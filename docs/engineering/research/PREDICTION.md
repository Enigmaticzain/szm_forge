# JEPA, simulation and digital twins

[Task index](../TECHNOLOGIES.md) · [Source register](REGISTER.md) · [Replay the numerical controls](EVIDENCE.md)

## Start with what the machine can tell you

A camera tracks two gears. At a fixed 100 rad/s input, a 20-tooth driver and an external 40-tooth driven gear give −50 rad/s at the output. In [the Forge calculation](../../../ai_service/solvers/mechanics.py), 1 N·m and 3 N·m input torques give **the same shaft speeds**. With efficiency assumed at 90%, they imply 10 W and 30 W lost respectively. Motion alone cannot distinguish those loads in this fixture. The loss calculation needs input torque and an efficiency basis. Temperature further requires a thermal model and boundary conditions.

This determines the most useful role for a learned video representation. Use it to find which part of a recording deserves inspection, track motion through occlusion or rank similar operating phases. Ask the evidence store for speed, torque, timestamps and calibration. Pass explicit values into the checked solver. Keep observed, assumed, predicted and calculated channels distinct.

## Which JEPA fits

Joint-embedding predictive architectures learn to predict a representation of missing or future observations from available context. They can reuse unlabeled video. A useful representation still needs a downstream task, evaluation labels and a comparison against a simpler method.

