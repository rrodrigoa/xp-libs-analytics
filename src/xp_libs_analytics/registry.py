"""Backward-compatible import surface; implementations live in focused packages."""

from xp_libs_analytics.datasets.registry import (
    DatasetInfo,
    DatasetRegistry,
    RecordsSnapshotSource,
    SnapshotSource,
    _Namespace,
    validate_name,
)

__all__ = [
    "DatasetInfo",
    "DatasetRegistry",
    "RecordsSnapshotSource",
    "SnapshotSource",
    "_Namespace",
    "validate_name",
]
