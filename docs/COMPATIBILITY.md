# Compatibility and versioning

XP Libs Analytics follows semantic versioning for public SDK, tool and packaged
resource contracts. This source ZIP is a **0.6.0.dev0 development candidate**;
0.5.0 is the last verified published release in the baseline GitHub repository.
Do not attempt to republish 0.5.0 under changed bytes.

## Stable surfaces

- `analytics.query/v1` is the declarative AST contract; new expressions require
  an explicit version/compatibility review. Restricted YAML is one authoring
  format, not the AST or the native Polars API.
- `analytics.result/v1` remains the result/error envelope. 0.6.0 adds optional
  `receipt`, and `pagination` only for explicitly enabled registered MCP paging.
  Existing keys are not renamed or removed.
- Existing `query_yaml`, `query_typed`, `query_parameterized`, `query_polars`,
  `register_records`, `replace_records` and `create_server` invocations remain
  accepted. New keyword arguments are optional.
- Existing registered definitions (`str`, `AnalyticsQuery`,
  `ParameterizedYamlQuery`, `PolarsQuery`) remain supported. A metadata wrapper
  (`RegisteredQuerySpec`) is available for versioned descriptions.
- Python 3.12+ remains supported; run the Linux/Windows 3.12–3.14 CI matrix.
- FastMCP is optional. The package must import and provide SDK functionality
  without FastMCP, Inspect AI, OpenAI, or an OpenTelemetry SDK installed.

## Security-sensitive semantic changes

- Registered-query discovery now denies queries whose datasets or referenced
  input fields the current principal cannot read. This means a previously
  visible catalog key may no longer be discoverable after access revocation.
- Malformed/unresolvable fixed definitions are deliberately not discoverable.
  This can change the error for a malformed *registered* query to the opaque
  `ACCESS_DENIED` rather than exposing a parser-specific error.
- `generated_tools=True` with a hosted per-principal resolver now requires
  `shared_generated_catalog=True`, explicitly accepting globally enumerated
  tool names/descriptions. Prefer generic key discovery for shared tenants.
- A registered native Polars query invoked through a hosted resolver must use
  `AnalyticsEngine(isolated=True)`; trusted local SDK and launcher-hosted
  process calls preserve existing behavior.
- `ParameterizedYamlQuery` entries are compiled/checked at MCP registration.
  Unregistered direct SDK calls keep their original per-invocation validation.
- `replace_records` without `metadata` clears prior semantic metadata because
  schema contents may have changed; explicitly pass updated metadata to retain.

## Deployment recommendations

Keep `v*` release tags immutable. Existing TestPyPI/PyPI Trusted Publishers
and optional production-reviewer policies are configured at the account level.
Use a new final version (`0.6.0` only after validation) and matching Git tag.
Review Python lock and FastMCP compatibility before publishing; verify both
wheel and sdist. Any response-contract breaking change should use
`analytics.result/v2` rather than changing V1 silently.
