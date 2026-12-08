# Plan 02 — Professional CAD and Parametric Geometry

**Priority and agent:** P1 | Arena CAD specialist

**Status at 2026-12-07:** Native import, generated-definition persistence and cache integrated; editable exact B-Rep incomplete.

**Dependencies:** 02A now; 02B/C G1; 02D feature graph.

## Evidence and retained work
CAD reports 47dd0046e and 4fd5f86ee. Exact OCP document tests blocked by libGL; fallback tested.

Retain full product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_02_CAD_and_Parametric_Geometry.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **02A:** Run pinned CadQuery/OCP/OCCT on supported Linux with real GL dependencies. Compare native/WASM/manifold paths; one editable B-Rep authority pending ADR, not another store. Test exact properties, STEP/IGES roundtrip, invalid geometry and dependency/license notices.
- **02B:** Persist feature graph, topology refs, datums, constraints, recompute, suppress/reorder/error recovery. Sketch line/arc/circle/rectangle/polygon, exact dimensions, snaps, coincidence/parallel/perpendicular/tangent/equal/symmetry; under/overconstraint. Reuse extrusion/revolve/Boolean; holes, fillet, chamfer, shell, sweep/loft as tested increments.
- **02C:** Actual UI feature editing, reusable Boolean operands, face/edge/vertex selection, precise measurements, STEP hierarchy/transform/material/loss reports; persist raw imported geometry or refs. Bounded tessellation cache/LOD, expose volume meshing handoff; never treat render mesh as FEA volume mesh or editable B-Rep.
- **02D:** Drawings/projection/dimension/GD&T, surfaces/freeform and sheet-metal flat patterns separately gated. Editable bracket and gearbox parts via same operations.

## Acceptance gates
Exact kernel tests not fallback-only. Actual user creates dimensioned solid, edits and recomputes topology, saves/reopens and exports with known losses. Analytical volume/area/COM/inertia, invalid/stale cases; real UI and resource evidence.

## Write ownership
CAD service/domain and dedicated CAD UI; project refs with 01, mesh with 04.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and the linked prior contracts. Claim only the assigned batch; use the approved code SHA in an isolated branch/worktree, never old main or this docs-only branch. Inspect real source/tests, reuse licensed pinned components and existing verified code; do not duplicate authority. Use code-review-graph, szm-feature-reconstruction and specialist skills when available; report exact failure and fall back to scoped inspection. Respect write ownership; submit scoped integration patches. Implement working increments, test actual app where possible, commit and push safe work. Report exact base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, UI evidence, resource costs, limitations and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_02_<batch>.md; no fabricated success, hidden failures, direct main merge or unapproved destructive action.
