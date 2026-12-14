# SZM Forge — working agreement for coding agents

## Start in this order

1. Read [README.md](README.md), [current repository status](docs/reports/CURRENT_STATUS.md), [CONTRIBUTING.md](CONTRIBUTING.md), [current roadmap](agent_plans/roadmap_2026-12-07/plan.md), [execution and ownership](agent_plans/roadmap_2026-12-07/EXECUTION.md), the assigned dated plan, and the [agent task workflow](docs/development/AGENT_WORKFLOW.md). The older numbered plans are technical references; their numbers are not interchangeable with current roadmap IDs. A plan or task board on an unmerged branch is proposed, not an approved baseline.
2. Run `python3 scripts/forge_dev.py doctor` (or equivalent read-only Git checks). Record HEAD, branch, dirty paths and worktrees. Fetch origin/main when authorized; use the current approved commit. Do not reset or clean an existing worktree.
3. Scope one task to one isolated branch/worktree. Reuse the assigned active task branch/PR when one exists; create a new branch only when needed, not as a duplicate coordination or archival mechanism. Declare expected write paths, dependencies, relevant contracts and acceptance tests. Coordinate shared-file changes with the owner listed in the execution plan.
4. Consult the [repository map](docs/development/REPOSITORY_MAP.md), [architecture index and system/source overview](docs/architecture/README.md), applicable [architecture contract](agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md), and [validation framework](agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md). Prefer installed and current Code Review Graph or relevant skills; otherwise use targeted source inspection. Never assume optional tool availability.
5. Implement the smallest real, testable increment inside the existing module and directory hierarchy. Keep the root for essential entry points, policies, build files and tool configuration; put documents, development tools, tests and media in their existing `docs/`, `scripts/`, `tests/` and `assets/` areas. Do not create parallel source trees or temporary root directories for convenience. For path changes, trace and update imports, CMake, workflows, launchers, packaging, tests and links before moving anything. Reuse existing project authority, stable IDs, explicit units/revisions and licensed libraries. Never create a second store, invent simulation output, expose raw observation, or execute unreviewed generated code.
6. Run scoped checks using [developer quick start](docs/development/QUICKSTART.md) and [validation and handoff](docs/development/VALIDATION_AND_HANDOFF.md). Numerical features need independent reference cases; user-visible features need actual workflow and persistence tests. Missing dependencies and skips are explicit.
7. Stage only intended paths, commit with a scoped message, push only the assigned task branch, and open/update a draft PR against the approved integration target. No bulk staging, lock removal, force push, automatic merge to main or global Git changes. Preserve unfinished or dependent branches. A maintainer may retire a branch only after verifying exact integration, no unique work, no active owner/agent, and no open PR, release or other dependency. Only the release owner promotes a reviewed, verified candidate.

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
