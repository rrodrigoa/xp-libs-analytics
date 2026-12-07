# XP Libs Analytics — Agent engineering contract

The source of truth for architecture and layer ownership is
[docs/architecture-layout.md](docs/architecture-layout.md). The existing public
contracts are `analytics.query/v1`, `analytics.result/v1`, `AnalyticsEngine`,
`create_server`, `query_typed`, `query_parameterized`, `query_polars`, and registered
query MCP tools. Do not remove or widen them without an explicit migration ADR.

Guidance adopted from the pinned skills repository
`rrodrigoa/xp-skills-development@9079756fadfb17279e2279ce05fd5df8afd30b8a`:

- `skills/python/py-design`, `py-implementation`, `py-delivery`, `py-testing`;
- `skills/common/dev-architecture-analysis`, `dev-refactoring`, `dev-migration`,
  `dev-deterministic`, `dev-quality-gates`, and `dev-observability`.

Work in small reviewable changes. Preserve stable imports through explicit reexports.
Do not use wildcard imports, catch-all `utils.py`, inheritance without substitutability,
or global mutable query state. Use Pydantic for transport validation, frozen value
objects where appropriate and classes only for real lifecycle/identity ownership.

Required verification (Python 3.12+, installed editable checkout):

```sh
python -m pip install -c requirements-lock.txt -e '.[dev,mcp,agent-eval]'
ruff check . && ruff format --check . && mypy src/xp_libs_analytics
python scripts/verify_agent_contracts.py
python -m pytest -m 'not agent_eval_live' --cov=xp_libs_analytics --cov=evals.agent_skill --cov-branch --cov-report=json --cov-fail-under=90
python scripts/check_critical_coverage.py coverage.json
python examples/run_examples.py --all
python -m examples.registered_queries
python scripts/resource_probe.py
python -m pip_audit
python -m build && python -m twine check dist/*
python scripts/verify_dist.py
```

Never claim the final release is verified based solely on offline tests. Observe
Windows/Linux hosted checks, actual MCP clients, worker isolation, fresh wheel/sdist
installation and optional live model evaluations. Do not create a tag or publish.

See [CODEX_FINAL_VERIFICATION.md](CODEX_FINAL_VERIFICATION.md) for the unresolved
gates and the exact handoff.
