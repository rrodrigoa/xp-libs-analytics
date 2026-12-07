"""Dependency-light feature checks, suitable for a fast preflight."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace

import pytest
from pydantic import BaseModel, Field

from xp_libs_analytics import (
    AnalyticsEngine,
    AnalyticsError,
    ParameterizedYamlQuery,
    Principal,
    RegisteredQuerySpec,
)
from xp_libs_analytics.catalog import catalog_entry, definition_digest, permitted
from xp_libs_analytics.result_pages import ResultPager


class Minimum(BaseModel):
    value: int = Field(default=0, ge=0, le=20)


TEMPLATE = """version: analytics.query/v1
dataset: {name: events}
filters: [{field: /value, op: gte, value: {$param: value}}]
aggregations: [{op: count, as: events}]
"""


def test_catalog_filters_revoked_fields():
    engine = AnalyticsEngine()
    engine.register_records(
        "events",
        [{"value": 1, "secret": 2}],
        metadata={
            "description": "Synthetic data",
            "fields": {
                "/value": {"description": "Allowed value", "unit": "count"},
                "/secret": {"description": "Protected"},
            },
        },
    )
    spec = RegisteredQuerySpec(
        ParameterizedYamlQuery(TEMPLATE, Minimum).compile(engine.limits),
        description="Count authorized events",
        version="1.0.0",
    )
    assert permitted(engine, spec)
    digest = definition_digest(spec)
    assert len(digest) == 64
    assert catalog_entry("events", spec, Minimum.model_json_schema())["version"] == "1.0.0"
    blocked = engine._authorized_view(replace(engine.principal, fields=frozenset({"/secret"})))
    assert not permitted(blocked, spec)
    assert "/value" not in blocked.describe("events")["metadata"]["fields"]
    assert "/secret" in blocked.describe("events")["metadata"]["fields"]
    engine.replace_records("events", [{"value": 2}])
    assert "metadata" not in engine.describe("events")


def test_template_compiles_once_and_rejects_injected_structure():
    engine = AnalyticsEngine()
    compiled = ParameterizedYamlQuery(TEMPLATE, Minimum).compile(engine.limits)
    assert compiled._compiled_json is not None
    assert compiled.bind({"value": 4}, engine.limits).filters[0].value == 4
    illegal = TEMPLATE.replace("field: /value", "field: {$param: value}")
    with pytest.raises(AnalyticsError):
        ParameterizedYamlQuery(illegal, Minimum).compile(engine.limits)


def test_result_cursor_rejects_tampering_cross_owner_and_stale_snapshot():
    engine = AnalyticsEngine()
    engine.register_records("events", [{"value": 1}])
    pages = ResultPager(page_size=2)
    result = pages.first_page(
        {
            "status": "OK",
            "rows": [{"value": i} for i in range(5)],
            "dataset": {"name": "events", "revision": 1},
        },
        engine,
        "events",
        1,
        {"/value"},
    )
    cursor = result["pagination"]["next_cursor"]
    assert [r["value"] for r in pages.read(cursor, engine)["rows"]] == [2, 3]
    with pytest.raises(AnalyticsError) as denied:
        pages.read(cursor + "a", engine)
    assert denied.value.code.value == "ACCESS_DENIED"
    other = AnalyticsEngine(principal=Principal("different-owner"), store=engine.store)
    with pytest.raises(AnalyticsError) as denied:
        pages.read(cursor, other)
    assert denied.value.code.value == "ACCESS_DENIED"
    engine.replace_records("events", [{"value": 9}])
    with pytest.raises(AnalyticsError) as denied:
        pages.read(cursor, engine)
    assert denied.value.code.value == "ACCESS_DENIED"


def test_execution_receipt_is_value_free():
    engine = AnalyticsEngine()
    engine.register_records("events", [{"value": 4}])
    events = []
    engine.telemetry = events.append

    @contextmanager
    def execution():
        with engine.registry.snapshot("events") as snapshot:
            yield (
                "events",
                "private-planner-fingerprint",
                snapshot,
                engine.clock(),
                lambda: {
                    "status": "OK",
                    "rows": [{"n": 1}],
                    "truncated": False,
                    "evidence": {},
                    "error": None,
                },
            )

    response = engine._execute(
        execution,
        definition={
            "key": "count",
            "version": "1.0.0",
            "digest": "d" * 64,
        },
    )
    receipt = response["receipt"]
    assert receipt["definition"] == {
        "key": "count",
        "version": "1.0.0",
        "digest": "d" * 64,
    }
    assert receipt["snapshot_revision"] == 1
    assert "private-planner-fingerprint" not in str(response)
    assert events[-1]["result_rows"] == 1
    assert "planning_seconds" in events[-1] and "execution_seconds" in events[-1]
