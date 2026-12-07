# Plan 04 — Validation & Benchmark Report

**Date:** 2026-12-06 · **Branch:** `arena/9f419b37-szm-forge` · **Verified code HEADs:** `05f5710d6` (Python containment) · `f1adaf456` (C++ solvers + 118-check suite) · `38b8f276f` (verifier + CI)
**Contract version:** `1.0.0` · **Fixture/suite version:** `1.0.0` · **Saved-case format:** `1.0.0`

> **Non-certification disclaimer**
> Verification evidence against declared mathematical/numerical references only. Passing tiers 1-4 does NOT certify structural safety, code compliance (ASME/Eurocode/AGMA), material traceability, or fitness for a particular real-world installation. 3D Tet4 bending results below additionally remain **discretization-limited** (shear-locked) until mesh independence is demonstrated.

## 1. Reproduce in one command

```bash
# Zero third-party Python dependencies (stdlib only):
PYTHONPATH=ai_service python3 -m solvers --state-dir /tmp/szm-p04-state list
PYTHONPATH=ai_service python3 -m solvers --state-dir /tmp/szm-p04-state benchmarks --out build-plan04/python_benchmarks.json

# Full verification (Python benchmarks + CLI negatives + pytest + C++ Plan 04 + main_test + 2 mutants):
python3 -m venv .venv && .venv/bin/pip install pytest numpy scipy fastapi httpx uvicorn
python3 scripts/verify_plan04_physics.py --jobs 2
```

CI: `.github/workflows/plan04-physics-validation.yml` runs both the zero-dependency stdlib job and the full verification job with strict exit-code propagation (no `|| true`).

## 2. Executive verification summary

| Stage | Tier / scope | Result | Runtime / evidence |
|---|---|---|---|
| Python reference benchmarks (`python -m solvers benchmarks`) | Tier 2: 10/10 · Tier 3: 5/5 · Tier 4: 6/6 | **21/21 PASS** | `0.315 s`; `build-plan04/python_benchmarks.json` |
| Python CLI negative controls | Unavailable contact, unknown solver, negative length, wrong unit dimension | **4/4 rejected** (`ok=false`, exit 1) | `scripts/verify_plan04_physics.py` stage 2 |
| Python pytest (`test_plan04_*` + containment `test_group04_fea`/`test_group05_cfd`) | Tiers 0–5 (contract, units, provenance, solvers, jobs, HTTP non-blocking routes, containment) | **77 passed** | `build-plan04/pytest.log` |
| C++ Plan 04 suite (`tests/plan04/plan04_cpp_tests.cpp`) | Tiers 0–4 + fail-closed semantics + conservation + ASan/UBSan | **118 passed, 0 failed** (`-O2` and `-fsanitize=address,undefined`) | `build-plan04/plan04_cpp_tests.log` |
| Legacy C++ regression (`tests/main_test.cpp`) | Integration / Tier 5 (incl. T08B, T09, T13, T13B, T15) | **106 passed, 0 failed** | `build-plan04/main_test.log` |
| C++ mutation kill checks | Missing convection area + silent 200 GPa default | **2/2 mutants killed** | `build-plan04/verify_mutants/` |

Total full-run wall time on 2 CPU / 3.8 GiB sandbox: **29.3 s** (incremental C++ objects; ~95 s cold compile). Python: `3.11.2`, compiler `g++ 12.2.0 -std=c++20`, Eigen 3.4.0 (vendored).

## 3. Validation tiers and acceptance rules

| Tier | Name | Meaning in Plan 04 | Current coverage |
|---|---|---|---|
| 0 | `FORMULA_UNIT` | Pure closed-form algebra + unit conversion identity + typed dimensional checks | `test_plan04_contracts.py`, `test_plan04_solvers.py`, C++ MNA/rod/unit checks |
| 1 | `COMPONENT_UNIT` | Solver API contract, invalid-input rejection, singularity & non-convergence gates | Python + C++ negative tests (`SINGULAR_SYSTEM`, `MATERIAL_NOT_FOUND`, `UNSUPPORTED_CAPABILITY`, `OUTPUT_VALIDATION_FAILED`) |
| 2 | `ANALYTICAL_BENCHMARK` | Exact closed-form / rational solution on declared geometry | 10 frozen Python fixtures + C++ uniaxial patch, Wheatstone, rod, lumped cooling |
| 3 | `PUBLISHED_REFERENCE` | Published exact characteristic roots / elliptic integral / published correlation table | 5 frozen Python fixtures: Blevins cantilever βL roots, complete elliptic integral pendulum period, Colebrook–White (Decimal-50) smooth & rough, Blasius range |
| 4 | `CONVERGENCE_CONSERVATION` | Mesh/time-step refinement order gate + strict monotonicity + physical conservation identity | 6 frozen Python refinement studies + C++ Tet4 monotonic refinement & 1D transient backward-Euler order study |
| 5 | `INTEGRATION` | End-to-end CLI, durable async job recovery/cancel/stale gating, HTTP containment, `main_test.cpp` | 77 pytest + 106 `main_test` + 118 C++ checks |
| 6 | `UI_ACCEPTANCE` | Real project revision → fields with units/extrema/deformed scale → stale banner in browser | **Blocked / deferred** (see `DEPENDENCIES_AND_STATUS.md` §2: `SimulationWorkspace.tsx` & `ProjectContext.tsx` owned by Plan 01 + sibling branch) |
| 7 | `CERTIFICATION` | External accredited audit / code compliance | **Never claimed by any tier** |

