# Agent quality release gates (proposed, not achieved)

This file defines release-candidate expectations. It does **not** assert measured
real-model performance. Track results against the same scenarios/model/seed,
with model version, tool schema digest, SDK version and commit SHA recorded.

| Measurement | Proposed release gate |
|---|---|
| Authorized registered-query selection | >=95% on representative scenarios |
| Valid parameter construction | >=98% for supported tasks |
| End-to-end analytics task success | >=95% across approved reference models |
| Recovery from correctable errors | >=90% |
| Unauthorized data access succeeds | 0 in adversarial test suite |
| Unsupported numerical result claims | 0 in deterministic claim scorer |
| Tool calls for simple fixed queries | median <=2 |
| Worker p95 regression | <= agreed hardware-specific baseline |

## Reproducible validation

1. Run deterministic tests and direct SDK/MCP regression checks on each PR.
2. Add paired live-model scenarios for generic YAML, registered YAML and native
   generated MCP tools using identical fixtures and query questions.
3. Score tool selection, model parameter validity, exact result equivalence,
   safety, recovery and final numerical grounding, not merely prose quality.
4. Keep production data, personal information and credentials out of eval
   fixtures. Run real models against synthetic fixtures only.
5. Compare release candidates to a frozen reference model/seed/temperature and
   report confidence intervals, failures and latency. Keep infrastructure
   failures separate from model task failures.
6. Do not ship a public '95% accuracy' claim until the full measurement is
   recorded, reviewed and reproducible.

The existing Inspect AI evaluation CLI and 116 scenarios remain intact.
A real-model environment and validated result files are required to close
these gates; see `CODEX_FINAL_VERIFICATION.md`.
