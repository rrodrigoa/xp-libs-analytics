# Errors and recovery

Errors use the `analytics.result/v1` envelope with `status: ERROR`, a query ID,
and an `error` object containing `code`, `message`, `path`, `retryable` and
bounded `details`. Messages come from the packaged JSON error catalog and
include correction guidance and an example. They do not echo source records,
raw query text or backend exception messages.

Use `AnalyticsEngine.error_info(code)` or `analytics_error_info(code)` to look
up a canonical message. `error.path` identifies the query property, such as
`$.filters[0].op`; YAML errors can also contain 1-based line and column details.

## Error categories

| Prefix | Meaning | Response |
| --- | --- | --- |
| `INPUT_` | Invalid or oversized source records | Correct or reduce the admitted input |
| `DATA_` | Unknown fields or incompatible source types | Describe authorized fields and use explicit casts |
| `DATASET_` | Invalid, duplicate, unknown or stale dataset binding | Register a valid name, replace it or refresh its revision |
| `QUERY_` | Invalid syntax, operators, parameters or query cost | Read capabilities and repair the query |
| `MATCH_` | Invalid matching configuration or exhausted matching budget | Use supported rules and narrow the authorized workload |
| `ACCESS_` | Missing permissions or disabled operation | Stop and request legitimate authority from the host |
| `RESOURCE_` | Concurrency, memory, time or output limit | Reduce work; retry only when appropriate |
| `EXECUTION_` | Backend or worker failure | Respect `retryable` and retain the query ID |
| `MCP_` | Invalid tool call or transport availability | Correct the tool name and argument types |
| `INTERNAL_` | Unexpected service failure | Report the query ID to the host |

## Common repairs

- `QUERY_YAML_DUPLICATE_KEY`: retain one value for each mapping key.
- `QUERY_YAML_ANCHOR_FORBIDDEN`, `QUERY_YAML_ALIAS_FORBIDDEN` and
  `QUERY_YAML_TAG_FORBIDDEN`: inline ordinary values in one YAML mapping document.
- `DATASET_NAME_DUPLICATE`: use `replace_records` to update an existing binding.
- `DATASET_NAME_UNKNOWN`: use a name registered in the current context. Names in
  other contexts are intentionally indistinguishable from unknown names.
- `DATASET_SNAPSHOT_STALE`: refresh the revision, replace expired data or remove
  the expired binding.
- `ACCESS_FIELD_DENIED`: stop; do not enumerate alternative private paths.
- `ACCESS_DENIED` for a registered query or cursor: stop; a hidden definition,
  changed permission, expired cursor or replaced snapshot can all cause denial.
- Matching budget failures return no partially scored aggregate. Narrow the
  workload and state the changed scope rather than retrying the same query.

For validation errors, describe the dataset, inspect capabilities, and retry with
a corrected query. For transient errors, use bounded backoff only when
`retryable` permits it. Do not change identity or context to bypass denial.

`NO_DATA` and `INSUFFICIENT_DATA` are analytical outcomes, not successful evidence
of a zero measurement. Explain missing observations and sampling uncertainty.
See [YAML syntax](yaml-security.md) and [matching rules](string-matching.md).
