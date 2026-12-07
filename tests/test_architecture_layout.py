"""Architectural regression tests: stable API, package boundaries and lifecycle."""

from __future__ import annotations

import ast
import importlib
import json
from pathlib import Path

import pytest

from xp_libs_analytics import AnalyticsEngine, AnalyticsQuery
from xp_libs_analytics.datasets.metadata import DatasetMetadata
from xp_libs_analytics.datasets.registry import DatasetRegistry
from xp_libs_analytics.ingest.records import admit, flatten, pointer_tokens
from xp_libs_analytics.ingest.store import DatasetStore
from xp_libs_analytics.models.aggregations import CountAggregate
from xp_libs_analytics.models.predicates import Eq
from xp_libs_analytics.models.schema import AnalyticsQuery as SchemaQuery
from xp_libs_analytics.policy import Limits
from xp_libs_analytics.queries.catalog import RegisteredQueryCatalog, RegisteredQuerySpec
from xp_libs_analytics.queries.definitions import ParameterizedYamlQuery
from xp_libs_analytics.queries.pagination import ResultPager

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "xp_libs_analytics"


def test_pydantic_query_json_schema_unchanged() -> None:
    """Mechanical module moves must not change the existing published query DSL."""
    fixture = json.loads((ROOT / "tests/fixtures/query-schema.json").read_text())
    assert AnalyticsQuery is SchemaQuery
    assert AnalyticsQuery.model_json_schema() == fixture
    assert Eq.model_fields["op"].annotation is not None
    assert CountAggregate.model_fields["op"].annotation is not None


def test_model_class_identities_resolve_in_both_owner_and_legacy_modules() -> None:
    from xp_libs_analytics import models

    for name in models.__all__:
        exported = getattr(models, name)
        if isinstance(exported, type):
            assert getattr(importlib.import_module(exported.__module__), name) is exported
    assert Eq.__module__ == "xp_libs_analytics.models.predicates"
    assert CountAggregate.__module__ == "xp_libs_analytics.models.aggregations"
    assert AnalyticsQuery.__module__ == "xp_libs_analytics.models.schema"


def test_legacy_exports_resolve_to_the_same_implementations() -> None:
    from xp_libs_analytics.catalog import RegisteredQueryCatalog as OldCatalog
    from xp_libs_analytics.ingest import DatasetStore as OldStore
    from xp_libs_analytics.metadata import DatasetMetadata as OldMetadata
    from xp_libs_analytics.registered import ParameterizedYamlQuery as OldDefinition
    from xp_libs_analytics.registry import DatasetRegistry as OldRegistry
    from xp_libs_analytics.result_pages import ResultPager as OldPager

    assert OldCatalog is RegisteredQueryCatalog
    assert OldStore is DatasetStore
    assert OldRegistry is DatasetRegistry
    assert OldMetadata is DatasetMetadata
    assert OldDefinition is ParameterizedYamlQuery
    assert OldPager is ResultPager


def test_query_catalog_is_defensive_and_authorization_is_dynamic() -> None:
    engine = AnalyticsEngine()
    engine.register_records("events", [{"x": 1}])
    query = RegisteredQuerySpec(
        definition=AnalyticsQuery.model_validate(
            {
                "version": "analytics.query/v1",
                "dataset": {"name": "events"},
                "filters": [{"op": "eq", "field": "/x", "value": 1}],
                "aggregations": [{"op": "count", "as": "n"}],
            }
        ),
        description="Count events",
    )
    originals = {"count": query}
    catalog = RegisteredQueryCatalog(originals)
    originals.clear()
    assert list(catalog) == ["count"]
    assert catalog.resolve("count", engine) == query
    assert list(catalog.visible(engine)) == [("count", query)]
    engine.unregister_dataset("events")
    assert list(catalog.visible(engine)) == []
    with pytest.raises(Exception) as error:
        catalog.resolve("count", engine)
    assert getattr(error.value, "code", None).value == "ACCESS_DENIED"


def test_ingestion_module_split_preserves_null_missing_and_revision() -> None:
    data, count = admit([{"a": None}, {}], Limits())
    assert count > 0 and len(data) == 2
    assert flatten(data[0]) == {"/a": None}
    assert flatten(data[1]) == {}
    assert pointer_tokens("/a~1b") == ["a/b"]
    engine = AnalyticsEngine()
    engine.register_records("observations", data)
    with engine.registry.snapshot("observations") as first:
        assert first.schema()["/a"]["null"] == 1
        assert first.schema()["/a"]["missing"] == 1
        engine.replace_records("observations", [{"a": 5}])
        assert first.records() == data
    assert engine.describe("observations")["revision"] == 2


def test_core_layers_do_not_import_mcp_adapter() -> None:
    """The transport must depend on the engine, never the reverse."""
    core = {"models", "ingest", "datasets", "queries", "engine", "matching", "policy"}
    for package in core:
        for path in (SRC / package).rglob("*.py"):
            syntax = ast.parse(path.read_text(), filename=str(path))
            for node in ast.walk(syntax):
                if isinstance(node, ast.ImportFrom):
                    assert not (node.module or "").startswith("xp_libs_analytics.mcp"), path
                elif isinstance(node, ast.Import):
                    assert all(
                        not alias.name.startswith("xp_libs_analytics.mcp") for alias in node.names
                    ), path
