"""Exceptional exits and trust boundaries introduced by the runtime decomposition."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta

import pytest

from xp_libs_analytics import AnalyticsEngine, AnalyticsError, Limits, Principal
from xp_libs_analytics.datasets.metadata import DatasetMetadata, coerce_metadata, visible_metadata
from xp_libs_analytics.ingest import DatasetStore
from xp_libs_analytics.queries import pagination
from xp_libs_analytics.queries.catalog import RegisteredQuerySpec, permitted
from xp_libs_analytics.queries.pagination import ResultPager

QUERY = """version: analytics.query/v1
dataset: {name: events}
aggregations: [{op: count, as: n}]
"""


@pytest.mark.parametrize("stage", ["prepare", "execute", "exit", "result", "definition", "trace"])
def test_execution_releases_slot_and_lease_on_every_exception(stage):
    engine = AnalyticsEngine(limits=Limits(max_concurrency=1))
    engine.register_records("events", [{"secret": "PRIVATE_VALUE"}])
    events = []
    engine.telemetry = events.append

    @contextmanager
    def prepare():
        with engine.registry.snapshot("events") as snapshot:
            if stage == "prepare":
                raise AnalyticsError("QUERY_MALFORMED")

            def execute():
                if stage == "execute":
                    raise RuntimeError("PRIVATE_VALUE")
                return {
                    "status": "OK",
                    "rows": [{"n": 1}],
                    "evidence": {},
                    "error": None,
                    "padding": "x" * engine.limits.max_result_bytes if stage == "result" else "",
                }

            yield "events", "safe-fingerprint", snapshot, engine.clock(), execute
            if stage == "exit":
                raise RuntimeError("PRIVATE_VALUE")

    class Tracer:
        @contextmanager
        def start_as_current_span(self, name):
            yield
            raise RuntimeError("PRIVATE_VALUE")

    if stage == "trace":
        engine.tracer = Tracer()
    result = engine._execute(prepare, {} if stage == "definition" else None)
    expected = {
        "prepare": "QUERY_MALFORMED",
        "result": "RESOURCE_RESULT_LIMIT",
    }.get(stage, "EXECUTION_BACKEND_ERROR")
    assert result["error"]["code"] == expected
    assert events[-1]["outcome"] == "ERROR"
    assert not engine.store._readers
    assert engine._slots.acquire(blocking=False)
    engine._slots.release()
    assert "PRIVATE_VALUE" not in json.dumps(events)
    engine.tracer = None
    assert engine.query_yaml(QUERY)["rows"] == [{"n": 1}]


def test_execution_concurrency_and_callback_failure_release_admission(monkeypatch):
    from xp_libs_analytics.engine import backend

    engine = AnalyticsEngine(limits=Limits(max_concurrency=1))
    engine.register_records("events", [{}])
    entered, resume = threading.Event(), threading.Event()
    original = backend.execute_plan

    def pause(*args):
        entered.set()
        assert resume.wait(10)
        return original(*args)

    def unavailable(event):
        raise RuntimeError("PRIVATE_VALUE")

    engine.telemetry = unavailable
    monkeypatch.setattr(backend, "execute_plan", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(engine.query_yaml, QUERY)
        try:
            assert entered.wait(10)
            denied = engine.query_yaml(QUERY)
            assert denied["error"]["code"] == "RESOURCE_CONCURRENCY_LIMIT"
        finally:
            resume.set()
        assert pending.result(timeout=10)["rows"] == [{"n": 1}]
    assert engine.query_yaml(QUERY)["rows"] == [{"n": 1}]


def result_page(pager, engine):
    return pager.first_page(
        {"status": "OK", "rows": [{"n": i} for i in range(5)]},
        engine,
        "events",
        engine.describe("events")["revision"],
        {"/value"},
    )


@pytest.mark.parametrize("shared_store", [False, True])
def test_cursor_cannot_cross_namespaces_with_identical_owner_name_revision(shared_store):
    first = AnalyticsEngine()
    second = first.create_context() if shared_store else AnalyticsEngine(principal=first.principal)
    first.register_records("events", [{"value": "PRIVATE_VALUE"}])
    second.register_records("events", [{"value": "public"}])
    assert first.describe("events")["revision"] == second.describe("events")["revision"]
    pager = ResultPager(page_size=2)
    cursor = result_page(pager, first)["pagination"]["next_cursor"]
    with pytest.raises(AnalyticsError) as denied:
        pager.read(cursor, second)
    assert denied.value.code == "ACCESS_DENIED"


def test_cursor_replay_returns_independent_pages_and_expiry_eviction_deny(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(pagination, "monotonic", lambda: now[0])
    engine = AnalyticsEngine()
    engine.register_records("events", [{"value": 1}])
    pager = ResultPager(page_size=2, max_entries=1, ttl_seconds=1)
    cursor = result_page(pager, engine)["pagination"]["next_cursor"]
    page = pager.read(cursor, engine)
    assert page == pager.read(cursor, engine)  # Retries are intentionally idempotent.
    page["rows"][0]["n"] = 99
    assert pager.read(cursor, engine)["rows"] == [{"n": 2}, {"n": 3}]
    last_cursor = page["pagination"]["next_cursor"]
    assert pager.read(last_cursor, engine)["pagination"]["next_cursor"] is None
    result_page(pager, engine)
    with pytest.raises(AnalyticsError) as denied:
        pager.read(cursor, engine)
    assert denied.value.code == "ACCESS_DENIED"
    cursor = result_page(pager, engine)["pagination"]["next_cursor"]
    now[0] = 1.0
    with pytest.raises(AnalyticsError) as denied:
        pager.read(cursor, engine)
    assert denied.value.code == "ACCESS_DENIED"


@pytest.mark.parametrize("cursor", [None, 2, "x" * 257, "bad", "a:0:" + "0" * 64])
def test_malformed_cursors_are_opaque(cursor):
    with pytest.raises(AnalyticsError) as denied:
        ResultPager().read(cursor, AnalyticsEngine())
    assert denied.value.code == "ACCESS_DENIED"


def test_pager_bounds_cache_bytes_and_does_not_cache_small_or_error_results():
    engine = AnalyticsEngine()
    engine.register_records("events", [{"value": 1}])
    pager = ResultPager(page_size=2, max_bytes=4096)
    for result in [
        {"status": "ERROR", "rows": []},
        {"status": "OK", "rows": [{"n": 1}]},
        {"status": "OK", "rows": [{"n": "x" * 2048}] * 3},
    ]:
        assert pager.first_page(result, engine, "events", 1, set()) is result
        assert not pager._entries
    result_page(pager, engine)
    assert sum(len(x.serialized.encode()) for x in pager._entries.values()) <= 4096


def test_pagination_metadata_and_later_pages_obey_response_byte_limit():
    engine = AnalyticsEngine()
    engine.register_records("events", [{"value": 1}])
    pager = ResultPager(page_size=2)
    result = {"status": "OK", "rows": [{"n": i} for i in range(5)]}
    engine.limits = replace(engine.limits, max_result_bytes=len(json.dumps(result).encode()))
    assert pager.first_page(result, engine, "events", 1, {"/value"}) is result
    assert not pager._entries
    engine.limits = replace(engine.limits, max_result_bytes=4096)
    cursor = result_page(pager, engine)["pagination"]["next_cursor"]
    engine.limits = replace(engine.limits, max_result_bytes=8)
    with pytest.raises(AnalyticsError) as error:
        pager.read(cursor, engine)
    assert error.value.code == "RESOURCE_RESULT_LIMIT"


@pytest.mark.parametrize(
    "section",
    [
        "filters: [{op: not, condition: {op: eq, field: /secret, value: 1}}]",
        "filters: [{match: {fields: [/secret], patterns: [{op: eq, value: x}], mode: any}}]",
        "aggregations: [{op: count_if, where: {op: eq, field: /secret, value: 1}, as: n}]",
        "group_by: [{field: /secret, as: key}]",
        "casts: [{field: /secret, to: string, on_error: reject}]",
        "time_range: {field: /secret, last_minutes: 10}",
    ],
)
def test_catalog_hides_all_source_field_forms(section):
    engine = AnalyticsEngine()
    engine.register_records("events", [{"secret": 1, "value": 2}])
    query = QUERY if section.startswith("aggregations:") else QUERY + section + "\n"
    if section.startswith("aggregations:"):
        query = QUERY.split("aggregations:")[0] + section + "\n"
    spec = RegisteredQuerySpec(query, description="Private query")
    assert permitted(engine, spec)
    denied = engine._authorized_view(replace(engine.principal, fields=frozenset({"/value"})))
    assert not permitted(denied, spec)
    engine.replace_records("events", [{"value": 2}])
    assert not permitted(engine, spec)


def test_catalog_revoked_scope_and_expired_snapshot():
    engine = AnalyticsEngine()
    engine.register_records("events", [{}])
    spec = RegisteredQuerySpec(QUERY, description="Count")
    assert permitted(engine, spec)
    assert not permitted(
        engine._authorized_view(replace(engine.principal, scopes=frozenset())), spec
    )
    now = engine.clock()
    engine.clock = lambda: now + timedelta(seconds=engine.limits.ttl_seconds)
    assert not permitted(engine, spec)


def test_store_owns_retirement_and_rejects_foreign_replacement():
    store = DatasetStore(Limits())
    owner = Principal("owner")
    engine = AnalyticsEngine(principal=owner, store=store)
    engine.register_records("events", [{"value": 1}])
    with engine.registry.snapshot("events") as snapshot:
        for mutate in [
            lambda: store.release(snapshot.handle, Principal("other")),
            lambda: store.register(
                [], Principal("other"), engine.clock(), replaces=snapshot.handle
            ),
        ]:
            with pytest.raises(AnalyticsError) as denied:
                mutate()
            assert denied.value.code == "ACCESS_DENIED"
        assert snapshot.handle.id not in store._retired
        store.release(snapshot.handle, owner)
        assert store.get_snapshot(snapshot.handle, owner, engine.clock()) is snapshot
    assert not store._snapshots
    store.release(snapshot.handle, owner)  # Idempotent after final lease reclamation.


def test_semantic_time_field_is_validated_copied_and_redacted():
    assert coerce_metadata(None) is None
    meta = DatasetMetadata(time_field="/time", fields={"/time": {"unit": "seconds"}})
    copied = coerce_metadata(meta)
    assert copied == meta and copied is not meta
    assert visible_metadata(meta, {"/time"})["time_field"] == "/time"
    assert "time_field" not in visible_metadata(meta, set())
    assert visible_metadata(meta, set())["fields"] == {}
    for raw in [{"time_field": "not-a-pointer"}, {"fields": {"bad": {}}}]:
        with pytest.raises(AnalyticsError) as error:
            coerce_metadata(raw)
        assert error.value.code == "QUERY_INVALID_POINTER"
