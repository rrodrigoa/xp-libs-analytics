"""Top-level query AST, temporal/grouping models, and YAML boundary parser."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, ValidationError

from xp_libs_analytics.errors import AnalyticsError
from xp_libs_analytics.matching.models import MatchingDetails
from xp_libs_analytics.policy import Limits

from .aggregations import Aggregate
from .core import AGG_OPS, FILTER_OPS, StrictModel
from .predicates import HavingPredicate, Predicate


class Dataset(StrictModel):
    name: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z][A-Za-z0-9_-]*$")


class Cast(StrictModel):
    field: str
    to: Literal["float64", "int64", "string", "datetime"]
    on_error: Literal["reject", "null"]
    format: Literal["rfc3339", "epoch_s", "epoch_ms", "epoch_us"] | None = None


class AbsoluteTime(StrictModel):
    field: str
    start: str
    end: str


class RelativeTime(StrictModel):
    field: str
    last_minutes: int = Field(ge=1, le=1440)


class Tumbling(StrictModel):
    type: Literal["tumbling"]
    size: str


class Sliding(StrictModel):
    type: Literal["sliding"]
    size: str
    step: str


class Group(StrictModel):
    field: str
    alias: str = Field(alias="as")


class Order(StrictModel):
    field: str
    direction: Literal["asc", "desc"] = "asc"
    nulls: Literal["first", "last"] = "last"


class Options(StrictModel):
    include_empty_windows: bool = False
    matching_details: MatchingDetails = Field(default_factory=MatchingDetails)


class AnalyticsQuery(StrictModel):
    version: Literal["analytics.query/v1"]
    dataset: Dataset
    casts: list[Cast] = Field(default_factory=list, max_length=8)
    time_range: AbsoluteTime | RelativeTime | None = None
    filters: list[Predicate] = Field(default_factory=list, max_length=20)
    window: Annotated[Tumbling | Sliding, Field(discriminator="type")] | None = None
    group_by: list[Group] = Field(default_factory=list, max_length=4)
    aggregations: list[Aggregate] = Field(min_length=1, max_length=20)
    having: list[HavingPredicate] = Field(default_factory=list, max_length=10)
    order_by: list[Order] = Field(default_factory=list, max_length=4)
    limit: int = Field(default=100, ge=1, le=500)
    options: Options = Field(default_factory=Options)


def parse_query(text: str, limits: Limits) -> AnalyticsQuery:
    from xp_libs_analytics.parser import parse_yaml

    marks: dict[str, tuple[int, int]] = {}
    data = parse_yaml(text, limits, source_marks=marks)
    if data.get("version") != "analytics.query/v1":
        raise AnalyticsError("QUERY_VERSION_UNSUPPORTED", "$.version")
    if set(data) & {
        "entity_inference",
        "entity_resolution",
        "resolve_entities",
        "identities",
        "aliases",
    }:
        raise AnalyticsError("MATCH_ENTITY_INFERENCE_UNSUPPORTED")
    if set(data) & {"sources", "joins", "unions", "outputs", "continuous", "sinks"}:
        raise AnalyticsError("QUERY_UNSUPPORTED_FEATURE")
    try:
        return AnalyticsQuery.model_validate(data)
    except ValidationError as exc:
        issue = exc.errors(include_input=False)[0]
        loc = issue["loc"]
        code = "QUERY_MALFORMED"
        if loc and loc[0] == "having":
            code = "QUERY_HAVING_INVALID"
        elif "algorithm" in loc:
            code = "MATCH_FUZZY_ALGORITHM_INVALID"
        elif "min_score" in loc:
            code = "MATCH_FUZZY_THRESHOLD_INVALID"
        elif "normalization" in loc:
            code = "MATCH_NORMALIZATION_INVALID"
        elif issue["type"] == "string_too_short" and "value" in loc:
            code = "MATCH_FUZZY_QUERY_TOO_SHORT" if "fuzzy" in loc else "MATCH_PATTERN_INVALID"
        elif issue["type"] == "union_tag_invalid":
            code = "QUERY_UNKNOWN_OPERATOR"
        elif loc and loc[0] in {"time_range", "window", "order_by", "group_by", "having", "limit"}:
            code = {
                "time_range": "QUERY_TIME_RANGE_INVALID",
                "window": "QUERY_WINDOW_INVALID",
                "order_by": "QUERY_ORDER_INVALID",
                "group_by": "QUERY_GROUP_INVALID",
                "having": "QUERY_HAVING_INVALID",
                "limit": "QUERY_LIMIT_INVALID",
            }[loc[0]]
        model_keys = {
            "version",
            "dataset",
            "name",
            "casts",
            "field",
            "to",
            "format",
            "on_error",
            "time_range",
            "start",
            "end",
            "last_minutes",
            "filters",
            "op",
            "value",
            "values",
            "lower",
            "upper",
            "conditions",
            "condition",
            "window",
            "type",
            "size",
            "step",
            "group_by",
            "as",
            "aggregations",
            "where",
            "having",
            "order_by",
            "direction",
            "nulls",
            "limit",
            "options",
            "match",
            "fields",
            "patterns",
            "mode",
            "normalization",
            "case_sensitive",
            "unicode",
            "trim",
            "algorithm",
            "min_score",
            "matching_details",
            "include",
            "top_values",
            "include_raw_values",
            "include_empty_windows",
        }
        segments = [
            v
            for v in loc
            if v
            not in set(
                FILTER_OPS
                + AGG_OPS
                + [
                    "single",
                    "LiteralRule",
                    "FuzzyRule",
                    "AbsoluteTime",
                    "RelativeTime",
                    "tumbling",
                    "sliding",
                ]
            )
        ]
        actual = "$" + "".join(f"[{v}]" if isinstance(v, int) else "." + str(v) for v in segments)
        path = "$" + "".join(
            f"[{v}]" if isinstance(v, int) else "." + (v if v in model_keys else "?")
            for v in segments
        )
        line, column = marks.get(actual, marks.get("$", (1, 1)))
        raise AnalyticsError(code, path, line=line, column=column) from None
