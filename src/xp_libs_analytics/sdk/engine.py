"""Headless Python API; identity is supplied by the trusted application."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager, nullcontext
from datetime import datetime
from pathlib import Path
from time import monotonic
from typing import Any

from pydantic import ValidationError
from pydantic_core import PydanticSerializationError

from xp_libs_analytics.engine.native import (
    NativeWorkerRequest,
    PolarsQuery,
    PolarsTransform,
    execute_native,
    import_reference,
    native_fingerprint,
    prepare_native,
)
from xp_libs_analytics.engine.planner import LogicalPlan, plan_query
from xp_libs_analytics.errors import CATALOG, AnalyticsError
from xp_libs_analytics.ingest import DatasetStore, Snapshot, utc_now
from xp_libs_analytics.metadata import DatasetMetadata
from xp_libs_analytics.models import AGG_OPS, FILTER_OPS, AnalyticsQuery, parse_query
from xp_libs_analytics.policy import Limits, Principal
from xp_libs_analytics.registered import ParameterizedYamlQuery, validate_parameters
from xp_libs_analytics.registry import DatasetInfo, DatasetRegistry

from .contracts import Execution
from .execution import QueryExecutor


def _validated_query_copy(query: AnalyticsQuery) -> AnalyticsQuery:
    if type(query) is not AnalyticsQuery:
        raise AnalyticsError("QUERY_MALFORMED")
    try:
        return AnalyticsQuery.model_validate(
            query.model_dump(by_alias=True, warnings=False), strict=True
        )
    except (ValidationError, PydanticSerializationError, ValueError, RecursionError):
        raise AnalyticsError("QUERY_MALFORMED") from None


class AnalyticsEngine:
    def __init__(
        self,
        *,
        limits: Limits | None = None,
        principal: Principal | None = None,
        store: DatasetStore | None = None,
        clock: Callable[[], datetime] = utc_now,
        isolated: bool = False,
        telemetry: Callable[[dict[str, Any]], None] | None = None,
        tracer: Any | None = None,
        native_transforms: Mapping[str, PolarsTransform] | None = None,
    ) -> None:
        self.limits = limits or Limits()
        self.principal = principal or Principal()
        self.store = store or DatasetStore(self.limits)
        self.registry = DatasetRegistry(self.store, lambda: self.principal, lambda: self.clock())
        self.clock = clock
        self.isolated = isolated
        self.telemetry = telemetry
        self.tracer = tracer
        self._native_transforms = {
            name: (transform, import_reference(transform))
            for name, transform in (native_transforms or {}).items()
        }
        request_budget = self.store.request_budget(self.principal)
        self._slots = request_budget.slots
        self._calls = request_budget.calls
        self._quota_lock = request_budget.lock

    def register_records(
        self,
        name: str,
        records: Any,
        *,
        ndjson: bool = False,
        metadata: DatasetMetadata | Mapping[str, Any] | None = None,
    ) -> DatasetInfo:
        return self.registry.register_records(name, records, ndjson=ndjson, metadata=metadata)

    def replace_records(
        self,
        name: str,
        records: Any,
        *,
        ndjson: bool = False,
        expected_revision: int | None = None,
        metadata: DatasetMetadata | Mapping[str, Any] | None = None,
    ) -> DatasetInfo:
        return self.registry.replace_records(
            name,
            records,
            ndjson=ndjson,
            expected_revision=expected_revision,
            metadata=metadata,
        )

    def describe(self, name: str) -> dict[str, Any]:
        return self.registry.describe(name)

    def list_datasets(self) -> list[dict[str, Any]]:
        return self.registry.list_datasets()

    def unregister_dataset(self, name: str, *, expected_revision: int | None = None) -> None:
        self.registry.unregister_dataset(name, expected_revision=expected_revision)

    def register_stream(self, name: str, source: Any) -> None:
        """Reserved seam; V1 cannot admit or execute continuous sources."""
        raise AnalyticsError("QUERY_UNSUPPORTED_FEATURE")

    def create_context(self) -> AnalyticsEngine:
        """Create an independent namespace with shared host resource/owner budgets."""
        context = AnalyticsEngine(
            limits=self.limits,
            principal=self.principal,
            store=self.store,
            clock=self.clock,
            isolated=self.isolated,
            telemetry=self.telemetry,
            tracer=self.tracer,
        )
        context._native_transforms = self._native_transforms
        return context

    def _authorized_view(self, principal: Principal) -> AnalyticsEngine:
        if principal.id != self.principal.id:
            raise AnalyticsError("ACCESS_DENIED")
        view = self.create_context()
        view.principal = principal
        view.registry = DatasetRegistry(
            self.store,
            lambda: view.principal,
            lambda: view.clock(),
            namespace=self.registry._namespace,
        )
        return view

    def close(self) -> None:
        self.registry.close()

    def __enter__(self) -> AnalyticsEngine:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def capabilities(self) -> dict[str, Any]:
        from dataclasses import asdict

        return {
            "version": "analytics.query/v1",
            "authoring_format": "yaml",
            "mode": "snapshot",
            "filters": FILTER_OPS,
            "matching": {
                "algorithms": ["ratio", "wratio", "token_sort"],
                "normalization": {
                    "case_sensitive": True,
                    "unicode": ["none", "nfc", "nfkc"],
                    "trim": False,
                },
                "diagnostics": "options.matching_details",
                "reference": "analytics://string-matching/v1",
                "entity_inference": False,
            },
            "aggregations": AGG_OPS,
            "limits": asdict(self.limits),
            "schema": AnalyticsQuery.model_json_schema(),
            "execution_isolated": self.isolated,
        }

    @contextmanager
    def _prepare(self, text: str) -> Iterator[tuple[LogicalPlan, Snapshot, datetime]]:
        with self._plan(parse_query(text, self.limits)) as prepared:
            yield prepared

    @contextmanager
    def _plan(self, query: AnalyticsQuery) -> Iterator[tuple[LogicalPlan, Snapshot, datetime]]:
        with self.registry.snapshot(query.dataset.name) as snapshot:
            now = self.clock()
            yield plan_query(query, snapshot, self.principal, self.limits, now), snapshot, now

    def validate_query(self, query_yaml: str) -> dict[str, Any]:
        return self.explain_query(query_yaml)

    def explain_query(self, query_yaml: str) -> dict[str, Any]:
        try:
            self._take_quota()
            with self._prepare(query_yaml) as (plan, snapshot, _):
                return {
                    "status": "OK",
                    "plan": plan.explain(),
                    "dataset": {
                        "name": json.loads(plan.query_json)["dataset"]["name"],
                        "revision": snapshot.handle.revision,
                    },
                }
        except AnalyticsError as exc:
            return exc.envelope()
        except Exception:
            return AnalyticsError("INTERNAL_ERROR").envelope()

    def _span(self, name: str) -> AbstractContextManager[Any]:
        return self.tracer.start_as_current_span(name) if self.tracer else nullcontext()

    def _take_quota(self) -> None:
        with self._quota_lock:
            now = monotonic()
            while self._calls and self._calls[0] < now - 60:
                self._calls.popleft()
            if len(self._calls) >= self.limits.max_queries_per_minute:
                raise AnalyticsError("QUERY_TOO_EXPENSIVE")
            self._calls.append(now)

    def query_yaml(
        self, query_yaml: str, *, definition: Mapping[str, str] | None = None
    ) -> dict[str, Any]:
        return self._execute(lambda: self._logical_execution(self._prepare(query_yaml)), definition)

    def query_typed(
        self, query: AnalyticsQuery, *, definition: Mapping[str, str] | None = None
    ) -> dict[str, Any]:
        """Execute a host-authored query definition through the snapshot planner."""
        return self._execute(
            lambda: self._logical_execution(self._plan(self._bounded_typed_query(query))),
            definition,
        )

    def query_parameterized(
        self,
        query: ParameterizedYamlQuery,
        parameters: Mapping[str, Any] | None = None,
        *,
        definition: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Bind host-approved YAML value slots and execute the resulting query."""
        return self._execute(
            lambda: self._logical_execution(
                self._plan(self._bounded_typed_query(query.bind(parameters, self.limits)))
            ),
            definition,
        )

    def query_polars(
        self,
        query: PolarsQuery,
        parameters: Mapping[str, Any] | None = None,
        *,
        definition: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Execute a trusted transformation over an authorized snapshot projection."""
        return self._execute(lambda: self._native_execution(query, parameters), definition)

    @contextmanager
    def _native_execution(
        self, query: PolarsQuery, parameters: Mapping[str, Any] | None
    ) -> Iterator[Execution]:
        with self.registry.snapshot(query.dataset) as snapshot:
            validated, raw_parameters = validate_parameters(
                query.parameters, parameters, self.limits
            )
            now = self.clock()
            plan = prepare_native(query, snapshot, self.principal, self.limits)
            if self.isolated:
                from xp_libs_analytics.engine.worker import execute_isolated

                reference = next(
                    (ref for fn, ref in self._native_transforms.values() if fn is query.transform),
                    None,
                )
                if reference is None:
                    raise AnalyticsError("QUERY_NATIVE_ISOLATION_INVALID")
                try:
                    model_ref = import_reference(query.parameters)
                except ValueError:
                    raise AnalyticsError("QUERY_NATIVE_ISOLATION_INVALID") from None
                request = NativeWorkerRequest(
                    plan,
                    reference,
                    model_ref,
                    raw_parameters,
                )

                def execute() -> dict[str, Any]:
                    return execute_isolated(request, self.limits)
            else:

                def execute() -> dict[str, Any]:
                    return execute_native(plan, query.transform, validated, self.limits)

            yield query.dataset, native_fingerprint(query), snapshot, now, execute

    @contextmanager
    def _logical_execution(
        self, prepare: AbstractContextManager[tuple[LogicalPlan, Snapshot, datetime]]
    ) -> Iterator[Execution]:
        with prepare as (plan, snapshot, now):
            backend: Callable[[LogicalPlan, Limits], dict[str, Any]]
            if (
                self.isolated
                or self.limits.force_matching_isolation
                and json.loads(plan.matching_cost_json).get("requires_isolation")
            ):
                from xp_libs_analytics.engine.worker import execute_isolated

                backend = execute_isolated
            else:
                from xp_libs_analytics.engine.backend import execute_plan

                backend = execute_plan
            yield (
                json.loads(plan.query_json)["dataset"]["name"],
                plan.fingerprint,
                snapshot,
                now,
                lambda: backend(plan, self.limits),
            )

    def _bounded_typed_query(self, query: AnalyticsQuery) -> AnalyticsQuery:
        validated = _validated_query_copy(query)
        try:
            size = len(validated.model_dump_json().encode("utf-8"))
        except (PydanticSerializationError, UnicodeError):
            raise AnalyticsError("QUERY_MALFORMED") from None
        if size > self.limits.max_query_bytes:
            raise AnalyticsError("QUERY_TOO_EXPENSIVE")
        return validated

    def _execute(
        self,
        prepare: Callable[[], AbstractContextManager[Execution]],
        definition: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        return QueryExecutor(self).run(prepare, definition)

    def query_file(self, path: Path) -> dict[str, Any]:
        if path.suffix.lower() not in (".yaml", ".yml"):
            return AnalyticsError("QUERY_MALFORMED").envelope()
        try:
            with path.open("rb") as stream:
                text = stream.read(self.limits.max_query_bytes + 1).decode("utf-8")
            return self.query_yaml(text)
        except (OSError, UnicodeError):
            return AnalyticsError("QUERY_YAML_INVALID").envelope()

    @staticmethod
    def error_info(code: str) -> dict[str, Any]:
        if code not in CATALOG:
            return AnalyticsError("MCP_INVALID_TOOL_CALL").envelope()
        return {"code": code, "message": CATALOG[code]}
