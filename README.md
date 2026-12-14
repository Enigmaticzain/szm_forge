# SZM Forge

**Imagine Further. Build the Future.**

SZM Forge is an active engineering prototype exploring a unified workflow for CAD, mechanical assemblies, physics-based analysis, engineering services, and virtual workshops. The repository contains native C++, React, Python, data, and third-party source surfaces. Their presence is not proof that every workflow is integrated, validated, or production-ready.

> **Engineering boundary:** Do not treat a demo, a UI estimate, a passing build, or a directory name as validated engineering output. Check the exact feature evidence, inputs, solver, assumptions, and independent validation before relying on a result. SZM Forge is not a certified design tool.

## Start here

| Destination | Start with |
|---|---|
| Application source | [`src/`](src/), [`new ui/`](<new ui/>), [root CMake](CMakeLists.txt), [system/source map](docs/architecture/SYSTEM_OVERVIEW.md) |
| SZM AI | [`ai_service/`](ai_service/), [`src/AI/`](src/AI/), [service/source overview](docs/architecture/SYSTEM_OVERVIEW.md#3-python-and-cad-services) |
| Engineering modules | [`src/CAD/`](src/CAD/), [`src/FEA/`](src/FEA/), [`src/Physics/`](src/Physics/), [solver inventory](docs/validation/plan04/SOLVER_INVENTORY.md), [baseline gates](agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md) |
| Complete documentation | [Documentation index](docs/README.md), [architecture index](docs/architecture/README.md) |
| Current project status | [Status and blockers](docs/reports/CURRENT_STATUS.md), [dated engineering audit](docs/reports/REPOSITORY_ENGINEERING_AUDIT_2026-12-14.md), [branch/PR snapshot](docs/reports/BRANCH_PR_INVENTORY_2026-12-14.json) |
| Development roadmap and active assignments | [Current roadmap](agent_plans/roadmap_2026-12-07/plan.md), [execution and ownership](agent_plans/roadmap_2026-12-07/EXECUTION.md), [baseline gates](agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md) |
| Testing and validation | [Developer quick start](docs/development/QUICKSTART.md), [validation/handoff](docs/development/VALIDATION_AND_HANDOFF.md), [Plan 04 evidence](docs/validation/plan04/BENCHMARK_REPORT.md) |
| Installation and releases | [Getting started](docs/guides/GETTING_STARTED.md), [launch guide](docs/guides/LAUNCH_GUIDE.md), [release/rollback guidance](docs/development/RELEASE_AND_ROLLBACK.md), [GitHub releases](https://github.com/Enigmaticzain/szm_forge/releases) |
| AI agent instructions | [Central working agreement](AGENTS.md), [agent workflow](docs/development/AGENT_WORKFLOW.md), [agent portability](docs/development/AGENT_PORTABILITY.md) |
| Contributing and security | [Contribution guide](CONTRIBUTING.md), [security policy](SECURITY.md) |

## Project and repository status

The current product status, exact GitHub snapshot, validation limits, open blockers, and recommended next owners are recorded in the [current status report](docs/reports/CURRENT_STATUS.md). Product maturity is **in progress**; roadmap scope and feature presence are not completion claims. Historical reports remain available but are not automatically current evidence.

The current execution order is the [December 7 roadmap](agent_plans/roadmap_2026-12-07/plan.md). The [December 6 roadmap](agent_plans/roadmap_2026-12-06/plan.md), numbered legacy plans, and phase-era status reports are references; consult the [technical crosswalk](agent_plans/roadmap_2026-12-07/TECHNICAL_PLAN_CROSSWALK.md) before reusing old plan IDs or assumptions.

## Development quick start

The standard-library developer helper is read-only by default and does not install packages or mutate Git:

```bash
python3 scripts/forge_dev.py doctor
python3 scripts/forge_dev.py check ui
python3 scripts/forge_dev.py check python
python3 scripts/forge_dev.py validate
```

These commands inspect tools, print scoped check commands, and validate the canonical navigation/governance surface. After reviewing prerequisites in the [developer quick start](docs/development/QUICKSTART.md), add `--run` to execute a profile. Local native builds may fetch declared CMake dependencies; they require a working CMake/C++ toolchain and should use bounded parallelism:

```bash
python3 scripts/forge_dev.py check native --run --jobs 2
```

The full desktop, browser, Python-service, dashboard, and physics gates are separate. Read [validation and handoff](docs/development/VALIDATION_AND_HANDOFF.md) and the relevant [CI workflows](https://github.com/Enigmaticzain/szm_forge/actions). A check passing on one commit is evidence for that commit and scope, not a release authorization.

## Main implementation surfaces

| Path | What is present | Starting point |
|---|---|---|
| `CMakeLists.txt`, `src/` | Native C++20 application/modules, optional integrations, and CTest targets | [CMake configuration](CMakeLists.txt), [module/source map](docs/architecture/SYSTEM_OVERVIEW.md) |
| `new ui/` | React/Vite desktop UI and browser-side engineering workflows; the path contains a space | [UI package](<new ui/package.json>), [UI validation profile](docs/development/QUICKSTART.md) |
| `ai_service/` | Python engineering/AI service, routes, solvers, and tests | [service tests](ai_service/tests/) |
| `cad_service/` | Separate CAD service surface | [service directory](cad_service/) |
| `webui/` | Separate React dashboard and Node/Express backend | [web UI package](webui/package.json), [backend package](webui/backend/package.json) |
| `website/`, `visualization new/`, `szm-autonomous-offline-system/` | Additional standalone front-end trees; their deployment/integration status is not inferred here | [repository map](docs/development/REPOSITORY_MAP.md) |
| `tests/`, `scripts/`, `.github/workflows/` | Native/service/engineering tests, developer helpers, CI and packaging | [validation guide](docs/development/VALIDATION_AND_HANDOFF.md), [script directory guide](scripts/README.md) |
| `assets/demo-media/` | Retained demo videos, narration, and representative frame; not engineering validation | [media inventory and regeneration limits](assets/demo-media/README.md) |
| `docs/history/`, `old_versions/` | Preserved historical notes, imported bundles, and offline UI snapshot | [history index](docs/history/README.md), [import bundle index](docs/history/imported_code/README.md), [archived UI index](old_versions/README.md) |
| `agent_plans/`, `docs/` | Current execution plan, technical contracts, evidence, guides, reports, and history | [plan index](agent_plans/README.md), [docs index](docs/README.md) |
| `codes/`, `external/`, `external_projects/` | Vendored/reference source snapshots, aliases, and pinned submodules; preserve upstream notices | [third-party inventory](codes/README.md), [external aliases](external/README.md) |

`new ui/`, `webui/`, `website/`, and the other standalone front ends are distinct code surfaces. The repository has multiple shell/service entry points; do not assume they share one runtime, project authority, or release contract without checking the exact code path and tests. See the [system overview](docs/architecture/SYSTEM_OVERVIEW.md).

## Governance and engineering principles

Use the maintainer-approved exact base SHA in an isolated task branch. Preserve dirty worktrees, source paths, test evidence, licenses, and provenance. Record assumptions and skipped validation. Keep unavailable solvers visibly unavailable; do not fabricate results or silently substitute estimates for analysis. No merge, release, branch deletion, history rewrite, or administrative permission change is authorized by a green check or this README.

- [Contributing](CONTRIBUTING.md)
- [Agent working agreement](AGENTS.md)
- [Security reporting](SECURITY.md)
- [Release and rollback](docs/development/RELEASE_AND_ROLLBACK.md)
- [Repository hygiene and path classification](docs/development/REPOSITORY_HYGIENE.md)
