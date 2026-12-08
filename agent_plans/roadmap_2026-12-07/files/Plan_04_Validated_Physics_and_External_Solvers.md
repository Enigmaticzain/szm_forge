# Plan 04 — Validated Physics and External Solvers

**Priority and agent:** P1 | Arena numerical specialist; optional GitHub runner

**Status at 2026-12-07:** Core solver suite integrated; actual external solver executions and full UI result binding incomplete.

**Dependencies:** 04A now; 04B G1/G2; 04C after individual capability validation.

## Evidence and retained work
Physics report a13e79f04 and CI 47792379534: 21 benchmarks, 77 pytest, 118 C++ checks, 106 main checks, 2/2 mutants. Gmsh cantilever final deflection error 5.879%, stress 5.582% with GUI stubs. ccx/ngspice/OpenFOAM absent.

Retain the product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_04_Validated_Physics_and_Simulation.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **04A:** Reproduce real Gmsh on normal supported Linux with actual runtime libraries. Provision pinned ccx/ngspice in optional runner, execute real decks/netlists, parse real outputs and independently compare with analytic/reference cases. Bounded OpenFOAM case if feasible. Record solver versions, license, inputs, tolerances, RAM/time. No fake executable counted as validation.
- **04B:** Preserve SI registry, immutable jobs, progress/cancel/restart and stale guards. Connect geometry→volumetric mesh→BC/load/material→solver→revision-linked result field→save/reopen. Verify reaction equilibrium, mesh refinement, extrema, deformation scale, units/provenance. Distinguish internal Tet4, beam proxy and CalculiX; actual UI cantilever and shaft case.
- **04C:** Separate capability gates for modal/vibration, rigid-body, contact/friction, nonlinear, fatigue, thermal/fluid/electrical and coupling; validate ranges, conservation/refinement. Fix misleading safety labels. Preserve negative/mutation fixtures, coordinate flaky timing fix with 00.

## Acceptance gates
Existing verifier passes plus actual external cases or explicit blockers. Mesh mapping and real UI results verified; stale/error cases rejected. Numerical convergence/tolerance rationale; no blanket accuracy or certification.

## Write ownership
Numerical registry, FEA/Physics/Thermal and benchmark modules. 05 consumes adapters; shared routes via 00.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and prior supporting contracts. Claim assigned batch only, verify approved code SHA and isolate branch/worktree. Inspect existing implementation and tests, reuse pinned license-reviewed components, avoid duplicate authority; coordinate shared files. Use code-review-graph, szm-feature-reconstruction and specialists if available; report failure and fall back to source/test inspection. Implement actual functionality or independently runnable tests; launch app where supported. Push safe tested increments. Report base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, observed UI, resource usage and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_04_<batch>.md. No fabricated success, hidden failures, direct main merge or destructive changes.
