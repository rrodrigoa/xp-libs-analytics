"""Backward-compatible import surface; implementations live in focused packages."""

from xp_libs_analytics.queries.definitions import (
    ParameterizedYamlQuery,
    _value_slot,
    parameter_schema,
    validate_parameters,
)

__all__ = [
    "ParameterizedYamlQuery",
    "parameter_schema",
    "validate_parameters",
    "_value_slot",
]
