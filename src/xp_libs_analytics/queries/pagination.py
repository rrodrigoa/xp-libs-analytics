"""Optional bounded, ephemeral pagination of already-computed analytics results.

This is *result* pagination, not source data scan pagination. Continuations
are bound to the current principal and the exact dataset revision; revocation
or replacement invalidates access. No source records or query source are stored.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
from collections import OrderedDict
from dataclasses import dataclass
from time import monotonic
from typing import TYPE_CHECKING, Any, cast

from xp_libs_analytics.errors import AnalyticsError

if TYPE_CHECKING:
    from xp_libs_analytics.sdk import AnalyticsEngine


@dataclass(frozen=True)
class _PageSet:
    owner: str
    dataset: str
    revision: int
    snapshot_id: str
    fields: tuple[str, ...]
    expires: float
    serialized: str
    count: int


class ResultPager:
    """Per-MCP-server cache with a strict size and lifetime budget."""

    def __init__(
        self,
        *,
        page_size: int = 50,
        max_entries: int = 64,
        max_bytes: int = 2 * 1024 * 1024,
        ttl_seconds: float = 300,
    ) -> None:
        if not 1 <= page_size <= 500 or not 1 <= max_entries <= 256 or max_bytes < 4096:
            raise ValueError("Invalid result pagination limits")
        if not 1 <= ttl_seconds <= 900:
            raise ValueError("Invalid result pagination TTL")
        self.page_size = page_size
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self.ttl_seconds = ttl_seconds
        self._secret = secrets.token_bytes(32)
        self._entries: OrderedDict[str, _PageSet] = OrderedDict()
        self._lock = threading.RLock()

    def _token(self, identifier: str, offset: int) -> str:
        body = f"{identifier}:{offset}"
        digest = hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()
        return f"{body}:{digest}"

    def _purge(self) -> None:
        now = monotonic()
        for identifier, entry in list(self._entries.items()):
            if entry.expires <= now:
                del self._entries[identifier]
        total = sum(len(x.serialized.encode("utf-8")) for x in self._entries.values())
        while self._entries and (total > self.max_bytes or len(self._entries) > self.max_entries):
            _, old = self._entries.popitem(last=False)
            total -= len(old.serialized.encode("utf-8"))

    def first_page(
        self,
        result: dict[str, Any],
        engine: AnalyticsEngine,
        dataset: str,
        revision: int,
        source_fields: set[str],
    ) -> dict[str, Any]:
        """Store a bounded computed result if it has more than one page."""
        rows = result.get("rows", [])
        if result.get("status") == "ERROR" or len(rows) <= self.page_size:
            return result
        text = json.dumps(result, ensure_ascii=False, allow_nan=False)
        if len(text.encode("utf-8")) > self.max_bytes:
            return result  # Preserve the successful response; do not cache it.
        identifier = secrets.token_urlsafe(18)
        with engine.registry.snapshot(dataset, revision=revision) as snapshot:
            snapshot_id = snapshot.handle.id
        entry = _PageSet(
            engine.principal.id,
            dataset,
            revision,
            snapshot_id,
            tuple(sorted(source_fields)),
            monotonic() + self.ttl_seconds,
            text,
            len(rows),
        )
        first = cast(dict[str, Any], json.loads(text))
        first["rows"] = first["rows"][: self.page_size]
        first["pagination"] = {
            "next_cursor": self._token(identifier, self.page_size),
            "total_result_rows": len(rows),
            "page_size": self.page_size,
        }
        if len(json.dumps(first, allow_nan=False).encode("utf-8")) > engine.limits.max_result_bytes:
            return result
        with self._lock:
            self._purge()
            self._entries[identifier] = entry
            self._purge()
        return first

    def read(self, cursor: str, engine: AnalyticsEngine) -> dict[str, Any]:
        """Recheck principal, field permissions and exact current snapshot revision."""
        try:
            if type(cursor) is not str or len(cursor) > 256:
                raise ValueError
            identifier, offset_text, digest = cursor.split(":")
            offset = int(offset_text)
            if len(digest) != 64 or not hmac.compare_digest(
                cursor, self._token(identifier, offset)
            ):
                raise ValueError
            with self._lock:
                self._purge()
                entry = self._entries.get(identifier)
            if (
                entry is None
                or entry.owner != engine.principal.id
                or offset < 1
                or offset >= entry.count
                or offset % self.page_size != 0
                or "read" not in engine.principal.scopes
                or not all(engine.principal.permits(f) for f in entry.fields)
            ):
                raise ValueError
            with engine.registry.snapshot(entry.dataset, revision=entry.revision) as snapshot:
                # Names and revision counters are local to a namespace. The same
                # owner can have independent contexts (or stores) with both equal.
                if snapshot.handle.id != entry.snapshot_id:
                    raise ValueError
            response = cast(dict[str, Any], json.loads(entry.serialized))
            end = min(offset + self.page_size, entry.count)
            response["rows"] = response["rows"][offset:end]
            response["pagination"] = {
                "next_cursor": self._token(identifier, end) if end < entry.count else None,
                "total_result_rows": entry.count,
                "page_size": self.page_size,
            }
        except (AttributeError, ValueError, TypeError, AnalyticsError):
            # Opaque denial deliberately hides key ownership, expiry and revisions.
            raise AnalyticsError("ACCESS_DENIED") from None
        if (
            len(json.dumps(response, allow_nan=False).encode("utf-8"))
            > engine.limits.max_result_bytes
        ):
            raise AnalyticsError("RESOURCE_RESULT_LIMIT")
        return response
