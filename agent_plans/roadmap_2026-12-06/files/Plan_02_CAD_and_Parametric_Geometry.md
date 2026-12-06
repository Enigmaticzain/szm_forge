# Plan 02 — CAD and Parametric Geometry

**Priority:** P1 · **Status:** Proposed · **Depends on:** Plans 00–01.

## Outcome

An editable, unit-safe CAD workflow in which canonical geometry and parameter/history data remain linked through recompute, assembly, analysis and exchange.

## Work packages

1. Audit actual geometry types and code paths: distinguish B-rep solids, procedural parameters, imported CAD, triangulated meshes, and display-only geometry. Identify active adapters and actual STEP/DXF import/export tests.
2. Choose a single authoritative solid kernel integration path after a small compatibility spike. Compare existing OCCT/CadQuery/build123d/FreeCAD routes for deployment, API stability, performance, formats and license obligations. Keep mesh editing separate from B-rep editing.
3. Define a CAD feature graph: sketch profiles, constraints, datum references, feature inputs/outputs, recompute order, suppression, errors and stable naming strategy.
4. Deliver sketches in increments: dimensional input, geometric constraints, solver status, under/fully constrained feedback, overconstraint diagnosis and deterministic recompute.
5. Implement/verify primitive, extrusion, revolve, hole, boolean, fillet/chamfer, shell, sweep/loft through kernel APIs; each operation validates topology and reports kernel errors explicitly.
6. Connect tessellation and selection to the canonical solid, preserving face/edge mapping where possible; invalidate derived meshes only when the source feature changes.
7. Add precise measurement, mass properties, material assignment, STEP/DXF/STL/USD exchange as appropriate; report lost parametric/history data on neutral-format import/export.
8. Add technical drawings and sheet-metal only after datum, projection, tolerance and flat-pattern semantics are specified.

## Acceptance criteria

- Create a dimensioned bracket/gearbox housing from scratch, edit a driving parameter, recompute dependent features and preserve valid solid topology.
- Unit conversion and coordinate-frame tests are dimensionally consistent.
- Known STEP fixtures round-trip with geometry checks; invalid/open profiles fail with an actionable diagnostic.
- Volume, area, center of mass and inertia agree with analytic reference shapes within documented tolerances.
- Each supported export declares whether parameters/history are retained or flattened.

## Risks and controls

Kernel replacement is high risk; do not replace a working path without comparative tests. Face/edge IDs can change during recompute; avoid promising persistent topology names without a strategy. License terms vary by kernel release and bindings; complete a pinned-version legal/provenance review before distribution.

## References / evidence

- Local: `new ui/package.json` includes `occt-import-js`, `three-bvh-csg`, Three.js; root CMake has geometry integration options. Presence is not proof of an editable native B-rep pipeline.
- OCCT overview: https://dev.opencascade.org/doc/overview/html/
- FreeCAD Sketcher workflow reference: https://wiki.freecad.org/Sketcher_Workbench
- CadQuery docs: https://cadquery.readthedocs.io/
- build123d docs: https://build123d.readthedocs.io/
- License sources/status: master [reference table](../plan.md#open-source-reference-and-license-notes).
