# Plan 10 — Functional Gearbox Engineering Demonstrator

**Priority:** Continuous P0–P1 integration track · **Status:** Proposed · **Starts with:** protected Plan 00 baseline and a small versioned project fixture. Do not wait for Plans 00–04 to finish.

## Outcome

Continuously prove that SZM Forge is an engineering environment rather than a static gearbox visualization. Start with the numerical fixture and a real project UI loop, then unlock CAD, assembly and analysis steps as their contracts become ready. This is the shared integration/user-experience proving ground, not a gearbox-only app or a gate blocking other foundations.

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

### Batch A — Start immediately: truth and numerical fixture
Create a versioned project fixture and analytic test before CAD completion. Inputs: 1440 RPM, 10 Nm, ratio 6:1, assumed efficiency 0.95. Expected speed: 240 RPM; output torque under that assumption: 57 Nm; output power: approximately 1432.57 W. Mark efficiency as assumed, not measured/simulated. Use relative tolerance `1e-9` for this deterministic formula-only test; derive solver tolerances separately under `VALIDATION_FRAMEWORK.md`.

### Batch B — Project UI slice
Create/open/save the fixture through the actual supported application, edit inputs, recompute and verify persistence while CAD decisions proceed.

### Batch C — Parametric parts and assembly
Create shafts/gears/housing through the active CAD path, preserve driving parameters, assemble using joints and detect deliberate interference.

### Batch D — Motion and calculations
Connect input rotation to kinematic output. Test direction, ratio, speed and ideal power balance. If efficiency is entered, label it as an assumption and calculate the resulting power/torque consistently.

### Batch E — Validated analysis
Add a benchmarked structural case, only for boundary conditions and materials actually supported. Display model/mesh/solver provenance, units, convergence and limitations. Thermal losses remain out-of-scope until their model is independently validated.

### Batch F — BOM, persistence and export
Derive BOM/mass from canonical entities, save/reopen, round-trip an export fixture, and show any flattened/lost history.

### Batch G — AI and polish
Add read-only explanation first, then previewed edits. Verify keyboard/mouse workflow, invalid inputs, error messages, low-resource performance and full regression.

## Acceptance criteria

- A user completes the workflow through the actual supported UI; no pre-scripted animation or canned result stands in for project computation.
- Changing tooth counts changes the computed ratio/motion; changing shaft dimensions changes measured mass/inertia and the relevant validated structural result.
- Values include units, assumptions, solver versions and quality status. Missing data never becomes fabricated success.
- Save/reopen preserves parameters, connections, materials, simulation case and result provenance.
- BOM and exported geometry are derived from the same authoritative project revision.
- Benchmark fixtures compare to analytical/reference values with declared tolerances.
- The numerical fixture runs in CI from Batch A; later capabilities add tests without weakening it.
- UI tests cover assumptions, invalid input, save/reopen and relevant geometry/assembly changes in the real application.
- Tooth-count changes update ratio/motion; shaft changes invalidate and recompute relevant mass/inertia/structural results.

## Out of scope for first demonstrator

Production gearbox certification, arbitrary machine synthesis, full nonlinear contact/tooth fatigue, thermal safety, CNC-ready toolpaths, live hardware control and unsupported multibody/FEA claims. Each can be added later with its own validation plan.

## Risks and controls

Visual correctness may hide incorrect engineering. Test data and UI must expose assumptions and solver status. Imported standard parts need provenance. A successful CAD export is not proof of parametric-history preservation. Keep all components small enough for target hardware and report slow operations.

## References / evidence

- Scope originates from the user's supplied assessment; the 15-step demonstration and sample calculator are proposed acceptance goals, not verified current behavior.
- Candidate engineering components: OCCT overview https://dev.opencascade.org/doc/overview/html/ ; Gmsh https://gmsh.info/doc/texinfo/gmsh.html ; CalculiX https://www.calculix.de/ ; Rapier https://rapier.rs/docs/
- Candidate features/licenses and exact-version review requirements: master [reference table](../plan.md#open-source-reference-and-license-notes).
- Dependency graph: master [plan.md](../plan.md#dependency-model-parallel-tracks-gated-increments); test/tolerance contract: [VALIDATION_FRAMEWORK.md](../VALIDATION_FRAMEWORK.md).
