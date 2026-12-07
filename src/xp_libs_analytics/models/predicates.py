"""Source and HAVING predicate definitions; recursive query expressions."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Discriminator, Field, Tag

from xp_libs_analytics.matching.models import (
    FuzzyPredicate,
    MatchFieldsPredicate,
    Normalization,
    StringPredicate,
)

from .core import Scalar, StrictModel


class PredicateBase(StrictModel):
    pass


class Eq(PredicateBase):
    op: Literal["eq"]
    field: str
    value: Scalar
    normalization: Normalization | None = None


class Ne(PredicateBase):
    op: Literal["ne"]
    field: str
    value: Scalar
    normalization: Normalization | None = None


class Gt(PredicateBase):
    op: Literal["gt"]
    field: str
    value: Scalar


class Gte(PredicateBase):
    op: Literal["gte"]
    field: str
    value: Scalar


class Lt(PredicateBase):
    op: Literal["lt"]
    field: str
    value: Scalar


class Lte(PredicateBase):
    op: Literal["lte"]
    field: str
    value: Scalar


class In(PredicateBase):
    op: Literal["in"]
    field: str
    values: list[Scalar] = Field(min_length=1, max_length=20)


class NotIn(PredicateBase):
    op: Literal["not_in"]
    field: str
    values: list[Scalar] = Field(min_length=1, max_length=20)


class Between(PredicateBase):
    op: Literal["between"]
    field: str
    lower: Scalar
    upper: Scalar


class IsNull(PredicateBase):
    op: Literal["is_null"]
    field: str


class IsNotNull(PredicateBase):
    op: Literal["is_not_null"]
    field: str


class IsMissing(PredicateBase):
    op: Literal["is_missing"]
    field: str


class IsPresent(PredicateBase):
    op: Literal["is_present"]
    field: str


class Contains(PredicateBase):
    op: Literal["contains"]
    field: str
    value: Scalar
    normalization: Normalization | None = None


class StartsWith(PredicateBase):
    op: Literal["starts_with"]
    field: str
    value: Scalar
    normalization: Normalization | None = None


class EndsWith(PredicateBase):
    op: Literal["ends_with"]
    field: str
    value: Scalar
    normalization: Normalization | None = None


class And(PredicateBase):
    op: Literal["and"]
    conditions: list[Predicate] = Field(min_length=2, max_length=32)


class Or(PredicateBase):
    op: Literal["or"]
    conditions: list[Predicate] = Field(min_length=2, max_length=32)


class Not(PredicateBase):
    op: Literal["not"]
    condition: Predicate


SinglePredicate: TypeAlias = Annotated[
    Eq
    | Ne
    | Gt
    | Gte
    | Lt
    | Lte
    | In
    | NotIn
    | Between
    | IsNull
    | IsNotNull
    | IsMissing
    | IsPresent
    | Contains
    | StartsWith
    | EndsWith
    | StringPredicate
    | FuzzyPredicate
    | And
    | Or
    | Not,
    Field(discriminator="op"),
]


def predicate_tag(value: object) -> str:
    return (
        "match"
        if isinstance(value, MatchFieldsPredicate) or isinstance(value, dict) and "match" in value
        else "single"
    )


Predicate: TypeAlias = Annotated[
    Annotated[SinglePredicate, Tag("single")] | Annotated[MatchFieldsPredicate, Tag("match")],
    Discriminator(predicate_tag),
]


Eq.model_rebuild()
Ne.model_rebuild()
Gt.model_rebuild()
Gte.model_rebuild()
Lt.model_rebuild()
Lte.model_rebuild()
In.model_rebuild()
NotIn.model_rebuild()
Between.model_rebuild()
IsNull.model_rebuild()
IsNotNull.model_rebuild()
IsMissing.model_rebuild()
IsPresent.model_rebuild()
Contains.model_rebuild()
StartsWith.model_rebuild()
EndsWith.model_rebuild()
And.model_rebuild()
Or.model_rebuild()
Not.model_rebuild()


class HavingPredicateBase(StrictModel):
    pass


class HavingEq(HavingPredicateBase):
    op: Literal["eq"]
    field: str
    value: Scalar


class HavingNe(HavingPredicateBase):
    op: Literal["ne"]
    field: str
    value: Scalar


class HavingGt(HavingPredicateBase):
    op: Literal["gt"]
    field: str
    value: Scalar


class HavingGte(HavingPredicateBase):
    op: Literal["gte"]
    field: str
    value: Scalar


class HavingLt(HavingPredicateBase):
    op: Literal["lt"]
    field: str
    value: Scalar


class HavingLte(HavingPredicateBase):
    op: Literal["lte"]
    field: str
    value: Scalar


class HavingBetween(HavingPredicateBase):
    op: Literal["between"]
    field: str
    lower: Scalar
    upper: Scalar


class HavingIsNull(HavingPredicateBase):
    op: Literal["is_null"]
    field: str


class HavingIsNotNull(HavingPredicateBase):
    op: Literal["is_not_null"]
    field: str


class HavingAnd(HavingPredicateBase):
    op: Literal["and"]
    conditions: list[HavingPredicate] = Field(min_length=2, max_length=32)


class HavingOr(HavingPredicateBase):
    op: Literal["or"]
    conditions: list[HavingPredicate] = Field(min_length=2, max_length=32)


class HavingNot(HavingPredicateBase):
    op: Literal["not"]
    condition: HavingPredicate


HavingPredicate: TypeAlias = Annotated[
    HavingEq
    | HavingNe
    | HavingGt
    | HavingGte
    | HavingLt
    | HavingLte
    | HavingBetween
    | HavingIsNull
    | HavingIsNotNull
    | HavingAnd
    | HavingOr
    | HavingNot,
    Field(discriminator="op"),
]

HavingEq.model_rebuild()
HavingNe.model_rebuild()
HavingGt.model_rebuild()
HavingGte.model_rebuild()
HavingLt.model_rebuild()
HavingLte.model_rebuild()
HavingBetween.model_rebuild()
HavingIsNull.model_rebuild()
HavingIsNotNull.model_rebuild()
HavingAnd.model_rebuild()
HavingOr.model_rebuild()
HavingNot.model_rebuild()
