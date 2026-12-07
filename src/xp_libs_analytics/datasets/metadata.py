"""Trusted, bounded semantic descriptions of registered JSON datasets.

Metadata is host-authored. Never infer an authoritative unit, grain or meaning
from record values. The registry filters field metadata under current policy.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from xp_libs_analytics.ingest import pointer_tokens


class SemanticField(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    description: str = Field(default="", max_length=512)
    unit: str | None = Field(default=None, max_length=64)
    meaning: str | None = Field(default=None, max_length=128)
    sensitivity: str | None = Field(default=None, max_length=64)


class DatasetMetadata(BaseModel):
    """Optional semantic catalog contract supplied by a trusted host."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    description: str = Field(default="", max_length=1024)
    grain: str = Field(default="", max_length=256)
    time_field: str | None = None
    time_zone: str | None = Field(default=None, max_length=64)
    fields: dict[str, SemanticField] = Field(default_factory=dict, max_length=256)

    @model_validator(mode="after")
    def valid_pointers(self) -> DatasetMetadata:
        for path in self.fields:
            pointer_tokens(path)
        if self.time_field is not None:
            pointer_tokens(self.time_field)
        return self


def coerce_metadata(raw: DatasetMetadata | Mapping[str, Any] | None) -> DatasetMetadata | None:
    if raw is None:
        return None
    if isinstance(raw, DatasetMetadata):
        return DatasetMetadata.model_validate(raw.model_dump(), strict=True)
    return DatasetMetadata.model_validate(dict(raw), strict=True)


def visible_metadata(meta: DatasetMetadata, allowed: set[str]) -> dict[str, Any]:
    """Field references do not leak through denied paths, including time_field."""
    out = meta.model_dump(exclude_none=True)
    out["fields"] = {p: info for p, info in out["fields"].items() if p in allowed}
    if meta.time_field is not None and meta.time_field not in allowed:
        out.pop("time_field", None)
    return out
