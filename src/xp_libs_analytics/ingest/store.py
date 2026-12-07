"""Immutable revisioned snapshot storage, leasing, quotas and reclamation."""

from __future__ import annotations

import json
import secrets
import threading
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from xp_libs_analytics.errors import AnalyticsError
from xp_libs_analytics.policy import Limits, Principal, RequestBudget

from .records import admit, flatten, kind


@dataclass(frozen=True)
class DatasetHandle:
    id: str
    revision: int = 1


@dataclass(frozen=True)
class Snapshot:
    handle: DatasetHandle
    owner: str
    created: datetime
    expires: datetime
    payload: str
    schema_json: str
    row_count: int
    byte_count: int
    source_kind: str

    def records(self) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], json.loads(self.payload))

    def schema(self) -> dict[str, Any]:
        return cast(dict[str, Any], json.loads(self.schema_json))


class DatasetStore:
    def __init__(self, limits: Limits) -> None:
        self.limits = limits
        self._snapshots: dict[str, Snapshot] = {}
        self._budgets: dict[str, RequestBudget] = {}
        self._readers: dict[str, int] = {}
        self._retired: set[str] = set()
        self._lock = threading.RLock()

    def request_budget(self, principal: Principal) -> RequestBudget:
        with self._lock:
            if principal.id not in self._budgets:
                self._budgets[principal.id] = RequestBudget(self.limits)
            return self._budgets[principal.id]

    def expire(self, now: datetime) -> None:
        with self._lock:
            for ident, snapshot in list(self._snapshots.items()):
                if snapshot.expires <= now:
                    self._retire(ident)

    def _retire(self, ident: str) -> None:
        if self._readers.get(ident, 0):
            self._retired.add(ident)
        else:
            self._snapshots.pop(ident, None)
            self._retired.discard(ident)

    def acquire(self, handle: DatasetHandle, principal: Principal, now: datetime) -> Snapshot:
        with self._lock:
            snapshot = self.get_snapshot(handle, principal, now)
            self._readers[handle.id] = self._readers.get(handle.id, 0) + 1
            return snapshot

    def unpin(self, handle: DatasetHandle) -> None:
        with self._lock:
            count = self._readers[handle.id] - 1
            if count:
                self._readers[handle.id] = count
            else:
                del self._readers[handle.id]
                if handle.id in self._retired:
                    self._retire(handle.id)

    def release(self, handle: DatasetHandle, principal: Principal) -> None:
        """Retire an owned snapshot, including an expired or already removed one.

        Active leases keep their immutable payload until the last reader exits.
        The store owns synchronization and reclamation; callers never take its lock.
        """
        with self._lock:
            snapshot = self._snapshots.get(handle.id)
            if snapshot is not None and snapshot.owner != principal.id:
                raise AnalyticsError("ACCESS_DENIED")
            self._retire(handle.id)

    def register(
        self,
        data: Any,
        principal: Principal,
        now: datetime,
        *,
        ndjson: bool = False,
        replaces: DatasetHandle | None = None,
        revision: int = 1,
    ) -> DatasetHandle:
        rows, size = admit(data, self.limits, ndjson=ndjson)
        flat = [flatten(row) for row in rows]
        paths = sorted({p for row in flat for p in row})
        schema = {}
        for p in paths:
            values = [row[p] for row in flat if p in row]
            types = sorted({kind(v) for v in values})
            nonnull = set(types) - {"null"}
            resolved = (
                "float"
                if nonnull == {"integer", "float"}
                else next(iter(nonnull))
                if len(nonnull) == 1
                else "null"
                if not nonnull
                else "mixed"
            )
            if resolved == "float" and any(type(v) is int and abs(v) > 2**53 for v in values):
                raise AnalyticsError("INPUT_INVALID_NUMBER")
            schema[p] = {
                "types": types,
                "type": resolved,
                "present": len(values),
                "null": sum(v is None for v in values),
                "missing": len(rows) - len(values),
            }
        with self._lock:
            replaced = self._snapshots.get(replaces.id) if replaces else None
            if replaced is not None and replaced.owner != principal.id:
                raise AnalyticsError("ACCESS_DENIED")
            self.expire(now)
            old = self._snapshots.get(replaces.id) if replaces else None
            reclaim = old.byte_count if old and not self._readers.get(old.handle.id) else 0
            if (
                size + sum(s.byte_count for s in self._snapshots.values()) - reclaim
                > self.limits.max_total_bytes
            ):
                raise AnalyticsError("RESOURCE_MEMORY_LIMIT")
            if (
                sum(
                    s.owner == principal.id and k not in self._retired
                    for k, s in self._snapshots.items()
                )
                - int(old is not None and old.handle.id not in self._retired)
                >= self.limits.max_datasets
            ):
                raise AnalyticsError("RESOURCE_DATASETS_LIMIT")
            handle = DatasetHandle("ds_" + secrets.token_urlsafe(24), revision)
            self._snapshots[handle.id] = Snapshot(
                handle,
                principal.id,
                now,
                now + timedelta(seconds=self.limits.ttl_seconds),
                json.dumps(rows, ensure_ascii=False),
                json.dumps(schema, sort_keys=True),
                len(rows),
                size,
                "inline_json" if isinstance(data, (str, bytes)) else "in_memory",
            )
            if replaces:
                self._retire(replaces.id)
            return handle

    def get_snapshot(
        self, handle: DatasetHandle | str, principal: Principal, now: datetime
    ) -> Snapshot:
        ident = handle.id if isinstance(handle, DatasetHandle) else handle
        with self._lock:
            snapshot = self._snapshots.get(ident)
            if snapshot is None or snapshot.owner != principal.id:
                raise AnalyticsError("ACCESS_DENIED")
            if snapshot.expires <= now:
                raise AnalyticsError("DATASET_SNAPSHOT_STALE")
            return snapshot


def utc_now() -> datetime:
    return datetime.now(UTC)
