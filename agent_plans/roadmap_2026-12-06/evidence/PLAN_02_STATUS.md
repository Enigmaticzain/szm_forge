# Plan 02 — CAD and Parametric Geometry: work-package status

Plan: [`../files/Plan_02_CAD_and_Parametric_Geometry.md`](../files/Plan_02_CAD_and_Parametric_Geometry.md)
Kernel decision record: [`cad_kernel_spike.json`](cad_kernel_spike.json)
Verification record: [`CAD_VERIFICATION_2026-12-07.md`](CAD_VERIFICATION_2026-12-07.md)
Completion report: [`PLAN_02_COMPLETION_REPORT.md`](PLAN_02_COMPLETION_REPORT.md)

Legend: **Done** = implemented and covered by reproducible tests/benchmarks;
**Partial** = part of the work package is done, the rest is named explicitly;
**Open** = not started.

| WP | Scope | Status | Where | Missing |
|---|---|---|---|---|
| 1 | Audit B-Rep/procedural/imported/mesh/display geometry and active adapters | **Done** | audit recorded in the verification record (“What was false before”; old stubs, mock bodies, mesh fallback) | — |
| 2 | Choose one authoritative kernel after a spike (deployment, API, performance, formats, license) | **Done** | `cad_kernel/`, `scripts/cad/kernel_spike.py`, `cad_kernel_spike.json` | licence review of the pinned OCCT release before binary distribution |
| 3 | CAD feature graph (dependencies, recompute order, suppression, errors, stable naming) | **Done** | `cad_kernel/document.py` | cross-document/assembly-level graph (Plan 03) |
| 4 | Sketch tools (line/arc/circle/rectangle/polygon, construction, dimensions, undo/redo, solver status) | **Partial** | `cad_kernel/sketch.py`, `constraints.py`; UI shows live solver status for the driven rectangle (`CadWorkbench`) | snapping, undo/redo stack, interactive sketch drawing; construction geometry exists in the model but has no UI |
| 5 | Constraints incrementally + under/over-constrained diagnosis | **Partial** | `constraints.py` (`SUPPORTED_CONSTRAINTS`, DOF, conflict diagnosis); DOF/residual shown in the UI panel | UI constraint palette; equal/symmetric/tangent only verified numerically, not interactively |
| 6 | Direct feature editing (dimension change, reorder/suppress, dependency inspection, failure recovery, imported-model limits) | **Partial** | `KernelDocument.edit_parameter/set_suppressed/reorder/downstream`, `/cad/kernel/*`; UI panel does dimension edit, rebuild, STEP export and error recovery with per-feature diagnostics | reorder/suppress controls and dependency graph view in the UI; imported (history-less) models are read-only by design but there is no UI affordance saying so |
| 7 | Primitives, extrude, revolve, hole, boolean, fillet, chamfer, shell, sweep, loft with topology validation and kernel errors | **Done** (kernel + API) | `cad_kernel/operations.py`, `test_cad_kernel_features.py` | variable-radius fillet, setback, guided loft |
| 8 | Surface/freeform modelling and sheet metal as separate capabilities | **Open** | — | everything; must be registered separately, not folded into “CAD” |
| 9 | Tessellation/selection, measurements, mass properties, STEP/DXF/STL exchange, report lost history | **Partial** | `tessellate.py`, `properties.py`, `exchange.py`, `/cad/kernel/.../mesh|properties|topology` | DXF export exists for sketches only and is not covered by a fixture; UI measurement/selection tools |
| 10 | Drawings (views, dimensions, tolerances/GD&T, title blocks, scales) | **Open** | — | everything; standards claims require fixtures first |

## Acceptance criteria from the plan

| Criterion | State |
|---|---|
| Dimensioned bracket/gearbox housing from scratch in the app | **Partially met** — the workbench panel builds a dimensioned plate-with-hole from parameters, edits driving dimensions, shows per-feature errors and exports STEP; a full bracket/gearbox (multiple sketch-driven features, fillets) is not yet assembled in the UI, and no browser click-through has been run |
| Editing a driving parameter recomputes and preserves valid topology | **Met at kernel/API level** — `CAD-01.feature_edit`, `test_topology_names_survive_dimension_edits` |
| Unit/frame consistency | **Met for the kernel** — millimetres/degrees declared in `occt.kernel_capability_report()` and every payload |
| STEP fixtures round-trip with geometry checks | **Met** — `CAD-01.step_fixture`, `CAD-01.step_round_trip`, multi-product names preserved |
| Invalid/open profiles fail with actionable diagnostics | **Met** — `InvalidProfile` diagnostics list endpoints/self-intersections |
| Volume/area/CoM/inertia within documented tolerances | **Met** — analytic fixtures, tolerance rationale in `expected_properties.json` and the verification record |
| Each export declares history retained vs flattened | **Met** — `exchange.assembly_export_declaration`, document export adds the feature-graph note |
| UI scenarios for sketch/snap/constraint/feature edit/selection/error recovery | **Partially met** — constraint status, dimension edit, topology-name stability and error recovery are wired and HTTP-verified (`cad_http_flow.json`); snapping and interactive selection are not implemented, and level-6 interaction testing is pending |
| Surface/sheet metal/drawings registered separately | **Met in the registry** (Open rows), no broad “CAD complete” label |

## Next increments (suggested order)

1. UI: interactive sketch plane + constrained rectangle/circle, extrude,
   picking/selection highlight using `face_groups`, then a browser-level
   acceptance run of the existing panel (`scripts/cad/smoke_http_flow.py` covers
   the HTTP half already).
2. C++ desktop wiring onto `/cad/kernel/*` (document open/save, selection ids).
3. DXF fixture + drawing skeleton (views/title block) as its own registered capability.
4. Surface/sheet-metal spikes before promising either.
