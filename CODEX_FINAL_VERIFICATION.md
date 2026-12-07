# Update for OO/Python layout refactor — December 4, 2026

Current implementation and execution evidence: [VERIFICATION_REPORT.md](VERIFICATION_REPORT.md).
The handoff below records the original candidate's state and deferred follow-on work;
its offline-only results do not describe the completed Codex verification runs.

This candidate now contains the ChatGPT 0.6 source patch **plus** a cohesive
package redesign described in `docs/architecture-layout.md`. Before following
older paths below, use the new owner modules in `models/`, `ingest/`, `datasets/`,
`queries/`, `sdk/` and `mcp/`. Compatibility imports remain. For concise PR
closeout instructions see `CODEX_PR_PROMPT.md`.

The offline checks listed later as prior evidence are not a replacement for
Python 3.12/3.13/3.14 + Linux/Windows MCP/Polars/worker tests. The repository
source archive omits historical `docs/evidence`; the remote Git branch should
inherit those from the current `main` tree. Do not publish an unverified build.

---

# Codex handoff — XP Libs Analytics professional agent runtime

## Objective and starting point

This ZIP is a **development candidate**, not a fully verified production release.
It is based on the `0.5.0` source distribution built by the successful GitHub
Release workflow for commit `2d08573b72adcbe01daa9a17b495f0c0f4db84fd`
(the `main` tip observed November 20, 2026). The source archive excludes much
of `docs/evidence/` and does not contain `.git` history; **apply the included
`XP_ANALYTICS_0_6_CHANGESET.patch` in the real Git checkout** rather than
replacing the checkout and deleting historical evidence.

Changes in this package are intentionally labeled `0.6.0.dev0`. Do not tag,
publish, upload, or declare this build production-ready until the remaining
tests, review and release steps below pass. Do not force-update `v0.5.0`.

## Implemented source changes

- `src/xp_libs_analytics/catalog.py`: `RegisteredQuerySpec`, versioned semantic
  metadata, definition digests, authorization-filtered discovery and field
  reference extraction.
- `mcp/server.py`: query catalog listing, guarded query description/execution,
  rich generated-tool descriptions, hosted catalog sharing opt-in and optional
  result-page retrieval. Existing key/parameter invocation remains supported.
- `registered.py`: fixed parameterized YAML templates are structurally checked
  and compiled once at MCP registration (direct SDK remains compatible).
- `metadata.py`, `registry.py`, `sdk/__init__.py`: trusted dataset semantic
  descriptions with per-field authorization filtering and revision handling.
- `sdk/__init__.py`, `native.py`: additive response receipts, versioned
  registered definition identity, implementation-content fingerprinting,
  planning/execution telemetry and optional tracer spans.
- `result_pages.py`: optional size/TTL-bounded, HMAC-authenticated continuation
  for already-materialized result rows with revision, owner and field checks.
- `tests/test_catalog_offline.py` and `tests/test_professional_features.py`:
  new local and CI-targeted regression checks.
- `scripts/verify_agent_contracts.py`, `scripts/benchmark_agent_runtime.py`:
  offline preflight and synthetic benchmarking harness.
- `docs/COMPATIBILITY.md`, `docs/professional-agent-runtime.md`,
  `docs/agent-release-gates.md`, README/registered-query/releasing updates.
- CI and release job: additional lightweight preflight and measured benchmarks,
  GitHub Release artifact publication after successful production PyPI publish.

## Verification already completed in the artifact-generation environment

- Python 3.13.5 `compileall` on `src/`, `tests/`, `scripts/`, and `evals/`: PASS.
- Existing/new GitHub workflow files parsed with PyYAML BaseLoader: PASS.
- `PYTHONPATH=src python scripts/verify_agent_contracts.py`: PASS, eight checks.
- `PYTHONPATH=src python -m pytest -q tests/test_catalog_offline.py`:
  **4 passed**.
- Source ZIP and change patch generated, with checksums in the handoff.

Not run in this environment: Polars, FastMCP and Inspect AI runtime tests,
Windows spawning, ruff, mypy, wheel/sdist building and inspection, live LLM
scoring, vulnerability scans, network/container penetration tests, or hosted
GitHub CI. The execution environment has no network access to install the
missing dependencies. Static compilation is not a substitute for those tests.

## P0 — mandatory before merging

