# Plan 03 — Mechanical Construction

**Priority:** P1 · **Status:** Proposed · **Depends on:** Plans 00–02.

## Outcome

Users can build mechanisms from engineering components with meaningful interfaces, constrained assemblies, motion transfer, inspectable interference and derived BOM/mass properties.

## Work packages

1. Audit the current assembly graph, kinematic solver, BOM, collision/interference code and candidate attachment branch. Compare source/tests and licenses; do not rebuild or merge based on reported counts.
2. Define a reusable part contract: parameters, geometry reference, material, mass/inertia provenance, datums, mounting faces, mechanical ports, electrical/fluid ports and supported operating limits.
3. Implement compatibility-aware attachment points and snapping with explicit tolerances and preview/undo.
4. Add assembly constraints/joints incrementally: fixed, revolute, prismatic, cylindrical and gear relation; include overconstraint diagnosis and solver status.
5. Implement kinematic solve and animation from assembly state, keeping motion independent of visual-only demos.
6. Add collision/interference checks with a clear distinction between static overlap, intended contact, clearance and dynamic collision.
7. Generate BOM and assembly properties from canonical parts and quantities; show source, unit and overrides.
8. Curate a small standards-based library (shafts, gears, bearings, fasteners, motors) with provenance and variant tests before expanding catalog scale.

## Acceptance criteria

- Assemble a two-stage gearbox from separate parameterized parts using datums/ports rather than hand-positioned meshes.
- Enforce gear ratio and joint constraints; input rotation yields the expected output direction/speed relationship.
- Deliberate incompatibility and interference are reported without crashing or silently snapping to invalid geometry.
- Mass, center of mass and BOM recalculate after changing material, dimensions or quantity.
- Save/reopen retains part identity, connection identity and assembly solution.

## Risks

Hard-coded demo motion can masquerade as solver results; label and replace it. Standard-part data may carry licensing or inaccurate dimensions; record source and units. Excessive constraint solving may exceed laptop resources; bound iterations and expose convergence failure.

## References / evidence

- Local: `src/Assembly/`, `src/Physics/`, `src/Materials/` exist; README describes assembly graph, BOM and kinematic solver modules. Verify actual active call paths and tests before integration.
- Rapier docs: https://rapier.rs/docs/ (already listed in `webui/package.json`; suitable to evaluate for real-time rigid-body simulation, not full CAD assembly constraints).
- OCCT modeling overview: https://dev.opencascade.org/doc/overview/html/
- Candidate license evidence: see master [license table](../plan.md#open-source-reference-and-license-notes).
