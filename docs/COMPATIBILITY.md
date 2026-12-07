# Public API contracts

The Python SDK supports Python 3.12 and later. Install the `mcp` extra only when
using the bundled FastMCP adapter. Core queries do not require FastMCP, Inspect AI,
OpenAI or an OpenTelemetry SDK.

## Query and result formats

`analytics.query/v1` defines the typed query AST. Restricted YAML is an authoring
format for that AST. Obtain its JSON Schema with `engine.capabilities()` or the
`analytics_capabilities` tool. See [query syntax](query-language.md).

`analytics.result/v1` contains status, rows, column types, truncation, quality
evidence and structured errors. Successful executions also include a provenance
receipt. Optional registered-result paging adds pagination metadata; it only
pages rows already computed within the original query limits.

## SDK calls and imports

Import `AnalyticsEngine`, `AnalyticsQuery`, `ParameterizedYamlQuery`, `PolarsQuery`,
`RegisteredQuerySpec`, `DatasetMetadata`, `SemanticField`, `Limits` and `Principal`
from `xp_libs_analytics`. Import `create_server` from
`xp_libs_analytics.mcp.server`.

Use `query_yaml`, `query_typed`, `query_parameterized` or `query_polars` for
execution. Register and replace named snapshots with `register_records` and
`replace_records`. Existing module imports such as `xp_libs_analytics.registry`
and `xp_libs_analytics.registered` expose the same implementations.

## Registered-query access

- Discovery and execution recheck the current principal, dataset snapshot and
  source-field permissions. Missing, malformed or unauthorized registered
  definitions return opaque `ACCESS_DENIED` errors.
- Generated tool names and descriptions are global to a server. With a hosted
  resolver, `generated_tools=True` requires `shared_generated_catalog=True`.
  Enable it only when every principal may see those names and descriptions.
- Hosted native queries require `AnalyticsEngine(isolated=True)` and importable
  host-approved transformations. MCP arguments never contain Python code.
- Replacement without `metadata` clears previous semantic descriptions; pass
  updated metadata explicitly when publishing a new snapshot.

See [registered queries](registered-queries.md), [agent integration](professional-agent-runtime.md)
and [errors and recovery](errors.md).
