# Plan 10 — Functional Gearbox Engineering Demonstrator

**Priority:** Cross-phase product milestone · **Status:** Proposed · **Depends on:** Plans 00–04; AI/manufacturing are later optional extensions.

## Outcome

Deliver one complete, honest user workflow that proves SZM Forge is an engineering environment rather than a static gearbox visualization. Scope the first release to a clearly bounded two-stage gearbox example; this is a vertical slice, not a claim of general-purpose CAD/CAE parity.

## User workflow

1. Create a project and specify desired input speed/torque and target reduction.
2. Create/edit parameterized shafts, gears and a simple housing using the supported CAD workflow.
3. Select documented materials and reusable bearings/fasteners from a small provenance-tracked library.
4. Assemble parts using datums, joints and verified gear relations.
5. Set an input rotation and run a kinematic/motion scenario tied to the assembly.
6. Calculate output speed/torque and power under a clearly stated efficiency assumption; distinguish ideal kinematics from losses/strength.
7. Run supported shaft/housing structural checks with explicit loads, restraints, material data, mesh and convergence; unsupported stress/thermal analyses must be disabled or labeled.
8. Run interference/clearance checks and derive BOM, mass, center of mass and report.
9. Save, reopen, compare revision, and export supported CAD formats.
10. Optionally ask SZM AI to explain sourced results and propose a change; require preview and rerun validation.

## Incremental delivery batches

### Batch A — Reproducible sample
Create a versioned sample project/fixture with known geometry, inputs and expected ideal ratios. Add project save/reopen contract.

### Batch B — Parametric parts and assembly
Create shafts/gears/housing through the active CAD path, preserve driving parameters, assemble using joints and detect deliberate interference.

### Batch C — Motion and calculations
Connect input rotation to kinematic output. Test direction, ratio, speed and ideal power balance. If efficiency is entered, label it as an assumption and calculate the resulting power/torque consistently.

### Batch D — Validated analysis
Add a benchmarked structural case, only for boundary conditions and materials actually supported. Display model/mesh/solver provenance, units, convergence and limitations. Thermal losses remain out-of-scope until their model is independently validated.

### Batch E — BOM, persistence and export
Derive BOM/mass from canonical entities, save/reopen, round-trip an export fixture, and show any flattened/lost history.

### Batch F — AI and polish
Add read-only explanation first, then previewed edits. Verify keyboard/mouse workflow, invalid inputs, error messages, low-resource performance and full regression.

## Acceptance criteria

- A user completes the workflow through the actual supported UI; no pre-scripted animation or canned result stands in for project computation.
- Changing tooth counts changes the computed ratio/motion; changing shaft dimensions changes measured mass/inertia and the relevant validated structural result.
- Values include units, assumptions, solver versions and quality status. Missing data never becomes fabricated success.
- Save/reopen preserves parameters, connections, materials, simulation case and result provenance.
- BOM and exported geometry are derived from the same authoritative project revision.
- Benchmark fixtures compare to analytical/reference values with declared tolerances.

## Out of scope for first demonstrator

Production gearbox certification, arbitrary machine synthesis, full nonlinear contact/tooth fatigue, thermal safety, CNC-ready toolpaths, live hardware control and unsupported multibody/FEA claims. Each can be added later with its own validation plan.

## Risks and controls

Visual correctness may hide incorrect engineering. Test data and UI must expose assumptions and solver status. Imported standard parts need provenance. A successful CAD export is not proof of parametric-history preservation. Keep all components small enough for target hardware and report slow operations.

## References / evidence

- Scope originates from the user's supplied assessment; the 15-step demonstration and sample calculator are proposed acceptance goals, not verified current behavior.
- Candidate engineering components: OCCT overview https://dev.opencascade.org/doc/overview/html/ ; Gmsh https://gmsh.info/doc/texinfo/gmsh.html ; CalculiX https://www.calculix.de/ ; Rapier https://rapier.rs/docs/
- Candidate features/licenses and exact-version review requirements: master [reference table](../plan.md#open-source-reference-and-license-notes).
