"""MCP tools for YAML queries or host-registered query keys."""

import re
import threading
from collections.abc import Callable, Mapping
from dataclasses import replace
from functools import wraps
from typing import Any, cast
from uuid import uuid4

from xp_libs_analytics import AnalyticsEngine, AnalyticsError, AnalyticsQuery, Limits, Principal
from xp_libs_analytics.catalog import (
    RegisteredQueryCatalog,
    RegisteredQuerySpec,
    _source_fields,
    as_spec,
    catalog_entry,
    definition_digest,
    static_query_document,
)
from xp_libs_analytics.engine.native import PolarsQuery
from xp_libs_analytics.ingest import DatasetStore
from xp_libs_analytics.registered import ParameterizedYamlQuery, parameter_schema
from xp_libs_analytics.result_pages import ResultPager
from xp_libs_analytics.sdk import _validated_query_copy

from .resources import register_resources

type RegisteredQuery = (
    str | AnalyticsQuery | ParameterizedYamlQuery | PolarsQuery | RegisteredQuerySpec
)
_EMPTY_PARAMETERS: dict[str, Any] = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}


def _valid_query_key(key: str) -> bool:
    return type(key) is str and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", key) is not None


def _copy_registered_queries(
    queries: Mapping[str, RegisteredQuery],
    limits: Limits | None = None,
) -> dict[str, RegisteredQuerySpec]:
    registered: dict[str, RegisteredQuerySpec] = {}
    active_limits = limits or Limits()
    if len(queries) > 128:
        raise ValueError("Registered query catalog exceeds 128 entries")
    for key, value in queries.items():
        if not _valid_query_key(key):
            raise ValueError("Invalid registered query key")
        spec = as_spec(value, key)
        query = spec.definition
        if not isinstance(query, (str, AnalyticsQuery, ParameterizedYamlQuery, PolarsQuery)):
            raise AnalyticsError("QUERY_MALFORMED")
        if isinstance(query, AnalyticsQuery):
            query = _validated_query_copy(query)
        elif isinstance(query, ParameterizedYamlQuery):
            # Reject malformed parameter binding templates before serving agents.
            query = query.compile(active_limits)
        registered[key] = replace(spec, definition=query)
    return registered


