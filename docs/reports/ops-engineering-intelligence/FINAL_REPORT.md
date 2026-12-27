# Engineering Intelligence Library · 27 December 2026

**Third research checkpoint.** The [library](../../engineering/research/README.md) reproduces all 100 registered experiments on the original baseline, two main revisions and three PR 160 revisions. [Product diagnostics](../../engineering/research/trials/products/README.md) show that the latest repair resolves 34 earlier solver failures. One CAD rejection test still fails on the mesh backend. Keep [PR 158](https://github.com/Enigmaticzain/szm_forge/pull/158) in draft. Product adoption, physical validation, commercial use and the broader research assignment remain open.

[Inventory](INVENTORY.json) · [Progress](PROGRESS.md) · [Continue](CONTINUE.md) · [Tested revision](return.json) · [Previous checkpoint](https://github.com/Enigmaticzain/szm_forge/blob/8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e/docs/reports/ops-engineering-intelligence/FINAL_REPORT.md)

## Completion matrix

| Measure | Observed | Target | Remaining | Counting boundary |
| --- | ---: | ---: | ---: | --- |
| Technically investigated repositories | 57 | 1,000 | 943 | R2 and above, one count per repository |
| Professional applications studied | 2 | 100 | 98 | FreeCAD and SolveSpace. Five workflow studies include repeated applications and the OpenXR SDK. |
| Dataset records | 18 | 300 | 282 | Four local fixtures and fourteen external data, file or index records. Rights and readiness vary. |
| Model identities | 8 | 200 | 192 | Zero measured inference runs. Family deduplication and permissions remain necessary. |
| Algorithms | 83 | 500 | 417 | Each has an experiment link, units, complexity and limits. |
| Portable specialist skills | 18 | 100 | 82 | The native replay skill is separate. |
| Registered experiments | 100 | 100 | 0 | 15 pilots, 19 machine cases, 16 earlier trials and 50 new controls. |
| Isolated integration prototypes | 50 | 50 | 0 | Named executable boundary comparisons. No production adoption inferred. |

The 485 indexed records include 25 capabilities and ten reference machines. Among **117** distinct repositories the counts are R0 0, R1 60, R2 47, R3 8, R4 2 and R5 0. All prior 75 screens remain available. MuJoCo advanced from screening to source review. CPython graphlib was reproduced using the installed module. FilterPy, FreeCAD, SolveSpace, geomdl, Drake, Robotics Toolbox for Python, SymPy and FiPy have new source reviews. Only the scoped Manifold mesh and SciPy fin comparisons hold R4. The 57 technical decisions include 27 conditional and 30 requiring review. No commercial approvals were issued.

## Planning and architecture

[The matrix](../../engineering/research/planning-interface/coverage.csv) joins PR 156 at 534e4340d0a28c7eef06442cd15be605967133e0 to PR 157 at 0b025df5bba1f5231579585f610ba5debab4b39b. All 1,040 requirements retain their own proof and challenge across 10,400 worker IDs. The 532 gates and 48 migration rows are distinct. All 69 direct assignment keys resolve. Both previously frozen consumer views retain their exact bytes. The planning owner must adopt the [new selection](../../engineering/research/planning-interface/README.md) explicitly.

| Annual evidence | Cases |
| --- | ---: |
| Both a selected implementation and a registered experiment | 132 |
| Implementation only | 184 |
| Registered experiment only | 89 |
| Neither | 635 |
| Fully qualified | 0 |

There are **405 partial** cases. The previous review had 531. Of those, 360 retained relevant evidence and 171 lost credit for weak analogies. Another 45 prior gaps gained evidence. Examples removed include survival analysis based on ridge regression and general optimization based on spur-pair enumeration. There are 724 missing implementation references, 819 cases without a registered experiment, 126 cases with a source requiring rights review, 43 with flagged terms and 100 with prototype opportunities. All 1,040 lack target-device qualification. The [23 supplemental comparisons](../../engineering/research/trials/discovery/science.json) bring the number of cases with any selected comparison to 242. No supplemental check is counted as a new EXP or PRT record. A case packet can identify the owner and acceptance requirement while its independent scientific reference, implementation or test is still missing.

- **W37-11** now uses Modelica Inertia for 436.011 through 445.011. The [rotor check](../../engineering/research/trials/rotation/README.md) reached 4 rad/s², 12 rad/s, 18 rad and 36 J. It refused zero inertia and energy mislabeled as torque. Keep measured and predicted channels separate.
- **W24** now has twenty individual [transient controls](../../engineering/research/trials/transients/README.md). A 0.1 s RK4 restart at 0.5 s gave 0.1839398872 after one jump. A serialized adaptive restart reproduced the uninterrupted trajectory. The steady fin no longer supports time integration. On a uniform fin the earlier reduced predictor still costs about 3.3 times the direct formula at 1,000 queries including setup.
- **W01–04** use [revision controls](../../engineering/research/trials/lineage/README.md) for repeated identities, concurrent edits, stale results, rollback, migration and rebuild dependencies. Local file and thread tests provide no distributed recovery guarantee.

## Product evidence and open failures

The old validator correctly stopped on five changed trial inputs at a65c9ab12. At 0b1521e7 it also detected mechanics drift. The [reviewed input sets](../../engineering/research/trials/products/index.json) preserve the old fixtures. An independent full capture agreed with a selective replay of 82 changed cases and 18 carried results. Exactly two historical expectations changed. Installed spur overlap fell from 15.9771 mm² to zero at the sampled phases. Duplicate constraints are now reported, and conflicting distances still fail to solve. Require continuous clearance analysis and independent residual checks. The separate stress gate rejects 16.67% coarse error despite equilibrium and accepts 0.0651% on the refined mesh. The bore comparison still shows a 0.612907 mm³ mesh excess over STEP. Recompute cutter extents on edits and carry the geometry type and revision into every derived result.

The earlier PR 160 repair at 0b1521e7 refused a changed persisted spring force and rejected a contradictory mesh count. Native telemetry now preserves timestamp order and drops nonfinite samples. On that revision the joint solver suite gave **43 passes and 34 failures**. The [failure list](../../engineering/research/trials/products/diagnostics.json) includes physically inconsistent results, absent evidence, negative absolute temperature and a consistent digest on inconsistent physics. Require output validation before publishing and when reopening. The selected CAD suite gave 98 passes and one unavailable exact-kernel check. No product, architecture or annual plan file was modified.

At **a32664bf3**, all 42 original integrity cases passed, including the 34 earlier failures. The current solver selection passed 99 tests. These groups overlap. After reviewing the earlier unit refusal in EXP-0279, the 76 reruns and 24 carried results agreed with a full replay. Five lineage tests covered the migration and assembly controls.

The mesh CAD selection had **127 passes, one failure and one skip**. On the mesh path the [assembly probe](../../engineering/research/trials/products/assembly.py) obtained HTTP 200 for each of three inconsistent producer measurements where the owner test requires 422. The complete responses matched the clean control. Mesh recomputation preserved the correct 0.54 kg and 72,000 mm³. Require consistent component evidence before aggregation.

The [separate CadQuery 2.7 comparison](../../engineering/research/trials/products/README.md#exact-assembly-comparison) passed all 129 selected CAD tests on a32664bf3. Each inconsistent value triggered HTTP 422. The exact and mesh controls agreed on mass, centroid, volume and all nine inertia entries. All 11 mate checks on 5cc2c222d passed in this environment. The product pins CadQuery 2.8 and OCP 7.9.3.1.1. Those versions still require verification.

Main advanced to 87d74bdfa2f33cd3582ba32a1b3a93b7569efb97. Two research fixtures initially failed the stricter rights requirements. Supplying actual attribution and explicit synthetic source identities fixed those inputs. Omitting either remains a negative control. A full replay and an incremental replay with 81 reruns and 19 carried results agreed. All 381 selected main tests passed for the asset manifest, permissions, part sources and catalogue. This main revision retains the earlier gear and sketch issues. It is separate from the PR 160 repair.

After the next main update at 5cc2c222d, the assembly transaction test detected a new computed report in the HTTP response. The [reopen comparison](../../engineering/research/trials/products/README.md#assembly-reference-update-on-main) now verifies the exact view separately and still compares all stored data. All 11 reruns matched the full capture, with 89 cases carried. Four research mutations and seven product checks passed. Four exact mate checks could not run without the service kernel. The earlier main revision also passed 29 additional family and catalogue checks.

## Acquisition and verification limits

The [supplier audit](../../engineering/research/trials/supplier/README.md) matched two official NVIDIA index files. The 2,748 locators represent 2,746 names at six revisions. Categories resolve for 2,743 names including 1,351 industrial assets. Four bearing-ball names are indexed. Hugging Face metadata returned HTTP 403. No supplier payload, dependency closure, installation rights or physics validation was established. No category or visual match confers dimensional accuracy. Six additional records cover bearings, alloy data, assemblies, industrial anomalies, machining and inter-failure times. The synthetic mass check cannot establish alloy condition or temperature suitability.

The latest captures summed individual timers to 6.912 s for the original baseline, 7.852 s for main at 5cc2c222d and 7.973 s for the latest repair. Main had a largest traced Python peak of 20,841,669 bytes. Captures shared a host and are unsuitable for ranking performance. These exclude native memory and parts of process startup. The supplemental CPU batch took 3.805 s including scientific imports. No throughput, GPU or physical equipment claims follow. All raw supplier scenes, external notebooks and model weights remained outside execution. See the [return](return.json) for the exact check scopes and unresolved owner failures.
