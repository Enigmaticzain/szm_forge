# Advanced research · What would justify the next trial?

**Prefer the direct formula for the uniform fin.** The earlier projection study below measures representation error. The [follow-up trial](../trials/thermal/README.md) predicted five held-out profiles with 0.001546 K maximum error. At 1,000 queries the reduced method including setup took about 3.3 times as long as the closed form. Recheck on a more expensive geometry before proposing an accelerator. See the [implementation and test reviews](../registry/expansion.json) for alternative methods.

These are research recommendations for the [existing leads](../registry/leads.json). Source and test inspection establish what the APIs implement. Only the local Forge and NumPy experiment below was executed for this comparison. No external candidate package, pretrained weights or publication benchmark was reproduced. The budgets and thresholds are proposed limits for screening, with no spending commitment. Recheck pinned terms and dependencies before installation. Keep generated observations and predictions outside shared solvers.

## Adopt now · An analytic control for automated validation

The [existing benchmark evaluator](../../../../ai_service/solvers/benchmarks/fixtures.py) compares the full profile and base heat rate. Use [Forge's fin solution](../../../../ai_service/solvers/thermal.py) for constant conductivity 20 W/(m·K), length 0.1 m, cross section 0.0001 m², perimeter 0.04 m, insulated tip, base 360 K and ambient 300 K. Only the side convection coefficient varies in W/(m²·K). No purchased data or accelerator is needed. Run from the repository root with the [research dependencies](../requirements.txt).

```sh
python -B - <<'PY'
import numpy as np
from ai_service.solvers.thermal import fin_exact_temperatures

x = np.linspace(0, .1, 101)
def fields(h):
    return np.array([fin_exact_temperatures(x, .1, 20., 1e-4, .04, v, 360., 300.)
                     for v in h]).T - 300.

train = fields(range(5, 86, 10))
test = fields(range(10, 81, 10))
assert np.allclose(fields([0]), 60.) and np.allclose(test[0], 60.)
assert np.all(np.diff(test, axis=0) <= 0)
U, _, _ = np.linalg.svd(train, full_matrices=False)
for r in (1, 2, 3, 4):
    B = U[:, :r]
    error = np.max(np.abs(test - B @ (B.T @ test)))
    print(r, round(float(error), 6))
PY
```

Nine training columns define the unweighted Euclidean basis. Each test column is an interpolating case at an unseen convection coefficient. The maximum absolute node errors in K were 18.436385, 2.130887, 0.078179 and 0.002315 in rank order. Projection uses the exact test solution to obtain coefficients. Even perfect compression would leave the prediction problem unsolved. Repeat this small CPU control before a trial. Stop on a failed base temperature, zero-loss limit or monotonicity check. Keep changes of geometry, boundary type and material outside this benchmark.

## Prototype soon · pyMOR for repeated parameter sweeps

[SRC-1050 · pod](https://github.com/pymor/pymor/blob/e043fc7de0a2e5114b4e222fb581363bd1376c57/src/pymor/algorithms/pod.py#L18-L96) accepts a vector array and optional inner product, truncates singular modes and checks orthogonality. The [upstream test](https://github.com/pymor/pymor/blob/e043fc7de0a2e5114b4e222fb581363bd1376c57/src/pymortests/algorithms/pod.py#L22-L38) checks the Gram matrix and excludes near-zero vectors. Check zero excess temperature separately. The [BSD-2-Clause terms](https://github.com/pymor/pymor/blob/e043fc7de0a2e5114b4e222fb581363bd1376c57/LICENSE.txt) require notices and disclaimer retention.

Allow one engineer-day and one CPU-hour. Reproduce the projection first. For prediction, first subtract the fixed base temperature from each training profile so the deviation vanishes there. Fit a new four-mode basis on these deviations, freeze it and project the finite-volume equations for all free nodes onto it. Precompute the constant and convection-dependent operators. Solve for coefficients using only the requested convection coefficient. Reserve fresh values 7, 27, 47, 67 and 83 for blind comparison with both the analytic profile and the full finite-volume solution. Require every node within 0.1 K of the exact solution, heat imbalance below 0.1% of input heat and at least 2× total speedup over the fastest applicable direct baseline at 1,000 queries. Charge training and reconstruction time. Stop if one condition fails. A cheap analytic solution may already win.

## Research during 2027 · BoTorch for noisy measurements

[SRC-1046 · qLogNoisyExpectedImprovement](https://github.com/meta-pytorch/botorch/blob/d9b087f50b8b7ce95634857e7ca91ce9b0e0edfe/botorch/acquisition/logei.py#L258-L315) draws jointly from a posterior over candidate and observed points. The [mock posterior test](https://github.com/meta-pytorch/botorch/blob/d9b087f50b8b7ce95634857e7ca91ce9b0e0edfe/test/acquisition/test_logei.py#L309-L340) checks a known improvement. Engineering calibration remains open. Retain [MIT notices](https://github.com/meta-pytorch/botorch/blob/d9b087f50b8b7ce95634857e7ca91ce9b0e0edfe/LICENSE).

Spend at most two engineer-days and two CPU-hours to test fewer evaluations. For a synthetic inverse problem maximize negative squared tip-temperature error against the exact case at 47 W/(m²·K), adding seeded Gaussian noise of standard deviation 0.2 K to each tip reading before scoring. Search integers 5–85. Compare 20 paired seeds using identical four initial points and twelve further observations per method against uniform sampling without replacement. Rescore selected designs with the noiseless model, log actual trials and distinguish the best recommendation from the last observation as discussed in [the optimization review](numerics.md). Continue only with at least 25% lower median absolute tip error and a win on at least 15 seeds. Stop if a direct monotone inversion reaches the same accuracy more cheaply. An acquisition score supplies no reliability guarantee.

## Monitor · NeuralOperator for regular-grid fields

[SRC-1055 · FNO](https://github.com/neuraloperator/neuraloperator/blob/a6648eeeb60fe0837f2d7d021517a945a159a0c8/neuralop/models/fno.py#L25-L70) uses spectral convolution on regular grids. The [resolution test](https://github.com/neuraloperator/neuraloperator/blob/a6648eeeb60fe0837f2d7d021517a945a159a0c8/neuralop/models/tests/test_fno.py#L97-L132) verifies output shape on random inputs. It gives no error bound on heat flux or arbitrary CAD meshes. Preserve [MIT notices](https://github.com/neuraloperator/neuraloperator/blob/a6648eeeb60fe0837f2d7d021517a945a159a0c8/LICENSE).

Defer training while the direct and reduced models suffice. Reopen for a costly field problem with independently checked data. A screening trial could use 256 generated fields with varying spatial heat sources, split by source shape into 192 training, 32 validation and 32 blind fields. Freeze the split before training. Cap at two engineer-days and two GPU-hours on one available accelerator. Compare with a reduced predictor at equal total cost. Stop on any boundary violation over 0.1 K, energy imbalance over 0.1% of input heat or failure to halve blind maximum temperature error at equal cost. A pass warrants a second mesh study only.

## Reject · Differentiating through discrete CAD choices

[SRC-1053 · JAX grad](https://github.com/jax-ml/jax/blob/7f1f22d57bb7423f282fad741346a0c2ea528943/jax/_src/api.py#L408-L438) expects a scalar objective and inexact argument types. Opting into integer inputs gives a trivial tangent space. [Scalar-output tests](https://github.com/jax-ml/jax/blob/7f1f22d57bb7423f282fad741346a0c2ea528943/tests/api_test.py#L1932-L1946) exercise this boundary on the output side. Keep integer counts, topology switches and failed rebuilds outside a gradient step. Allocate zero training budget to this route.

For a separate smooth sensitivity trial, allow half a day and ten CPU-minutes under [Apache-2.0](https://github.com/jax-ml/jax/blob/7f1f22d57bb7423f282fad741346a0c2ea528943/LICENSE). At fixed heat rate Q, area A and length L compare the float64 derivative of QL/(kA) with −QL/(Ak²) and centered differences at k = 10, 20 and 40 W/(m·K), using a relative step of 0.00001. Require relative error below 0.000001 for every nonzero derivative and reject k ≤ 0 before differentiation. Only then investigate a continuous shape parameter at fixed topology. This check cannot justify gradients across a feature insertion.
