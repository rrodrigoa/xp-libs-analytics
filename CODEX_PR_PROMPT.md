# Codex handoff: professional agent analytics + OO/Python architecture

Target repository: `https://github.com/rrodrigoa/xp-libs-analytics`.
Review branch: development candidate based on `main` commit
`2d08573b72adcbe01daa9a17b495f0c0f4db84fd`; do **not** publish or tag.
Candidate version: `0.6.0.dev0`.

## Objective

Finish and verify a non-breaking architecture modernization that incorporates the
ChatGPT 0.6 professional-agent-runtime patch and a cohesive Python/OO package
layout, following `rrodrigoa/xp-skills-development` at
`9079756fadfb17279e2279ce05fd5df8afd30b8a`.

Read `docs/architecture-layout.md`, `AGENTS.md`, `CODEX_FINAL_VERIFICATION.md`,
`VERIFICATION_REPORT.md`, `docs/COMPATIBILITY.md`,
`docs/professional-agent-runtime.md`, and `docs/agent-release-gates.md` first.
Preserve public imports and behavior: `AnalyticsEngine`, `AnalyticsQuery`,
`ParameterizedYamlQuery`, `PolarsQuery`, `RegisteredQuerySpec`, `create_server`,
existing default MCP tools, `analytics.query/v1`, `analytics.result/v1`, and
query error codes.

## Required work (P0; do not merge before green)

1. Inspect the final PR diff from `main` and ensure archived `docs/evidence/` and
   Git history were preserved in the remote branch. The source ZIP was
   reconstructed from the published 0.5.0 source distribution, which excludes
   historical evidence; never replace the full checkout wholesale with it.
2. Correct all `ruff`, `ruff format --check`, strict `mypy`, `actionlint`,
   dependency-audit and full pytest failures without weakening checks or coverage.
3. Review the `models` decomposition: recursive predicate Pydantic rebuilds,
   aliases, JSON Schema exactly matching `tests/fixtures/query-schema.json`, and
   class model-module identities. Ensure old imports and aliases remain valid.
4. Review `ingest/records.py` and `ingest/store.py`: missing versus explicit
   null, duplicate keys, owner budgets, concurrent snapshot leases, replace,
   expiration, pin/unpin and errors. Verify the old `ingest` public exports.
5. Review `datasets` and `queries` imports with the legacy compatibility facades;
   ensure core never requires FastMCP and there are no import cycles or hidden
   direct `__init__` side-effects. Keep compatibility imports supported.
6. Verify `QueryExecutor` lifetime: slot acquisition/release on every success,
   validation error, worker error and callback failure; correct no-PII telemetry,
   tracing, receipt and result limits. Test concurrency and exceptional exits.
7. Exercise actual `mcp/factory.py`, `mcp/resources.py`, `mcp/cli.py` and the
   original `mcp/server.py` entrypoint with FastMCP. Verify default MCP tool
   inventory, packaged skills/resources, CLI help, generated registered tools,
   key-only/parameterized YAML/typed/native calls and endpoint auth behavior.
8. Verify `RegisteredQueryCatalog` authorization *at discovery and execution*
   under principal change/revocation/unknown fields, schema replacement and
   expired snapshots. No tenant-private metadata from list_tools or schema.
9. Verify native Polars isolated workers on Windows and Linux, importable
   host-approved functions only, worker timeout/memory/CPU ceilings, strict
   projection and output types, matching/fuzzy bounded behavior, no code from
   request arguments.
10. Test ResultPager cursor forged/replayed/cross-owner/expired/revoked/evicted/
    replacement behavior; it only pages already bounded computed results.
11. Verify actual installed wheel and sdist using clean venvs on Python
    3.12, 3.13, 3.14; check bundled skills and optional MCP dependencies.
12. Review GitHub Actions permissions for generated GitHub Release; the PR must
    not trigger OIDC publishing. Confirm full CI is green and report exact run URL.

### Suggested commands (PowerShell)

```powershell
cd D:\Source\Git\xp-libs-analytics
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -c requirements-lock.txt -e ".[dev,mcp,agent-eval]"
& $py -m ruff check .
& $py -m ruff format --check .
& $py -m mypy src/xp_libs_analytics
& $py scripts/verify_agent_contracts.py
& $py -m pytest tests/test_architecture_layout.py tests/test_catalog_offline.py tests/test_professional_features.py -v
& $py -m pytest -m "not agent_eval_live" --cov=xp_libs_analytics --cov=evals.agent_skill --cov-branch --cov-report=json --cov-report=xml --cov-fail-under=90
& $py scripts/check_critical_coverage.py coverage.json
& $py examples/run_examples.py --all
& $py -m examples.registered_queries
& $py scripts/resource_probe.py
& $py -m pip_audit
& $py -m build
& $py -m twine check dist/*
& $py scripts/verify_dist.py
git diff --check origin/main...HEAD
```

On Linux use a Linux venv and the same commands. Run `actionlint` on workflows.
Before full run, verify dependency resolution and current `requirements-lock.txt`.

## Recommended follow-on work (not implied implemented)

- Real agent comparisons for free-form YAML vs registered YAML vs Polars generated
  tool paths, using actual tool-capable models and measured accuracy, latency,
  token usage, failure recovery and numerical answer grounding.
- OpenTelemetry adapter and sampled, privacy-reviewed READS signals; currently
  only hook/tracer spans and stage timings are provided.
- Revision-keyed immutable columnar projection cache, but only after measuring
  cold/warm latency, concurrency, memory amplification and correctness.
- Durable multi-turn result references and full source pagination require
  separate designs; the present result pager only pages bounded computed rows.
- Complete hosted-service design for real HTTP authentication, authz, process
  isolation/egress controls, namespace/lease persistence and deployment.
- A real release-readiness gate with reviewed live evaluation thresholds and
  external security review.

## Acceptance and output

Document run environment, commands, exit codes, check URLs, measured performance
against 0.5.0, zero authorized-scope regressions, uncovered cases and risks.
Submit fixes on the PR branch, retain old compatibility imports, and do not
merge or publish automatically. If a blocker cannot be closed, mark the PR draft
and report a reproducible failing command and owner for the follow-up.

## If the GitHub PR is not present (connector lacked write permissions)

The ChatGPT GitHub connector failed both create_tree and create_branch with
`403 Resource not accessible by integration`. Use the exact supplied patch in
an actual checkout of current `main` and push from an authorized Git client:

```powershell
cd D:\Source\Git\xp-libs-analytics
git switch main
git pull --ff-only origin main
git switch -c feature/analytics-agent-runtime-oo-0-6-dev
# Replace with actual downloaded path:
git apply --check C:\path\to\XP_LIBS_ANALYTICS_0_6_OO_FROM_MAIN.patch
git apply C:\path\to\XP_LIBS_ANALYTICS_0_6_OO_FROM_MAIN.patch
git status --short
# Run P0 validations above; resolve any issues before pushing.
git add -A
git commit -m "feat: modularize analytics for professional agent runtime"
git push -u origin feature/analytics-agent-runtime-oo-0-6-dev
# If GitHub CLI is installed/authenticated:
gh pr create --draft --base main --head feature/analytics-agent-runtime-oo-0-6-dev --title "Professional agent analytics runtime and OO/Python architecture (0.6 dev)" --body-file PR_BODY.md
```

If `main` moved past `2d08573`, inspect and rebase the patch manually. Do not
force-push a release tag. The source ZIP is not a replacement for `.git` or
historical `docs/evidence`.
