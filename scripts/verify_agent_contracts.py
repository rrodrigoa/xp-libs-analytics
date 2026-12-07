"""Offline, dependency-light contract verification for release preparation.

Run from a checkout after installing the project. This script deliberately does
not execute Polars workloads; the CI pytest matrix covers those workloads.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from pydantic import BaseModel, Field

from xp_libs_analytics import (
    AnalyticsEngine,
    AnalyticsError,
    DatasetMetadata,
    ParameterizedYamlQuery,
    RegisteredQuerySpec,
)
from xp_libs_analytics.catalog import catalog_entry, permitted
from xp_libs_analytics.result_pages import ResultPager


class Filter(BaseModel):
    minimum: int = Field(default=0, ge=0, le=100)


def verify() -> None:
    engine = AnalyticsEngine()
    metadata = DatasetMetadata.model_validate(
        {
            "description": "Synthetic observations",
            "fields": {"/value": {"description": "Measurement", "unit": "count"}},
        }
    )
    engine.register_records("observations", [{"value": 3}], metadata=metadata)
    assert engine.describe("observations")["metadata"]["fields"]["/value"]["unit"] == "count"

    template = ParameterizedYamlQuery(
        "version: analytics.query/v1\n"
        "dataset: {name: observations}\n"
        "filters: [{field: /value, op: gte, value: {$param: minimum}}]\n"
        "aggregations: [{op: count, as: n}]\n",
        Filter,
    )
    compiled = template.compile(engine.limits)
    assert compiled._compiled_json is not None
    assert compiled.bind({"minimum": 2}, engine.limits).dataset.name == "observations"
    spec = RegisteredQuerySpec(compiled, description="Count observations", version="1.0.0")
    assert permitted(engine, spec)
    record = catalog_entry("count", spec, Filter.model_json_schema())
    assert record["version"] == "1.0.0" and record["definition_digest"]
    restricted = engine._authorized_view(replace(engine.principal, fields=frozenset()))
    assert not permitted(restricted, spec)
    assert restricted.describe("observations")["metadata"]["fields"] == {}

    fake_result = {
        "status": "OK",
        "rows": [{"value": x} for x in range(5)],
        "dataset": {"name": "observations", "revision": 1},
        "receipt": {"query_id": "synthetic"},
    }
    pages = ResultPager(page_size=2)
    first = pages.first_page(fake_result, engine, "observations", 1, {"/value"})
    assert len(first["rows"]) == 2
    next_page = pages.read(first["pagination"]["next_cursor"], engine)
    assert [x["value"] for x in next_page["rows"]] == [2, 3]
    try:
        pages.read(first["pagination"]["next_cursor"], restricted)
    except AnalyticsError as exc:
        assert exc.code.value == "ACCESS_DENIED"
    else:
        raise AssertionError("Revoked field access was not enforced")
    engine.replace_records("observations", [{"value": 9}])
    try:
        pages.read(first["pagination"]["next_cursor"], engine)
    except AnalyticsError as exc:
        assert exc.code.value == "ACCESS_DENIED"
    else:
        raise AssertionError("Stale result page unexpectedly succeeded")

    base = Path(__file__).resolve().parents[1]
    assert (base / "docs" / "COMPATIBILITY.md").is_file()
    print(
        json.dumps(
            {
                "result": "PASS",
                "checks": [
                    "metadata",
                    "authorization",
                    "template-binding",
                    "catalog",
                    "versioned-definition",
                    "opaque-paging",
                    "revocation",
                    "snapshot-replacement",
                ],
            }
        )
    )


if __name__ == "__main__":
    verify()
