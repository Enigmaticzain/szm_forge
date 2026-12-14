# Architecture and engineering-reference index

Use the [system/source overview](SYSTEM_OVERVIEW.md) for the repository's current observable boundaries. It is a map of source and build configuration—not a claim that every UI, service, solver, or optional library forms one validated end-to-end system.

## Read by purpose

| Need | Reference |
|---|---|
| Locate active source boundaries and build surfaces | [System/source overview](SYSTEM_OVERVIEW.md), [developer repository map](../development/REPOSITORY_MAP.md) |
| Understand current product direction and gating | [Current roadmap](../../agent_plans/roadmap_2026-12-07/plan.md), [baseline and gates](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md) |
| Review the project-file slice and persistence assumptions | [Plan 01 project-file slice](plan-01-project-file-slice.md) |
| Review the gearbox demonstrator acceptance slice | [Plan 10 gearbox demonstrator](plan-10-gearbox-demonstrator.md) |
| Review parametric sketch requirements | [FreeCAD parametric-sketch specification](freecad-parametric-sketch-spec.md) |
| Review the existing ECS boundary | [ECS integration notes](../ECS_INTEGRATION.md) |
| Review CAD and geometry entry points | [CAD bridge](../CAD_BRIDGE.md), [geometry guide](../GEOMETRY.md) |
| Review what has validation evidence | [Plan 04 solver inventory](../validation/plan04/SOLVER_INVENTORY.md), [benchmark report](../validation/plan04/BENCHMARK_REPORT.md), [integrated baseline report](../reports/INTEGRATED_BASELINE_REPORT.md) |

## Confidence and status rules

- Directory names, source files, package manifests, build targets, and workflow definitions establish what is present/configured. They do not by themselves establish a usable product capability.
- Architecture plans and specifications may describe proposed behavior. Treat them as contracts or proposals unless current implementation and acceptance evidence are linked.
- Numerical claims require explicit units, assumptions, inputs, an independent reference, and test provenance. See [validation](../validation/) and the [current status report](../reports/CURRENT_STATUS.md).
- The repository currently has multiple application and service surfaces. Do not infer a single shared runtime, persistence authority, or deployment path from similar names; verify the call path for the feature being changed.

The top-level `src/` module names are listed in [SYSTEM_OVERVIEW.md](SYSTEM_OVERVIEW.md). Third-party boundaries and license-file locations are indexed separately in [`codes/README.md`](../../codes/README.md), [`external/README.md`](../../external/README.md), and [`external_projects/README.md`](../../external_projects/README.md).
