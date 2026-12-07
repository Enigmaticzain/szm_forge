# Plan 03 — Mechanical Construction

**Priority:** P1 · **Status:** Proposed · **Depends on:** project identity, units, geometry and port contracts; components can proceed while advanced CAD continues.

## Outcome

Users can build mechanisms from engineering components with meaningful interfaces, constrained assemblies, motion transfer, inspectable interference and derived BOM/mass properties.

## Work packages

1. Audit the current assembly graph, kinematic solver, BOM, collision/interference code and candidate attachment branch. Compare source/tests and licenses; do not rebuild or merge based on reported counts.
2. Define a reusable part contract: parameters/configurations, geometry, material, mass/inertia provenance, datums, mounting faces, mechanical/electrical/fluid/signal ports and operating limits.
3. Implement compatibility-aware attachment points and snapping with explicit tolerances and preview/undo.
4. Add assembly constraints/joints incrementally: fixed, revolute, prismatic, cylindrical and gear relation; include overconstraint diagnosis and solver status.
5. Implement kinematic solve and animation from assembly state, keeping motion independent of visual-only demos.
6. Add power transmission: gears/trains, belts, pulleys, chains/sprockets and couplings with ratio/direction. Add efficiency/losses only when a validated data model exists.
7. Add separate, sourced engineering calculators for shafts, gears, bearings, springs, fasteners and belts/chains; show equations, units, assumptions and operating envelope.
8. Add collision/interference checks that distinguish static overlap, intended contact, clearance and dynamic collision.
9. Generate BOM, configured-part quantities, assembly/exploded views and mass properties from canonical entities with source, units, standard/vendor provenance and overrides.
10. Curate a small standards-based library (shafts, gears, bearings, springs, fasteners, motors, belts/chains) with traceability and dimensional regression fixtures.

## Acceptance criteria

- Assemble a two-stage gearbox from separate parameterized parts using datums/ports rather than hand-positioned meshes.
- Enforce gear ratio and joint constraints; input rotation yields the expected output direction/speed relationship.
- Deliberate incompatibility and interference are reported without crashing or silently snapping to invalid geometry.
- Mass, center of mass and BOM recalculate after changing material, dimensions or quantity.
- Save/reopen retains part identity, connection identity and assembly solution.
- A user can select/configure a reusable component, inspect its ports/limits, snap it into a compatible mount, and receive a useful error for incompatible geometry or port types.
- Gear/bearing/spring/shaft/belt-chain/fastener calculators and library records each have separate tests and source traceability.

## Risks

Hard-coded demo motion can masquerade as solver results; label and replace it. Standard-part data may carry licensing or inaccurate dimensions; record source and units. Excessive constraint solving may exceed laptop resources; bound iterations and expose convergence failure.

## References / evidence

- Local: `src/Assembly/`, `src/Physics/`, `src/Materials/` exist; README describes assembly graph, BOM and kinematic solver modules. Verify actual active call paths and tests before integration.
- Rapier docs: https://rapier.rs/docs/ (already listed in `webui/package.json`; suitable to evaluate for real-time rigid-body simulation, not full CAD assembly constraints).
- OCCT modeling overview: https://dev.opencascade.org/doc/overview/html/
- Candidate license evidence: see master [license table](../plan.md#open-source-reference-and-license-notes).
- Port and source-of-truth definitions: [ARCHITECTURE_CONTRACT.md](../ARCHITECTURE_CONTRACT.md).
