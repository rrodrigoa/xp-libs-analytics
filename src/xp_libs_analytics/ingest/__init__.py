"""Public bounded-ingestion API; implementations organized by lifecycle."""

from .records import admit, flatten, kind, loads, pairs_hook, pointer_tokens, reject_constant
from .store import DatasetHandle, DatasetStore, Snapshot, utc_now

__all__ = [
    "admit",
    "flatten",
    "kind",
    "loads",
    "pairs_hook",
    "pointer_tokens",
    "reject_constant",
    "DatasetHandle",
    "DatasetStore",
    "Snapshot",
    "utc_now",
]
