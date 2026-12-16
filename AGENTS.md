# SZM Forge — working agreement for coding agents

## Start in this order

1. Use the [single execution plan](agent_plans/README.md) on the current default branch. Fetch origin/main and run `python3 -B scripts/plan.py --prompt N.XXX` from a clean control checkout. Decline other ID formats, stale snapshots and later sets. Use the issued product SHA in a separate worktree. Never restore superseded plan files from a feature branch.
2. Run `python3 scripts/forge_dev.py doctor` (or equivalent read-only Git checks). Record HEAD, branch, dirty paths and worktrees. Fetch origin/main when authorized; use the current approved commit. Do not reset or clean an existing worktree.
3. Scope one task to one isolated branch/worktree. Declare expected write paths, dependencies, relevant contracts and acceptance tests. Coordinate shared-file changes with the owner listed in the execution plan.
4. Consult the [repository map](docs/development/REPOSITORY_MAP.md), [architecture contract](docs/engineering/ARCHITECTURE_CONTRACT.md) and [validation framework](docs/engineering/VALIDATION_FRAMEWORK.md). Apply [szm-feature-reconstruction](.agents/skills/szm-feature-reconstruction/SKILL.md) and the issued specialist skill from the control checkout. Check the [source files and terms](docs/engineering/REUSE.md) before adapting a feature. Use the REA adapter for owned artifact inventory where the brief calls for it.
5. Implement the smallest real, testable increment. Reuse existing project authority, stable IDs, explicit units/revisions and licensed libraries. Never create a second store, invent simulation output, expose raw observation, or execute unreviewed generated code.
6. Run scoped checks using [developer quick start](docs/development/QUICKSTART.md) and [validation and handoff](docs/development/VALIDATION_AND_HANDOFF.md). Numerical features need independent reference cases; user-visible features need actual workflow and persistence tests. Missing dependencies and skips are explicit.
7. Stage only intended paths, commit with scope, push your task branch, and open a draft PR against the approved integration target. No bulk staging, lock removal, force push, branch deletion, automatic merge to main or global Git changes. Only the release owner promotes a reviewed, verified candidate.

## Shared ownership and resource limits

- One writer per dotted ID. Follow the brief's scope. Submit shared-path changes to the integrator as separate proposals. Workers cannot accept their own job or edit owner records.
- The release owner controls shared registrations, CMake, CI, project schema, units, plan decisions and the integrated product SHA. Every job requires independent review. For Sets 2–66 the final acceptance includes the combined test decision and opens the next set once published on main. Set 67 requires separate release signoff. Never mix sets.
- Keep local parallelism bounded (default two build jobs); never install heavyweight toolchains, download large datasets, train models, use paid APIs or start cloud work without approval. Consult the [resource budget](docs/engineering/RESOURCE_BUDGET.md) and [agent resource-sharing guide](docs/agent-resource-sharing/README.md).
- Do not run historical bulk-push helpers, commit credentials, private logs, generated output, local model weights or unreviewed third-party data. Retain upstream licenses. Any deletion requires dependency and provenance review.

## Handoff

Use `python3 scripts/agent_handoff.py --task N.XXX` to print a local template. Report the skill action, source revision, rights decision, adopted code or independent check, exact base/head SHA, changed paths, commands and exit codes, expected vs observed results, CI links, resource limits, assumptions, skipped tests, unresolved gaps and next owner. A push or green isolated test is not whole-plan completion.

## Reference

Optional graph setup: [agent portability](docs/development/AGENT_PORTABILITY.md). Earlier lengthy AI interface notes and graph examples: [historical agent reference](docs/history/AGENTS_pre_navigation.md). These are not permission to enable autonomous modification or capture, and do not certify capability.
