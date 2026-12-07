"""Exercise actual installed adapters and resources outside the source checkout."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from pydantic import BaseModel

if TYPE_CHECKING:
    import polars as pl


class Parameters(BaseModel):
    minimum: int = 2


def count_values(frame: pl.DataFrame, parameters: BaseModel) -> pl.DataFrame:
    import polars as pl

    assert isinstance(parameters, Parameters)
    assert frame.columns == ["row_index", "/value", "present:/value"]
    return frame.filter(pl.col("/value") >= parameters.minimum).select(
        pl.len().cast(pl.Int64).alias("count")
    )


async def main() -> None:
    from fastmcp import Client
    from smoke_mcp import Parameters, count_values

    from xp_libs_analytics import (
        AnalyticsEngine,
        AnalyticsQuery,
        ParameterizedYamlQuery,
        PolarsQuery,
    )
    from xp_libs_analytics.mcp.factory import create_server
    from xp_libs_analytics.mcp.server import create_server as legacy_create_server

    assert create_server is legacy_create_server
    engine = AnalyticsEngine(isolated=True, native_transforms={"count": count_values})
    engine.register_records("events", [{"value": 1, "private": 9}, {"value": 3, "private": 8}])
    async with Client(create_server(engine)) as client:
        assert len(await client.list_tools()) == 9
        assert len(await client.list_resources()) == 32
        for uri, expected in [
            ("analytics://skill/generic-analytics", "NO_DATA"),
            ("analytics://query-language/v1", "ratio_if"),
            ("analytics://string-matching/v1", "RapidFuzz"),
            ("analytics://examples/01_count_all.yaml", "analytics.query/v1"),
        ]:
            assert expected in (await client.read_resource(uri))[0].text

    template = """version: analytics.query/v1
dataset: {name: events}
filters: [{op: gte, field: /value, value: {$param: minimum}}]
aggregations: [{op: count, as: count}]
"""
    fixed = template.replace("{$param: minimum}", "2")
    definitions = {
        "yaml": fixed,
        "typed": AnalyticsQuery.model_validate_json(
            '{"version":"analytics.query/v1","dataset":{"name":"events"},'
            '"filters":[{"op":"gte","field":"/value","value":2}],'
            '"aggregations":[{"op":"count","as":"count"}]}'
        ),
        "parameterized": ParameterizedYamlQuery(template, Parameters),
        "native": PolarsQuery(
            "events", ("/value",), count_values, Parameters, {"count": "integer"}
        ),
    }
    server = create_server(engine, registered_queries=definitions, generated_tools=True)
    async with Client(server) as client:
        for key in definitions:
            for tool, args in [
                ("analytics_query_by_key", {"key": key}),
                ("analytics_registered_" + key, {}),
            ]:
                result = (await client.call_tool(tool, args)).structured_content
                assert result["rows"] == [{"count": 1}], result
                assert result["receipt"]["definition"]["key"] == key
    print("Installed MCP resources, fixed/typed/parameterized/native tools and workers passed")


if __name__ == "__main__":
    asyncio.run(main())
