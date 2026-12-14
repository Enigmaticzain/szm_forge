# SZM Forge documentation map

The repository [README](../README.md) is the navigation centre. This page indexes documentation by task and separates current guidance from dated evidence and historical material.

## By audience

| Audience | Start here |
|---|---|
| Application users | [Getting started](guides/GETTING_STARTED.md), [launch guide](guides/LAUNCH_GUIDE.md), [user manual](guides/USER_MANUAL.md) |
| Developers | [Quick start](development/QUICKSTART.md), [repository map](development/REPOSITORY_MAP.md), [build/development guide](guides/BUILD_AND_DEVELOPMENT.md), [validation and handoff](development/VALIDATION_AND_HANDOFF.md) |
| Engineering specialists | [Architecture index](architecture/README.md), [system/source overview](architecture/SYSTEM_OVERVIEW.md), [solver inventory](validation/plan04/SOLVER_INVENTORY.md), [Plan 04 benchmark report](validation/plan04/BENCHMARK_REPORT.md) |
| Coding agents | [AGENTS.md](../AGENTS.md), [agent workflow](development/AGENT_WORKFLOW.md), [agent portability](development/AGENT_PORTABILITY.md), [resource-sharing guide](agent-resource-sharing/README.md) |
| Owners and reviewers | [Current status](reports/CURRENT_STATUS.md), [repository engineering audit](reports/REPOSITORY_ENGINEERING_AUDIT_2026-12-14.md), [branch/PR inventory](reports/BRANCH_PR_INVENTORY_2026-12-14.json) |

## Current plans and development controls

- [Current roadmap](../agent_plans/roadmap_2026-12-07/plan.md), [execution and ownership](../agent_plans/roadmap_2026-12-07/EXECUTION.md), and [baseline gates](../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md) define current scope and dependencies. Plans are not proof of implementation or assignment.
- [Developer quick start](development/QUICKSTART.md), [repository map](development/REPOSITORY_MAP.md), [agent workflow](development/AGENT_WORKFLOW.md), [validation/handoff](development/VALIDATION_AND_HANDOFF.md), and [release/rollback](development/RELEASE_AND_ROLLBACK.md) explain the development process.
- [Contributing](../CONTRIBUTING.md), [security](../SECURITY.md), and [agent portability](development/AGENT_PORTABILITY.md) define collaboration and security expectations.

## Technical references and evidence

| Category | Index / starting point |
|---|---|
| Architecture and design contracts | [architecture/](architecture/), [ECS integration](ECS_INTEGRATION.md), [CAD bridge](CAD_BRIDGE.md), [geometry guide](GEOMETRY.md) |
| Engineering/user guides | [guides/](guides/) |
| Numerical and solver evidence | [validation/](validation/), [Plan 04 solver inventory](validation/plan04/SOLVER_INVENTORY.md), [benchmark report](validation/plan04/BENCHMARK_REPORT.md) |
| Repository and project reports | [Current status](reports/CURRENT_STATUS.md), [integrated baseline report](reports/INTEGRATED_BASELINE_REPORT.md), [dated engineering audit](reports/REPOSITORY_ENGINEERING_AUDIT_2026-12-14.md), [reports index](reports/INDEX.md) |
| Repository layout and developer tools | [Repository map](development/REPOSITORY_MAP.md), [hygiene inventory](development/REPOSITORY_HYGIENE.md), [scripts index](../scripts/README.md), [demo media inventory](../assets/demo-media/README.md) |
| Third-party source provenance | [`codes/README.md`](../codes/README.md), [`external/README.md`](../external/README.md), [`external_projects/README.md`](../external_projects/README.md) |
| Agent resource/compute work | [agent-resource-sharing/](agent-resource-sharing/), [resource plan](../agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md) |

## Historical and superseded material

- [History index](history/README.md) covers retained earlier plans, module prototypes, and pre-navigation documents.
- [Phase6 reference set](Phase6/README.md) is historical material, not the current execution plan.
- [Older roadmap](../agent_plans/roadmap_2026-12-06/plan.md) and phase-era reports preserve context. Consult the current [technical crosswalk](../agent_plans/roadmap_2026-12-07/TECHNICAL_PLAN_CROSSWALK.md) before reusing a legacy plan or status claim.

Age alone is not a reason to discard engineering specifications, tests, or evidence. Historical documents may retain their original assumptions and path names; verify them against current source and exact commit before reuse.
