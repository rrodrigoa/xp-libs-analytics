"""Owns query execution lifecycle, admission, receipts and telemetry.

The AnalyticsEngine owns datasets and policy; this collaborator owns one
execution lifecycle and releases its slot even when execution fails.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from time import monotonic
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from xp_libs_analytics.errors import AnalyticsError

from .contracts import Execution

if TYPE_CHECKING:
    from .engine import AnalyticsEngine


class QueryExecutor:
    def __init__(self, engine: AnalyticsEngine) -> None:
        self._engine = engine

    def run(
        self,
        prepare: Callable[[], AbstractContextManager[Execution]],
        definition: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        query_id = uuid4().hex
        started = monotonic()
        event: dict[str, Any] = {
            "query_id": query_id,
            "event": "query",
            "principal_hash": hashlib.sha256(self._engine.principal.id.encode()).hexdigest(),
            "outcome": "ERROR",
        }
        acquired = False
        try:
            with self._engine._span("xp.analytics.admission"):
                self._engine._take_quota()
                acquired = self._engine._slots.acquire(blocking=False)
            if not acquired:
                raise AnalyticsError("RESOURCE_CONCURRENCY_LIMIT")
            planning_started = monotonic()
            with (
                self._engine._span("xp.analytics.plan"),
                prepare() as (dataset, fingerprint, snapshot, now, execute),
            ):
                event["planning_seconds"] = monotonic() - planning_started
                event["plan_fingerprint"] = fingerprint
                event["snapshot_id"] = snapshot.handle.id
                event["snapshot_revision"] = snapshot.handle.revision
                executing_started = monotonic()
                with self._engine._span("xp.analytics.execute"):
                    result = execute()
                event["execution_seconds"] = monotonic() - executing_started
                result.update(
                    version="analytics.result/v1",
                    query_id=query_id,
                    dataset={
                        "name": dataset,
                        "revision": snapshot.handle.revision,
                    },
                )
                if result["status"] != "ERROR":
                    result["evidence"].update(
                        schema_revision=snapshot.handle.revision,
                        source_kind=snapshot.source_kind,
                        computed_at=now.isoformat().replace("+00:00", "Z"),
                    )
                if result["status"] != "ERROR":
                    receipt: dict[str, Any] = {
                        "query_id": query_id,
                        "dataset": dataset,
                        "snapshot_revision": snapshot.handle.revision,
                        "source_kind": snapshot.source_kind,
                        "computed_at": now.isoformat().replace("+00:00", "Z"),
                        "input_rows": snapshot.row_count,
                        "returned_rows": len(result.get("rows", [])),
                        "truncated": result.get("truncated", False),
                    }
                    if definition is not None:
                        # A registered definition fingerprint excludes runtime values.
                        # Never expose source code or raw parameter values here.
                        receipt["definition"] = {
                            "key": definition["key"],
                            "version": definition["version"],
                            "digest": definition["digest"],
                        }
                    # Do not expose plan fingerprints derived from low-entropy
                    # private parameter values to an untrusted MCP caller.
                    result["receipt"] = receipt
                if (
                    len(json.dumps(result, allow_nan=False).encode("utf-8"))
                    > self._engine.limits.max_result_bytes
                ):
                    raise AnalyticsError("RESOURCE_RESULT_LIMIT")
                event["result_rows"] = len(result.get("rows", []))
                event["outcome"] = result["status"]
                if result["status"] == "ERROR":
                    event["error_code"] = result["error"]["code"]
                return result
        except AnalyticsError as exc:
            event["outcome"] = "ERROR"
            event["error_code"] = exc.code.value
            return exc.envelope(query_id)
        except Exception:
            event["outcome"] = "ERROR"
            event["error_code"] = "EXECUTION_BACKEND_ERROR"
            return AnalyticsError("EXECUTION_BACKEND_ERROR").envelope(query_id)
        finally:
            if acquired:
                self._engine._slots.release()
            if self._engine.telemetry is not None:
                event["duration_seconds"] = monotonic() - started
                try:
                    self._engine.telemetry(event)
                except Exception:  # noqa: S110 -- do not log sensitive host hook exceptions
                    # A host observability outage cannot alter analytical results.
                    pass
