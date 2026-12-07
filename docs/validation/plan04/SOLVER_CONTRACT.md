# Plan 04 — Solver Registry, Unit, Provenance & Validation Contract

**Scope:** WP2 (solver registry/contract), WP3 (async lifecycle), WP4 (validation tiers), WP9 (result field presentation), WP10 (saved cases & regression).
**Authority boundary:** This document specifies **simulation solver contracts only**. It does not define a project schema, CAD kernel, scene graph, or application entry point (owned by Plans 00–03). Project identity and revisions are consumed opaquely.

---

## 1. Units (`ai_service/solvers/units.py`)

- All solver inputs and outputs at the registry boundary are **SI base/derived units**:
  - Length `m`, mass `kg`, time `s`, temperature `K`, current `A`, angle `rad`.
  - Derived: force `N`, pressure/stress/modulus `Pa`, torque/energy `N·m` / `J`, power `W`, voltage `V`, resistance `ohm`, frequency `Hz`, dynamic viscosity `Pa·s`, thermal conductivity `W/(m·K)`, heat capacity `J/(kg·K)`, heat transfer coefficient `W/(m^2·K)`.
- Every physical field in a `SolverDescriptor` declares its exact unit symbol and dimension vector `(m, kg, s, K, A, rad)`.
- `Quantity(value, unit)` converts **explicitly** at API/UI boundaries (`mm`, `cm`, `in`, `MPa`, `GPa`, `kPa`, `bar`, `degC`, `rpm`, `deg`, `kN`, `mPa_s`/`cP`, `L/min`).
  - Celsius is affine (`K = °C + 273.15`) and allowed only for absolute temperature, never for temperature differences (`ΔT` uses `K` or `degC_delta`).
  - `rpm` converts to `rad/s` via `2π/60` (rotational speed); `Hz` is cycles/s (`ω = 2π f`). Mixing `rpm` and `Hz` raises `UNITS_MISMATCH`.
- Unknown units, dimension mismatches (e.g. passing `MPa` where `m` is required), and non-finite numbers raise `SolverError(UNITS_MISMATCH | INVALID_INPUT)`. No silent scale guesses such as `cadScale = 0.01`.

## 2. Solver descriptor (`SolverDescriptor`)

Each registry entry declares:

| Field | Meaning |
|---|---|
| `solver_id` | Stable key, e.g. `beam.euler_bernoulli.fe_static`, `electrical.mna.dc` |
| `version` | Semantic solver implementation version (`1.0.0`) — bumping numerical methods requires fixture review |
| `domain` | `rigid_body`, `kinematics`, `mechanism`, `linear_statics`, `modal`, `fatigue`, `nonlinear`, `thermal`, `fluids`, `electrical`, `coupled` |
| `capability` | Narrow single capability. Contact, friction, vibration, fatigue, nonlinear material and coupled physics are **separate entries** |
| `status` | `available` or `unavailable` (missing binary, unvalidated method, or out-of-scope until fixtures pass) |
| `input_fields` / `output_fields` | Field name → unit, bounds, required/optional |
| `boundary_conditions` | Supported BC kinds (e.g. `clamped`, `pinned`, `dirichlet_temperature`, `convection`, `heat_flux`, `ground`) |
| `material_fields` | Required properties with units (e.g. `youngs_modulus [Pa]`, `poisson_ratio [-]`, `density [kg/m^3]`) |
| `discretization_controls` | Mesh element count / element size [m] and/or time step `dt [s]` with allowed bounds |
| `assumptions` | Explicit physical/model assumptions (e.g. small deflection, isotropic linear elasticity, slender beam `L/h >= 10`, rigid massless gear teeth, fully developed pipe flow) |
| `applicability_range` | Valid parameter regime; outside it the solver returns `OUT_OF_RANGE` (or downgraded warning where explicitly documented) |
| `limitations` | Known limits + non-certification notice |
| `validation_tier` | Highest tier demonstrated by checked-in fixtures (see §4) |
| `benchmark_ids` | Linked fixture IDs from `ai_service/solvers/benchmarks/fixtures.py` |
| `resource_estimate` | Deterministic estimator of peak RAM / scratch disk / complexity given inputs, used by the job resource gate |

## 3. Result envelope & provenance (`SolverResult`)

Every result — success or failure — carries:
- `job_id`, `solver_id`, `solver_version`, `method` (e.g. `hermite_cubic_fe`, `rk4`, `partial_pivot_lu`), `runtime` (`python`, `g++`/`eigen`, external binary version), `created_utc`.
- `source_revision`: opaque project/geometry/material revision token supplied at submission (Plan 01 boundary).
- `input_snapshot` (immutable dict) and `input_sha256` (canonical JSON hash).
- `units`: explicit unit per output/field.
- `assumptions`: echoed effective assumptions (including user-assumed efficiencies labeled `assumed`, never `measured`).
- `quality`: `converged`, `iterations`, `residual_norm`, `residual_scale`, `condition_estimate` (where computable), `element_count` / `time_step_s`, `conservation_checks` (KCL residual [A], thermal energy imbalance [W], ideal power imbalance [W], mechanical energy drift [J]), `warnings`.
- `validity`: `current` or `stale` (recomputed whenever compared against a newer `source_revision`). A stale result may be inspected for history but **must not** be presented as current.
- `fields`: optional `FieldSummary` per spatial/time field: `unit`, `min`, `max`, `argmin`/`argmax` (node/position/time), `samples`, plus for structural fields `undeformed` coordinates, `displacement` vectors, `deformed` coordinates, and an explicit `display_scale` (labeled as visualization magnification, never physical deformation).
- `disclaimer`: `"Engineering calculation for stated assumptions only; validation tier does not constitute safety certification."`