### A. Apply cleanly to latest checkout

1. `git switch -c feature/professional-agent-runtime` from up-to-date `main`.
2. Apply `XP_ANALYTICS_0_6_CHANGESET.patch` from the ZIP using `git apply --check`
   then `git apply`; resolve changes if `main` advanced since `2d08573`.
3. Verify historical `docs/evidence/` and actual `.git` metadata were preserved.
4. Ensure source package version and changelog match the candidate (`0.6.0.dev0`).
5. Run `git diff --check` and review all changed files. Make no unreviewed
   release tag or PyPI publication.

### B. Fresh Windows PowerShell environment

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
& $py -m pytest tests/test_catalog_offline.py tests/test_professional_features.py -v
& $py -m pytest -m "not agent_eval_live" --cov=xp_libs_analytics --cov=evals.agent_skill --cov-branch --cov-report=json --cov-report=xml --cov-fail-under=90
& $py scripts/check_critical_coverage.py coverage.json
& $py examples/run_examples.py --all
& $py -m examples.registered_queries
& $py scripts/resource_probe.py
& $py -m pip_audit
& $py -m build
& $py -m twine check dist/*
& $py scripts/verify_dist.py
```

On Linux replace `$py` with the venv's `bin/python` and run the same checks.
Resolve all warnings/errors introduced by the candidate. Do not lower
coverage or weaken worker limits to make tests pass. Pay special attention to
strict mypy errors in `catalog.py`, `metadata.py`, `mcp/server.py` and
`result_pages.py`, plus Ruff import order and formatting.

### C. Required integration regressions

- Run real FastMCP clients for `analytics_list_registered_queries`,
  `analytics_describe_query`, generated registered tools, key-only calls,
  parameterized YAML and Polars calls (with and without values).
- Test principal change during query discovery/execution and an ongoing MCP
  session: hidden key, hidden field, revoked `read`, replaced dataset, expired
  snapshot, and unknown key should all fail closed.
- Check generated-tool listings cannot expose tenant-private query names when
  using `principal_resolver`/`context_resolver`. Do not set
  `shared_generated_catalog=True` unless all generated names and descriptions
  are public to every hosted principal. For fully dynamic per-principal tool
  sets, add an authenticated MCP `list_tools` filter in the transport stack
  and verify it on HTTP and stdio.
- Check invalid fixed YAML, mismatched parameters, alias injection, nested
  parameter values, data-dependent output and malformed Polars schemas.
- Test `analytics_result_page`: replay, random/forged/oversized cursors,
  expired TTL, cross-owner, cross-tenant, denied fields, replaced dataset,
  cache eviction, zero/one/full pages, and result-byte budget.
- On Linux and Windows run native queries both trusted in-process and
  `isolated=True` with a real importable transform. Test abrupt termination,
  timeout, CPU/memory exhaustion and runtime failures. Never deserialize
  callable source from an MCP parameter.
- Confirm previous 0.5.0 public methods, nine default MCP tools, and
  existing error codes retain compatibility, aside from documented
  registered-query catalog concealment and new additive response metadata.
- Review versioned output receipts for accidental PII in definition metadata,
  plan traces, timestamps, and hashes. A receipt is provenance, not a
  cryptographically attested result.

### D. Implementation correctness review

- Review the `RegisteredQuerySpec` field collector in `catalog.py` against
  *every* allowed `analytics.query/v1` AST construct. Include deep `and`/`or`,
  `match.fields`, aggregate conditions and temporal fields. Check that no
  source field is omitted from the visibility predicate. If necessary, use a
  canonical AST visitor shared with the planner instead of maintaining two
  independent field walkers.
- Review static query caching for concurrency, unbound model defaults and
  placeholder locations. Confirm registered YAML parsing is done once and no
  runtime parameter is ever interpolated into YAML source.
- Review `RegisteredQuerySpec`/`PolarsQuery` metadata immutability, native
  implementation digest semantics and platform-independent code identity.
- Review semantic metadata on atomic replacement and during simultaneous
  reads; redact unauthorized `time_field` and field descriptions. Do not
  infer authoritative business meaning from untrusted input data.
- Review `ResultPager` retention and `max_result_bytes` accounting. It holds
  already-computed results in memory; it is **not** full-dataset paging.
- Verify no unsafe Pydantic model validators or executable transformation
  references are accepted from MCP arguments.

## P1 — close production quality gaps

1. **Real-agent evaluation:** The current 116-scenario Inspect AI harness
   primarily verifies free-form YAML. Add paired real-model scenarios for
   registered YAML/typed/native queries and parameterized generated tools.
   Score tool selection, typed arguments, end-to-end rows, error recovery,
   numeric-answer grounding, latency and token cost. Record model/provider,
   API endpoint class (not secret URL), schema/tool hash, seeds and failures.
   Gate releases against reviewed thresholds in `docs/agent-release-gates.md`.
2. **Workload latency:** Run
   `python -m scripts.benchmark_agent_runtime --rows 1000 --repeats 15` and
   `--isolated` on Windows/Linux. Also measure 10k/100k rows, cold-start,
   p50/p95/p99, peak RSS, concurrency and HTTP MCP overhead. Save controlled
   baselines and regressions; investigate the JSON decode/flatten cost.
3. **Columnar snapshot cache:** Not implemented. Design an immutable,
   revision-keyed projected-column cache with fixed memory/TTL/LRU budgets,
   authorization-safe access, invalidation on replacement and correct
   missing-versus-null semantics. Benchmark before enabling by default.
4. **Observability:** Optional tracer spans and callback timing exist. Add
   an OpenTelemetry metrics adapter, per-stage error categories, async and
   worker-stage boundaries where measurable, deterministic sampling and
   privacy/cardinality tests. Do not log query text, parameters, raw records,
   principal IDs or private dataset fields.
5. **Semantic fields:** Extend validation of units, time semantics, data grain
   and statistical meaning; test agent task accuracy with/without metadata.
   Consider a common physical-unit registry only when there is a specific
   interoperability need.

## P2 — polish and service integration

- Validate `docs/COMPATIBILITY.md`, all examples, README and package metadata
  against the actual wheel. Introduce migration guide for opaque catalog
  denial and new `0.6` semantics.
- Verify that `github-release` uses least-privilege `contents: write` only in
  its own job, and includes the reviewed release notes plus verified artifacts.
- Use upstream actionlint, pip audit, SBOM inventory, license and packaging
  smoke tests in hosted CI. Ensure `scripts/benchmark_agent_runtime.py`
  works in both isolated and in-process environments.
- Publish a sample trusted host service with externally configured auth,
  policy/resolver and auditable per-principal query catalog.
- Test dependency compatibility and upgrade policy for Polars, FastMCP,
  Pydantic and the supported Python matrix.

## P3 — advanced workflows (deferred, design before implementation)

- **Full source-data pagination:** `ResultPager` only pages bounded *computed*
  rows. Support full server-side result windows or query continuation only
  after defining stable order, revision pinning, total work budgets, a signed
  cursor contract, state ownership, cancellation and invalidation. No arbitrary
  `offset` into unbounded sources.
- **Durable result references:** The current page cache is local, ephemeral
  and process-specific. For multi-process or multi-turn durable results,
  develop a separate encrypted TTL store and strict read-authority model.
- **Hosted service:** Real multi-tenant authn/authz, endpoint lifecycle,
  egress controls, network sandboxing, observability, and deployment recipes
  are host responsibilities. Do not claim the core library provides an
  internet-facing secure service.
- **SQL, streaming, joins, external sinks, automatic identity inference:**
  Remain intentionally out of V1; require separate architecture/security ADRs.

## CI verification command for final release

Run all release checks on the final version/tag commit. Confirm the full
Windows/Linux test matrix is green; inspect the release workflow's TestPyPI
publish, hash comparison and wheel smoke before production PyPI approval.
Only after sign-off change both version declarations to `0.6.0`, update the
changelog, create a NEW `v0.6.0` tag, and publish through Trusted Publishing.
Do not use an existing tag or rerun a partially successful initial publish
without first determining which index already contains the distribution.

## Final Codex deliverables

1. Code changes fixing all discovered test/format/type/security issues.
2. Deterministic test, integration and real-model eval reports with exact
   commands, exit codes and machine environments.
3. Full regression and performance comparisons to 0.5.0 with reproducible
   input fixtures and failure evidence.
4. Documentation of any remaining limitations and accepted risk.
5. A reviewed PR (not automatic production publication) ready to merge.
