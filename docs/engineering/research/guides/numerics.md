# Numerical references and solver comparison

Start with [the ten source records](../registry/numerics.json). Each entry pairs an implementation symbol with a pinned test or worked example, source and license Git blobs, the target Forge files, compatibility issues and the smallest proposed comparison. The source reviews are R2. The executable checks below exercise Forge and local research dependencies. They do not establish that all ten upstream revisions ran here.

## Choose an independent check

| Source | Engineering use | What to preserve or challenge |
| --- | --- | --- |
| SRC-0201 · scikit-fem | Compare a vector elasticity discretization with [the beam control](../skills/beam-verification/SKILL.md). | Condense displacement conditions only after retaining the force balance. Resolve the load over a face before comparing section quantities. A single point can introduce a local singularity. |
| SRC-0202 · SciPy | Compare fixed-step dynamics with adaptive integration and the closed form. | Log method, state tolerances, final time and event direction. A successful terminal event may end the trajectory early. |
| SRC-0203 · Pint | Challenge scale and offset conversions using [the units workflow](../skills/solver-units/SKILL.md). | Use Python 3.13+ for this pin in an isolated environment. Preserve explicit quantity kinds and clock conventions. |
| SRC-0204 · fluids | Cross-check [pipe loss](../skills/flow-regime/SKILL.md) against the pinned friction values. | Compare like regimes. The upstream switch at Re = 2040 differs from Forge at 2300. Fanning is one quarter of Darcy. |
| SRC-0205 · python-control | Replay a small, known state-space model against independent step data. | Keep contiguous segments separate. Preserve the input hold model, channel orientation and sampling interval. |
| SRC-0206 · Project Chrono | Check shaft inertia and signed speed transmission. | For a 20-to-60 external pair set Chrono r = ω₂/ω₁ = −1/3. Restore phase reference and support conventions. |
| SRC-0207 · CoolProp | Challenge water properties in [the existing thermal service](../../../../ai_service/thermal_engine.py). | Supply phase information at saturation. Reject invalid numbers and binding exceptions. The zero uncertainty fields in the CoolProp path require separate evidence. |
| SRC-0208 · OpenMDAO | Test an implicit pressure or torque balance with feedback. | Verify dimensional residuals and the chosen root. The pinned networkx ≥3.3 requirement conflicts with Forge base 3.2. Use a separate environment. |
| SRC-0209 · Modelica Standard Library | Check power and rotation using the support-relative IdealGear equations. | The same pair has q = φ₁/φ₂ = −3 for fixed support and compatible zero angles. Convert an incoming connector torque to a delivered torque before comparing signs. |
| SRC-0210 · Optuna | Compare a constrained multi-objective search with a small exact grid. | The existing [optimization engine](../../../../ai_service/engines/optimization_engine.py) uses a single-objective study and reports the last history record. Store actual feasible trials and distinguish them from the selected optimum. |

Keep the primary engineering state with its current owner. Freeze source revision, geometry, frame, units, load case and material evidence before evaluating a candidate. Run the reference on a detached copy and keep its result, errors and dependencies separate. A changed dependent input requires a new comparison. A failed or unavailable optional evaluator should leave the last valid project unchanged.

## A gearbox contradiction worth reproducing

At `b93c350df40bde2803f5f56134a2e27d6d59bd19`, [the gear solver](../../../../ai_service/solvers/mechanics.py) computes sign from the stage list. Its check for a supplied `external_meshes` compares the stage-derived count with the stage-derived sign. Both quantities come from the same source. The check misses a contradictory caller value.

Run from the repository root in the [research environment](../README.md). The following read-only probe also checks the rough-pipe factor and shows the limit of dimensional conversion.

```sh
python -B - <<'PY'
from ai_service.solvers import create_default_registry, convert_value
from ai_service.solvers.fluids import colebrook_x

registry = create_default_registry()
for count in (0, 1, 2):
    result = registry.solve_sync("mechanism.gear_train.analytic", {
        "input_speed": 30.0, "input_torque": 10.0, "external_meshes": count,
        "stages": [{"driver_teeth": 20, "driven_teeth": 60, "mesh_type": "external"}]
    })
    print(count, result.outputs["output_speed"], result.outputs["direction_reversed"])
x, iterations, residual = colebrook_x(1e5, 1e-4)
print(1/x**2, iterations, residual)
print(convert_value(1, "J", "N*m"))
PY
```

- **Observed gear result.** Counts 0, 1 and 2 all returned −10 rad/s with reversed direction. With one external mesh, 1 is consistent. The other counts should trigger a contradiction if supplied as declarations. The solver owner should clarify the field and add explicit conflicting-count tests. This evidence concerns input validation. The sign for the specified pair is correct.
- **Observed flow result.** The local Newton iteration returned Darcy factor 0.018513866077471648 in four iterations with residual 8.882 × 10⁻¹⁶. This matches the [pinned upstream expectation](https://github.com/CalebBell/fluids/blob/7737f7051109d4de62cfccfc38af37a9214c3103/tests/test_friction.py#L174) within 10⁻¹². No physical pressure measurement was made.
- **Observed unit result.** One joule converted numerically to 1.0 N·m. The helper checks dimensions. A caller checking semantic kind must distinguish energy and torque before this conversion.

## Replay and acquisition

```sh
PYTHONPATH=ai_service python -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_solvers.py
```

The 12 tests passed on Linux with Python 3.12.14 and SciPy 1.17.0 on 2026-12-23. The three linked workflows give the experimental IDs, exact expectations, deliberately invalid inputs and narrower test selections. Archive the input and software revisions with any new comparison. Changes to accepted tolerances require an engineering rationale.

For each proposed reuse, fetch only the reviewed source file, test or example, and terms at the recorded commit. Compare `git hash-object FILE` with the corresponding `blob`, `test_blob` and `terms_blob` before trusting local copies. Review the exact wheel or native build separately. The SciPy development pin includes third-party license terms beyond the core file. Chrono's license at this pin contains a truncated third clause. Hold distribution review for these cases. Do not import external projects or modify shared dependency files to run an exploratory comparison.
