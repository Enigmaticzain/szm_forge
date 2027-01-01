# A steady fin through the Forge job queue

**Use the closed form for this geometry.** The four-mode predictor met the temperature and energy targets on five unseen convection coefficients. Including training, it took about 3.3 times as long as the direct formula for 1,000 queries on this CPU. An accurate low-dimensional representation alone does not establish a performance advantage.

[Worked skill](../../skills/thermal-replay/SKILL.md) · [Inputs and acceptance](cases.json) · [Algorithms](algorithms.json) · [Source and rights](src.json) · [Runner](run.py) · [Tests](checks.py)

## Reproduce offline

Use the isolated Python 3.12 [research requirements](../../requirements.txt) and run from the repository root. No GPU, network, physical instrument or live project is needed. The queue writes to a disposable local directory.

```sh
python -B -m docs.engineering.research.trials.run EXP-0211
python -B -m docs.engineering.research.trials.run EXP-0212
python -B -m unittest docs.engineering.research.trials.thermal.checks
PYTHONPATH=ai_service python -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_solvers.py ai_service/tests/test_plan04_jobs.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B -m docs.engineering.research.trials.thermal.benchmark
```

The six focused tests and 22 existing solver and job tests passed in the isolated research environment. Runtime comparison verifies SciPy 1.17.0, its release revision and five installed integration module blobs against [SRC-0202](src.json). This release differs from both the earlier development snapshot and the [AI service base requirements](../../../../../ai_service/requirements/base.txt). No production dependency change is proposed. These checks establish file identity for the listed modules. Before packaging, review the full wheel, the BSD conditions, DOP notices and native library obligations separately.

## EXP-0211 and PRT-0211 · Three checks of a single fin

On Forge baseline [21107cdf](https://github.com/Enigmaticzain/szm_forge/tree/21107cdfdc828a4e18b827585cb2d56a4f19cf17), submit a 400-element case to [JobManager](../../../../../ai_service/solvers/jobs.py) using [the steady thermal solver](../../../../../ai_service/solvers/thermal.py). Shut down the queue, reopen it and request the result with an altered source revision. Require STALE_REVISION. Retrieve with the original revision and check solver identity, normalized inputs, field coordinates in metres, temperatures in kelvin, power in watts and conservation. The [architecture review](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/capabilities.json) identifies ARC-SOLVER-001 and ARC-RESULTS-001 as the lifecycle and publication boundaries. This trial uses the existing application queue. The architecture branch's experimental jobs and dependency graph remain outside the comparison. R4 applies only to this SciPy comparison at the existing result boundary.

The coordinate x increases from the 360 K base to the insulated tip at L = 0.1 m. The uniform cross section has area A = 0.0001 m² and perimeter P = 0.04 m. Conductivity k = 20 W/(m·K), ambient temperature Ta = 300 K and side coefficient h = 83 W/(m²·K) are synthetic assumptions. There is no volumetric source or radiation. Positive heat enters at the base.

- **Analytical control.** For θ = T − Ta, kA θ″ = hP θ. With m = √(hP/(kA)), θ(x) = 60 cosh(m(L−x))/cosh(mL). The base heat rate is 60 kAm tanh(mL) W.
- **Adaptive spatial integration.** ALG-0211 integrates u″ = (mL)²u from s = x/L = 1 down to zero, starting at u = 1, u′ = 0. The [SciPy integrator](https://github.com/scipy/scipy/blob/8c75ae75176236f233824e9a0483c26a69e6dfec/scipy/integrate/_ivp/ivp.py#L161) uses DOP853 with relative tolerance 10⁻¹² and absolute tolerance 10⁻¹³. Recover θ = 60u/u(0) and Q = −60 kA u′(0)/(L u(0)). A terminal event at s = 0.5 reports success but leaves the profile incomplete. Reject it and check endpoint and sample count. The scaling relies on homogeneous linear equations.
- **Finite volumes.** Compare the full numerical field against the independent profile at each mesh size. A heat balance includes both end half-cells. With no convection and both ends insulated the unanchored problem must fail with SINGULAR_SYSTEM.

| Elements | Maximum absolute profile error (K) | Forge base power (W) |
|---:|---:|---:|
| 25 | 0.02466171 | 4.90251549 |
| 50 | 0.00617654 | 4.89039288 |
| 100 | 0.00154592 | 4.88735749 |
| 200 | 0.00038652 | 4.88659835 |
| 400 | 0.00009663 | 4.88640854 |

The tip was 302.039883897 K and base power 4.886345272 W by spatial integration. Both agreed with the analytical solution within 10⁻⁹ in their respective units. Minimum observed log₂(error ratio) was 1.9974. The largest reported absolute imbalance across the five grids was below 7 × 10⁻¹¹ W. A Simpson integration of the side flux independently checks the heat rate. These observations describe numerical error for the specified fixture. Measurement uncertainty and real material validity are unknown.

## EXP-0212 · Prediction before comparison

The [earlier projection study](../../guides/advanced.md) required the full test profile to obtain coefficients. ALG-0212 fits nine 100-element profiles with h from 5 to 85 in steps of 10 W/(m²·K). Remove the fixed base, subtract 360 K and retain four left singular vectors V. Form conductive and side-loss matrices once from successive differences of V and nodal side areas. For a query solve the four projected equations in [algorithms.json](algorithms.json) with h as the only parameter. Restore the base exactly. A test disables the analytical routine during fitting and prediction and blocks further full solves on the training registry.

| Held-out h (W/(m²·K)) | Maximum absolute error (K) | Relative energy imbalance |
|---:|---:|---:|
| 7 | 0.00020520 | 5.97 × 10⁻⁶ |
| 27 | 0.00062073 | 1.74 × 10⁻⁶ |
| 47 | 0.00093975 | 2.72 × 10⁻⁶ |
| 67 | 0.00125906 | 2.20 × 10⁻⁶ |
| 83 | 0.00154588 | 4.13 × 10⁻⁷ |

Compute imbalance as absolute net power divided by incoming power. A single mode missed by up to 3.446 K. A request for h = 86 was refused. The benchmark samples 1,000 equally spaced interior points with three method orders and includes setup, fitting and reconstruction. Recorded wall times in milliseconds on Linux x86-64, Python 3.12.14 and NumPy 2.3.5 with one BLAS thread were as follows.

| Method | Trial 1 | Trial 2 | Trial 3 | Median |
|---|---:|---:|---:|---:|
| Analytical | 8.44 | 18.96 | 5.91 | 8.44 |
| Four modes | 63.84 | 23.48 | 28.22 | 28.22 |
| Forge synchronous registry | 426.43 | 358.63 | 482.12 | 426.43 |

The registry also builds and checks result metadata. The other methods produce temperature arrays only. Timing is descriptive and excluded from numerical pass criteria. Reject deployment for this example because the model misses the earlier 2× speed target against the fastest applicable direct baseline. Refit and independently test any geometry, material or boundary change. No claim about a laptop, speedup on arbitrary models or physical validation follows.
