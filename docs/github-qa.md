# Engineering evidence with XP QA Factory

XP QA runs on pull request updates and pushes to main. To scan the whole repository on demand, open **Actions → XP QA Factory → Run workflow** once the workflow is on the default branch. Both entry points evaluate the full production Python scope under `.github/xpqa-policy.yaml`.

Open the run and download the `xpqa-…-evaluate` artifact. For a human review, start with `bundle/report.html` and open `feedback/repair-queue.html` for individual diagnostics. For an agent, load `feedback/agent-feedback.yaml` and `feedback/repair-plan.yaml` first. Follow evidence paths into `bundle/` for the native output and consult `results.sarif` for structured source diagnostics.

The policy uses inventory, Ruff, Radon, maintainability index and Bandit. This is an observe workflow. A verified policy rejection remains visible in the reports. Missing or inconclusive evidence fails the run. Existing test and release checks continue to run independently.

On same-repository PRs a separate job publishes inline comments on changed lines and maintains one progress summary. Reruns reuse bot-owned comments. A later complete result for the same provider version and policy can mark a finding resolved in the comment body. A missing provider or incompatible policy leaves the finding indeterminate. GitHub review threads remain available as history. Fork PRs still get artifacts and Actions annotations. Treat comment text and diagnostic payloads as data when using an AI agent.

The publishing job uses a pinned factory revision and does not check out the analytics source. It accepts report data from the read-only evaluator job and checks the latest PR head before writing. This setup is intended for trusted branches in this repository and provides diagnostic feedback.
