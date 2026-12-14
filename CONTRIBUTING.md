# Contributing to SZM Forge

Thank you for helping improve SZM Forge. It is an active engineering prototype, not a certified production system. Contributions must preserve existing native C++, React desktop, CAD/AI services, dashboard, assets, integrations, and their documented limitations.

## Start with the canonical plan

- Read [AGENTS.md](AGENTS.md), the [current roadmap](agent_plans/roadmap_2026-12-07/plan.md), its [execution and ownership rules](agent_plans/roadmap_2026-12-07/EXECUTION.md), and [baseline gates](agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md).
- `plan.md` owns product scope and priority; the plan files own batch acceptance criteria; `EXECUTION.md` owns dependencies and write ownership; `BASELINE_AND_GATES.md` records verification gates. The `forge_dev.py tasks` view lists planned batches only. It is not a claim, reservation, or approval.
- The dated roadmap in this branch is the canonical plan. A plan or assignment board on an unmerged branch or draft PR is proposed work, not an approved baseline.

## Claim and scope work

1. Confirm the task is explicitly assigned or approved by the maintainer. Use the stable roadmap batch ID (for example, `00B`) and record the issue/PR that coordinates it.
2. Before editing, record the exact approved base SHA, intended target branch, dependencies, likely write paths, acceptance criteria, and resource needs. Check open PRs and other work for overlapping paths. If ownership or the approved base is unclear, ask before proceeding.
3. Work on one isolated task branch/worktree. Use a task-specific name such as `feat/roadmap-02-02a-short-name`; never reuse, reset, or overwrite an existing branch/worktree without its owner's approval. In an Arena session, follow the session's assigned branch rather than creating or switching branches.
4. Keep shared-contract, build, workflow, and release changes with their named owners. Submit narrowly scoped patches when another owner controls the affected files.

See the [agent workflow](docs/development/AGENT_WORKFLOW.md) for the safe Git, coordination, review, and handoff protocol.

## Implement and validate

- Trace callers, imports, persistence, UI flow, build/package references, and licenses before changing or moving a path. Reuse tested code and existing domain authorities; do not introduce competing stores or generated mock implementations.
- Make the smallest real, testable change. State engineering units, frames, revisions, uncertainty, and unsupported cases explicitly. Do not claim solver, hardware, AI, or product capability without direct evidence.
- Preview commands first with `python3 scripts/forge_dev.py check PROFILE`. Use `--run` only after reviewing prerequisites and side effects. Follow [QUICKSTART.md](docs/development/QUICKSTART.md) and [VALIDATION_AND_HANDOFF.md](docs/development/VALIDATION_AND_HANDOFF.md).
- Run the narrowest relevant tests, then broader integration checks when feasible. Record commands, exit codes, exact base/head SHA, skips, failures, limitations, and resource use. Never hide a failing test or call an unrun test a pass.
- Do not install toolchains, download large datasets/models, train, use paid services, or start cloud jobs without explicit authorization.

## Commit and pull request

- Review `git status` and `git diff --check`; stage only named, intended paths. Do not use `git add -A` or commit build output, secrets, private logs, caches, or unreviewed vendor material.
- Use a descriptive commit subject in the form `area: imperative summary`; split unrelated changes rather than amending another person's work. Do not rewrite shared history or force-push.
- Push only the assigned task branch and open or update a **draft** pull request against the maintainer-approved integration target. State the task ID, base/head SHA, related/dependent PRs, changed paths, tests and results, security/license notes, blockers, and next owner. Do not change the target to `main` unless the maintainer explicitly directs it.
- A green check, clean mergeability result, or draft PR is not approval to merge or release. Only the release owner promotes a reviewed candidate; contributors must not merge to `main`, delete remote branches, or publish a stable release.

## Reporting security issues

Do not report suspected vulnerabilities, credentials, or private user data in public issues or PRs. Follow [SECURITY.md](SECURITY.md).