def create_server(
    engine: AnalyticsEngine | None = None,
    *,
    uploads: bool = False,
    principal_resolver: Callable[[], Principal] | None = None,
    context_resolver: Callable[[], AnalyticsEngine] | None = None,
    registered_queries: Mapping[str, RegisteredQuery] | None = None,
    generated_tools: bool = False,
    shared_generated_catalog: bool = False,
    enable_result_pages: bool = False,
    result_page_size: int = 50,
) -> Any:
    from fastmcp import FastMCP
    from fastmcp.server.dependencies import get_context
    from fastmcp.server.middleware import Middleware
    from fastmcp.tools.base import Tool, ToolResult
    from starlette.concurrency import run_in_threadpool

    if registered_queries is not None and uploads:
        raise ValueError("Uploads are unavailable in key-only mode")
    if enable_result_pages and registered_queries is None:
        raise ValueError("Result pages require registered queries")
    if generated_tools and registered_queries is None:
        raise ValueError("Generated tools require registered queries")
    if (
        generated_tools
        and (principal_resolver or context_resolver)
        and not shared_generated_catalog
    ):
        raise ValueError(
            "Generated tools may reveal catalog metadata across hosted principals; "
            "use generic key tools or explicitly opt in to a shared generated catalog"
        )
    limits = engine.limits if engine else Limits()
    registered = (
        _copy_registered_queries(registered_queries, limits)
        if registered_queries is not None
        else None
    )

    server = FastMCP(
        "Generic Analytics",
        instructions=(
            "Execute host-provided query keys with analytics_query_by_key."
            if registered is not None
            else "Read analytics://skill/generic-analytics. Discover analytics_list_datasets. "
            "Author restricted YAML; describe and validate before querying."
        ),
    )
    store = engine.store if engine else DatasetStore(limits)
    # Default server is stdio/local only. Remote hosts MUST provide an authenticated
    # principal resolver and configure FastMCP's transport authentication.
    if context_resolver is not None and (engine is not None or principal_resolver is not None):
        raise ValueError("Supply a context resolver or an engine/principal resolver")
    if engine is not None and principal_resolver is not None:
        raise ValueError("Use a context resolver to bind authenticated hosted contexts")
    sessions: dict[str, AnalyticsEngine] = {}
    session_lock = threading.Lock()
    launcher_principal = Principal(id="launcher_" + uuid4().hex)

    def service() -> AnalyticsEngine:
        context = get_context()
        if (
            principal_resolver is None
            and context_resolver is None
            and context.transport in ("sse", "streamable-http")
        ):
            raise AnalyticsError("ACCESS_DENIED")
        if context_resolver is not None:
            return context_resolver()
        if engine is not None:
            return engine
        # Modern MCP connections are per-request. Local stdio inherits the
        # launcher's authority; remote identity must come from authenticated hosting.
        principal = principal_resolver() if principal_resolver else launcher_principal
        key = principal.id
        with session_lock:
            if key not in sessions:
                if len(sessions) >= 128:
                    raise AnalyticsError("RESOURCE_CONCURRENCY_LIMIT")
                sessions[key] = AnalyticsEngine(
                    limits=limits, store=store, principal=principal, isolated=True
                )
            return sessions[key]._authorized_view(principal)

    def reply(value: dict[str, Any]) -> ToolResult:
        return ToolResult(structured_content=value, is_error=value.get("status") == "ERROR")

    def guarded(fn: Any) -> Any:
        @wraps(fn)
        def invoke(*args: Any, **kwargs: Any) -> ToolResult:
            try:
                return cast(ToolResult, fn(*args, **kwargs))
            except AnalyticsError as exc:
                return reply(exc.envelope())
            except Exception:
                return reply(AnalyticsError("INTERNAL_ERROR").envelope())

        return invoke

    tool_args: dict[str, dict[str, type[Any]]] = {
        "analytics_capabilities": {},
        "analytics_list_datasets": {},
        "analytics_load_json": {"name": str, "data": str},
        "analytics_describe": {"name": str},
        "analytics_validate_query": {"query_yaml": str},
        "analytics_explain_query": {"query_yaml": str},
        "analytics_query": {"query_yaml": str},
        "analytics_unregister_dataset": {"name": str},
        "analytics_error_info": {"code": str},
    }
    generated_names: set[str] = set()
    if registered is not None:
        tool_args = {
            "analytics_query_by_key": {"key": str},
            "analytics_describe_query": {"key": str},
            "analytics_list_registered_queries": {},
            **({"analytics_result_page": {"cursor": str}} if enable_result_pages else {}),
            "analytics_error_info": {"code": str},
        }

    class ErrorBoundary(Middleware):
        async def on_call_tool(self, context: Any, call_next: Any) -> Any:
            try:
                expected = tool_args.get(context.message.name)
                arguments = context.message.arguments or {}
                if context.message.name in generated_names:
                    return await call_next(context)
                if context.message.name == "analytics_query_by_key" and "parameters" in arguments:
                    expected = {"key": str, "parameters": dict}
                if (
                    expected is None
                    or set(arguments) != set(expected)
                    or any(type(arguments[k]) is not typ for k, typ in expected.items())
                ):
                    raise AnalyticsError("MCP_INVALID_TOOL_CALL")
                return await call_next(context)
            except AnalyticsError as exc:
                return reply(exc.envelope())
            except Exception:
                return reply(AnalyticsError("INTERNAL_ERROR").envelope())

    server.add_middleware(ErrorBoundary())

    @server.tool
    @guarded
    def analytics_error_info(code: str) -> ToolResult:
        """Look up the exact canonical error message and repair example."""
        return reply(AnalyticsEngine.error_info(code))

    if registered is not None:
        queries = RegisteredQueryCatalog(registered)
        pager = ResultPager(page_size=result_page_size) if enable_result_pages else None
        schemas = {
            key: parameter_schema(spec.definition.parameters)
            if isinstance(spec.definition, (ParameterizedYamlQuery, PolarsQuery))
            else _EMPTY_PARAMETERS
            for key, spec in queries.items()
        }

        def resolve(key: str) -> tuple[AnalyticsEngine, RegisteredQuerySpec]:
            if not _valid_query_key(key):
                raise AnalyticsError("MCP_INVALID_TOOL_CALL")
            current = service()
            return current, queries.resolve(key, current)

        def present(
            current: AnalyticsEngine, spec: RegisteredQuerySpec, value: dict[str, Any]
        ) -> ToolResult:
            if pager is not None and value.get("status") != "ERROR":
                source = static_query_document(spec.definition, current.limits)
                value = pager.first_page(
                    value,
                    current,
                    value["dataset"]["name"],
                    value["dataset"]["revision"],
                    _source_fields(source),
                )
            return reply(value)

        @guarded
        def execute(key: str, parameters: dict[str, Any] | None) -> ToolResult:
            current = service()
            try:
                spec = queries.resolve(key, current)
            except AnalyticsError:
                # Discovery concealment must not bypass the shared execution
                # quota. Successful calls are charged once by QueryExecutor.
                current._take_quota()
                raise
            query = spec.definition
            identity = {"key": key, "version": spec.version, "digest": definition_digest(spec)}
            if isinstance(query, ParameterizedYamlQuery):
                return present(
                    current,
                    spec,
                    current.query_parameterized(query, parameters, definition=identity),
                )
            if isinstance(query, PolarsQuery):
                if (principal_resolver or context_resolver) and not current.isolated:
                    raise AnalyticsError("QUERY_NATIVE_ISOLATION_INVALID")
                return present(
                    current, spec, current.query_polars(query, parameters, definition=identity)
                )
            if parameters:
                raise AnalyticsError("QUERY_PARAMETERS_INVALID")
            value = (
                current.query_yaml(query, definition=identity)
                if isinstance(query, str)
                else current.query_typed(query, definition=identity)
            )
            return present(current, spec, value)

        @server.tool
        def analytics_query_by_key(
            key: str, parameters: dict[str, Any] | None = None
        ) -> ToolResult:
            """Execute a registered query with its approved parameter values."""
            return cast(ToolResult, execute(key, parameters))

        @server.tool
        @guarded
        def analytics_describe_query(key: str) -> ToolResult:
            """Read the parameter schema for a registered query."""
            _, spec = resolve(key)
            return reply({"status": "OK", **catalog_entry(key, spec, schemas[key])})

        @server.tool
        @guarded
        def analytics_list_registered_queries() -> ToolResult:
            """Discover only query definitions usable in the current authorized context."""
            current = service()
            return reply(
                {
                    "status": "OK",
                    "queries": [
                        catalog_entry(key, spec, schemas[key])
                        for key, spec in queries.visible(current)
                    ],
                }
            )

        if pager is not None:

            @server.tool
            @guarded
            def analytics_result_page(cursor: str) -> ToolResult:
                """Continue a bounded registered result within its pinned revision."""
                return reply(pager.read(cursor, service()))

        if generated_tools:

            class RegisteredTool(Tool):
                query_key: str

                async def run(self, arguments: dict[str, Any]) -> ToolResult:
                    return cast(
                        ToolResult, await run_in_threadpool(execute, self.query_key, arguments)
                    )

            for key, schema in schemas.items():
                name = "analytics_registered_" + key
                server.add_tool(
                    RegisteredTool(
                        name=name,
                        description=queries[key].tool_description(key),
                        parameters=schema,
                        query_key=key,
                    )
                )
                generated_names.add(name)

        return server

    @server.tool
    @guarded
    def analytics_capabilities() -> ToolResult:
        """Discover YAML AST schema, snapshot operations and host-owned limits."""
        return reply(service().capabilities())

    @server.tool
    @guarded
    def analytics_list_datasets() -> ToolResult:
        """Discover logical dataset names and authorized metadata in this context."""
        return reply({"datasets": service().list_datasets()})

    @server.tool
    @guarded
    def analytics_load_json(name: str, data: str) -> ToolResult:
        """Bind bounded JSON/NDJSON to a unique logical name if uploads are enabled."""
        current = service()
        if not uploads or "upload" not in current.principal.scopes:
            raise AnalyticsError("ACCESS_UPLOAD_DISABLED")
        current.register_records(name, data)
        return reply(current.describe(name))

    @server.tool
    @guarded
    def analytics_describe(name: str) -> ToolResult:
        """Discover authorized JSON Pointer fields and quality; returns no sample values."""
        return reply(service().describe(name))

    @server.tool
    @guarded
    def analytics_validate_query(query_yaml: str) -> ToolResult:
        """Validate one restricted YAML string through typing, authorization and budgets."""
        return reply(service().validate_query(query_yaml))

    @server.tool
    @guarded
    def analytics_explain_query(query_yaml: str) -> ToolResult:
        """Return an approved logical plan and conservative cost without backend execution."""
        return reply(service().explain_query(query_yaml))

    @server.tool
    @guarded
    def analytics_query(query_yaml: str) -> ToolResult:
        """Execute one authorized bounded snapshot query authored as restricted YAML text."""
        return reply(service().query_yaml(query_yaml))

    @server.tool
    @guarded
    def analytics_unregister_dataset(name: str) -> ToolResult:
        """Remove a caller-context binding; running queries retain pinned snapshots."""
        service().unregister_dataset(name)
        return reply({"status": "OK"})

    register_resources(server)
    return server