Failures return `SolverError` with a stable `FailureCode`:
`INVALID_INPUT`, `UNITS_MISMATCH`, `OUT_OF_RANGE`, `UNSUPPORTED_CAPABILITY`, `SOLVER_UNAVAILABLE`, `MESH_INVALID`, `SINGULAR_SYSTEM`, `NOT_CONVERGED`, `CANCELLED`, `STALE_REVISION`, `RESOURCE_LIMIT`, `JOB_NOT_FOUND`, `OUTPUT_VALIDATION_FAILED`, `ADAPTER_PROTOCOL_ERROR`.
No failure path returns `success=True`, `converged=True`, or plausible-looking placeholder numbers.

## 4. Validation tiers (WP4, aligned with `VALIDATION_FRAMEWORK.md`)

| Tier | Name | Evidence required |
|---|---|---|
| 1 | `contract_unit` | Schemas, SI conversions, bounds, deterministic formulas, error codes, serialization round-trip |
| 2 | `analytical_benchmark` | Closed-form comparison within fixture-specific tolerance |
| 3 | `reference_benchmark` | Cited published constant/standard correlation or independent solver (`scipy.linalg.eigh`, `scipy.integrate.solve_ivp` DOP853, `numpy.linalg.solve`, vendored C++ Eigen MNA/FEA) with recorded versions & conditions |
| 4 | `convergence_robustness` | Mesh/time-step refinement with observed order of accuracy + conservation + invalid/singular input robustness |
| 5 | `integration` | Immutable snapshot → async job manager → persistence → result freshness/invalidation path |
| 6 | `ui_acceptance` | Real supported app UI workflow (blocked until Plan 00/01 shell & concurrent UI edits settle) |
| 7 | `operational_profile` | Measured peak RSS / wall time / cancellation latency on 2-CPU, 3.8 GiB sandbox within `RESOURCE_BUDGET.md` guardrails |

Passing Tiers 1–5/7 does **not** imply Tier 6 and never implies regulatory/safety certification.

## 5. Tolerance policy

All floating comparisons use `abs(actual - expected) <= max(abs_tol, rel_tol * abs(expected))`, stored per fixture as `ToleranceSpec(abs_tol, rel_tol, rationale)`:

- **Deterministic arithmetic (MEC-01 gear ratio/power, MEC-03 Hooke law, ELEC-01 analytic divider):** `rel_tol = 1e-9` (gearbox fixture per framework; IEEE-754 double accumulation margin for short sums).
- **Direct linear solves (ELEC-01 MNA bridge, THM-01 steady 1D FV with linear exact solution):** `rel_tol = 1e-8` to `1e-7` for nodal unknowns (conditioned tridiagonal/small dense systems); KCL/energy residual checked against scale-aware `abs_tol`.
- **RK4 time integration (MEC-04 free fall / pendulum, spring-mass):** tolerance derived from `O(dt^4)` global truncation error at the requested `dt`, plus a refinement study `dt, dt/2, dt/4` verifying observed order `p ≈ 4` (accept `3.5 <= p <= 4.5` away from roundoff floor). Semi-implicit Euler is benchmarked separately as `O(dt)` (`0.8 <= p <= 1.2`), never conflated with RK4.
- **Discretized FEA/FV (MEC-02 beam FE static/modal, THM-01 fin FV, C++ Tet4):** tolerance at a given mesh derives from the measured discretization error curve, not copied from arithmetic tests. Hermite beam modal frequencies converge `O(h^4)` (`p ≈ 4`); 2nd-order FV fin temperature converges `O(h^2)` (`p ≈ 2`); CST Tet4 cantilever tip deflection converges slowly with shear locking (`p < 1` for coarse aspect ratios) and must report locking warnings rather than claim beam-theory accuracy on coarse meshes.
- **Empirical correlations (FLU-01 Blasius/Colebrook):** algebraic residual of the correlation itself is checked tightly (`< 1e-10`), while **physical model uncertainty** (e.g. Blasius ±~5% vs Nikuradse data, transition regime `2300 < Re < 4000`) is declared separately as a limitation/warning — numerical precision is not physical accuracy.

## 6. Async job lifecycle (WP3)

`submit(immutable_snapshot, source_revision)`
→ `validate_schema_and_units`
→ `resource_gate` (default ≤ 2 CPU workers; estimated peak RSS must preserve ≥ 30% of physical RAM; scratch disk checked against free space)
→ `PENDING` → `RUNNING` (cooperative `CancellationToken` + monotonic progress `0.0..1.0` checked inside time-stepping / eigenvalue / iterative loops)
→ `output_quality_gate` (finite values, residual/conservation checks, converged flag)
→ `SUCCEEDED` | `FAILED` | `CANCELLED` (or `INTERRUPTED` on recovery of persisted non-terminal jobs after restart).

- Inputs are persisted atomically (`write temp + fsync + os.replace`) before enqueueing.
- `cancel(job_id)` is idempotent, non-blocking for the caller, and never mutates source project data.
- Every completion records `source_revision`; `get_result(job_id, current_revision=...)` marks `validity = stale` and refuses `attach_as_current` when revisions differ.
- Cancellation and restart leave all persisted job records valid JSON and never turn interrupted jobs into successes.
