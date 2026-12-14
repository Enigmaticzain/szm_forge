# Agent task, branch, and review workflow

This page defines how coding agents coordinate work. It complements the root [AGENTS.md](../../AGENTS.md); it does not grant task, release, merge, or cleanup authority.

## Sources of truth

The [2026-12-07 roadmap](../../agent_plans/roadmap_2026-12-07/plan.md) is the current product plan on this baseline. Its files under `agent_plans/roadmap_2026-12-07/files/` define plan batches and acceptance criteria. The three governance documents have distinct roles:

- `plan.md`: product scope and priority.
- `EXECUTION.md`: ownership, ordering, dependencies, and parallel-write boundaries.
- `BASELINE_AND_GATES.md`: verified baseline evidence, gate criteria, and capability limits.

Batch IDs are read from the plan files; `python3 scripts/forge_dev.py tasks` and `--card ID` are read-only views. They report planned scope, **not** live ownership, availability, readiness, approval, or task reservation. Do not create a second roadmap or infer status from dates, a branch name, or an unmerged plan. A plan or board visible only in an open PR or another branch remains proposed until the maintainer approves and integrates it.

## Claim and coordinate one task

1. Obtain an explicit maintainer assignment or approval. Use the stable plan/batch ID and coordinate it in the relevant GitHub issue or PR. If repository issue access or ownership is unclear, ask the maintainer instead of opening an unapproved parallel task.
2. In the issue/PR, record the named owner, exact approved base SHA, intended target branch, batch dependencies (including `Depends on #NN` for stacked PRs), expected write paths, acceptance checks, resource limits, and next handoff. An issue being open is not by itself a claim.
3. Before editing, inspect the current branch, worktree status, other worktrees, local refs, and open PRs. Check the existing owners in `EXECUTION.md`; agree on any overlapping write set. Never reset, clean, overwrite, or switch another agent's workspace.
4. Use one isolated branch/worktree per task. Start only from the maintainer-approved SHA. If a branch or PR for the task already exists, update it only with its owner's agreement; do not create a competing branch or change its target.
5. If blocked, preserve the work and report the exact blocker and a safe next step. Do not mutate assignment state, reclassify a blocked task, or close/reassign another owner's PR without maintainer approval.

The GitHub branch/PR snapshot can be generated read-only with `python3 scripts/forge_dev.py inventory --github --compare --format json --output PATH`. It is evidence for review, not a branch deletion, merge, or task-dispatch tool.

## Implement, validate, and hand off

- Read the relevant architecture, licenses, source callers, tests, and runtime/package references before changing behavior or paths. Reuse the existing authority; preserve unique functionality and previous work.
- Keep changes scoped. Shared build, route, schema, persistence, and release files have owners in `EXECUTION.md`; coordinate before changing them.
- Preview checks with `python3 scripts/forge_dev.py check PROFILE`; run only the checks appropriate to the change and available environment. Record skipped/blocked tests separately from passes. A green isolated test or GitHub `mergeable_state=clean` is not a release gate.
- Before committing, inspect exact staged paths and diff. Use descriptive, scoped commits. Never force-push, bypass checks, stage the whole repository, remove Git locks, run historical bulk-push helpers, or rewrite shared history.
- Push only the assigned task branch. Open/update a **draft** PR to the approved integration target. Include the task ID, exact base/head SHAs, dependency PRs, write paths, tests and exit codes, evidence, limitations, resource use, and next owner. Keep commits/branches of uncertain ownership intact.
- Do not merge to `main`, publish a release, delete a remote branch, or declare a capability/roadmap item complete without explicit owner authorization and evidence for the exact candidate.

## Handoff checklist

Use `python3 scripts/agent_handoff.py --task ID` for a local metadata-only template. Complete it with:

- Objective, acceptance criteria, task owner, branch, target, exact base/head SHA, and related PRs.
- Changed paths and ownership overlaps; decisions, evidence, licenses, provenance, and user-visible workflow.
- Exact commands and exit codes; passed, failed, skipped, blocked, and not-run checks kept distinct.
- Limitations, unsupported cases, stale evidence, blockers, resource/quota state without credentials, and one explicit next action/owner.

Review the template before sharing; it is not an automated handoff or a substitute for a draft PR and independent review.
