# SZM Forge Validation Framework

**Purpose:** establish reproducible evidence for software behavior and numerical engineering outputs. Passing a test does not certify a design or solver for regulated use.

## Validation levels

1. **Contract/unit:** schemas, units, transformations, bounds, deterministic formulas, error codes and serialization.
2. **Analytical benchmark:** compare against a closed-form result with known assumptions.
3. **Reference benchmark:** compare to a cited trusted example, published standard or independently verified solver, noting version and conditions.
4. **Convergence/robustness:** mesh/time-step/iteration refinement, conservation, conditioning and sensitivity to input uncertainty.
5. **Integration:** actual project → service/engine → result → persistence path.
6. **UI acceptance:** user performs the workflow in the actual supported app; verify affordances, values, units, errors and recovery.
7. **Operational profile:** supported host, resource usage, startup, cancellation, install and logs.

Each feature declares required levels. Do not label a feature `Verified` until all applicable levels pass. Label educational/experimental work explicitly.

## Benchmark record

Store for each fixture: stable ID, purpose/domain, exact inputs and units, geometry/material/data source, boundary/initial conditions, expected result and source, method/solver/version, measured quantity, error metric, tolerance and rationale, test command, output/evidence, known limits and review date.

Fixtures are version-controlled, deterministic and small enough for routine CI where possible. Large/heavy benchmarks can be scheduled, but must have an explicit blocking release gate and visible latest result.

## Tolerance policy

- Derive tolerance from numerical method, conditioning, discretization error, floating precision and intended scope; record the rationale.
- Use exact equality only for exact discrete/identifier results or deliberately exact rational arithmetic.
- For floating values, define absolute and relative tolerances and the unit/scale. Use `abs(actual - expected) <= max(abs_tol, rel_tol * abs(expected))`.
- A simple deterministic gearbox formula can use a tight arithmetic regression tolerance (proposed relative `1e-9`), but this does not establish physical gearbox accuracy.
- Solver tolerances require independent method/mesh/time convergence and reference comparison. Never reuse the arithmetic tolerance as a blanket FEA/CFD requirement.
- Report numerical error/uncertainty; do not round away material discrepancies in the UI.

## Initial cross-domain benchmark suite

| ID | Case | Core checks |
|---|---|---|
| MEC-01 | Gear relation | Ratio/direction and power relation; distinguish ideal from assumed efficiency |
| MEC-02 | Cantilever beam | Deflection/stress versus selected beam theory within documented assumptions |
| MEC-03 | Spring | Force-displacement linearity and unit consistency |
| MEC-04 | Free fall / pendulum | Time integration and step-size sensitivity against analytic result |
| ELEC-01 | Resistor network | Kirchhoff current/voltage laws and analytic divider |
| THM-01 | 1D conduction | Steady solution and energy conservation |
| FLU-01 | Pipe pressure loss | Correlation/range and assumptions, independently sourced |
| CAD-01 | Analytic primitive | Volume, area, center of mass and inertia |
| PROJ-01 | Project round trip | Save/reopen, migration and stable entity IDs |

Do not treat this list as validation evidence until fixtures are implemented and run.

## Gearbox fixture (analytic, not a solver certification)

Input: 1440 RPM, 10 Nm input torque, total speed-reduction ratio 6:1, assumed efficiency 0.95.

- Output speed: `1440 / 6 = 240 RPM`.
- Input power: `10 * 1440 * 2π / 60 ≈ 1507.96 W`.
- Output power with the assumed efficiency: `1507.96 * 0.95 ≈ 1432.57 W`.
- Output torque: `1432.57 / (240 * 2π / 60) ≈ 57 Nm`.

The fixture tests arithmetic and propagation only. It does not establish tooth geometry, contact stress, fatigue, lubrication, thermal safety or real efficiency. UI must label efficiency as an assumption.

## CI and release rules

- Required tests propagate nonzero exit status. Optional checks use explicit conditions and report `skipped` with reason; never append `|| true` to make a check green.
- Test result summary distinguishes pass/fail/skip/not-run. CI checks the actual app build and supported smoke path, not only individual modules.
- No benchmark is considered passed if it silently skips due missing dependencies; report capability missing and block only the release scope that requires it.
- Feature registry links to tests and evidence; changes to numerical methods require fixture review.

## Result presentation contract

Show values with units, assumptions, input/project revision, source/data provenance, solver/method version, validation tier, convergence/quality, uncertainty and known limitations. If any required field is unknown or failed, show it as such; never emit success-shaped output.
