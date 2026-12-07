# Plan 07 — Manufacturing and Optimization

**Priority and agent:** P2 | Arena manufacturing specialist

**Status at 2026-12-07:** Early DFM/rectangular G-code path; slicer unavailable; no production qualification.

**Dependencies:** 07A now; 07B G1–G3; 07C G4.

## Evidence and retained work
Integrated dashboard and earlier DFM/CAM code present; slicer service unavailable. File generation is not manufacturing validation.

Retain the product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_07_Manufacturing_and_Optimization.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **07A:** Audit existing DFM/CAM. Versioned machine/tool/stock/workholding/controller limits, coordinate frames, process selection, tolerance fits/stack-up and cost assumptions; CNC/additive/forming/standard-part profiles. Unknown supplier prices remain unknown.
- **07B:** Revision-linked drawings/BOM/stock, setup sheets, process and assembly plans. Bounded drilling/2D profiles then 2.5D milling; stock/fixture collision simulation and golden postprocessor before export. Additive orientation/support/build volume and optional slicer; sheet metal via 02. Supplier date/region/source/license.
- **07C:** Multi-objective constrained optimization using real verified solver evaluations, explicit infeasibility, baseline comparison. AI optional. No automatic hardware dispatch.

## Acceptance gates
Profiles reject unsupported tools/travel/stock/units. Real revision-linked DFM; independent G-code parser/simulator catches collision. Gearbox process preview from actual CAD/BOM. Separate slicer and optimization maturity; operator review required.

## Write ownership
Manufacturing modules/profiles/postprocessor tests; consume CAD/solver contracts.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and prior supporting contracts. Claim assigned batch only, verify approved code SHA and isolate branch/worktree. Inspect existing implementation and tests, reuse pinned license-reviewed components, avoid duplicate authority; coordinate shared files. Use code-review-graph, szm-feature-reconstruction and specialists if available; report failure and fall back to source/test inspection. Implement actual functionality or independently runnable tests; launch app where supported. Push safe tested increments. Report base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, observed UI, resource usage and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_07_<batch>.md. No fabricated success, hidden failures, direct main merge or destructive changes.
