"""Host-owned registered analytics catalog and authorization-aware discovery.

The catalog is deliberately distinct from execution. It never returns source
code, record values, dataset names or fields beyond the caller's authorization.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from xp_libs_analytics.engine.native import PolarsQuery
from xp_libs_analytics.errors import AnalyticsError
from xp_libs_analytics.models import AnalyticsQuery, parse_query
from xp_libs_analytics.policy import Limits
from xp_libs_analytics.registered import ParameterizedYamlQuery, parameter_schema

if TYPE_CHECKING:
    from xp_libs_analytics.sdk import AnalyticsEngine


type QueryImplementation = str | AnalyticsQuery | ParameterizedYamlQuery | PolarsQuery


@dataclass(frozen=True)
class RegisteredQuerySpec:
    """Optional metadata wrapper around an existing fixed query implementation."""

    definition: QueryImplementation
    description: str
    version: str = "1.0.0"
    title: str = ""
    use_when: str = ""
    required_scopes: frozenset[str] = field(default_factory=lambda: frozenset({"read"}))

    def __post_init__(self) -> None:
        if not self.description or len(self.description) > 2048:
            raise ValueError("Registered query description must be 1-2048 characters")
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?", self.version):
            raise ValueError("Registered query version must be semver")
        if len(self.title) > 128 or len(self.use_when) > 1024:
            raise ValueError("Registered query metadata exceeds limits")
        if not self.required_scopes or any(
            not isinstance(x, str) or not x for x in self.required_scopes
        ):
            raise ValueError("Invalid required scopes")
        object.__setattr__(self, "required_scopes", frozenset(self.required_scopes))

    def tool_description(self, key: str) -> str:
        text = self.description
        if self.use_when:
            text += " Use when: " + self.use_when
        return text


def as_spec(value: QueryImplementation | RegisteredQuerySpec, key: str) -> RegisteredQuerySpec:
    if isinstance(value, RegisteredQuerySpec):
        return value
    return RegisteredQuerySpec(
        definition=value,
        description=f"Execute the preapproved analytical query '{key}'.",
    )


def static_query_document(implementation: QueryImplementation, limits: Limits) -> dict[str, Any]:
    if isinstance(implementation, PolarsQuery):
        return {"dataset": {"name": implementation.dataset}, "projection": implementation.fields}
    if isinstance(implementation, ParameterizedYamlQuery):
        return implementation.static_document(limits)
    if isinstance(implementation, AnalyticsQuery):
        return implementation.model_dump(by_alias=True)
    return parse_query(implementation, limits).model_dump(by_alias=True)


def _source_fields(document: dict[str, Any]) -> set[str]:
    """Only inspect source-referencing paths, not HAVING/ORDER output aliases."""
    paths: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if isinstance(node.get("field"), str):
                paths.add(node["field"])
            match = node.get("match")
            if isinstance(match, dict) and isinstance(match.get("fields"), list):
                paths.update(x for x in match["fields"] if isinstance(x, str))
            for key, value in node.items():
                if key != "match":
                    walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for section in ("filters", "aggregations", "group_by", "casts", "time_range"):
        walk(document.get(section))
    if "projection" in document:
        paths.update(document["projection"])
    return paths


def permitted(engine: AnalyticsEngine, spec: RegisteredQuerySpec) -> bool:
    """Fail closed, including for missing or expired datasets and restricted fields."""
    if not spec.required_scopes <= engine.principal.scopes:
        return False
    try:
        document = static_query_document(spec.definition, engine.limits)
        dataset = document["dataset"]["name"]
        with engine.registry.snapshot(dataset) as snapshot:
            schema = snapshot.schema()
            return all(
                p in schema and engine.principal.permits(p) for p in _source_fields(document)
            )
    except (AnalyticsError, KeyError, ValueError, TypeError):
        return False


def definition_digest(spec: RegisteredQuerySpec) -> str:
    """Stable identity for a deployed definition, never containing caller parameters."""
    impl = spec.definition
    if isinstance(impl, PolarsQuery):
        from xp_libs_analytics.engine.native import native_fingerprint

        payload = native_fingerprint(impl)
    elif isinstance(impl, AnalyticsQuery):
        payload = impl.model_dump_json(by_alias=True)
    elif isinstance(impl, ParameterizedYamlQuery):
        payload = impl.yaml + ":" + impl.parameters.__module__ + "." + impl.parameters.__qualname__
    else:
        payload = impl
    contract: dict[str, Any] = {
        "definition_version": spec.version,
        "implementation": payload,
        "required_scopes": sorted(spec.required_scopes),
    }
    if isinstance(impl, (ParameterizedYamlQuery, PolarsQuery)):
        # A parameter constraint change is a definition change even when the
        # host leaves the Python class name untouched.
        contract["parameters_schema"] = parameter_schema(impl.parameters)
    return hashlib.sha256(
        json.dumps(contract, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def catalog_entry(
    key: str, spec: RegisteredQuerySpec, parameter_json_schema: dict[str, Any]
) -> dict[str, Any]:
    impl = spec.definition
    out = {
        "key": key,
        "version": spec.version,
        "title": spec.title or key.replace("_", " ").title(),
        "description": spec.description,
        "use_when": spec.use_when,
        "parameters_schema": parameter_json_schema,
        "definition_digest": definition_digest(spec),
        "implementation": "polars" if isinstance(impl, PolarsQuery) else "declarative",
    }
    if isinstance(impl, PolarsQuery):
        out["output_schema"] = dict(impl.output_schema)
    return out


class RegisteredQueryCatalog(Mapping[str, RegisteredQuerySpec]):
    """Immutable catalog of host-owned query definitions.

    Keeps the mapping identity and the authorized discovery contract in one
    component. Does not cache permission decisions or snapshots: both can
    change between MCP requests, and are checked against the current engine.
    """

    def __init__(self, definitions: Mapping[str, RegisteredQuerySpec]) -> None:
        self._definitions = MappingProxyType(dict(definitions))

    def __len__(self) -> int:
        return len(self._definitions)

    def __iter__(self) -> Iterator[str]:
        return iter(self._definitions)

    def __getitem__(self, key: str) -> RegisteredQuerySpec:
        return self._definitions[key]

    def resolve(self, key: str, engine: AnalyticsEngine) -> RegisteredQuerySpec:
        if type(key) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", key):
            raise AnalyticsError("MCP_INVALID_TOOL_CALL")
        definition = self._definitions.get(key)
        if definition is None or not permitted(engine, definition):
            raise AnalyticsError("ACCESS_DENIED")
        return definition

    def visible(self, engine: AnalyticsEngine) -> Iterator[tuple[str, RegisteredQuerySpec]]:
        for key, spec in self._definitions.items():
            if permitted(engine, spec):
                yield key, spec
