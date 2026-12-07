# 0.6.0 release preparation

The repository owner explicitly authorized check-in, merge and package publication
on December 6, 2026 (America/Los_Angeles), superseding the original handoff's
draft-only restriction. The original development evidence remains historical.

Before promotion, both indexes returned 0.5.0 as current and neither contained
0.6.0. The existing distribution name `xp-libs-analytics` is retained. Both
`pyproject.toml` and `xp_libs_analytics.__version__` now declare 0.6.0.
Changelog, usage, compatibility and release operations documentation were updated.
Installed smoke verifies metadata and runtime versions agree.

Development revision `531ca9dc9c6d0dc5faa1195c19b9a096e3854010` passed:

- [CI run 47744646759](https://github.com/rrodrigoa/xp-libs-analytics/actions/runs/47744646759):
  lint/type/actionlint plus all six Windows/Linux × Python 3.12/3.13/3.14
  full test/coverage/example/resource-probe jobs and all six wheel/sdist
  clean-install MCP/native smoke jobs. The push-only benchmark job was skipped
  for the PR, as configured; measured local comparisons are in the development report.
- [Security run 47744647002](https://github.com/rrodrigoa/xp-libs-analytics/actions/runs/47744647002):
  dependency audit, dependency review and CodeQL all passed.
- Local final-development suite: 941 passed, five optional live tests deselected,
  97.04% combined coverage, all critical modules ≥95% branch coverage.

The version-promotion commit receives a fresh hosted matrix before merge.
Publication uses a new immutable `v0.6.0` tag on the merged commit and the existing
Release workflow: checks/build → TestPyPI → downloaded-artifact verification →
PyPI → GitHub Release. Exact final check/release URLs and publication outcomes
are recorded on [PR #19](https://github.com/rrodrigoa/xp-libs-analytics/pull/19).
No previous tag or published artifact is replaced. Credentialed live-model
comparisons and independent production-service review are not claimed by this release.
