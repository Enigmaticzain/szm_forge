# Independent control cases

Run from the root using the [research environment](../../requirements.txt). See [fixture definitions](cases.json) and [methods](algorithms.json). The initial gear and sketch comparisons use existing application entry points. The other four cases are synthetic controls written for this library. No external model, code from a paper or supplier sample was executed.

```sh
python -B -m docs.engineering.research.trials.run EXP-0231
python -B -m docs.engineering.research.trials.run EXP-0232
python -B -m docs.engineering.research.trials.run EXP-0233
python -B -m docs.engineering.research.trials.run EXP-0234
python -B -m docs.engineering.research.trials.run EXP-0235
python -B -m docs.engineering.research.trials.run EXP-0236
```

## Gear placement and constraint diagnostics

Following [the original interference report](../../guides/design.md), intersect the upward projected sections at fixed installed centers over one driver pitch. The original 20/60 placement peaked at 15.977104 mm². Doubling 32 angular samples changed the observed maximum by 0.000159 mm². Repositioning only the center yielded 0.016138 mm². The 20/59 control peaked at 0.015995 mm². These measurements identify a placement effect. They leave profile approximation and root behavior unresolved. Refine the flank, fillet and phase independently before judging clearance. Neither the declared center distance nor a kinematic gear ratio establishes nonpenetration.

For [the architecture pitch fixture](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/reports/ops-core-architecture-2027/gearbox.json) keep rigid signed ratios separate from contact. Use [SRC-0102](../../registry/design.json) as a public implementation reference for module and pressure angle. Its backlash convention differs from the Forge pair allowance. These references supply no licensed standards tables, material strength or certified tooth profile.

The [sketch example](../../skills/constraint-rank/SKILL.md) shows that a successful HTTP request can return an unsolved model. It also preserves a redundant length that the service did not flag in this fixture. Keep a consistency test in addition to the rank check.

## Material and lifecycle controls

The binary lever rule reproduces a 0.25 mole fraction for one phase and rejects an outside composition. A named grade still needs an authorized thermodynamic database, exact processing history, independently evidenced elastic properties, uncertainty and validity range. The mode comparison uses Hermitian products and rejects a null vector. Test measured coordinate order and missing channels before comparison.

For life prediction, the tied censor at 4 h stays in the risk set for that event. The product-limit estimate at 10 h is 1/3. Treating every withdrawal as a failure gives zero. This exposes the consequence of discarding a prediction horizon flag. The two-clock fixture DAT-0012 deliberately changes sensor, clock origin, rate and bias at the replacement. The end pulses are independent reference timestamps, never temperature labels. The 0.15 K held-out error assumes both time anchors are already available. A real-time predictor needs a separate causal synchronization test. The architecture request for measured calibration and replacement evidence remains open.
