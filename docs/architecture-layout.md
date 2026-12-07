# Architecture and Python package boundaries (0.6 development)

Baseline: `rrodrigoa/xp-libs-analytics` `main` at `2d08573b72adcbe01daa9a17b495f0c0f4db84fd`.
Development skills reviewed: `rrodrigoa/xp-skills-development` `main` at `9079756fadfb17279e2279ce05fd5df8afd30b8a`.

This is a **behavior-preserving decomposition**, not a new analytics language. The `src/`
layout, Hatchling wheel configuration, top-level `xp_libs_analytics` import surface,
FastMCP entry point and `analytics.query/v1`/`analytics.result/v1` remain intact.

## Production source tree

```text
src/xp_libs_analytics/
  __init__.py              stable public SDK API
  models/
    core.py                strict immutable Pydantic base and vocabularies
    predicates.py          source / HAVING predicate AST
    aggregations.py        aggregate AST and conditional aggregates
    schema.py              query and temporal/grouping AST; YAML boundary
    __init__.py            compatibility exports
  ingest/
    records.py             pure JSON admission and JSON Pointer traversal
    store.py               snapshot/lease owner; quotas and reclamation
    __init__.py            compatibility exports
  datasets/
    registry.py            context-local binding lifecycle and atomic replacement
    metadata.py            trusted semantic field descriptions and redaction
  queries/
    definitions.py         parameter model and prepared YAML definitions
    catalog.py             registered query identity, discovery and policy
    pagination.py          bounded, revision-bound result continuations
  engine/
    planner.py             schema, authorization and cost planning
    backend.py             fixed expression compilation and result production
    native.py              host-owned Polars query execution and validation
    worker.py              bounded child process execution
  sdk/
    engine.py              public AnalyticsEngine, policy and dataset facade
    execution.py           QueryExecutor, one query's lifecycle and receipt
    contracts.py           narrow internal execution contract
    __init__.py            stable AnalyticsEngine import
  mcp/
    factory.py             adapter composition, MCP tools and auth resolution
    resources.py           allowlisted read-only resources
    cli.py                 stdio CLI entry point
    server.py              stable create_server/main imports and `-m` entry
  matching/                fuzzy/text operations and diagnostics
  parser/                  restricted untrusted YAML parser
  errors/                  canonical error codes and messages
  policy/                  host-owned limits, principals and request budget
  catalog.py               legacy import facade for queries.catalog
  registered.py            legacy import facade for queries.definitions
  result_pages.py          legacy import facade for queries.pagination
  registry.py              legacy import facade for datasets.registry
  metadata.py              legacy import facade for datasets.metadata
```

## Ownership and allowed dependencies

- **Domain models and ingestion** do not import transport/MCP or the SDK.
- **Dataset registry** owns named bindings and snapshot leases; the store owns immutable
  payloads and memory/reader budgets. The SDK never mutates `DatasetStore` private members.
  The registry retires snapshots through `DatasetStore.release`; the store checks
  ownership and keeps active leases alive until their last reader exits.
- **Query catalog** owns registered definition metadata and authorization-aware discovery;
  it does **not** cache an authorization decision or dataset snapshot between requests.
- **Planner and backend** depend on typed query models and immutable snapshots, never
  on MCP input models or the hosting transport.
- **QueryExecutor** owns admission slots, lifecycle telemetry and result receipts;
  `AnalyticsEngine` owns policy and forwards its public execution methods.
- **MCP adapter** composes the SDK, catalog and optional pagination; CLI/resources
  are separate to avoid mixing invocation with business logic.
- **Compatibility modules** are explicit reexports; do not add new behavior there.

## Why this organization

The original model and ingestion `__init__.py` modules were respectively ~655 and
~309 lines with independent reasons to change; splitting them separates value object
contracts, parser boundary, admission and stateful storage. The SDK module mixed
public API, execution lifecycle and instrumentation. The MCP module mixed transport,
resource packaging, CLI and query execution. This refactor follows the repository's
`py-design`, `py-implementation`, `dev-architecture-analysis`, `dev-migration` and
`py-delivery` skills: explicit ownership, narrow collaborations, value objects for
immutable facts, no class for pure utility functions, and compatibility-preserving moves.

See also:
- [PyPA source-layout guidance](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/)
- [pytest good integration practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html)
- [Python import system](https://docs.python.org/3/reference/import.html)

## Architecture invariants

1. The installed wheel's public imports and typed JSON Schema are unchanged.
2. No new runtime import of `fastmcp`, `inspect_ai`, or `openai` occurs in the core.
3. Domain source packages (`models`, `ingest`, `datasets`, `queries`, `engine`,
   `matching`, `policy`) must not import `xp_libs_analytics.mcp`.
4. The catalog always rechecks the current authorized snapshot before disclosure;
   raw native transformations are host-defined, not agent-supplied.
5. Source metadata, snapshots, presence/null semantics, budgets, and original
   error/result shapes must survive module moves.
6. A file move is not an excuse to change dependency pins or public interfaces.

`tests/test_architecture_layout.py` checks several of these contracts. The complete
GitHub hosted matrix and wheel/sdist installs are still **required** before merge.

## Deliberately deferred architecture work

Do not add a generalized DI container, interfaces for every object, a plugin framework,
ORM/SQL, or simultaneous alternate engines simply for architectural symmetry.
Incrementally split remaining large modules (`engine/planner.py`, `engine/backend.py`,
`mcp/factory.py`) only after baseline equivalence and real integration tests are green.
Track any exception in a revision-bound review instead of weakening tests.
