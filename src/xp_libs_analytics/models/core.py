"""Common immutable query value objects and operator vocabularies."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

Scalar = bool | int | float | str | None
LEAF_OPS = (
    "eq ne gt gte lt lte in not_in between is_null is_not_null "
    "is_missing is_present contains starts_with ends_with"
).split()
LEGACY_FILTER_OPS = LEAF_OPS + ["and", "or", "not"]
FILTER_OPS = LEGACY_FILTER_OPS + [
    "not_contains",
    "word",
    "like",
    "ilike",
    "regex",
    "fuzzy",
    "match",
]
AGG_OPS = (
    "count count_non_null null_count missing_count count_distinct sum avg min max "
    "median p50 p90 p95 p99 stddev variance count_if sum_if avg_if ratio_if"
).split()
HAVING_OPS = "eq ne gt gte lt lte between is_null is_not_null and or not".split()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, populate_by_name=False)
