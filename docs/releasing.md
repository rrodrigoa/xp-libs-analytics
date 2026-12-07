# Build and release operations

Releases use the GitHub Actions `Release` workflow and the existing
`xp-libs-analytics` project on PyPI and TestPyPI. Account-level protection and
Trusted Publisher settings are maintained by the repository owner.

Use Python 3.12+ and reviewed dependency constraints. Run README checks, resource probes, audit and inventory. Build wheel/sdist once with `python -m build`; run `twine check`; install each in a fresh environment and execute `scripts/smoke.py` and CLI help. Verify optional MCP separately. Preserve MIT and third-party notices.

Before first public release, confirm availability and control of PyPI/TestPyPI name `xp-libs-analytics`; an index 404 does not reserve a name or establish trademark rights. Configure a real repository and monitored security contact. Protect main, require review and CI, set actual CODEOWNERS, and configure environment reviewers and tag policies.

Register separate [Trusted Publishers](https://docs.pypi.org/trusted-publishers/) matching repository owner, `release.yml`, and `testpypi`/`pypi` environments. No long-lived tokens are used. Only protected publication jobs receive `id-token: write`. PR tokens are read-only; fork PRs cannot publish.

The release workflow validates tag/version, runs quality gates, builds once, smoke-tests artifacts and records SHA256 hashes. It publishes to protected TestPyPI, downloads and compares the exact wheel, smoke-tests that fetched wheel, then publishes identical artifacts through protected PyPI. Never rebuild between stages or replace an existing version.

After publication, verify a fresh PyPI install, packaged resources, CLI and an actual YAML query; record release SHA/hashes. Workflow files cannot configure account protections or prove hosted CI execution. Follow the [GitHub setup checklist](GITHUB_SETUP.md) before enabling publication.

## Version 0.6.1

The owner authorized merging and publishing after completion of the OO
modernization and deterministic verification. Both indexes were checked before
the version promotion: 0.5.0 existed and 0.6.0 was available. Both `pyproject.toml`
and package `__version__` now declare 0.6.1. Preserve all existing tags and files.

The 0.6.0 tag exposed a push-only benchmark import of optional FastMCP. Its release
workflow was cancelled during verification, and both indexes confirmed 0.6.0 was
absent. Keep that tag unchanged; the corrected release uses 0.6.1, also checked
available on both indexes. Benchmarks now run before PR merge as well.

Observe the Windows/Linux × Python 3.12–3.14 test and installed-artifact matrix,
lint/type checks, dependency audit and security checks before merging the PR.
Create `v0.6.1` on the merged commit; the workflow independently repeats checks
before TestPyPI → exact-artifact verification → PyPI → GitHub Release. Verify
the published artifact hashes and install the indexed package in a fresh venv.
See [PR #19](https://github.com/rrodrigoa/xp-libs-analytics/pull/19) for exact
revision-bound checks and final publication links. Live-model comparisons and
hosted-service deployment remain separate operational work.
