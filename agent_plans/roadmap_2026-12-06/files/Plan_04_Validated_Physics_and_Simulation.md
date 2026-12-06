# Plan 04 — Validated Physics and Simulation

**Priority:** P1 · **Status:** Proposed · **Depends on:** project units, input/result and provenance contracts; independent benchmark/solver tracks need not wait for all CAD or assembly features.

## Outcome

Simulation is an explicit, reproducible engineering operation over the user's actual project, with declared assumptions, limits, solver provenance and independently checked results.

## Work packages

1. Inventory all current solver implementations and map equations, supported domains, units, validation tests and UI call paths. Mark analytical/demo approximations honestly.
2. Define a solver registry/contract: domain, input schema, SI units, boundary conditions, material fields, mesh/time controls, outputs, assumptions, solver version, quality metrics, cancellation and failure codes.
3. Keep the application responsive: dispatch expensive jobs asynchronously, persist job inputs, show progress/cancel, reject stale results after source geometry changes, and never freeze the main simulation/UI tick.
4. Set validation tiers: formula/unit test, analytical benchmark, convergence study, published/reference case, integration test and UI acceptance. Every model declares its tier and limits; no tier implies certification.
5. Establish fixtures before external adapters: free fall, pendulum, gear ratio, cantilever, spring, Kirchhoff circuit, steady 1D conduction and pressure loss. Add mesh/time-step refinement and conservation checks where applicable.
6. Add solver capabilities separately: rigid-body/kinematics; linear statics; modal/vibration; fatigue; nonlinear material/contact; thermal; fluids/CFD; then coupled models. Each gets an explicit range, failure semantics and fixture.
7. Add structural analysis only after mesh/BC/material mapping is verified. Evaluate Gmsh for meshing and CalculiX/other candidates as separate components; mesher output is not solver output.
8. Add thermal/fluid/electrical adapters only with explicit mappings, conservation and convergence checks.
9. Visualize result fields with units, extrema, scale, undeformed/deformed comparison and mesh/solver warnings. Do not imply safety certification.
10. Provide repeatable saved cases and compare solver versions with justified tolerances and regression fixtures.

## Acceptance criteria

- Every displayed result links to project revision, input parameters, solver/build version, units, assumptions, and convergence status.
- Analytical benchmarks meet declared tolerances and fail visibly outside them.
- Mesh refinement/time-step studies demonstrate convergence for selected supported examples.
- Stale, malformed or unsupported jobs return explicit errors; cancellation and restart do not corrupt project state.
- No engine returns fabricated data or a success-shaped placeholder.
- Every benchmark stores exact input, analytical/reference solution, units, error metric, solver version, applicability and justified tolerance. Do not copy one tolerance across unrelated methods.
- Contact, friction, vibration, fatigue, nonlinear behavior and coupled physics remain separate registry entries until their individual fixtures pass.

## Candidate boundaries

- Gmsh is a geometry/meshing/post-processing tool, not a general FEA solver.
- CalculiX is a possible external structural solver; exact supported physics, input mapping, build package and license must be audited for the selected release.
- OpenFOAM, Code_Aster, MuJoCo and others are evaluation candidates only; choose based on actual target cases and integration/maintenance cost.

## References / evidence

- Local: `src/FEA/`, `src/Simulation/`, `src/Physics/`, `src/Thermal/`, `src/Fluids/`; `config/szm_forge.json` marks module states but does not establish accuracy.
- Gmsh docs and copying-conditions section: https://gmsh.info/doc/texinfo/gmsh.html
- CalculiX official site: https://www.calculix.de/
- CoolProp docs: https://coolprop.org/
- Candidate license evidence and unresolved license checks: master [reference table](../plan.md#open-source-reference-and-license-notes).
- Fixture and tolerance policy: [VALIDATION_FRAMEWORK.md](../VALIDATION_FRAMEWORK.md).
