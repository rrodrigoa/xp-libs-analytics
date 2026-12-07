# Verification report — XP Libs Analytics OO and agent runtime candidate

Current Codex execution evidence is recorded in
[docs/evidence/verification-0.6-dev.md](docs/evidence/verification-0.6-dev.md).
The report below is the original archive-generation report, retained as provenance.

Date: December 4, 2026 (Hawaii). Local interpreter: CPython 3.13.5, Linux.
Baseline: published `0.5.0` source archive, `main` commit
`2d08573b72adcbe01daa9a17b495f0c0f4db84fd`.
XP skills reviewed: `xp-skills-development@9079756fadfb17279e2279ce05fd5df8afd30b8a`.
Package declares **0.6.0.dev0** (development candidate; not released).

## Completed locally

| Check | Command | Observed result |
| --- | --- | --- |
| Offline architecture, catalog, admission/lifecycle regressions | `PYTHONPATH=src python -m pytest -q tests/test_architecture_layout.py tests/test_catalog_offline.py tests/test_ingest_policy.py` | **37 passed** |
| Agent static contract preflight | `PYTHONPATH=src python scripts/verify_agent_contracts.py` | **PASS (8 checks)** |
| AST source compilation | `python -m compileall -q src tests scripts evals` | **PASS** |
| Versioned query AST/schema | `tests/test_architecture_layout.py::test_pydantic_query_json_schema_unchanged` | **PASS; exact equality to existing `query-schema.json` fixture** |
| MCP/core dependency boundary (static) | `tests/test_architecture_layout.py::test_core_layers_do_not_import_mcp_adapter` | **PASS** |
| Patch whitespace integrity | `git diff --cached --check` | See final artifact validation |
| Python module import smoke | SDK/model/ingest/MCP factory imports | **PASS** |

## Important limitations

This local environment does **not** contain Polars, FastMCP, Inspect AI, Ruff,
mypy, Hatchling/build or Twine. Network access to install them is unavailable.
Therefore the full MCP, native query engine, worker isolation, complete pytest
matrix, static type/format checks, wheel and sdist installation, security audit,
live LLM evaluation and runtime benchmarks **were not executed**.

The 0.5.0 baseline source distribution excludes much of `docs/evidence/` and
has no `.git` history. The patch is intended for the actual Git checkout; a
GitHub PR created from the original `main` tree will retain that history/evidence.
The downloadable ZIP contains the complete reconstructible *code/test/docs*
checkout and explicitly documents the unavailable historical evidence.

Do **not** use offline pass status as production ship approval. The PR should
remain **draft** until GitHub-hosted Windows/Linux Python 3.12/3.13/3.14 checks,
package smoke, Ruff, mypy, Polars/FastMCP end-to-end tests, and security review
are complete. Never retag or republish 0.5.0.

See `CODEX_PR_PROMPT.md` for exact commands, required pass criteria and follow-up
workload/security evaluation.

## GitHub write-access limitation

During this task, the GitHub connector successfully read `main` and the release
artifacts but rejected `git/trees` creation and `git/refs` branch creation with
HTTP 403, `Resource not accessible by integration`. Repository metadata reports
user-level push privileges, but the connector's app installation lacks the
necessary write permission. No remote branch or pull request was created.
The source patch and `PR_BODY.md` are ready for a maintainer with GitHub write
access to push from a local checkout. See `CODEX_PR_PROMPT.md`.
