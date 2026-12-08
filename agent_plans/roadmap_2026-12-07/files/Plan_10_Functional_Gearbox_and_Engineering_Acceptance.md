# Plan 10 — Functional Gearbox and Engineering Acceptance

**Priority and agent:** Continuous P1 | Arena acceptance/UX; Codex milestone review

**Status at 2026-12-07:** Analytical operating study integrated; complete physical machine remains incomplete.

**Dependencies:** 10A now; 10B G1–G3; 10C G4; 10D 07/06 and optional 08/09.

## Evidence and retained work
Recovery 2594e3483: stable UUID/revision, save/reopen, G4 tooth edit, SVG schematic. MEC-01: 1440 RPM, 10 Nm, 6:1, assumed 95% efficiency, 240 RPM, 57 Nm, 1432.566 W. No physical CAD/FEA yet.

Retain product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_10_Functional_Gearbox_Demonstrator.md); this supersedes execution ordering/status, not history.

## Remaining execution batches

- **10A:** Preserve MEC-01 formula tolerance 1e-9 (not solver tolerance), real UI persistence/invalid draft. Add acceptance matrix and second-machine fixture.
- **10B:** Actual editable gear/shaft/bearing/housing via 02/03, constrained ports and motion. G4 teeth 48→32 changes 6:1→4:1; verify direction, dimensions, interference, material, mass/inertia/BOM and stable IDs. Shaft edits invalidate dependent data.
- **10C:** Geometry-derived volume mesh, BC/load/material solve, independent refinement and field visualization. Thermal/motor coupling only with validated models. Reject stale output after edits.
- **10D:** CAD export with loss, drawings/BOM/DFM preview, save/reopen revision consistency, optional grounded AI explanation/preview and workshop commissioning. Second machine proves general tools rather than hardcoded gearbox app.

## Acceptance gates
Real launched app create→edit→assemble→solve→inspect→save→reopen→export; independent checks, invalid/stale and resource tests. Distinguish formula, schematic, physical and manufacturing acceptance.

## Write ownership
Acceptance fixtures and test orchestration; domain owners implement engines.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and prior supporting contracts. Claim assigned batch only; verify approved code SHA and isolate branch/worktree. Inspect existing code/tests, reuse pinned license-reviewed components, avoid duplicate authority and coordinate shared files. Use code-review-graph, szm-feature-reconstruction and specialists if available; record failure and fall back to scoped source/test review. Implement actual working increments, launch app where supported and push safe tested work. Report base/head SHA, commands/exit codes, CI links, scope, tolerance, observed UI, resource usage and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_10_<batch>.md. No fabricated success, hidden failures, direct main merge or destructive changes.
