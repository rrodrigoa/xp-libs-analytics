# Safe hosting and data handling

The trusted host chooses admitted records, execution context, principal, scopes,
field permissions and limits. Agent tool arguments cannot choose an identity,
read arbitrary files, fetch network sources or supply executable expressions.

## Inputs and authorization

Restricted YAML accepts one bounded mapping document. Tags, directives, aliases,
anchors, merge keys and duplicate keys are rejected. Strict models reject
unknown properties. Validation, explanation and execution check current dataset
and field permissions. Dataset discovery returns authorized metadata without
record samples. Keep sensitive values out of host-written semantic descriptions.

Snapshots copy admitted JSON and distinguish absent fields from explicit null.
Each query uses one immutable revision. Replacing or removing a binding blocks
new resolution while active executions retain their pinned snapshot. Store,
owner, query and response limits bound memory and work.

## Process and transport controls

Use `AnalyticsEngine(isolated=True)` for process isolation. Workers have a wall
deadline, CPU ceiling and absolute memory limit. Parsing and admission remain in
the host process. Process limits do not restrict filesystem or network access;
use containers or OS sandboxing when running privileged native transformations.

Local stdio inherits launcher authority. For remote access configure FastMCP
transport authentication and a trusted principal or context resolver. The
default server denies HTTP data operations without a resolver. Upload is disabled
by default. Resource names are read-only and allowlisted.

Registered native Polars functions and Pydantic validators are trusted Python
code. Approve them in the host; never construct them from request arguments.
Generated tool schemas are globally visible, so enable a shared generated
catalog only when all principals may see its names and descriptions.

## Results and diagnostics

Public errors use canonical messages and safe locations instead of raw parser
or backend exceptions. The SDK performs no default payload logging. Host telemetry
callbacks should retain only permitted IDs, hashes, status and timing.

Matching diagnostics redact raw values by default. Raw values require both host
policy and per-field permission. Similarity and HMAC references do not prove
identity. A receipt records execution provenance; it is not a signature or an
independent proof that a business interpretation is correct.

See [security reporting](../SECURITY.md), [query syntax](yaml-security.md),
[matching diagnostics](string-matching.md) and [agent integration](professional-agent-runtime.md).
