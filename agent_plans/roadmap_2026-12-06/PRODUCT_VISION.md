# SZM Forge Product Vision

**Status:** Planning baseline · **Audience:** product, engineering and implementation agents

## Product purpose

SZM Forge is an engineering creation environment for designing, assembling, analyzing, explaining and improving machines. It should make construction intuitive while keeping engineering inputs, equations, units, assumptions, provenance and validation inspectable.

The product's distinctive value is not owning a replacement for every CAD kernel, solver or AI model. It is connecting appropriate technologies through one coherent engineering project so a user's geometry, components, materials, loads, simulations, manufacturing decisions and evidence remain related.

## Product promise

For every capability that SZM Forge presents as available, a user can:

1. Reach it through the supported application.
2. Provide or inspect its real engineering inputs.
3. See which project entities and engines it uses.
4. Receive a result with units, assumptions, provenance, limitations and errors.
5. Save, reopen and reproduce the relevant project state.
6. Verify behavior through an accepted test or independently known case.

If a capability cannot meet this promise, it must be visibly experimental, educational, unavailable or unsupported—not represented as a validated engineering result.

## Target users and workflows

- **Inventor / maker:** turn a concept into editable geometry and a buildable mechanism.
- **Mechanical/electrical engineer:** create assemblies, connect power and motion, analyze constraints and compare design alternatives.
- **Student / educator:** inspect assumptions and equations, run bounded experiments and learn from predictable results.
- **Researcher / advanced user:** use documented adapters, solver settings, data provenance and export to external tools.
- **Operator / maintainer:** inspect a calibrated virtual machine and trace telemetry to a known asset and model.

Initial product work should prove one user workflow at a time; it must not claim all these user groups or safety-critical use are already supported.

## Signature experience

The signature experience is constructing a functioning engineering system from understandable components—not arranging disconnected 3D models. Parts have parameters, materials, units, datums, ports and operating limits. Connections have type and compatibility. Solver and AI outputs refer to the same project entities. A change propagates only through validated dependencies and clearly marks stale results.

The first representative integration proving ground is the functional gearbox plan. It is a shared project/UI/geometry/assembly/analysis fixture, not a separate product.

## Product principles

1. **Engineering truth over demo polish:** never fabricate values or hide failed convergence.
2. **Intuitive creation with inspectable precision:** snapping and visual interactions coexist with explicit dimensions, units and constraints.
3. **One authoritative project:** all workspaces display and edit the same saved engineering entities.
4. **Composable open technology:** reuse suitable libraries behind adapters; keep interfaces and project semantics owned by SZM.
5. **Evidence and provenance:** preserve source, license, model version, assumptions and validation state.
6. **Progressive capability:** lightweight local workflows remain usable; heavy solvers/assets/cloud/AI are optional and on demand.
7. **Safe autonomy:** AI can explain and propose; mutations require typed validation, review and permission.
8. **Honest scope:** distinguish implemented code, integrated workflow, verified behavior and qualified engineering applicability.

## Product boundaries and non-goals

- SZM Forge is not initially a replacement for every feature of SolidWorks, Fusion, Ansys, COMSOL, MATLAB/Simulink, KiCad or Omniverse.
- Imported mesh appearance is not editable B-rep; solver integration is not validation; AI text is not engineering proof.
- The product does not claim certification, machine safety, production-ready G-code, or real-time hardware control without separate evidence and review.
- AR/VR, marketplace, broad cloud compute and autonomous code generation must not take priority over a working local engineering workflow.

## Success measures

Measure feature completion by workflows that pass the acceptance registry: launch, construct/edit, calculate/simulate, explain, save/reopen, export and regress. Track user task completion, error recovery, result reproducibility, memory/startup performance, validation coverage and unsupported/unknown behavior. Avoid unsupported overall completion percentages.

## Relationship to plans

The master [plan.md](plan.md) and its phase plans provide execution sequencing. The [feature registry](FEATURE_REGISTRY.md) is the evidence-backed status source. The [architecture contract](ARCHITECTURE_CONTRACT.md), [validation framework](VALIDATION_FRAMEWORK.md), [agent protocol](AGENT_EXECUTION_PROTOCOL.md) and [resource budget](RESOURCE_BUDGET.md) constrain implementation.
