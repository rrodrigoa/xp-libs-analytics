# Professional analytics for AI agents — architecture and threat boundaries

Development version: **0.6.0.dev0**. Source baseline: 0.5.0 at `2d08573`.
This document describes source changes, not production-validated assurances.

## Query modes and trust

| Mode | Caller can supply | Host controls | Engine contract |
|---|---|---|---|
| Unrestricted authoring | Restricted YAML string | Principal, datasets, budgets | Typed AST + semantic plan + Polars |
| Registered YAML | Key and validated parameter object | Fixed template/operators/fields | One-time template compilation, typed binding, current plan |
| Registered typed | Key, empty parameters | Fixed `AnalyticsQuery` AST | Current authorization + planner |
| Registered native | Key and validated parameters | Trusted Python transform, input projection, output schema | Authorized snapshot + Polars, optionally isolated worker |

Never accept Python source, user-controlled import paths, raw `pl.Expr` text,
SQL fragments or arbitrary field selectors from MCP calls. A registered Polars
function is fully privileged Python **within its process**. Process CPU/memory
limits do **not** block filesystem, network or environment access; use service
isolation, containers or OS sandboxing where required.

## Registered query contract

Wrap definitions in `RegisteredQuerySpec` with a title, semantic description,
`use_when`, version and optional `required_scopes`. The static catalog returns
only queries whose fixed dataset exists for the *current* principal and whose
source fields remain allowed. The allowed status is checked again at invocation.
Discovery never returns query YAML, executable Python, record samples or
unauthorized paths. Generated tool schemas are global to a server instance:
when using `context_resolver` or `principal_resolver`, default to generic key
lookup (`analytics_list_registered_queries` and
`analytics_describe_query`). Hosted generated tools require an explicit
`shared_generated_catalog=True` opt-in and should be used only if all tenants
can see the same names and descriptions. Tool descriptions use the developer's
metadata instead of generic identifiers when available.

The registered YAML implementation is parsed once on registration. During
execution, caller values are checked with Pydantic then structurally bound to
literal slots in a fresh copy. Snapshot discovery, field policy and all
execution budgets are evaluated on every call. The compiled JSON cache is
internal and is not an independent authorization plan.

## Execution receipt

Successful execution adds `receipt` to the existing `analytics.result/v1`
envelope. It includes a query execution ID, dataset, current snapshot revision,
source kind, computation time, input row count, produced result rows, truncation
state, and (for registered queries) key/version/deployed definition digest.
The receipt deliberately does not contain raw parameter values, source code,
private snapshot IDs, or potentially guessable parameter-derived plan hashes.
`receipt` is provenance metadata, **not a cryptographic signature or a proof of
mathematical truth**. Do not equate a valid receipt with independently audited
computation. Agents must still ground numerical claims in the returned rows.

## Trusted dataset semantic metadata

`register_records(..., metadata=...)` accepts trusted host-written descriptions,
grain, time-field/time-zone and per-field description/unit/meaning/sensitivity.
`describe()` and `list_datasets()` only expose field metadata for currently
allowed JSON Pointer fields. Metadata is bound to the currently published
revision, and replacing without metadata clears it. Do not put sensitive
values or protected field names into dataset-wide free-text descriptions.

## Optional result continuation

With `create_server(..., enable_result_pages=True, result_page_size=50)`,
registered query results longer than a page return the first page and an opaque
continuation cursor. Fetch the next page with
`analytics_result_page(cursor)`. Each cursor is HMAC-authenticated, scoped to
one process and principal, bound to the exact dataset revision and checked
against the current authorization before serving. A bounded in-memory cache
retains only *already computed result rows* for up to five minutes; the
cache disappears on process restart. A result page does not extend a query's
source scan, and cannot retrieve records beyond the original query result
limit. Historical continuation is denied after dataset replacement/revocation.
This behavior is intentionally optional and additive to existing MCP results.
The binding includes the internal snapshot identity, so equal names and revision
numbers in independent contexts cannot share cursors, even for the same principal.
Replaying a valid cursor is an idempotent retry and returns an independent copy.
Pagination metadata counts toward the response byte budget; when it cannot fit,
the original bounded response is returned without caching a continuation.

## Observability

Pass a telemetry callback to `AnalyticsEngine(telemetry=...)` to receive
principal-hashed status, plan fingerprint (internal-only event), result count,
planning/execution/total durations, and error code. No source record or
parameter values should be placed in events. Pass a host-supplied OpenTelemetry
tracer to `AnalyticsEngine(tracer=trace.get_tracer("xp_libs_analytics"))`
to create static admission, planning and execution spans. Add an exporter,
transport security and sampling through the host application, not in the SDK.
Do not include high-cardinality or sensitive attributes in spans.

Example of optional tracing:

```python
from opentelemetry import trace  # supplied by host, not a core dependency
from xp_libs_analytics import AnalyticsEngine

engine = AnalyticsEngine(tracer=trace.get_tracer("xp_libs_analytics"))
```

## Operational maturity

- Use structured metrics and evaluation traces to distinguish planning,
  parameter validation, worker execution and presentation failures.
- Benchmark in-process and `isolated=True` paths on Linux **and** Windows;
  compare warm/cold p50/p95/p99 with agreed cost and memory budgets.
- Documented 116 scenario recipes are *not* a published real-model accuracy
  claim; release-gate real-model tests on known endpoints before production.
- For durable multi-process result stores, live streams, joins or large-scale
  historical datasets, create a separately designed hosting/storage contract.
  Do not silently widen this embedded library's snapshot semantics.
