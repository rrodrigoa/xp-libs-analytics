# Corrected 0.6.1 release

The owner-authorized 0.6 publication exposed a CI-only issue after PR #19 merged:
the newly added SDK benchmark imported native definitions from the MCP demo,
which imported optional FastMCP at module load. The benchmark environment installs
core plus dev dependencies, so the main-push benchmark failed with
`ModuleNotFoundError: No module named 'fastmcp'`.

The [0.6.0 release run](https://github.com/rrodrigoa/xp-libs-analytics/actions/runs/47746634677)
was cancelled during its build/verification stage; every publication job was
cancelled. Both PyPI and TestPyPI returned 404 for versions 0.6.0 and 0.6.1
after cancellation. No version or tag is replaced; v0.6.0 remains an unpublished
verification tag, and the corrected final version is 0.6.1.

The fix loads FastMCP and its adapter only when running the MCP demo. A new
regression runs all four SDK benchmark paths with optional MCP and evaluation
imports blocked and asserts that no analytics MCP adapter was imported.
The focused import suite passed (four tests), as did the normal 1,000-row
benchmark. CI now runs benchmarks on PRs, closing the prior push-only gap.
Runtime query behavior is unchanged.

Both project and runtime version declarations, install instructions and release
operations declare 0.6.1. The complete hosted matrix, benchmark, security checks,
tagged publication and public artifact hashes are recorded in the corrective PR
and final release workflow. Historical verification evidence is preserved.