| Approach | Published evidence and rights | Forge decision |
|---|---|---|
| [I-JEPA](https://arxiv.org/abs/2301.08243) | Predicts masked image-region representations. The inspected [implementation](REGISTER.md#restricted-references) is CC BY-NC 4.0. | Read for method background. Exclude the code from the commercial path. |
| [V-JEPA 2](https://arxiv.org/abs/2506.09985) | The paper reports over one million hours of video for pretraining. Under 62 hours refers to later robot adaptation for 2-AC. The [code](REGISTER.md#machine-vision-and-predictive-models) is mostly MIT, with named Apache files. | Reuse a frozen [specific encoder](REGISTER.md#model-cards-and-storage) if approved. No attempt to reproduce foundation pretraining. Its features do not supply an action model. |
| [V-JEPA 2.1](https://arxiv.org/abs/2603.14482) | The 2026 work emphasizes dense spatial and temporal features. Published depth and interaction results concern other benchmarks. | Consider for localized evidence such as a moving linkage partly behind a guard. Verify the chosen checkpoint independently. Hold if rights, resolution or memory are unclear. |
| [LeJEPA](https://arxiv.org/abs/2511.08544) | Pairs predictive learning with a distribution regularizer to discourage collapse. The inspected implementation carries CC BY-NC 4.0. | Method reference only. Check imported packages even when a wrapper has permissive terms. |
| [LeWorldModel](https://arxiv.org/abs/2603.19312) | The authors report a roughly 15M-parameter, action-conditioned model trained on a single GPU for their control tasks. The inspected code is MIT. | A later small-scale control experiment with known actions. Audit environments, data and transitive dependencies separately. No timing transfer to Forge. |

### First video trial

**Question.** Can we detect a stopped follower or an interval of unexpected speed change more reliably when the visual marker is briefly occluded? The intended output is a ranked interval with evidence and uncertainty. It never commands a machine.

1. For [telemetry replay](../../../agent_plans/sets/45/45.003.md) and [alignment](../../../agent_plans/sets/40/40.002.md), start with authorized simulated clips. Record project hash, joint ID, commanded rate, actual angular history, frame time, camera transform, lighting and occlusion. A simulated fault is a test intervention. Physical validity needs separately authorized recordings with synchronized ground truth.
2. Use a proposed pilot of 12 independent trajectories across three mechanisms, four runs each. Hold out an entire mechanism in rotation. Keep all crops, neighboring windows, speed variants and renders of each originating trajectory together. Hold out a camera view and a lighting condition. Report per-run results. Expand before making general claims.
3. Compare a constant-speed extrapolator, calibrated OpenCV marker tracking, frozen DINOv2-small frame features plus temporal differences and a frozen V-JEPA 2 clip encoder. Fit the same small regularized readout where applicable. Align temporal coverage, preprocessing budget and decision latency. For live prediction disallow every frame after decision time. Never give a baseline future context through interpolation.
4. Cache only permitted features with keys for source hash, sampling rate, crop, encoder revision and preprocessing. Example storage for 10,000 pooled vectors of 768 FP16 values is about 14.6 MiB. Token grids multiply this by the retained token count. Start with pooled vectors, measure, then delete derived caches when consent or revisions change.
5. Compare event precision and recall, false alerts per operating hour, angular error against encoder ground truth, detection delay, peak memory and total preprocessing time. Set the false-alert budget before looking at results. Require better held-out recall at the same budget and usable delay. Report misses under complete occlusion, dropped frames, repetitive teeth and speed aliasing. Return “insufficient evidence” when observations are ambiguous.
6. Shuffle the frame order, mask the moving region and vary only the background. If performance survives motion removal, investigate shortcuts. Disable the branch if it adds no consistent benefit over markers. A successful clip trial supports triage on that distribution only.

**Later action study.** In a simulated, bounded joint, store state, applied action, timestamps and next state. Compare a known kinematic predictor, a linear state-space baseline and LeWorldModel at 1, 5 and 20 steps. Shuffle the actions as a control. Score rollout drift, limit violations, speed and error on unseen action sequences. A learned ranking can nominate simulated candidates. Replay any selected sequence with the reference solver. Keep hardware output disabled.

## Reduce solver calls before training a surrogate

| Shape of the problem | First experiment | Reject or escalate when |
|---|---|---|
| Same inputs, repeated jobs | Canonicalize quantities once. Key cached results by geometry and material revisions, boundary conditions, solver build, tolerances, mesh, seed and fidelity. Preserve validity and evidence links. | Changing a source, precision or unit interpretation hits a stale result. Never cache a failed or cancelled result as valid. |
| One monotone threshold | For integers use a proven monotone predicate and binary search. For a continuous sign-changing bracket try [Brent's method](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html). | Discontinuities, multiple feasible islands or missing brackets require explicit exploration. See the [thermal control](EVIDENCE.md#thermal-threshold). |
| Many loads on one linear system | Reuse a [factorization](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.factorized.html) only when the coefficient matrix is unchanged. | Boundary conditions, topology, temperature-dependent material or nonlinear contact change the operator. Reassemble and compare residuals. |
| Many integer design choices | Use exact counts or [CP-SAT](https://developers.google.com/optimization/cp/cp_solver) to remove impossible combinations. Keep integer scaling explicit. | Rounding changes feasibility. Replay boundary cases using original units. |
| Many expensive continuous variables | Screen variables with Morris, then compare seeded [Sobol samples](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.qmc.Sobol.html), Optuna and [BoTorch](https://botorch.org/docs/overview). | If optimizer overhead exceeds saved solves, retain the simpler design. Preserve invalid cases and uncertainty. |
| Many solves across related fields | Compare interpolation and a reduced basis against a neural operator. | New geometry classes, new contacts, unsupported boundary types or high residuals trigger the original solver. |

### Gearbox optimization with evidence

[51.001](../../../agent_plans/sets/51/51.001.md) asks for physical optimization. [The current optimization module](../../../ai_service/engines/optimization_engine.py#L53) exposes an objective callback. Its Optuna history still constructs stress and mass using formulas and [returns the last entry](../../../ai_service/engines/optimization_engine.py#L89). Passing a real objective alone would leave those displayed quantities ungrounded. Recheck the path at the issued SHA.

- Start with the 20/40 relation above. Enumerate driver and driven tooth counts in a small authorized range. Apply ratio constraints exactly. Require center distance, module and envelope inputs before filtering by fit. Require a separate stiffness or stress model for those claims.
- Persist each trial's input hash, solver ID, returned values and units, feasibility, warnings, elapsed time and failed status. Use the recorded best feasible trial or [Pareto set](../../../agent_plans/sets/52/52.002.md). Force the last trial to be inferior to reveal selection errors. Vary an assumed efficiency and label its provenance.
- Proposed comparison for costlier candidates with continuous parameters, use the same eight initial points, 24 additional calls per method and three seeds. Count every failed job. For discrete spaces first establish the exact best feasible value on a small grid. Compare regret to that reference, time to first feasible result and total time. Re-solve the winner outside the optimizer. A solver disagreement or an unsupported quantity blocks promotion.
- [Thermal coupling](../../../agent_plans/sets/34/34.003.md) needs an explicit allocation of each power loss to a thermal region. Confirm that the sum matches the available loss. A 30 W total cannot by itself assign temperatures or heat partitions.

### When field learning earns its cost

For a duct study, [the pipe solver](../../../ai_service/solvers/fluids.py) is a scope-limited pressure-loss reference. It cannot provide labels for arbitrary three-dimensional flow fields. Use a qualified field solver on documented geometry, boundary conditions and a mesh-refinement series. Preserve failed convergence and reserve entire geometry families and Reynolds-number ranges. Reserve an independent measurement set for physical validation.

1. Compare a scalar baseline against ridge and LightGBM for pressure drop. For a fixed mesh form a snapshot matrix, subtract the training mean and use a truncated [SVD](https://numpy.org/doc/stable/reference/generated/numpy.linalg.svd.html) or pyMOR reduced basis. Choose rank on development data. Reconstruct held-out fields and compare near-wall peaks.
2. Only if this fails at useful scale, trial a [Fourier neural operator](https://arxiv.org/abs/2010.08895) for fixed grids or [GINO](https://arxiv.org/abs/2309.00583) when geometry varies. Compare at the same training designs and physical resolution. Include meshing, transfers and projection. Challenge [unseen boundary conditions](https://arxiv.org/abs/2602.04923) and geometry changes independently.
3. Score integrated pressure loss, relative field error with a small-denominator policy, worst local error, conservation, boundary residuals and ranking of feasible designs. Bind each prediction to its domain, model and training data version. Trigger a full solve at domain edges, on excessive discrepancy or on any finalist. An uncertainty score alone cannot demonstrate accuracy.

**Break-even calculation.** Let preparation cost include *new* reference solves, training and validation. Let the full-solve cost be F, prediction cost P and fraction replayed with a full solve r. The saving per request is (1 − r)F − P. When positive, divide preparation cost by that saving. For an illustrative 12,000 s setup, 60 s solve, 0.2 s prediction and 20% replay, the first whole request count above break-even is 252. If only 50 queries are expected, retain the solver. Recompute after a model-invalidating design change.

## Make twin data reusable

[The telemetry helper](../../../ai_service/telemetry_ws.py) broadcasts JSON. Connect a versioned replay reader to the current evidence path. Preserve sensor serial, calibration version, unit, source time, reception time, machine revision and quality. [MCAP](https://mcap.dev/spec) is a candidate for indexed multi-channel logs. Never equate reception time with sample time. Test clock skew, repeated timestamps, gaps, a dropped sensor and a serial swap.

- For [filter fouling](../../../agent_plans/sets/46/46.006.md), align pressure and flow to a comparable operating point, subtract a calibrated baseline and test [ruptures](https://centre-borelli.github.io/ruptures-docs/) on historical residuals. Hold out whole runs. Compare against a fixed threshold. Report false alarms and delay when a load changes without fouling. Offline segmentation can see future samples.
- For multibody models, start with matched frames in Chrono or MuJoCo and a single reference joint. Benchmark [MuJoCo Warp](https://mujoco.readthedocs.io/en/stable/mjwarp/) or Newton only for repeated trajectories. Compare energy drift and constraints at the same timestep with a refined CPU trace. Time transfers, initialization and failure recovery.
- For an external model, [FMPy](https://fmpy.readthedocs.io/en/latest/) can replay an authorized FMU. Treat its binaries as executable and isolate them. Its inspected source license says BSD-2-Clause, the website says BSD 3-clause and the source lists separate asset terms. Resolve the exact package terms before distribution.
