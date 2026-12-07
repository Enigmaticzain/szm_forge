# Plan 05 — Multidisciplinary Engineering

**Priority:** P2 · **Status:** Proposed · **Depends on:** shared project/port/unit contracts and only the relevant domain solver; discipline tracks are independent.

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

## Feature-level subplans

Track each workstream separately in `FEATURE_REGISTRY.md`, including a user-visible workflow, input/output contract, provenance/license review, benchmark fixture and release gate. Passing one discipline does not mark the entire suite complete.

### 05.1 Electrical networks and circuit simulation
- Implement placement, editable values/models, ground/reference, wire/net graph, connectivity feedback, netlist preview and electrical rule checks.
- Add DC operating point, then AC and transient analysis; connect virtual meters/oscilloscopes to solver output.
- Test resistor divider, RC transient and representative semiconductor cases against analytic/trusted references; report missing model libraries.

### 05.2 Electronics, PCB and embedded control
- Define schematic → netlist → board/firmware boundaries and verified import/export fixtures.
- Add PCB constraints only with traceable symbols, footprints and library versions. Hardware emulation is an optional adapter, not implied by schematic support.

### 05.3 Thermal engineering
- Model conduction, convection and radiation with temperature-dependent material data and explicit boundary conditions.
- Couple electrical/mechanical losses only through validated ports. Test steady/transient conduction, energy balance and convergence.

### 05.4 Fluid systems and CFD
- Add fluid properties, pipe networks, pumps/fans and pressure losses before 3D CFD.
- Record property ranges, Reynolds/regime assumptions, geometry and boundary conditions. CFD engines remain optional solver adapters.

### 05.5 Materials science and selection
- Maintain cited properties, units, test method, temperature range, uncertainty and measured/calculated/predicted label.
- Add material matching before generation/prediction; composites, anisotropy, fatigue and nonlinear behavior each require dedicated datasets and validation.

### 05.6 Chemistry and reaction engineering
- Separate molecular informatics from reaction balancing, thermodynamics, kinetics, equilibrium, phase behavior and molecular dynamics.
- Use RDKit only for verified cheminformatics; it is not a general chemistry or molecular-dynamics solver.
- Require vetted property sources, operating conditions, citations and benchmark cases.

### 05.7 Optics and photonics
- Define bounded ray-optics inputs/outputs for sources, surfaces, materials and detectors; validate reflection/refraction/lens fixtures analytically.
- Treat wave optics as a different solver scope.

### 05.8 Acoustics and vibration coupling
- Specify material, geometry, modal/fluid assumptions, damping and frequency range.
- Validate a bounded analytic cavity/beam case before coupling structural modes to acoustic fields.

### 05.9 Control systems and co-simulation
- Specify signal types/units, sample time, continuous/discrete semantics, integrator and cancellation.
- Start with transfer-function and PID fixtures; couple to physical ports only through explicit, validated interfaces.
- FMI/OpenModelica interoperability remains a pinned-version and license/compatibility investigation.

## Acceptance criteria

- Every domain reports supported ranges, assumptions, provenance and invalid-input behavior.
- A circuit benchmark satisfies Kirchhoff's laws; thermal/fluid examples satisfy conservation within declared tolerance.
- Cross-domain outputs change only through documented, tested coupling edges.
- No discipline returns fabricated values for missing data.
- Each subplan has its own feature-registry entry, user-visible workflow, schema, benchmark and known-limit statement.
- A test in one domain never implies validation in another; coupled tests verify power/energy conservation and sample timing.

## References / evidence

- Local: `src/Electrical/`, `src/Fluids/`, `src/Thermal/`, `src/Chemistry/`, `src/Materials/`; both frontend package manifests indicate distinct workspaces but do not prove integrated physics.
- ngspice upstream: https://ngspice.sourceforge.io/ (netlist-based SPICE; license verification pending per pinned version).
- RDKit docs/license: https://www.rdkit.org/docs/ ; https://raw.githubusercontent.com/rdkit/rdkit/master/license.txt (BSD 3-Clause observed).
- CoolProp docs/license: https://coolprop.org/ ; https://raw.githubusercontent.com/CoolProp/CoolProp/master/LICENSE (MIT observed).
- MuJoCo docs/license: https://mujoco.org/ ; https://raw.githubusercontent.com/google-deepmind/mujoco/main/LICENSE (Apache 2.0 observed).
- Remaining candidates and license review gates: master [reference table](../plan.md#open-source-reference-and-license-notes).
- Project-port contracts and capability evidence: [ARCHITECTURE_CONTRACT.md](../ARCHITECTURE_CONTRACT.md) and [FEATURE_REGISTRY.md](../FEATURE_REGISTRY.md).
