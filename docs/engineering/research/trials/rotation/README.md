# W37 · Axial rotor and estimator controls

The [fixtures](cases.json) pair annual cases with [methods](algorithms.json), assumptions, units, tolerances and refusal cases. The [runner](run.py) uses existing Forge solvers on synthetic inputs. It publishes no machine or telemetry records. Follow the [worked procedure](../../skills/rotor-balance/SKILL.md) in the [research environment](../../README.md#reproduce-the-comparisons). From the repository root, replay a single control with its stable ID.

```sh
python -B -m docs.engineering.research.trials.revalidate EXP-0251
```

## Model and source boundary

The [Modelica inertia equations](https://github.com/modelica/ModelicaStandardLibrary/blob/7ac7a113d1dc96042e0e3d62db8d1c24093a5d99/Modelica/Mechanics/Rotational/Components/Inertia.mo#L18-L23) sum both flange torques. At the [constant torque source](https://github.com/modelica/ModelicaStandardLibrary/blob/7ac7a113d1dc96042e0e3d62db8d1c24093a5d99/Modelica/Mechanics/Rotational/Sources/ConstantTorque.mo#L10-L13) the connector reaction has the opposite sign. Apply the drive once to the free shaft. The coupled example in the EXP-0251 source review demonstrates component use with a gear and spring. The free-rotor numerical reference comes from integrating constant acceleration analytically. No Modelica runtime ran here. Review the pinned BSD-3-Clause license before source reuse and preserve notices, conditions, disclaimer and non-endorsement terms.

[SRC-1058 and SRC-1201](src.json) document MuJoCo dynamics and FilterPy estimator implementations at R2. The comparisons below use [Forge time integration](../../../../../ai_service/solvers/dynamics.py) and [linear algebra](../../../../../ai_service/solvers/linalg.py). Neither upstream package was run. Seven named adapters have prototype IDs. EXP-0254 and EXP-0259 remain separate diagnostics.

## Observed checks

| Experiment | Annual case | Signal and counterexample |
| --- | --- | --- |
| EXP-0251 | W37-11 | At 3 s the free rotor reached 12 rad/s and 18 rad. Applied work and kinetic energy were 36 J. Zero inertia and an energy tag failed. |
| EXP-0252 | W37-09 | The fitted decay rate was 0.69314718 s⁻¹. The 32-step prediction was 12.500000016 rad/s. A zero or reversed final speed invalidated the segment. |
| EXP-0253 | W37-12 | Independent estimates 10 and 14 m/s with variances 3 and 1 (m/s)² gave 13 m/s and 0.75 (m/s)². Zero variances failed. |
| EXP-0254 | W37-13 | A residual of 6 at variance 4 scored 9, above the fixture gate of 6.63. The state stayed unchanged. An indefinite covariance failed. |
| EXP-0255 | W37-14 | Two angle observations exposed both states and gave 3 rad/s. Speed alone left the initial angle hidden, rank 1. |
| EXP-0256 | W37-17 | Singular values 5 and 0 exposed rank 1. Two distinct parameter vectors matched. |
| EXP-0257 | W37-19 | Replaying a late correction produced 19.3 rad and 13 rad/s. Wrong-model and too-late checkpoints failed. |
| EXP-0258 | W37-04 | Removing 0.1 cross-axis coupling from readings 2.3 and 3 gave 2 and 3 m/s². Singular coupling failed. |
| EXP-0259 | W37-16 | Three coincident samples gave zero bias and RMSE √(2/3). Duplicate times and empty overlap failed. |

Keep solver outputs separate from observed samples under ARC-TWIN-001. Require the model revision, time grid, sample phase and units when accepting a checkpoint. These small controls establish no sensor calibration, statistical tuning, hard real-time performance or measured plant agreement. Traced Python allocations exclude native memory.
