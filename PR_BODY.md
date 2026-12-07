# Professional agent analytics runtime and OO/Python architecture

Modernize the 0.5.0 package behind its existing SDK, V1 query/result contracts, and nine default MCP tools. Separate model, ingestion/storage, dataset, query catalog, execution lifecycle, and transport responsibilities using the pinned xp-skills-development OO/Python guidance. Add authorization-aware registered-query discovery, semantic metadata, receipts, safe compiled parameter binding, and optional bounded result pages.

Complete the supplied candidate by fixing cross-context cursor disclosure, response-byte accounting, denied-query quota accounting, retirement ownership, exception telemetry, lint and strict typing. Add adversarial/concurrency regressions, preserve critical coverage across moved code, update the two vulnerable transitive pins, and verify both installed distributions through actual MCP/native worker calls. Preserve all historical evidence and Git ancestry.

Validation on Windows / CPython 3.12.14: 941 tests passed with 97.04% combined coverage; all critical modules pass the 95% branch gate. Final targeted suite: 41 passed. Ruff, format, strict mypy, actionlint, eight agent contracts, 28 examples, seven hostile resource probes, clean dependency audit, wheel/sdist build and clean installs pass. Hosted six-platform outcomes and exact run links are recorded in the final description and checks of [PR #19](https://github.com/rrodrigoa/xp-libs-analytics/pull/19).

See [verification evidence](docs/evidence/verification-0.6-dev.md) for exact commands, measured 0.5/0.6 performance, limits, and review requirements. Remain draft until hosted checks and required review pass. No merge, tag, release, or package publication is part of this PR.