Every output envelope embeds: `source_revision`, `input_sha256`, canonicalized SI `inputs`, `solver_id`, `solver_version`, `method`, `contract_version`, platform/Python or C++ build info, `created_utc`, `quality.converged`, `quality.residual_norm`, `quality.conservation`, `quality.warnings`, and `validation_disclaimer`.

## 4. Python reference benchmark matrix (21/21 PASS)

All manifests (exact inputs, analytical/published reference values, units, error metric, applicability, solver version, and per-quantity tolerance rationale) are stored in `ai_service/solvers/benchmarks/fixtures.py` and echoed into every `benchmarks --out` artifact.

| Benchmark ID | Tier | Solver ID (`v1.0.0`) | Evaluator | Max rel err / bound | Worst conservation / residual |
|---|---|---|---|---|---|
| `MEC-01-GEAR-IDEAL` | 2 | `mechanism.gear_train.analytic` | `direct` | `output_speed_magnitude`: 1.414e-16 rel (0.01% of bound) | `ideal_power_balance`: 0.000e+00 W / tol 1.508e-09 (0.00%) |
| `MEC-01-GEAR-ASSUMED-LOSS` | 2 | `mechanism.gear_train.analytic` | `direct` | `power_loss`: 3.770e-16 rel (0.04% of bound) | `ideal_power_balance`: 0.000e+00 W / tol 1.508e-09 (0.00%) |
| `MEC-02-CANTILEVER-TIP-EB` | 2 | `beam.cantilever.analytic` | `direct` | `max_bending_stress`: 1.987e-16 rel (0.02% of bound) | `vertical_force_equilibrium`: 0.000e+00 N / tol 1.000e-09 (0.00%) |
| `MEC-02-CANTILEVER-UDL-TIMOSHENKO` | 2 | `beam.cantilever.analytic` | `direct` | `max_bending_stress`: 1.589e-16 rel (0.02% of bound) | `vertical_force_equilibrium`: 0.000e+00 N / tol 2.000e-09 (0.00%) |
| `MEC-02-FE-STATIC-REFINEMENT` | 4 | `beam.cantilever.fe_static` | `beam_static_errors` | mean order: root_stress_rel_error=`2.0` | `discrete_moment_equilibrium`: 1.439e-09 N*m / tol 6.676e-04 (0.00%) |
| `MEC-03-SPRING-PARALLEL-SI-MIXED-UNITS` | 2 | `mechanism.spring.linear` | `direct` | `equivalent_stiffness`: 0.000e+00 rel (0.00% of bound) | `spring_work_energy`: 0.000e+00 J / tol 1.500e-13 (0.00%) |
| `MEC-03-SPRING-MASS-RK4-REFINEMENT` | 4 | `dynamics.spring_mass.rk4` | `spring_mass_errors` | mean order: displacement_error=`3.986` | `state_vs_analytic_lti`: 1.982e-09 m / tol 1.283e-07 (1.55%) |
| `MEC-04-FREEFALL-RK4-EXACT` | 2 | `dynamics.free_fall.rk4` | `direct` | `final_velocity`: 1.651e-16 rel (0.36% of bound) | `position_vs_closed_form`: 1.421e-14 m / tol 1.382e-09 (0.00%) |
| `MEC-04-FREEFALL-SIE-REFINEMENT` | 4 | `dynamics.free_fall.semi_implicit_euler` | `free_fall_errors` | mean order: position_error=`0.9968` | `specific_mechanical_energy_drift`: 3.606e-01 J/kg / tol 6.268e-01 (57.53%) |
| `MEC-04-PENDULUM-ELLIPTIC-PERIOD-RETURN` | 3 | `dynamics.pendulum.rk4` | `pendulum_period_return` | mean order: period_return_angle_error=`4.9993` | `pendulum_energy_drift`: 1.618e-06 J/kg / tol 1.936e-04 (0.84%) |
| `MEC-04-PENDULUM-RK4-STATE-REFINEMENT` | 4 | `dynamics.pendulum.rk4` | `pendulum_state_error` | mean order: angle_error=`4.1718` | `pendulum_energy_drift`: 4.755e-08 J/kg / tol 1.146e-05 (0.41%) |
| `MOD-01-CANTILEVER-BLEVINS-PUBLISHED` | 3 | `beam.cantilever.fe_modal` | `direct` | `first_frequency`: 1.306e-07 rel (87.05% of bound) | `mode_3_frequency_vs_exact_eb`: 3.975e-05 - / tol 6.180e-05 (64.33%) |
| `MOD-01-CANTILEVER-FE-REFINEMENT` | 4 | `beam.cantilever.fe_modal` | `modal_errors` | mean order: mode1_rel_error=`4.1364`, mode2_rel_error=`3.9805` | `mode_2_frequency_vs_exact_eb`: 3.209e-07 - / tol 7.629e-07 (42.06%) |
| `ELEC-01-VOLTAGE-DIVIDER-SPICE-SIGN` | 2 | `electrical.mna.dc` | `voltage_divider` | `node_2_voltage`: 0.000e+00 rel (0.00% of bound) | `kirchhoff_current_law`: 0.000e+00 A / tol 5.349e-13 (0.00%) |
| `ELEC-01-WHEATSTONE-THEVENIN` | 2 | `electrical.mna.dc` | `wheatstone_bridge` | `kcl_residual`: 6.939e-18 A abs (0.69% of bound) | `kirchhoff_current_law`: 6.939e-18 A / tol 9.811e-13 (0.00%) |
| `THM-01-PLANE-WALL-SERIES-RESISTANCE` | 2 | `thermal.conduction_1d.steady_fv` | `direct` | `min_temperature`: 1.091e-14 rel (4.04% of bound) | `steady_thermal_energy_balance`: 2.004e-11 W / tol 3.077e-08 (0.07%) |
| `THM-01-FIN-INCROPERA-REFINEMENT` | 4 | `thermal.conduction_1d.steady_fv` | `fin_profile_and_heat` | mean order: base_heat_error=`1.9996`, profile_linf_error=`1.9995` | `steady_thermal_energy_balance`: 4.322e-11 W / tol 3.628e-09 (1.19%) |
| `FLU-01-POISEUILLE-LAMINAR-EXACT` | 2 | `fluids.pipe.darcy_weisbach` | `direct` | `pressure_drop`: 0.000e+00 rel (0.00% of bound) | `darcy_weisbach_mechanical_power_identity`: 1.084e-19 W / tol 8.175e-16 (0.01%) |
| `FLU-01-COLEBROOK-DECIMAL50-SMOOTH-RE1E5` | 3 | `fluids.pipe.darcy_weisbach` | `direct` | `darcy_friction_factor`: 1.929e-16 rel (0.00% of bound) | `darcy_weisbach_mechanical_power_identity`: 0.000e+00 W / tol 2.826e-11 (0.00%) |
| `FLU-01-COLEBROOK-DECIMAL50-ROUGH-RE1E6` | 3 | `fluids.pipe.darcy_weisbach` | `direct` | `darcy_friction_factor`: 3.479e-16 rel (0.01% of bound) | `darcy_weisbach_mechanical_power_identity`: 0.000e+00 W / tol 3.916e-08 (0.00%) |
| `FLU-01-BLASIUS-RANGE-RE1E4` | 3 | `fluids.pipe.darcy_weisbach` | `direct` | `reynolds_number`: 0.000e+00 rel (0.00% of bound) | `darcy_weisbach_mechanical_power_identity`: 0.000e+00 W / tol 1.004e-13 (0.00%) |

