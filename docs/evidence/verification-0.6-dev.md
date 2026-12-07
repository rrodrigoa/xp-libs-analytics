# OO runtime verification — 0.6.0.dev0

Date: December 6, 2026, America/Los_Angeles. Base:
`2d08573b72adcbe01daa9a17b495f0c0f4db84fd` (0.5.0).
Design guidance: `xp-skills-development@9079756fadfb17279e2279ce05fd5df8afd30b8a`.
Implementation branch: `codex/analytics-agent-runtime-oo-0-6-dev`.
This is PR validation evidence, not a release or independent security approval.

## Environment

Windows 11 build 26200, AMD64, CPython 3.12.14 (MSC v.1944).
Locked editable install of `.[dev,mcp,agent-eval]` completed with exit 0.
Polars 2.1.0, Pydantic 2.14.3, FastMCP 4.1.6, RapidFuzz 3.14.6,
pytest 9.2.0, Ruff 0.17.4, mypy 2.4.1, actionlint 1.7.11.
Network and isolated-process checks ran outside the restricted command sandbox.
The restricted integration attempt could not complete worker startup; the same
focused test command passed with normal host process permissions.

## Changes validated

- Decomposed models, admission/storage, registry/metadata, query catalog/definitions,
  SDK execution and MCP factory/resources/CLI, retaining explicit legacy exports.
- Exact equality with the existing V1 query-schema fixture; recursive models and
  their canonical class identities resolve through both new and old import paths.
- Restored shared execution quota accounting for catalog-denied requests.
- Bound cursors to internal snapshot identity in addition to owner/name/revision,
  preventing cross-context disclosure when the same owner has equal revision counters.
  Cursor retries are idempotent; returned pages are independent copies.
- Enforced response byte limits including pagination metadata and later pages.
- Store-owned retirement/reclamation API and rejection of foreign replacements.
- Corrected telemetry outcome when preparation/execution context exit fails after
  producing a result; exercised slot and lease cleanup on all exceptional exits.
- Updated only filelock 4.2.9 → 4.3.0 and semver 3.1.0 → 3.1.3 in the existing
  constraints after the dependency audit reported 31 advisories across those packages.
- Expanded installed wheel/sdist verification to all six OS/Python CI combinations;
  included real MCP resource and generated/native-tool calls for both artifacts.
  Artifact selection now uses the project version rather than an arbitrary old file.
- Moved the existing eager Pydantic alias Ruff exemption to its owner modules;
  retained coverage thresholds and added the moved dataset implementation to the
  critical-module gate. No checks or coverage thresholds were relaxed.

## Local commands and results

