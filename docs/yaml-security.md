# Restricted YAML query syntax

Pass one UTF-8 YAML mapping as `query_yaml: str` to the SDK or MCP query tools.
Use `engine.query_yaml(query_yaml)` for execution and `engine.query_file(Path(...))`
only with a file chosen by the trusted local application. MCP accepts query text,
not file paths, SQL, Jinja templates, Python expressions or external references.

## Accepted values

Use block or flow mappings/sequences and JSON-compatible scalar values:
lowercase `true`, `false`, `null`, decimal integers, finite floats and strings.
Quoted values remain strings. Unquoted `yes`, `no`, `on`, `off` and timestamp text
are strings rather than YAML 1.1 booleans or automatic datetime objects.
Use explicit query casts for timestamp and numeric conversions.

```yaml
version: analytics.query/v1
dataset: {name: observations}
filters: [{field: /status, op: eq, value: "on"}]
aggregations: [{op: count, as: records}]
```

YAML comments and quoted strings containing characters such as `*` or `!` are
allowed. Quote literal text containing `#` when it should not start a comment.

## Rejected syntax

| Input | Error or correction |
| --- | --- |
| Empty document, scalar or sequence root | Use one root mapping |
| Multiple documents | `QUERY_YAML_MULTI_DOCUMENT` |
| Duplicate keys at any depth | `QUERY_YAML_DUPLICATE_KEY` |
| Declared anchors | `QUERY_YAML_ANCHOR_FORBIDDEN` |
| Alias references | `QUERY_YAML_ALIAS_FORBIDDEN` |
| Explicit tags or tag directives | `QUERY_YAML_TAG_FORBIDDEN` |
| Merge keys, unknown properties or non-string keys | Use explicit supported properties |
| Nonfinite numbers and unsupported numeric forms | Use finite decimal values |
| Excess bytes, depth, nodes, scalar length or collection size | Narrow the query |

Defaults include 64 KiB of query text, depth 16, 4,096 nodes, 1,024 scalar
characters and 1,024 collection items. The trusted host may configure tighter
limits. Query arguments cannot relax limits or grant access.

## Dataset and error handling

`dataset.name` selects a live binding in the current authorized context. It is
not a path, opaque handle or selector for another principal. Field paths are
RFC 6901 JSON Pointers discovered through dataset description.

Validation, explanation and execution apply the same syntax and authorization
rules. A syntactically valid query can still fail field, type, cost or permission
checks. Errors contain canonical messages and safe query locations; raw YAML
excerpts, record values and backend traces are not returned.

For fixed parameterized queries, place `{$param: name}` only in supported literal
value slots. Values are bound structurally and are never interpolated into YAML.
See [registered queries](registered-queries.md), [query language](query-language.md)
and [error recovery](errors.md).
