"""Backward-compatible import surface; implementations live in focused packages."""

from xp_libs_analytics.datasets.metadata import (
    DatasetMetadata,
    SemanticField,
    coerce_metadata,
    visible_metadata,
)

__all__ = [
    "SemanticField",
    "DatasetMetadata",
    "coerce_metadata",
    "visible_metadata",
]