Commands use `.venv/Scripts/python.exe` as `python` and run from the repository root.
Each successful command below returned exit 0. Hosted results and exact run links
are recorded in [PR #19](https://github.com/rrodrigoa/xp-libs-analytics/pull/19)
after observing their actual completion; the PR checks identify the tested head.

| Command | Observed result |
| --- | --- |
| `python -m pip install -c requirements-lock.txt -e '.[dev,mcp,agent-eval]'` | Successful resolution and install |
| `python -m pip check` | No broken requirements |
| `python -m ruff check .` | Pass |
| `python -m ruff format --check .` | Pass |
| `python -m mypy src/xp_libs_analytics` | 46 modules, no errors |
| `actionlint -color` | All three workflows pass |
| `python scripts/verify_agent_contracts.py` | Eight contract checks pass |
| `python -m pytest -m 'not agent_eval_live' --cov=xp_libs_analytics --cov=evals.agent_skill --cov-branch --cov-report=json --cov-report=xml --cov-fail-under=90` | Final source: 941 passed, five live tests deselected; 97.04% combined coverage; 137.64 seconds |
| `python scripts/check_critical_coverage.py coverage.json` | Pass: every critical module ≥95%; dataset registry/metadata 100%, store 96.67% |
| `python -m pytest tests/test_runtime_regressions.py tests/test_architecture_layout.py tests/test_catalog_offline.py tests/test_professional_features.py -q` | 41 passed with final isolation/budget/class-identity regressions |
| `python examples/run_examples.py --all` | All 28 examples pass |
| `python -m examples.registered_queries` | Parameterized YAML and generated native tool both return count 2 |
| `python scripts/resource_probe.py` | All seven probes rejected or terminated within limits; CPU killed by OS, memory allocation rejected |
| `python -m pip_audit --format json --output .work/pip-audit-fixed.json` | Zero known vulnerabilities; 172 dependencies audited; this unpublished development package has no database entry |
| `python -m build` | Wheel and sdist built in isolated environments |
| `python -m twine check dist/xp_libs_analytics-0.6.0.dev0*` | Both pass |
| `python scripts/verify_dist.py` | Both artifacts installed into separate clean venvs; core without MCP, packaged resources, CLI help, real generated/typed/YAML/native MCP calls and isolated workers pass |
| `git diff --check` | Pass |

The first complete suite exposed the shared-quota regression (913 passed, one
failed); it was fixed before the passing runs. The initial audit failed on the
two inherited transitive pins; the updated constraints produced a clean audit.
Nineteen upstream Inspect AI deprecation warnings concern tenacity's renamed
`initial` parameter; no project warning was suppressed to obtain a pass.

## Controlled baseline comparison

Baseline extracted with `git archive origin/main`, never replacing the checkout.
The same benchmark script, CPython, dependency versions, synthetic 1,000-row
snapshot, one warm-up and 15 measured calls per path were used for both revisions.
Commands: `python -m scripts.benchmark_agent_runtime --rows 1000 --repeats 15`
and the same command with `--isolated`, with versioned JSON output paths.
Every query asserted the independently calculated expected count (700).

| Mode / path | 0.5 p50 / p95 ms | 0.6 p50 / p95 ms |
| --- | --- | --- |
| In-process fixed YAML | 1.564 / 1.843 | 1.649 / 2.115 |
| In-process typed | 0.855 / 1.209 | 0.983 / 1.080 |
| In-process parameterized YAML | 1.641 / 1.868 | 1.644 / 2.187 |
| In-process native | 0.738 / 0.810 | 0.810 / 1.200 |
| Isolated fixed YAML | 1461.091 / 1652.695 | 1419.280 / 1546.370 |
| Isolated typed | 1356.450 / 1505.440 | 1377.790 / 1446.821 |
| Isolated parameterized YAML | 1391.235 / 1426.845 | 1378.712 / 1420.163 |
| Isolated native | 1377.096 / 1438.006 | 1401.490 / 1512.572 |

These are shared-host measurements, with concurrent verification work, not an
isolated performance laboratory or production SLO. Sub-millisecond absolute
in-process differences include receipt construction and timing hooks. Isolated
latency is dominated by Windows spawn. No approved numeric regression threshold
was supplied, so this evidence does not certify a performance gate. Larger-scale
load, HTTP overhead, cold-start/RSS and live-model comparisons remain follow-on work.

## Coverage, compatibility and remaining review

No failures remain in the exercised authorized workflows. Direct SDK error codes,
the nine default MCP tools, 32 default resources, V1 schema, optional dependency
boundary and old imports are preserved. Registered discovery intentionally uses
opaque `ACCESS_DENIED` for malformed, missing or unauthorized definitions as
documented in `docs/COMPATIBILITY.md`; this changes denial detail, not read authority.

All 34 original `docs/evidence/` files and base commit ancestry are retained.
Current reports use new filenames; none replaces historical evidence. Release
workflow triggers only on `v*` tags. OIDC write permission exists only in the
publishing jobs; GitHub Release gets contents-write only after successful PyPI
publication. This PR creates no tag, merge, release or package publication.

Hosted Windows/Linux × Python 3.12/3.13/3.14 outcomes and exact run links belong
to the PR's revision-bound checks and final PR description. Independent code/security review and credentialed live-model
release evaluation remain maintainer-owned release requirements. The optional
follow-on service, durable paging, cache and OpenTelemetry adapter designs are
explicitly outside this PR's implementation scope.
