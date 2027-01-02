---
name: fastener-inspection
description: Reconcile socket floors, gauge uncertainty, radial finishing and assembly pitch evidence before a fastener drawing review.
---

# SKL-0020 · Fastener dimensions and drawing evidence

Use separate fixture records for head geometry, plain shank, pitch measurement and installed threads. Nominal M8 alone cannot identify a pitch or a tolerance class. Record measured values in mm and keep each measurement tied to its feature and revision.

Set up the [research environment](../../README.md#reproduce-the-comparisons) first. Run from the repository root.

```sh
P=../szm-replay/bin/python
for id in EXP-0315 EXP-0316 EXP-0317 EXP-0318; do
  "$P" -B -m docs.engineering.research.trials.revalidate "$id" || exit 1
done
```

- In a flat 5 mm head cut a 4 mm blind hex socket of circumradius 3 mm. Measure 1 mm floor on the upward faces. Independently require removed volume of 54√3 mm³ within 0.0001 mm³. Reject breakthrough and zero floor.
- Compare [7.13, 7.17] against the [7.10, 7.16] pitch band. Record indeterminate and seek a more precise measurement. Never release on the center reading alone.
- Add 12 µm per side to a plain 8 mm land. Recover 8.024 mm from the OCCT volume of the 20 mm cylinder. Never infer thread flank or fatigue behavior from this check.
- Change the fourth bolt to M8x1 while keeping four coarse holes. Expect one incompatible tap and group counts 3 and 1. Block drawing issue on mismatch or stale section data, even with an updated revision label.

Keep the negative results and compare a regenerated drawing before approval. The examples cover synthetic geometry and grouping. Actual inspection needs the applicable standard, traceable gauges and an agreed decision rule.
