# SZM Forge — working agreement for coding agents

## Start in this order

1. Read [README.md](README.md), [current roadmap](agent_plans/roadmap_2026-12-07/plan.md), [execution and ownership](agent_plans/roadmap_2026-12-07/EXECUTION.md) and the assigned dated plan. The older numbered plans are technical references; their numbers are not interchangeable with current roadmap IDs.
2. Run `python3 scripts/forge_dev.py doctor` (or equivalent read-only Git checks). Record HEAD, branch, dirty paths and worktrees. Fetch origin/main when authorized; use the current approved commit. Do not reset or clean an existing worktree.
3. Scope one task to one isolated branch/worktree. Declare expected write paths, dependencies, relevant contracts and acceptance tests. Coordinate shared-file changes with the owner listed in the execution plan.
4. Consult the [repository map](docs/development/REPOSITORY_MAP.md), applicable [architecture contract](agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md) and [validation framework](agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md). Prefer installed and current Code Review Graph or relevant skills; otherwise use targeted source inspection. Never assume optional tool availability.
5. Implement the smallest real, testable increment. Reuse existing project authority, stable IDs, explicit units/revisions and licensed libraries. Never create a second store, invent simulation output, expose raw observation, or execute unreviewed generated code.
6. Run scoped checks using [developer quick start](docs/development/QUICKSTART.md) and [validation and handoff](docs/development/VALIDATION_AND_HANDOFF.md). Numerical features need independent reference cases; user-visible features need actual workflow and persistence tests. Missing dependencies and skips are explicit.
7. Stage only intended paths, commit with scope, push your task branch, and open a draft PR against the approved integration target. No bulk staging, lock removal, force push, branch deletion, automatic merge to main or global Git changes. Only the release owner promotes a reviewed, verified candidate.

## Active path convention

The primary React application is `desktop-ui/` (formerly `new ui/`). Do not recreate the former folder. Reconcile old-branch edits through reviewed path-aware merges and preserve behavior. Archived and experimental trees are not active application source. Use lowercase descriptive names with hyphens for new top-level non-package directories; respect existing Python package and C++ module naming contracts.

## Shared ownership and resource limits

- Plan 00: root CMake, CI, shared route registration, dependency and repository quality.
- Plan 01: project persistence, shared schema, units, command authority and application shell.
- Plans 02–10: their named domains and acceptance suites. Plan 11: resources, handoffs and compute. See the detailed [execution plan](agent_plans/roadmap_2026-12-07/EXECUTION.md).
- Keep local parallelism bounded (default two build jobs); never install heavyweight toolchains, download large datasets, train models, use paid APIs or start cloud work without approval. Consult the [resource budget](agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md) and [agent resource-sharing guide](docs/agent-resource-sharing/README.md).
- Do not run historical bulk-push helpers, commit credentials, private logs, generated output, local model weights or unreviewed third-party data. Retain upstream licenses. Any deletion requires dependency and provenance review.

## Handoff

Use `python3 scripts/agent_handoff.py --task YOUR-TASK` to print a local template. Report exact base/head SHA, changed paths, commands and exit codes, expected vs observed results, CI links, resource limits, assumptions, skipped tests, unresolved gaps and next owner. A push or green isolated test is not whole-plan completion.

## Reference

Optional graph setup: [agent portability](docs/development/AGENT_PORTABILITY.md). Earlier lengthy AI interface notes and graph examples: [historical agent reference](docs/history/AGENTS_pre_navigation.md). These are not permission to enable autonomous modification or capture, and do not certify capability.
