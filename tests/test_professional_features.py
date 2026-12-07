"""Professional agent catalog, evidence, isolation and continuation regressions."""

from dataclasses import replace

import polars as pl
import pytest
from fastmcp import Client
from pydantic import BaseModel

from examples.registered_queries import YAML_COUNT, PageParams, list_values
from xp_libs_analytics import (
    AnalyticsEngine,
    AnalyticsError,
    DatasetMetadata,
    ParameterizedYamlQuery,
    PolarsQuery,
    RegisteredQuerySpec,
)
from xp_libs_analytics.catalog import definition_digest
from xp_libs_analytics.mcp.server import create_server


def test_semantic_metadata_follows_revision_and_hides_denied_fields():
    engine = AnalyticsEngine()
    metadata = DatasetMetadata.model_validate(
        {
            "description": "Event measurements",
            "grain": "one record per event",
            "fields": {
                "/value": {"description": "Measured value", "unit": "ms"},
                "/secret": {"description": "Internal identifier"},
            },
        }
    )
    engine.register_records("events", [{"value": 3, "secret": "hidden"}], metadata=metadata)
    restricted = engine._authorized_view(replace(engine.principal, fields=frozenset({"/value"})))
    public = restricted.describe("events")
    assert public["metadata"]["grain"] == "one record per event"
    assert public["metadata"]["fields"] == {
        "/value": {"description": "Measured value", "unit": "ms"}
    }
    engine.replace_records("events", [{"value": 5}])
    assert "metadata" not in engine.describe("events")


def test_catalog_definition_digest_changes_with_implementation():
    def alternative(df: pl.DataFrame, params: BaseModel) -> pl.DataFrame:
        return df.select(pl.len().cast(pl.Int64).alias("value"))

    a = RegisteredQuerySpec(
        PolarsQuery("events", ("/value",), list_values, PageParams, {"value": "integer"}),
        description="Return event values",
        version="1.0.0",
    )
    b = replace(a, definition=replace(a.definition, transform=alternative))
    assert definition_digest(a) != definition_digest(b)


@pytest.mark.asyncio
async def test_registered_catalog_visibility_receipt_and_page_revocation():
    engine = AnalyticsEngine(isolated=True, native_transforms={"values": list_values})
    engine.register_records("events", [{"value": i, "secret": i} for i in range(5)])
    current = [engine]
    definition = RegisteredQuerySpec(
        PolarsQuery(
            "events",
            ("/value",),
            list_values,
            PageParams,
            {"value": "integer"},
            max_output_rows=100,
        ),
        title="Event Values",
        description="Return numeric event values",
        use_when="The user wants individual authorized event measurements.",
        version="1.0.0",
    )
    # Hosted catalog: no globally enumerated generated tools by default.
    with pytest.raises(ValueError, match="shared generated catalog"):
        create_server(
            context_resolver=lambda: current[0],
            registered_queries={"values": definition},
            generated_tools=True,
        )
    server = create_server(
        context_resolver=lambda: current[0],
        registered_queries={"values": definition},
        enable_result_pages=True,
        result_page_size=2,
    )
    async with Client(server) as client:
        names = {tool.name for tool in await client.list_tools()}
        assert {"analytics_list_registered_queries", "analytics_result_page"} <= names
        catalog = await client.call_tool("analytics_list_registered_queries", {})
        entry = catalog.structured_content["queries"][0]
        assert entry["description"] == definition.description
        assert entry["definition_digest"] == definition_digest(definition)
        result = await client.call_tool(
            "analytics_query_by_key",
            {
                "key": "values",
                "parameters": {"min_value": 0},
            },
        )
        page = result.structured_content
        assert [r["value"] for r in page["rows"]] == [0, 1]
        assert page["receipt"]["definition"]["version"] == "1.0.0"
        assert "min_value" not in str(page["receipt"])
        token = page["pagination"]["next_cursor"]
        second = (
            await client.call_tool("analytics_result_page", {"cursor": token})
        ).structured_content
        assert [r["value"] for r in second["rows"]] == [2, 3]
        denied = engine._authorized_view(replace(engine.principal, fields=frozenset()))
        current[0] = denied
        hidden = (
            await client.call_tool("analytics_list_registered_queries", {})
        ).structured_content
        assert hidden["queries"] == []
        invalid = (
            await client.call_tool(
                "analytics_describe_query", {"key": "values"}, raise_on_error=False
            )
        ).structured_content
        assert invalid["error"]["code"] == "ACCESS_DENIED"
        page_denied = (
            await client.call_tool("analytics_result_page", {"cursor": token}, raise_on_error=False)
        ).structured_content
        assert page_denied["error"]["code"] == "ACCESS_DENIED"
        current[0] = engine
        engine.replace_records("events", [{"value": 9}])
        stale = (
            await client.call_tool("analytics_result_page", {"cursor": token}, raise_on_error=False)
        ).structured_content
        assert stale["error"]["code"] == "ACCESS_DENIED"


def test_parameterized_registration_compiles_and_rejects_invalid_template():
    with pytest.raises(AnalyticsError):
        create_server(
            registered_queries={
                "broken": ParameterizedYamlQuery(
                    "version: analytics.query/v1\ndataset: {name: {$param: min_value}}\n"
                    "aggregations: [{op: count, as: count}]",
                    PageParams,
                )
            }
        )
    server = create_server(registered_queries={"normal": YAML_COUNT})
    assert server is not None


def test_trace_callback_receives_bounded_metrics_and_no_values():
    """No native runtime needed: execute a fake approved result via the real SDK."""
    engine = AnalyticsEngine()
    engine.register_records("events", [{"value": 1}])
    events = []
    engine.telemetry = events.append

    class Tracer:
        def __init__(self):
            self.names = []

        def start_as_current_span(self, name):
            from contextlib import nullcontext

            self.names.append(name)
            return nullcontext()

    tracer = Tracer()
    engine.tracer = tracer

    class FakeExecution:
        def __enter__(self):
            with engine.registry.snapshot("events") as snapshot:
                self._snapshot = snapshot
                return (
                    "events",
                    "static-digest",
                    snapshot,
                    engine.clock(),
                    lambda: {
                        "status": "OK",
                        "rows": [{"count": 1}],
                        "evidence": {},
                        "error": None,
                        "truncated": False,
                    },
                )

        def __exit__(self, *exc):
            return False

    result = engine._execute(lambda: FakeExecution())
    assert result["receipt"]["snapshot_revision"] == 1
    assert result["receipt"]["returned_rows"] == 1
    assert events and events[-1]["result_rows"] == 1
    assert {"xp.analytics.plan", "xp.analytics.execute"} <= set(tracer.names)
    assert "value" not in str(events)
