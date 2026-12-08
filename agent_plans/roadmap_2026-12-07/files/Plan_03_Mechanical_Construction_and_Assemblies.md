# Plan 03 — Mechanical Construction and Assemblies

**Priority and agent:** P1 | Arena mechanical specialist (separate from CAD)

**Status at 2026-12-07:** 37 calculators, 15 standard part types and attachment module integrated; general construction incomplete.

**Dependencies:** 03A now; 03B G1/G2; 03C/D verified graph.

## Evidence and retained work
Integrated report: 37 mechanical calculators, 15 standard parts, 88 materials, attachment module compiled. No dedicated roadmap03 report located.

Retain full product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_03_Mechanical_Construction.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **03A:** Audit existing catalogue, fastener/attachment/calculator modules; reuse traceable parametric gears, shafts, bearings, motors, springs, fasteners, pulleys, belts and chains. Include dimensions, materials, mass/inertia source, axes/bores/datums, limits and ports.
- **03B:** Real selection, compatible snap/alignment/preview/undo, fixed/revolute/prismatic/cylindrical/gear joints, overconstraint errors. Distinguish intended contact, clearance, static/dynamic interference. No visual placement claimed as solved.
- **03C:** Kinematics, direction, ratio and power transmission; explicit efficiency assumptions, validated belt/chain relations; link calculators to entities. Canonical BOM, quantity, mass/inertia/COM, exploded view and persistence.
- **03D:** Assemble real two-stage gearbox and second machine; verify incompatible fits and dimensional changes; optional assets through 08 provenance.

## Acceptance gates
Actual UI configures/attaches parts, rejects incompatibility, solves motion, recalculates BOM/mass/inertia, saves/reopens stable IDs. G4 48→32 teeth changes 6:1→4:1; direction verified. Calculator fixtures and sources.

## Write ownership
Assembly/attachment/mechanical component modules. Plan10 owns acceptance, not another engine.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and the linked prior contracts. Claim only the assigned batch; use the approved code SHA in an isolated branch/worktree, never old main or this docs-only branch. Inspect real source/tests, reuse licensed pinned components and existing verified code; do not duplicate authority. Use code-review-graph, szm-feature-reconstruction and specialist skills when available; report exact failure and fall back to scoped inspection. Respect write ownership; submit scoped integration patches. Implement working increments, test actual app where possible, commit and push safe work. Report exact base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, UI evidence, resource costs, limitations and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_03_<batch>.md; no fabricated success, hidden failures, direct main merge or unapproved destructive action.
