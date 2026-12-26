# Contributing to SZM Forge

Start with [AGENTS.md](AGENTS.md), the [single execution plan](agent_plans/README.md), and [repository map](docs/development/REPOSITORY_MAP.md). The main branch owns the current plan; its owner record identifies the approved receiving product. Do not start a later set, restore a retired plan, or self-approve work.

## Preserve work across agents

Read [reports and recovery](docs/reports/README.md) first. Every new PR starts with a bracketed assignment ID or `[ops-name]` and includes `docs/reports/ID/return.json`. Push a draft checkpoint before switching agents. A working or blocked report stays in draft.

## One assignment, one branch

Fetch current main, obtain the dotted assignment with `python3 -B scripts/plan.py --prompt N.XXX` and work in a separate checkout of the issued product SHA. Keep the existing assignment owner and branch if one exists. Use descriptive task-ID branch names and declare the write paths, dependencies, tests and acceptance evidence. Follow [branch lifecycle](docs/development/REPOSITORY_CONSOLIDATION.md).

## Implement and verify

Reuse existing components and approved sources. Preserve units, revisions, identity, licenses and persisted data. Run relevant checks from the [quick start](docs/development/QUICKSTART.md) and document every skip, failure and limitation. Real CAD, physics, UI and packaging evidence is required for corresponding claims. Do not download large resources or use paid services without authorization.

## Review

Stage only intended files, open a scoped draft PR against the authorized target, include exact base/head commits and tests. Never force-push, delete branches or merge to main as a task worker. Only the release owner accepts the independently reviewed candidate. Use [SECURITY.md](SECURITY.md) for private vulnerability reports.

Before review, run the read-only repository guard with exact base/head and repeated `--scope` arguments for each authorized path. See [agent portability and hygiene](docs/development/AGENT_PORTABILITY.md). Preserve failed/partial work and state the next exact action; never bypass a failing check.

## Branch names, labels and cleanup

Temporary branches use `feat/`, `fix/`, `refactor/`, `docs/`, `test/`, `research/` or `chore/` prefixes (hosted `arena/*` branches record their task ID in the PR title instead of being renamed). Issues and PRs use the maintained labels (`bug`, `feature`, `research`, `performance`, `security`, `technical-debt`, `documentation`, `architecture`, `agent-ready`, `blocked`, `owner-required`, `priority:*`). The permanent rules, health targets and current branch/PR inventory are in [repository governance](docs/development/REPOSITORY_GOVERNANCE.md). Completing a task includes verification, integration and cleanup — see the completion checklist in [AGENTS.md](AGENTS.md#repository-governance-permanent).
