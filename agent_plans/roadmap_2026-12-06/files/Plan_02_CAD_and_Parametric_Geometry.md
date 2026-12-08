# Plan 02 — CAD and Parametric Geometry

**Priority:** P1 · **Status:** Proposed · **Depends on:** protected baseline and minimal project identity/unit contract; continue incrementally with Plan 10.

## Outcome

An editable, unit-safe CAD workflow in which canonical geometry and parameter/history data remain linked through recompute, assembly, analysis and exchange.

## Work packages

1. Audit actual geometry types and code paths: distinguish B-rep solids, procedural parameters, imported CAD, triangulated meshes, and display-only geometry. Identify active adapters and actual STEP/DXF import/export tests.
2. Choose a single authoritative solid kernel integration path after a small compatibility spike. Compare existing OCCT/CadQuery/build123d/FreeCAD routes for deployment, API stability, performance, formats and license obligations. Keep mesh editing separate from B-rep editing.
3. Define a CAD feature graph with sketch profiles, construction geometry, constraints, datum references, feature inputs/outputs, recompute order, suppression, errors and stable naming strategy.
4. Specify sketch interaction tools: line/arc/circle/rectangle/polygon, construction geometry, exact dimensions, snapping/grid, selection/edit/delete, coordinate entry, undo/redo and solver status.
5. Implement geometric constraints incrementally: coincidence, horizontal/vertical, parallel/perpendicular, tangent, equal, symmetry and dimensions, with under/fully constrained feedback and overconstraint diagnosis.
6. Add direct feature editing: dimension changes, reorder/suppress, dependency inspection, downstream failure recovery and explicit imported-model limitations.
7. Implement/verify primitive, extrusion, revolve, hole, boolean, fillet/chamfer, shell, sweep/loft; validate topology and report kernel errors.
8. Evaluate surface/freeform and sheet-metal as separate capabilities with explicit operations, bend/radius/thickness assumptions, flat-pattern tests and exchange boundaries.
9. Connect tessellation and selection to canonical solids; add precise measurements, mass properties, materials and STEP/DXF/STL exchange. Report any lost parameter/history data.
10. Add drawings: projected views, dimensions, tolerances/GD&T symbols, title blocks and scales; claim standards compliance only after fixture verification.

## Acceptance criteria

- Create a dimensioned bracket/gearbox housing from scratch, edit a driving parameter, recompute dependent features and preserve valid solid topology.
- Unit conversion and coordinate-frame tests are dimensionally consistent.
- Known STEP fixtures round-trip with geometry checks; invalid/open profiles fail with an actionable diagnostic.
- Volume, area, center of mass and inertia agree with analytic reference shapes within documented tolerances.
- Each supported export declares whether parameters/history are retained or flattened.
- UI scenarios test sketch-tool operation, snap/constraint editing, coordinate entry, feature edit/recompute, selection and error recovery in the launched application.
- Surface modeling, sheet metal, drawings and GD&T each have separate registry entries and acceptance fixtures; none is hidden under a broad “CAD complete” label.

## Risks and controls

Kernel replacement is high risk; do not replace a working path without comparative tests. Face/edge IDs can change during recompute; avoid promising persistent topology names without a strategy. License terms vary by kernel release and bindings; complete a pinned-version legal/provenance review before distribution.

## References / evidence

- Local: `desktop-ui/package.json` includes `occt-import-js`, `three-bvh-csg`, Three.js; root CMake has geometry integration options. Presence is not proof of an editable native B-rep pipeline.
- OCCT overview: https://dev.opencascade.org/doc/overview/html/
- FreeCAD Sketcher workflow reference: https://wiki.freecad.org/Sketcher_Workbench
- CadQuery docs: https://cadquery.readthedocs.io/
- build123d docs: https://build123d.readthedocs.io/
- License sources/status: master [reference table](../plan.md#open-source-reference-and-license-notes).
- Workflow and numerical acceptance evidence: [VALIDATION_FRAMEWORK.md](../VALIDATION_FRAMEWORK.md).
