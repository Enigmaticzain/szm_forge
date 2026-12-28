# Research intake for the six additional proposals

The published planning selections remain at `694cb7d66`. [Research #158 at 801bf36b8](https://github.com/Enigmaticzain/szm_forge/tree/801bf36b86515243906c2b69841bfa2b20013f2d/docs/engineering/research) contains six more comparisons. These are advisory. Each case still has a planning gap, pending rights review, no registered experiment and no target hardware measurement. Keep all ten existing stages and their original rejection conditions. Use the related [source and reviewer records](https://github.com/Enigmaticzain/szm_forge/tree/801bf36b86515243906c2b69841bfa2b20013f2d/docs/engineering/research/knowledge/rehearsal) under the case ID before making a reuse decision.

| Case and worker range | Method to compare | Reference result and refusal |
| --- | --- | --- |
| W03-01 · 88.001–97.001 | SRC-1239 · jsonschema `oneOf` | Exactly two families. Reject a bore expressed in volts and duplicate matching branches. |
| W03-10 · 88.010–97.010 | SRC-1240 · Composites `calc_equivalent_properties` | Rotate the 120/10 GPa coupon by 90°. Require global X modulus 10 ±0.01 GPa under uniaxial stress. Reject skew axes. |
| W03-16 · 88.016–97.016 | SRC-1241 · Uncertainties `correlated_values_norm` | At 100 cm³ and 8 g/cm³ require 800 g. With independent standard uncertainties 2 cm³ and 0.1 g/cm³, require 18.87 ±0.01 g standard uncertainty. Hold unknown correlation. |
| W21-03 · 272.003–281.003 | SRC-1242 · ht parallel flow | Equal capacity rates and NTU 1 give effectiveness 0.43233 ±0.0001. Reject counterflow 0.5. |
| W21-04 · 272.004–281.004 | SRC-1242 · ht balanced inverse | At effectiveness 0.75 and capacity rates 2 kW/K require NTU 3 and UA 6 ±0.001 kW/K. Reject effectiveness 1 for finite area. |
| W21-05 · 272.005–281.005 | SRC-1242 · ht mixed crossflow | Mixing the maximum capacity stream at NTU 1 and ratio 0.5 gives effectiveness 0.54197 ±0.001. Reject changing the mixed stream while retaining its correlation. |

Preserve MIT notices for SRC-1239 and SRC-1242 and BSD-3-Clause conditions, disclaimers and non-endorsement terms for SRC-1240 and SRC-1241. Resolve the provider's missing license classification for SRC-1241 before use. Review each dependency, compiled library and supplier dataset independently. The fifth new source SRC-1243 has conflicting Matbench terms and no assignment binding. These observations give no permission to redistribute.

## Reproduce the comparison

From a full clone of the planning revision, run the following read-only checks after fetching the specialist refs.

```sh
git fetch --no-tags origin refs/pull/157/head refs/pull/158/head refs/pull/160/head
python3 -B scripts/plan.py --annual handoff-live
python3 -B -m unittest scripts.test_annual_handoff
```

The handoff verifies the main merge `febc50c87`, the specialist's tested revision `b64786357`, the reports-only changes since that test, the five new manifest entries, and every change to the 1,040 cases and 645 outstanding rows. It reads the six recorded comparisons as data. The negative tests cover stale heads, duplicate rows, mismatched worker and review evidence, units, controls and changed rights. For any difference, retain the prior selection and reconcile the changed evidence before adoption. See the separate [combined replay](README.md) for actual engineering tests.

The specialist matrix now has 413 partial and 627 gap cases, with none fully qualified. Of 645 outstanding decisions, 617 need investigation, ten need replacement comparisons and eighteen need planner review. The six above are included in those eighteen. A specialist research review does not approve a planning change, a production assignment or an engineering result.