## 5. Mesh & time-step convergence studies (Tier 4)

For each refinement level $h$, observed order between consecutive levels is $p_i = \ln(e_{i-1}/e_i)/\ln(h_{i-1}/h_i)$. Gates require **strict monotonic error decrease**, every consecutive order inside the method-specific `expected_order` window (starting at `asymptotic_start` where pre-asymptotic coarse steps are excluded by justification), and per-level conservation within tolerance.

### `MEC-02-FE-STATIC-REFINEMENT` — `beam.cantilever.fe_static`

- **Control:** `element_count` over levels `[2, 4, 8, 16, 32]` ($h$ unit: `normalized h/L = 1/N`).
- **Error metrics:** `['root_stress_rel_error']` · **Expected order window:** `[1.9, 2.1]` · **Asymptotic start:** `{"all": 0}`.
- **Justification:** C1 cubic Hermite reproduces w''' at O(h) and nodal curvature w'' at O(h^2); under constant UDL w''''=q/EI the exact nodal curvature defect is h^2 q/(24 M_root).

| Level | `root_stress_rel_error` error | `root_stress_rel_error` order |
|---|---|---|
| `2` | `3.2051e-02` | — |
| `4` | `8.0128e-03` | `2.0000` |
| `8` | `2.0032e-03` | `2.0000` |
| `16` | `5.0080e-04` | `2.0000` |
| `32` | `1.2520e-04` | `2.0000` |

Mean asymptotic order: `root_stress_rel_error` mean = **2.0000** (expected `[1.9, 2.1]`) — **PASS**.

### `MEC-03-SPRING-MASS-RK4-REFINEMENT` — `dynamics.spring_mass.rk4`

- **Control:** `time_step` over levels `[0.01, 0.005, 0.0025, 0.00125]` ($h$ unit: `s`).
- **Error metrics:** `['displacement_error']` · **Expected order window:** `[3.7, 4.3]` · **Asymptotic start:** `{"all": 0}`.
- **Justification:** Classical explicit RK4 has local truncation error O(dt^5) and global error O(dt^4) for smooth LTI ODE.

| Level | `displacement_error` error | `displacement_error` order |
|---|---|---|
| `0.01` | `7.8861e-06` | — |
| `0.005` | `5.0306e-07` | `3.9705` |
| `0.0025` | `3.1644e-08` | `3.9907` |
| `0.00125` | `1.9823e-09` | `3.9967` |

Mean asymptotic order: `displacement_error` mean = **3.9860** (expected `[3.7, 4.3]`) — **PASS**.

### `MEC-04-FREEFALL-SIE-REFINEMENT` — `dynamics.free_fall.semi_implicit_euler`

- **Control:** `time_step` over levels `[0.04, 0.02, 0.01, 0.005]` ($h$ unit: `s`).
- **Error metrics:** `['position_error']` · **Expected order window:** `[0.95, 1.05]` · **Asymptotic start:** `{"all": 0}`.
- **Justification:** Semi-implicit (symplectic) Euler has O(dt) global position error while conserving a shadow Hamiltonian; velocity for constant a is exact.

| Level | `position_error` error | `position_error` order |
|---|---|---|
| `0.04` | `2.9224e-01` | — |
| `0.02` | `1.4710e-01` | `0.9903` |
| `0.01` | `7.3550e-02` | `1.0000` |
| `0.005` | `3.6775e-02` | `1.0000` |

Mean asymptotic order: `position_error` mean = **0.9968** (expected `[0.95, 1.05]`) — **PASS**.

### `MEC-04-PENDULUM-ELLIPTIC-PERIOD-RETURN` — `dynamics.pendulum.rk4`

