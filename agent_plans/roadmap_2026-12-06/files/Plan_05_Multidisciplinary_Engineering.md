# Plan 05 — Multidisciplinary Engineering

**Priority:** P2 · **Status:** Proposed · **Depends on:** Plans 00–04.

## Outcome

Engineering domains exchange typed, unit-aware physical quantities through the shared project and validated solver interfaces, instead of appearing as unrelated dashboards.

## Work packages

### A. Electrical and electronics
- Audit existing circuit canvas, netlist, calculators and any solver path. Specify terminals, wires, ground, component parameters, model provenance and electrical rules.
- Build schematic/netlist validation before solver integration; evaluate ngspice for DC/AC/transient circuit workloads.
- Add measurement instruments and controls only against solver state. PCB/firmware are later subprojects; KiCad format support does not imply KiCad source integration.
- Connect motor electrical load to a mechanical shaft only after power, torque, speed, losses and units have a validated coupling model.

### B. Thermal and fluids
- Begin with property models and conservation checks; identify material/fluid source, temperature/pressure range and interpolation limits.
- Add conduction, convection, radiation, pipes, pumps and heat-exchanger models in that order where supported.
- Keep CFD external and optional; define geometry, boundary-condition and mesh adapters separately from the solver.
- Couple motor/gearbox losses into thermal analysis only when loss models and boundary conditions are explicit.

### C. Materials and chemistry
- Consolidate material data with citation, units, temperature range, uncertainty, test standard and measured/predicted label.
- Add temperature dependence, anisotropy, composites and fatigue curves only with traceable sources and validated interpolation.
- For chemistry, evaluate RDKit for molecular representation/informatics; do not mistake it for reaction kinetics or molecular dynamics.
- Keep reaction balancing, thermodynamics, equilibrium and phase calculations as separately validated capabilities.

### D. Optics, robotics and controls
- Audit existing workspaces and solvers; define capability boundary before extending UI.
- Model optics in focused ray/lens systems with analytic fixtures.
- Specify robot joints, actuators, sensors, frames, collision and controller contracts; evaluate existing engines only for verified target workflows.
- Add block-diagram/control simulation and co-simulation after a stable solver interface exists.

### E. Cross-domain integration
- Define a typed port graph with units, direction, sample rate/time base and conversion/error rules.
- Add one validated coupling scenario at a time (e.g., motor → shaft → load → heat), with energy/power conservation checks.
- Provide clear “not coupled” states rather than implied physical links.

## Acceptance criteria

- Every domain reports supported ranges, assumptions, provenance and invalid-input behavior.
- A circuit benchmark satisfies Kirchhoff's laws; thermal/fluid examples satisfy conservation within declared tolerance.
- Cross-domain outputs change only through documented, tested coupling edges.
- No discipline returns fabricated values for missing data.

## References / evidence

- Local: `src/Electrical/`, `src/Fluids/`, `src/Thermal/`, `src/Chemistry/`, `src/Materials/`; both frontend package manifests indicate distinct workspaces but do not prove integrated physics.
- ngspice upstream: https://ngspice.sourceforge.io/ (netlist-based SPICE; license verification pending per pinned version).
- RDKit docs/license: https://www.rdkit.org/docs/ ; https://raw.githubusercontent.com/rdkit/rdkit/master/license.txt (BSD 3-Clause observed).
- CoolProp docs/license: https://coolprop.org/ ; https://raw.githubusercontent.com/CoolProp/CoolProp/master/LICENSE (MIT observed).
- MuJoCo docs/license: https://mujoco.org/ ; https://raw.githubusercontent.com/google-deepmind/mujoco/main/LICENSE (Apache 2.0 observed).
- Remaining candidates and license review gates: master [reference table](../plan.md#open-source-reference-and-license-notes).
