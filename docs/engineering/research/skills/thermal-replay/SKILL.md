---
name: thermal-replay
description: Check a persisted Forge temperature field against a steady fin solution, diagnose stale or truncated results and assess a reduced predictor on held-out cases.
---

# SKL-0010 · Replay a thermal fin

Use this when a new steady thermal path, revision cache or reduced model may change a field. The reference covers constant conductivity and cross section, uniform side convection, a prescribed base and an insulated tip. Exclude radiating or transient fins, temperature-dependent properties, nonzero generation and safety decisions. Treat the fixture properties as assumed values.

Read [the cases](../../trials/thermal/cases.json), [the source review](../../trials/thermal/src.json) and [the Forge solver](../../../../../ai_service/solvers/thermal.py). Run from repository root in the isolated Python 3.12 [research environment](../../requirements.txt) with a writable temporary directory. Never point the trial at a live job directory.

## Worked example

1. Freeze the solver ID, source revision and inputs. Use length 0.1 m along positive x, area 0.0001 m², perimeter 0.04 m, conductivity 20 W/(m·K), base 360 K and ambient 300 K. Set side convection to 83 W/(m²·K). Positive power enters at the base.
2. With m = √(hP/(kA)), independently predict tip temperature 300 + 60/cosh(mL) K and input power 60 kAm tanh(mL) W. Expect 302.039883897 K and 4.886345272 W. At zero convection the entire fin must reach 360 K with zero input.
3. Run the code below. EXP-0211 compares every temperature sample after job shutdown and reopen. EXP-0212 fits nine finite-volume profiles before predicting five other coefficients. The focused tests also check the zero-loss limit and disable the reference during prediction.

```sh
git rev-parse HEAD
python -B -m docs.engineering.research.trials.run EXP-0211
python -B -m docs.engineering.research.trials.run EXP-0212
python -B -m unittest docs.engineering.research.trials.thermal.checks
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B -m docs.engineering.research.trials.thermal.benchmark
```

4. Compare the 400-element field to the spatial integrator. Require maximum error below 0.0002 K, base power difference below 0.0001 W and absolute imbalance below 10⁻⁸ W. Check that halving spacing on 25 through 400 elements gives order between 1.95 and 2.05 each time.
5. Challenge the job with an obsolete revision. Require STALE_REVISION. Reject a successful integration that stops at the halfway point. Removing all thermal anchors must yield SINGULAR_SYSTEM. Hold any result lacking the original grid, unit, inputs or provenance.
6. For the reduced predictor require an unseen-case error below 0.1 K, relative energy imbalance below 0.001, rejection outside 5–85 W/(m²·K) and failure of the one-mode control. Compare total time for 1,000 queries including fitting. Require at least twice the speed of the fastest applicable direct method before recommending adoption. Here the closed form wins.

## Failure handling and evidence

Check the order of the descending integrator coordinates, the sign of the spatial derivative, the exclusion of the fixed base from the fitted basis and the half-cell contribution to heat flow. A correct tip value alone can hide a bad field. Restore the pinned environment when file checks differ. Recompute in a fresh spool after a revision change. Retain raw fields, error by mesh, held-out coefficients, failure codes, timings, thread limits and the reviewed build identity. Route unresolved job or publication behavior to the owner of ARC-SOLVER-001 or ARC-RESULTS-001. See [the measured example](../../trials/thermal/README.md) for the comparison limits.