- **Control:** `__duration_over_steps__` over levels `[50, 100, 200, 400, 800]` ($h$ unit: `normalized dt/T = 1/N`).
- **Error metrics:** `['period_return_angle_error']` · **Expected order window:** `[4.8, 5.2]` · **Asymptotic start:** `{"all": 0}`.
- **Justification:** Observed O(dt^5) superconvergence at the symmetric turning point (theta'=0): time-reversible RK4's O(dt^4) phase-shift term cancels in theta(T)-theta0 (measured p=4.998..5.000 over 4 doublings); generic non-turning times are O(dt^4).

| Level | `period_return_angle_error` error | `period_return_angle_error` order |
|---|---|---|
| `50` | `4.8129e-07` | — |
| `100` | `1.5063e-08` | `4.9978` |
| `200` | `4.7089e-10` | `4.9995` |
| `400` | `1.4717e-11` | `4.9999` |
| `800` | `4.5991e-13` | `5.0000` |

Mean asymptotic order: `period_return_angle_error` mean = **4.9993** (expected `[4.8, 5.2]`) — **PASS**.

### `MEC-04-PENDULUM-RK4-STATE-REFINEMENT` — `dynamics.pendulum.rk4`

- **Control:** `time_step` over levels `[0.02, 0.01, 0.005, 0.0025]` ($h$ unit: `s`).
- **Error metrics:** `['angle_error']` · **Expected order window:** `[3.9, 4.4]` · **Asymptotic start:** `{"angle_error": 1}`.
- **Justification:** Smooth pendulum ODE away from separatrix obeys RK4 O(dt^4) asymptotic convergence; opposing O(dt^6) term makes coarse-mesh pairwise rates approach 4 from above (4.52 -> 4.36 -> 4.22 -> 4.13), so order gate starts at dt=0.01 s while monotonicity holds across all levels.

| Level | `angle_error` error | `angle_error` order |
|---|---|---|
| `0.02` | `3.1980e-08` | — |
| `0.01` | `1.5610e-09` | `4.3566` |
| `0.005` | `8.3852e-11` | `4.2185` |
| `0.0025` | `4.8053e-12` | `4.1252` |

Mean asymptotic order: `angle_error` mean = **4.1718** (expected `[3.9, 4.4]`) — **PASS**.

### `MOD-01-CANTILEVER-FE-REFINEMENT` — `beam.cantilever.fe_modal`

- **Control:** `element_count` over levels `[4, 8, 16, 32]` ($h$ unit: `normalized h/L = 1/N`).
- **Error metrics:** `['mode1_rel_error', 'mode2_rel_error']` · **Expected order window:** `[3.7, 4.6]` · **Asymptotic start:** `{"mode2_rel_error": 1}`.
- **Justification:** Consistent-mass Hermite beam eigenvalues converge from above at O(h^4); finite-N O(h^6) terms yield transient pairwise p up to ~4.44 for mode 1 (approaching 4.0 as N->inf) and pre-asymptotic p~2.86 at N=4 for mode 2.

| Level | `mode1_rel_error` error | `mode2_rel_error` error | `mode1_rel_error` order | `mode2_rel_error` order |
|---|---|---|---|---|
| `4` | `3.2708e-05` | `1.1652e-03` | — | — |
| `8` | `2.0830e-06` | `7.9959e-05` | `3.9729` | `3.8652` |
| `16` | `1.3057e-07` | `5.1079e-06` | `3.9958` | `3.9685` |
| `32` | `6.0139e-09` | `3.2090e-07` | `4.4404` | `3.9925` |

Mean asymptotic order: `mode1_rel_error` mean = **4.1364**, `mode2_rel_error` mean = **3.9805** (expected `[3.7, 4.6]`) — **PASS**.

### `THM-01-FIN-INCROPERA-REFINEMENT` — `thermal.conduction_1d.steady_fv`

- **Control:** `element_count` over levels `[10, 20, 40, 80, 160]` ($h$ unit: `normalized dx/L = 1/N`).
- **Error metrics:** `['base_heat_error', 'profile_linf_error']` · **Expected order window:** `[1.9, 2.1]` · **Asymptotic start:** `{"all": 0}`.
- **Justification:** Node-centered conservative FV with half-cell boundary volumes is 2nd-order accurate for smooth m^2 fin ODE and boundary flux recovery.

| Level | `base_heat_error` error | `profile_linf_error` error | `base_heat_error` order | `profile_linf_error` order |
|---|---|---|---|---|
| `10` | `2.3749e-03` | `2.2175e-02` | — | — |
| `20` | `5.9418e-04` | `5.5492e-03` | `1.9989` | `1.9986` |
| `40` | `1.4857e-04` | `1.3876e-03` | `1.9997` | `1.9996` |
| `80` | `3.7145e-05` | `3.4693e-04` | `1.9999` | `1.9999` |
| `160` | `9.2864e-06` | `8.6734e-05` | `2.0000` | `2.0000` |

Mean asymptotic order: `base_heat_error` mean = **1.9996**, `profile_linf_error` mean = **1.9995** (expected `[1.9, 2.1]`) — **PASS**.

## 6. Per-family tolerance rationale (no copied tolerances across methods)

| Tolerance (abs / rel) & quantities | Method-specific justification (verbatim from frozen manifests) |
|---|---|
| `MEC-01-GEAR-IDEAL:output_power` (abs `1e-12`, rel `1e-12`), `MEC-01-GEAR-IDEAL:output_speed_magnitude` (abs `1e-12`, rel `1e-12`), `MEC-01-GEAR-IDEAL:output_torque` (abs `1e-12`, rel `1e-12`), `MEC-01-GEAR-ASSUMED-LOSS:output_power` (abs `1e-12`, rel `1e-12`) … | Pure float64 algebraic evaluation (<= 10 ops): <= 10 ulp (~2e-15 rel); 1e-12 gives 500x roundoff margin while catching unit/sign errors. |
| `MEC-02-FE-STATIC-REFINEMENT:reaction_force_rel_error` (abs `1e-08`, rel `0`) | Clamped reaction recovery multiplies roundoff by EI/h^3 (~1.75e8 N/m); observed 6.4e-12 rel at N=32. |
| `MEC-02-FE-STATIC-REFINEMENT:reaction_moment_rel_error` (abs `1e-08`, rel `0`) | Same roundoff amplification through h_e * ke ~ EI/h^2. |
| `MEC-02-FE-STATIC-REFINEMENT:root_stress_rel_error` (abs `0.00015`, rel `0`) | Analytical bound h^2/(24)*(qL^2/2)/M0 = 1.282e-4 at N=32; 1.5e-4 bound + O(h^2) order gate. |
| `MEC-02-FE-STATIC-REFINEMENT:tip_rel_error` (abs `1e-09`, rel `0`) | Superconvergent nodal tip: roundoff amplified by ke~EI/h^3 at N=32 stays < 1e-11 rel; 1e-9 catches assembly errors. |
| `MEC-03-SPRING-MASS-RK4-REFINEMENT:displacement_error` (abs `3e-09`, rel `0`) | RK4 O(dt^4) truncation at dt=1.25e-3 s is 1.982e-9 m (Observed); 3e-9 m bound + order gate. |
| `MEC-03-SPRING-MASS-RK4-REFINEMENT:velocity_error` (abs `1.5e-07`, rel `0`) | Velocity scales by wn ~ 23.09 s^-1; observed 9.16e-8 m/s at finest dt. |
| `MEC-04-FREEFALL-RK4-EXACT:final_position` (abs `1e-11`, rel `0`) | RK4 integrates quadratic position and linear velocity exactly up to ~50-step float accumulation (~1e-13 m). |
| `MEC-04-FREEFALL-RK4-EXACT:final_velocity` (abs `1e-12`, rel `0`) | 50 float additions of a*dt accumulate < 50 ulp ~ 2e-13 m/s. |
| `MEC-04-FREEFALL-SIE-REFINEMENT:position_error` (abs `0.037`, rel `0`) | Exact truncation defect at dt=0.005 s is 0.0367749 m; NOT zero — proves 1st-order behavior. |
| `MEC-04-FREEFALL-SIE-REFINEMENT:velocity_error` (abs `1e-12`, rel `0`) | Constant-acceleration velocity sum over 300 steps accumulates < 1e-13 m/s roundoff. |
| `MEC-04-PENDULUM-ELLIPTIC-PERIOD-RETURN:energy_drift` (abs `1e-09`, rel `0`) | RK4 secular energy drift over 800 steps < 2e-10 J/kg (Observed). |
| `MEC-04-PENDULUM-ELLIPTIC-PERIOD-RETURN:period_return_angle_error` (abs `2e-11`, rel `0`) | N=800 RK4 steps over exact period gives 4.60e-13 rad (Observed); 2e-11 rad allows >40x roundoff/platform margin. |
| `MEC-04-PENDULUM-ELLIPTIC-PERIOD-RETURN:series_period` (abs `1e-13`, rel `1e-13`) | Direct polynomial evaluation in float64. |
| `MEC-04-PENDULUM-ELLIPTIC-PERIOD-RETURN:series_vs_elliptic_rel_gap` (abs `1e-08`, rel `0`) | Documents 3.92e-9 (3.9 ppm) series truncation at 0.35 rad; must stay below 1e-8. |
| `MEC-04-PENDULUM-RK4-STATE-REFINEMENT:angle_error` (abs `1e-11`, rel `0`) | Same finest-level RK4 truncation bound (4.81e-12 rad at dt=0.0025). |
| `MEC-04-PENDULUM-RK4-STATE-REFINEMENT:energy_drift` (abs `1e-10`, rel `0`) | dt=0.0025 energy drift ~ 3.2e-12 J/kg (Observed 5.2e-11 at dt=0.005). |
| `MEC-04-PENDULUM-RK4-STATE-REFINEMENT:final_angle` (abs `1e-11`, rel `0`) | Finest dt=0.0025 RK4 vs DOP853 error is 4.81e-12 rad (Observed); 1e-11 rad gives 2x margin. |
| `MOD-01-CANTILEVER-BLEVINS-PUBLISHED:exact_first_frequency` (abs `1e-12`, rel `1e-13`) | Closed-form root Newton solve converges to < 1e-15 rel against published 15-digit Blevins constant. |
| `MOD-01-CANTILEVER-BLEVINS-PUBLISHED:first_frequency` (abs `1e-09`, rel `1.5e-07`) | Declared N=16 mesh discretization error is 1.306e-7 rel; gate ensures mesh resolution is honored. |
| `MOD-01-CANTILEVER-FE-REFINEMENT:exact_f1_root_error` (abs `1e-13`, rel `0`) | Newton root evaluation roundoff only. |
| `MOD-01-CANTILEVER-FE-REFINEMENT:mode1_rel_error` (abs `7e-09`, rel `0`) | At N=32 consistent-mass O(h^4) error is 6.014e-9 (Observed); 7e-9 bound + order gate. |
| `MOD-01-CANTILEVER-FE-REFINEMENT:mode2_rel_error` (abs `4e-07`, rel `0`) | At N=32 mode-2 error is 3.209e-7 (Observed); 4e-7 bound + asymptotic order gate. |
| `ELEC-01-VOLTAGE-DIVIDER-SPICE-SIGN:kcl_residual` (abs `1e-15`, rel `0`) | 2x2 float LU on 3 unknowns yields ~1e-19 A residual; 1e-15 A is 1000x margin. |
| `ELEC-01-WHEATSTONE-THEVENIN:kcl_residual` (abs `1e-15`, rel `0`) | Well-conditioned 4-DOF MNA LU roundoff ~ 1e-17 A. |
| `THM-01-PLANE-WALL-SERIES-RESISTANCE:left_heat_in` (abs `1e-09`, rel `1e-11`) | Exact nodal linear profile; Thomas tridiagonal roundoff over 41 nodes ~ 1e-12 W. |
| `THM-01-PLANE-WALL-SERIES-RESISTANCE:min_temperature` (abs `1e-10`, rel `0`) | Nodal FV is exact for linear steady conduction without source/side loss. |
| `THM-01-PLANE-WALL-SERIES-RESISTANCE:right_heat_in` (abs `1e-09`, rel `1e-11`) | Same linear-profile exactness. |
| `THM-01-FIN-INCROPERA-REFINEMENT:base_heat_error` (abs `1.1e-05`, rel `0`) | At N=160, half-cell Fourier base-flux recovery error is 9.286e-6 W (Observed). |
| `THM-01-FIN-INCROPERA-REFINEMENT:left_heat_in` (abs `1.1e-05`, rel `0`) | Matches base_heat_error discretization bound. |
| `THM-01-FIN-INCROPERA-REFINEMENT:profile_linf_error` (abs `0.0001`, rel `0`) | At N=160, 2nd-order FV L_inf error is 8.673e-5 K (Observed); 1e-4 K bound + O(h^2) order gate. |
| `FLU-01-COLEBROOK-DECIMAL50-SMOOTH-RE1E5:darcy_friction_factor` (abs `1e-13`, rel `1e-12`) | Bracketed Newton algebraic residual < 1e-13 on x=1/sqrt(f) -> ~1e-14 on f_D; distinct from ~5-10% empirical physical scatter. |
| `FLU-01-COLEBROOK-DECIMAL50-ROUGH-RE1E6:darcy_friction_factor` (abs `1e-13`, rel `1e-12`) | Verifies Haaland+Newton converges to true Colebrook root (explicit Haaland alone differs by ~1e-3 rel). |
| `FLU-01-BLASIUS-RANGE-RE1E4:darcy_friction_factor` (abs `1e-13`, rel `1e-12`) | Direct power evaluation; solver also emits warning quantifying +2.45% Blasius-vs-Colebrook discrepancy. |

## 7. C++ validation metrics & physical limits

All numbers below are measured by `tests/plan04/plan04_cpp_tests.cpp` (`-O2`, IEEE-754 float64 inside Eigen matrices; legacy geometry/thermal public structs noted where `float32`).

### 7.1 DC Modified Nodal Analysis (`Electrical::MNASolver`)

- **Formulation:** $A x = z$ with conductance stamps $G$, V-source branch rows, and I-source sign convention `AddCurrentSource(n1, n2, I)` = current flows `n1 -> n2` ($z_{n1} -= I$, $z_{n2} += I$). Full-pivot LU rank test (`1e-14` relative threshold) rejects floating subcircuits with `SINGULAR_SYSTEM`; post-solve KCL + Tellegen $\sum P = 0$ gate (`1e-9`) guards against stamping corruption; unsolved getters return `NaN`.
- **Wheatstone bridge:** $v_g = 0.41666666666666785$ V (exact Thévenin reference $5/12$ V); KCL residual `8.673617379884035e-19` A; Tellegen power imbalance `2.0816681711721685e-17` W — float64 roundoff floor.
- **`NgspiceCircuitSolver` containment:** DC R/V/I circuits execute through validated MNA; AC, transient, and nonlinear semiconductor decks return `UNSUPPORTED_CAPABILITY` (no invented `1000 V`/`10 A` faults); missing `ngspice` binary returns `SOLVER_UNAVAILABLE`.

### 7.2 Linear static FEA (`FEA::LinearStaticSolver`, Tet4 only)

- **Strict gates:** Hex8/Tet10 → `UNSUPPORTED_CAPABILITY` (ad-hoc extra-node spring hack removed); shifted `|det| <= 1e-12 * l_max^3` → `MESH_INVALID`; unknown material → `MATERIAL_NOT_FOUND`; `nu` outside `(-1, 0.5)` → rejected; `< 6` fixed DOFs → `SINGULAR_SYSTEM`; Jacobi-PCG (`1e-12`) + `SimplicialLDLT` cross-check with backward error & global force-equilibrium gate (`1e-8`).
- **Uniaxial patch test:** $u_x = 0.0005000000000000002$ m, relative error `4.3368086899420177e-16`, net reaction residual `1.210719347000122e-08` N on a $10^8$ N load scale.
- **Cantilever Tet4 refinement (6 / 24 / 96 elements):** tip ratio $w_{\text{Tet4}/w_{\text{Timoshenko} = `[0.2887835896990372, 0.4604221044672528, 0.7653278458285578]`; max linear-solve backward error `1.7089753733462715e-15`.

> **Why Tet4 reaches only 0.289 → 0.460 → 0.765 instead of 1.0:**
> 4-node constant-strain tetrahedra have linear displacement fields, so bending of a beam forces parasitic shear $\gamma_{xz} \approx \theta$ inside each element (Documented CST shear locking). Refining along the beam reduces parasitic shear energy monotonically ($O(h)$–$O(h^2)$ error decay in displacement norm), but slender-beam convergence is very slow until $h_{\text{elem} \ll h_{\text{beam}$. Plan 04 therefore:
> 1. asserts **strict monotonic improvement** toward the Timoshenko value (not false convergence to 1.0 on 3 meshes);
> 2. restricts validated slender-beam claims to the Hermite cubic beam solver (`O(h^2)` stress, exact tip displacement) and validated cantilever modal idealization;
> 3. rejects Hex8/Tet10 in `LinearStaticSolver` rather than pretending higher-order accuracy with ad-hoc springs.

### 7.3 Modal & thermal adapter idealizations (`CalculiXModalSolver`, `CalculiXThermalSolver`)

- **Modal:** `useCantileverIdealization` is explicit opt-in. Frequencies use $f_n = (\beta_n L)^2/(2\pi L^2)\sqrt{EI/(\rho A)}$ with clamped-free roots `1.875104068711961`, `4.694091132974174`, `7.854757438237613`; measured $f_1 = 16.710331888881612$ Hz, $f_2/f_1 = 6.266893025770666$ (exact $(4.69409/1.87510)^2 = 6.26689$). Mode shapes use true cantilever eigenfunctions; invented damping removed (`dampingRatio = 0`, `damping_predicted = false`); mislabeled `wavelength = 1/f` replaced by `period_s`.
- **Thermal adapter:** `useSlabIdealization` explicit opt-in; °C↔K affine conversion verified; `*NSET,NSET=NALL` emitted; `maxServiceTemperatureC = NaN` + `dangerEvaluated = false` when no material temperature limit is supplied.

### 7.4 C++ 1D thermal network (`Thermal::ThermalSolver`)

- **Steady rod + convection:** $Q = 15.384615375798138$ W vs exact $80/5.2 = 15.384615384615383$ W (`rel ≈ 6e-10`), $T_{end} = 370.0730895996094$ K vs $370.0730769230769$ K (legacy public `GetHeatFlux`/temperature path passes through `float` at `373.15f`; internal solve and stored fields are `double`). Global energy imbalance `4.440892098500626e-13` W.
- **Radiating free node:** $10\,\text{W} = \varepsilon\sigma A (T^4 - T_{sur}^4)$ → $T = 371.8642883300781$ K (reference `371.8642796506823` K, float32 getter ULP `3.05e-5` K), converged in `6` damped-Newton iterations.
- **Backward-Euler transient cooling:** $C=1000$ J/K, $hA=10$ W/K, $T_0=400$ K, $T_{amb}=300$ K; error at $t=20$ s drops `0.16579991717321718` K ($\Delta t=2$) → `0.02050572772009218` K ($\Delta t=0.25$), observed order `1.0088080021174963` (theoretical $1.0$).
- **Two real solver bugs caught by the suite during bring-up:** (1) diagonal sink pre-check rejected purely radiating free nodes where $G_{ff}(a,a)=0$ (fixed to allow radiative sink); (2) global energy audit summed full nodal residuals including Dirichlet internal sources, double-counting $Q$ (fixed to audit $Q_{dir} + Q_{conv} + Q_{rad} - Q_{src} = 0$).

### 7.5 Rigid-body mass properties & float32 ULP bound (`Physics::RigidBody`)

- **Closed cube ($L=0.2$ m, $\rho=7850$ kg/m³):** $m = 62.80670928955078$ kg (float32 accumulation; exact `62.8` kg), $I_{xx} = 0.41873055696487427$ kg·m² (exact `0.4186666667`). Static/kinematic/invalid bodies have identically zero inverse inertia tensor (asserted elementwise).
- **Why translation to 500 m changes inertia by `2.28856e-4` relative:** `Geometry::Vector3` stores vertex coordinates in **float32**. At $x = 500$ m, `std::nextafter(500.0f, inf) - 500.0f = 3.05176e-5` m (1 ULP). For a $0.2$ m cube, a 1-ULP edge perturbation shifts volume/second moment by up to $\sim 3\times(3.05\times10^{-5}/0.2) \approx 4.6\times10^{-4}$; measured spread `0.0002288561966605788` lies inside that quantization bound. Exact bit-identical inertia is verified under power-of-two translations (exact binary exponent shift). Float32 damping over 120 steps uses `1e-5` relative tolerance.

## 8. Fail-visibly negative controls & mutation testing

### 8.1 Python negative controls (`test_plan04_benchmarks.py`)
- All **21/21** benchmarks are individually re-run with a perturbed observation outside its tolerance bound (`test_every_benchmark_fails_visibly_on_perturbed_observation`) — every case flips to `passed=False, negative_control=True`.
- 2nd-order error sequence `[1e-4, 2.5e-5, 6.25e-6, 1.5625e-6]` injected into the RK4 fixture → **fails** `observed order` gate.
- Non-monotonic error sequence `[1e-6, 5e-6, 1e-8, 1e-9]` → **fails** `non-monotonic` gate.
- Tellegen power imbalance `1e-3 W` (tol `1e-12 W`) → **fails** even if primary voltage checks pass.
- Historical SZM Forge regressions injected via public `SolverRegistry`: (a) wrong geometry scaling on modal frequencies (+10% first mode, +5%/mode higher modes), (b) silent `E = 200 GPa` material substitution — both **fail visibly**.
- Large-deflection gate: strip with $|\delta_{tip}|/L > 0.25$ → `OUT_OF_RANGE` (small-angle linear elasticity rejected outside validity envelope).

### 8.2 HTTP & async containment (`test_plan04_containment.py`, `test_plan04_jobs.py`)
- Legacy FEA endpoint: `2000 N` on `0.05 × 0.02 m` → `600 MPa`, utilization `2.4` (**unclamped**; no `min(ratio, 1.0)`); literal fallback strings (`"150.5"`) statically rejected by source guard.
- HTTP non-success mapping: `422` invalid/unit/singular/not-converged; `404` unknown job; `409` stale/interrupted/conflict/cancelled; `501` unsupported capability (reactive AC/transient circuit, transient 1D thermal, contact/fatigue/CFD); `503` external solver unavailable; `507` RAM/disk admission; `502` adapter error. Event loop never blocked (all dispatch runs on bounded background workers, max 2).
- Crash/restart safety: atomic temp-file + `fsync` + `os.replace` state writes; in-flight jobs on restart become `INTERRUPTED` (uncommitted outputs discarded); queued cancel never invokes handler; stale `source_revision` rejected both at admission and at read time; saved-case tamper detected via SHA-256.

### 8.3 C++ mutation tests (compiled & executed against real solver code)

| Mutant | Source mutation | Exit | Failing checks | Verdict |
|---|---|---|---|---|
| `missing_convection_area` | Convection term changed from `h * A * (T - T_inf)` to `h * (T - T_inf)` (drops m²) | `1` | `4` | **KILLED** |
| `silent_200gpa_material` | Unknown material silently substituted with `E=200 GPa, nu=0.30` | `1` | `1` | **KILLED** |

Dropping the convection area degraded transient observed order from `1.009` to `0.030` and failed 4 thermal checks; restoring the silent material default failed the explicit `MATERIAL_NOT_FOUND` contract check.

## 9. Applicability limits & non-goals

- **Rigid-body / mechanisms:** Rigid ideal meshes; efficiency is an explicit user input (`efficiency_basis = 'assumed'`), never predicted from tooth tribology. Nonlinear pendulum valid for `|θ0| < π` (separatrix rejected). Built-in C++ `RigidBody` integrates translation & angular velocity with frame-rate-normalized exponential damping (`pow(0.999f, 60*dt)`) but **does not integrate orientation** in `Integrate`; validated inertia & mass properties are benchmarked, full 3D gyroscopic dynamics is **not** claimed.
- **Statics:** Small-strain, small-displacement, isotropic linear elasticity (`|δ|/L ≤ 0.25` advisory/reject gate in Python beam solver). No buckling, plasticity, fatigue, fracture, or contact.
- **Modal:** Undamped Euler–Bernoulli cantilever (consistent mass Hermite FE in Python; clamped-free root idealization in C++). Rotary inertia/shear deformation excluded; damping is never invented.
- **Thermal:** 1D steady conduction/fin (Python FV + C++ lumped network) and explicit/sub-stepped backward-Euler lumped transient in C++; Python transient 1D thermal returns `501 UNSUPPORTED_CAPABILITY`. No 3D CFD/conjugate heat transfer.
- **Fluids:** Circular constant-area fully developed pipe flow; exact Hagen–Poiseuille (`Re < 2300`), Blasius smooth (`4000 ≤ Re ≤ 1e5`), Colebrook–White rough/smooth turbulent (`Re ≥ 4000`); transition `2300–4000` declared uncertain with explicit warnings. No compressible, multiphase, or 3D CFD claims.
- **Electrical:** Linear DC R/V/I networks only. AC phasor, transient SPICE, and nonlinear devices fail closed.
- **Unavailable external engines:** CalculiX (`ccx`), `ngspice`, OpenFOAM, Elmer, Gmsh are absent in this sandbox. Input writers/parsers are format-tested; live execution returns `SOLVER_UNAVAILABLE` / `UNVERIFIED` and is never marked `passed`.

## 10. Shared-file defects NOT fixed in Plan 04 (cross-plan handoff)

Per agreed edit boundaries, these files were audited and documented in `SOLVER_INVENTORY.md` §5 without modification:
- `src/Simulation/CouplingManager.cpp`: hardcoded `E=200e9`, `alpha=12e-6`, thermal stress scaled by `0.01`, mock fluid `h=10 W/(m²K), T=293.15 K, Cp=500`.
- `src/Simulation/SimulationEngine.cpp`: `DispatchCalculiXJob` hardcodes `E=210e9f`; posts legacy FEA request schema (now rejected `422` and logged as bridge unreachable); `PhysicsStateComponent` unsynchronized.
- `src/Electrical/CircuitSolver.cpp`: all-zero DC initial state, empty admittance/KCL path, hardcoded `R_th=50 K/W`, `293.15 K`.
- `src/WebAPI/FastAPIBridge.cpp`: `:1771-1809` fabricates circuit/thermal/modal demo values; upstream proxy errors returned as HTTP 200 `{"status":"error"}`; duplicate `POST /api/simulation/submit` (`:1512`, `:1592`); `/cfd/run` lacks Python handler.
- `src/WebAPI/StructuralSolveService.cpp` (and `new ui/src/offline/structuralSolver.ts`): `loadShare:64` mass×topness heuristic, `vonMises = sqrt(axial² + bending²)`, `M = FL/4`, buckling `1 + 0.35 F/Pcr`, silent `Sy=250 MPa / E=200 GPa`.
