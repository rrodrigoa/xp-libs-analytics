"""Typed aggregate expressions, including conditional aggregation."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field

from .core import StrictModel
from .predicates import Predicate


class CountAggregate(StrictModel):
    op: Literal["count"]
    alias: str = Field(alias="as")


class CountNonNullAggregate(StrictModel):
    op: Literal["count_non_null"]
    alias: str = Field(alias="as")
    field: str


class NullCountAggregate(StrictModel):
    op: Literal["null_count"]
    alias: str = Field(alias="as")
    field: str


class MissingCountAggregate(StrictModel):
    op: Literal["missing_count"]
    alias: str = Field(alias="as")
    field: str


class CountDistinctAggregate(StrictModel):
    op: Literal["count_distinct"]
    alias: str = Field(alias="as")
    field: str


class SumAggregate(StrictModel):
    op: Literal["sum"]
    alias: str = Field(alias="as")
    field: str


class AvgAggregate(StrictModel):
    op: Literal["avg"]
    alias: str = Field(alias="as")
    field: str


class MinAggregate(StrictModel):
    op: Literal["min"]
    alias: str = Field(alias="as")
    field: str


class MaxAggregate(StrictModel):
    op: Literal["max"]
    alias: str = Field(alias="as")
    field: str


class MedianAggregate(StrictModel):
    op: Literal["median"]
    alias: str = Field(alias="as")
    field: str


class P50Aggregate(StrictModel):
    op: Literal["p50"]
    alias: str = Field(alias="as")
    field: str


class P90Aggregate(StrictModel):
    op: Literal["p90"]
    alias: str = Field(alias="as")
    field: str


class P95Aggregate(StrictModel):
    op: Literal["p95"]
    alias: str = Field(alias="as")
    field: str


class P99Aggregate(StrictModel):
    op: Literal["p99"]
    alias: str = Field(alias="as")
    field: str


class StddevAggregate(StrictModel):
    op: Literal["stddev"]
    alias: str = Field(alias="as")
    field: str


class VarianceAggregate(StrictModel):
    op: Literal["variance"]
    alias: str = Field(alias="as")
    field: str


class CountIfAggregate(StrictModel):
    op: Literal["count_if"]
    alias: str = Field(alias="as")
    where: Predicate


class SumIfAggregate(StrictModel):
    op: Literal["sum_if"]
    alias: str = Field(alias="as")
    field: str
    where: Predicate


class AvgIfAggregate(StrictModel):
    op: Literal["avg_if"]
    alias: str = Field(alias="as")
    field: str
    where: Predicate


class RatioIfAggregate(StrictModel):
    op: Literal["ratio_if"]
    alias: str = Field(alias="as")
    field: str
    where: Predicate


Aggregate: TypeAlias = Annotated[
    CountAggregate
    | CountNonNullAggregate
    | NullCountAggregate
    | MissingCountAggregate
    | CountDistinctAggregate
    | SumAggregate
    | AvgAggregate
    | MinAggregate
    | MaxAggregate
    | MedianAggregate
    | P50Aggregate
    | P90Aggregate
    | P95Aggregate
    | P99Aggregate
    | StddevAggregate
    | VarianceAggregate
    | CountIfAggregate
    | SumIfAggregate
    | AvgIfAggregate
    | RatioIfAggregate,
    Field(discriminator="op"),
]
