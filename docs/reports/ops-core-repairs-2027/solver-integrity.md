# Plan 04 result integrity and beam stress refinement

The registered Python workflows now check physical consistency at solve, worker publication and reopen. **Coarse beam equilibrium can still pass while the root stress field fails its accuracy budget.** Consumers of recovered stress must inspect `quality.field_accuracy.recovered_root_stress.accepted`. The flag covers the stated 1D model only.

## Evidence and scope

- Reviewed repair base `a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8`. The solver and adapter sources at the first red test commit matched that base.
- Reviewed research PR 158 at `8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e`. The [fixtures and bounds](https://github.com/Enigmaticzain/szm_forge/blob/8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e/docs/engineering/research/trials/verification/cases.json) and comparison code informed independent local tests. EXP-0241 maps to PRT-0241, ALG-0241 and SKL-0013. EXP-0242 maps to PRT-0242, ALG-0242 and SKL-0014. Both touch ARC-SOLVER-001. No research or planning files changed.
- Tested source `dd9f601a39c21ebd5b75834e2f5b7f533644e5eb`. An isolated Git archive passed **164 tests and 12 subtests**, exit 0, in 11.20 s on Python 3.12.14. The complete checkout passed the same tests. See [return.json](return.json) for the combined repair revision and checks.
- Forge reconstruction and debugging traced registration through the registry, worker files, HTTP service and Python design adapter. Scoped source searches and controlled faulty handlers supplied the call paths and reproductions where a repository graph was unavailable. Fixtures use synthetic loads, local storage and loopback application clients. No equipment, external solvers or private design files were involved.

| Checkpoint | Measured outcome |
| --- | --- |
| `d3ed4d6d1` | 41 expected failures in `test_plan04_integrity.py`, exit 1. Includes incorrect outputs, missing evidence, missing field acceptance and a wrong result with a matching digest. |
| `8ccbccd43` | Added the field budget and refinement, corrected units, shear displacement and mesh count. |
| `511a425a3` | Registered checks implemented. Two additional opposing-load failures remained in the full selection, with 149 tests and 12 subtests passing. |
| `9c5cd321f` | Corrected span extrema and exercised both signs and both beam theories. The focused integrity and containment selection passed 65 tests. |
| `6c3cb2c71` | Seven new failures and 57 passes in the integrity file. Rebuilt field extrema hid five corrupt histories or mode shapes. The DC residual lacked a physical unit and an altered request still reopened. |
| `dd9f601a3` | Motion and modal checks, DC current residual and original input normalization closed these cases. Existing benchmarks and their negative controls ran unchanged. |

The counts above are results for the named selections at each stage. They overlap. The original controls remain in [test_plan04_integrity.py](../../../ai_service/tests/test_plan04_integrity.py) and [test_plan04_containment.py](../../../ai_service/tests/test_plan04_containment.py).

## Previously reported beam finding

EXP-0241 uses a rectangular cantilever with length 1 m, width 0.02 m, height 0.04 m, Young's modulus 200 GPa and a uniform positive load of 120 N/m. The exact section moment is 60 N m and the nominal root stress is 11,250,000 Pa. The analytical tip is 0.000703125 m. Every mesh passed the nodal and reaction checks. The unchanged acceptance controls require the tip within 1e-12 m, reactions of −120 N and −60 N m within 1e-7 in their units, and successive error ratios of four within 1e-7 relative.

The uniform load produces quartic deflection. The cubic Hermite interpolation preserves the nodal values but its end curvature misses a moment of `q (L/n)² / 12`. For this pure uniform load the relative root stress error is `1 / (6 n²)`. That rate depends on the load, interpolation and recovery method. The earlier API supplied an absolute error with no separate acceptance decision. A caller relying on solver convergence could use an inaccurate stress.

| Elements | Measured recovered stress in Pa | Relative error | Converged before and after | New 0.1% field decision |
| --- | --- | --- | --- | --- |
| 1 | 9,375,000 | 16.666667% | Yes | Reject |
| 2 | 10,781,250 | 4.166667% | Yes | Reject |
| 4 | 11,132,812.500 | 1.041667% | Yes | Reject |
| 8 | 11,220,703.125 | 0.260417% | Yes | Reject |
| 16 | 11,242,675.781 | 0.065104% | Yes | Accept |

The recovered values are unchanged. The new evidence records absolute error in Pa, relative error and limit, acceptance, reference and the proposed next element count. A rejected field carries a warning. A zero reference makes the relative measure undefined and leaves the field unaccepted. The owner must select an absolute error policy for that situation. The 0.1% limit comes from the referenced screening experiment. It cannot qualify materials, safety factors or 3D stress.

`PhysicsSimulationService.refine_beam_root_stress` opts into bounded mesh doubling. Each solve retains its job, input hash and source revision. The fixture took five jobs through 16 elements with five distinct input hashes. A cap of eight returned `NOT_CONVERGED` with four job IDs. A changed revision returned `STALE_REVISION`. Reopening the service preserved the decisions. `POST /simulation/run` returned HTTP 200 for the one- and sixteen-element converged calculations and exposed the respective false and true field decisions. Existing clients using equilibrium can still inspect the coarse solution.

## Additional findings from controlled failures

| Area | Before | Repair and check |
| --- | --- | --- |
| Result publication and reuse | A spring job could report 8,000 N for 1,000 N/m at 0.02 m and reopen with a matching result digest. A request could relabel 0.02 m as 0.02 mm and retain the old SI snapshot. | The expected force is 20 N. Rebuild the normalized input hash from the original fields, check the snapshot, descriptor, method, revision, runtime, dated provenance, units and validation scope, and verify the governing identities. Reopening rejects inconsistent evidence without changing the files. |
| Convergence, mesh and fields | Truthy strings, wrong residual dimensions, changed mesh sizes, missing checks, damaged coordinates and fabricated field acceptance could survive individual producer checks. | Require exact flags, named checks with units, finite residuals, iteration evidence, element and sample counts, extrema and consistent field metadata. Controlled worker faults now produce `OUTPUT_VALIDATION_FAILED` with no result file. |
| Static cantilever | A zero reaction was accepted for a 120 N resultant. A changed stress could leave the remaining output intact. | Check reactions, residuals, clamp, DOFs, full nodal displacement and slope profiles, displayed displacements, root curvature, analytical reference and field decision. The 1D Timoshenko profile previously ended at 0.000703125 m despite a 0.000704295 m scalar. Integrating shear gives 0.000704295 m in both. |
| Opposing beam loads | With −60 N at the tip and +120 N/m, zero root moment was mistaken for zero maximum stress. With −45 N and the same uniform load, the design adapter treated zero tip displacement as zero maximum displacement. | Check the stationary moment and the roots of the displacement derivative across the span. The first case gives 2.8125 MPa and a nominal yield ratio of 80 at 225 MPa. The second gives a 0.030465684 mm Euler–Bernoulli peak. A separate polynomial calculation verifies both load signs and the shear correction. The signed tip and FE root quantities retain their original meaning. |
| Modal beam | Non-numeric frequency samples and an implausible interior mode amplitude could escape collection checks. | Require finite positive ascending frequencies in Hz, reference roots, relative errors, mesh and residual checks. Check the clamped, monotone fundamental shape and unit tip amplitude. |
| Gear train | The 20/60 pair accepted a contradictory claim of two external meshes. A faulty producer could reverse the speed sign. | Count the external stages, compare declared and computed ratios, check direction, torque, powers and loss, and require the assumption warning when efficiency is below one. For +6 rad/s the single external stage yields −2 rad/s. This calculation makes no inference about tooth geometry or clearance. |
| Spring and oscillator | Incorrect static force and inconsistent motion samples could pass. | Check equivalent stiffness including series and parallel combinations, preload, strain energy, dynamic state against the analytical oscillator, damping, elapsed time, dissipated energy and residuals. |
| Free fall and pendulum | Tampered endpoints and large interior excursions could survive. Specific energy scalars lacked the correct unit. | Check sampled times and constant-acceleration motion including the last short semi-implicit step. Check pendulum periods, initial and terminal energy, the potential-energy envelope and the drift budget in J/kg. |
| Thermal | An extracted heat flux produced −100 K. Altered temperatures, extrema and end powers could agree with a success flag. | Require a profile in K above or at absolute zero, boundary conditions, generated and convected powers, and local balances including the half cells at both ends. Replacing an interior value and rebuilding the extrema still fails. |
| DC network | A 12 V source could be reported as 1,000 V. The solver reported an undimensioned residual over mixed voltage and current equations. | Check the submitted topology, voltage drops, resistance laws, source currents, every node's current balance and total power. Report the maximum absolute current imbalance in A. Voltage and current maps declare V and A. |
| Pipe loss | A faulty producer could report 1 Pa or a laminar regime for the rough turbulent trial. | Check regime and correlation range, friction equation residual, velocity, head, loss and power. EXP-0242 yielded Darcy factor 0.025106645888418492, pressure drop 15,063.987533 Pa and loss 59.156141 W. Independent 60-step bisection agrees. Requesting Blasius for this rough wall returns `OUT_OF_RANGE`. |

## Contract and migration notes

[The shared validator](../../../ai_service/solvers/integrity.py) covers all 12 executable built-in descriptors at their listed versions. A test compares coverage against the actual default registry. [Registry](../../../ai_service/solvers/registry.py) handlers receive copies of the normalized inputs. [Job readers and writers](../../../ai_service/solvers/jobs.py) validate the raw wire payload before deserialization can normalize malformed evidence. Field samples are reused in memory. There is no second matrix solve or time integration.

- `beam.cantilever.analytic` adds `max_abs_deflection` in m and uses the span maximum for `max_bending_stress` in Pa. The [1D design adapter](../../../ai_service/simulation_integration.py) converts these to mm and MPa and preserves SI output. `beam.cantilever.fe_static` adds the optional field accuracy map. `beam.cantilever.fe_modal` marks the frequency vectors in Hz.
- `dynamics.pendulum.rk4` declares specific energies in J/kg. `thermal.conduction_1d.steady_fv` marks temperature samples in K. `electrical.mna.dc` marks node voltages in V, branch source currents and KCL residual in A.
- These six descriptors use version 1.0.1. The outer contract remains 1.0.0. Old files stay intact. A different solver definition, unverified job or invalid payload requires rerunning the original inputs at a known current revision. Keep the full prior job store for historical review. No production migration was activated.
- The remaining six built-ins use 1.0.0. Additional checks apply when their current jobs are read. Custom descriptors with their own versions retain responsibility for domain-specific checks. An unloaded custom handler cannot supply new physical verification for its historical jobs.

Most algebraic identities use 1e-12 relative agreement in SI. Cancellation-sensitive checks also use absolute tolerances scaled by the applied loads, powers or initial energies. The static beam allows forward roundoff growth with the fourth power of element count and checks the residual against a stiffness and load scale. Time histories use the declared integration order and step size. These numerical allowances are distinct from the field accuracy criterion. Matching invariants cannot prove uniqueness, calibration or correctness outside the modeled domain. The pendulum energy envelope cannot detect every phase error. The first-mode shape checks cannot prove an eigenvector. Actual design loads, nonlinear response, stress concentrations and material uncertainty still require engineering review.

## Reproduction and cost

Run from the repair checkout with the CAD test dependencies. To reproduce a red stage, export the corresponding revision to a disposable directory. Include `ai_service`, `cad_service`, `experimental/core_engineering`, `tests/core_engineering` and `data/knowledge/materials.json`. An initial export missing the material register produced an HTTP 500 during CAD fixture creation. Restoring that tracked file from the same pin gave the complete passing run. Use just `ai_service/tests/test_plan04_integrity.py` for the first and last red selections.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=.:ai_service
.venv-cad/bin/python -B -m pytest -q --tb=short ai_service/tests/test_plan04*.py tests/core_engineering/test_jobs.py
```

The table shows median CPU microseconds per call across five batches on one runtime. A check reads an already materialized result. The full registry call includes one in-memory validation, solver execution, normalization and result construction. The two columns overlap. Job publication and reopen each repeat validation and add serialization, digest and storage costs outside this timing.

| Synthetic case | Calls per batch | Semantic check in µs | Full registry in µs |
| --- | --- | --- | --- |
| Spring | 1,000 | 2.39 | 30.87 |
| Rough pipe | 500 | 4.43 | 47.92 |
| DC source and resistor | 200 | 14.24 | 90.96 |
| Pendulum | 100 | 196.83 | 714.92 |
| Static beam, 1 element | 200 | 22.34 | 117.02 |
| Static beam, 16 elements | 100 | 66.38 | 354.14 |
| Modal beam, 8 elements | 5 | 24.75 | 5,564.65 |
| Thermal, 1,000 elements | 10 | 1,402.98 | 2,773.72 |
| Thermal, 20,000 elements | 1 | 24,537.02 | 64,686.52 |

Large thermal fields incur a full linear scan for each validation. Measurements exclude file I/O, network latency and contention. Reproduce the timing with the same exported variables.

```sh
.venv-cad/bin/python -B - <<'PY'
from statistics import median
from time import process_time
from timeit import repeat
import platform
from solvers import create_default_registry
from solvers.integrity import validate_physics
from ai_service.tests.test_plan04_integrity import SPRING, UDL, ROD, MODAL, CIRCUIT, PIPE, STATIC, PENDULUM

reg = create_default_registry()
print(platform.python_version())
for sid, data, count in [
    ("mechanism.spring.linear", SPRING, 1000),
    ("fluids.pipe.darcy_weisbach", PIPE, 500),
    ("electrical.mna.dc", CIRCUIT, 200),
    ("dynamics.pendulum.rk4", PENDULUM, 100),
    (STATIC, UDL, 200),
    (STATIC, dict(UDL, element_count=16), 100),
    ("beam.cantilever.fe_modal", MODAL, 5),
    ("thermal.conduction_1d.steady_fv", dict(ROD, element_count=1000), 10),
    ("thermal.conduction_1d.steady_fv", dict(ROD, element_count=20000), 1),
]:
    desc = reg.get_descriptor(sid)
    def run():
        return reg.solve_sync(sid, data)
    r = run().to_dict()
    def check():
        validate_physics(desc, r["input_snapshot"], r["outputs"], r["quality"], r["fields"])
    def measure(fn):
        return round(1e6*median(repeat(fn, number=count, repeat=5, timer=process_time))/count, 2)
    print(sid, data.get("element_count", "-"), count, measure(check), measure(run))
PY
```
