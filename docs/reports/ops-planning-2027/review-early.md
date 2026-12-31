# Independent review of early 2027 case specifications

A different agent from the author read all 340 rows of agent_plans/annual/first.txt, including method, target and adverse case for W01–17 positions 01–20. This review concerns the initially examined working copy. Findings remain here for traceability after any corrections. It checks semantics and selected arithmetic, without executing the planned product experiments or independently approving all 3,400 expanded workers. No qualified physical, standards or safety review is implied.

## Weekly decisions

Screened means no blocking defect identified in the compact rows. Repair means amend the named controls before use. All other cases in a repair week received the same preliminary screening. Numbers in parentheses are first set IDs from scripts/annual.py. Append the three-digit row ordinal to identify a first-stage worker.

| Week | Decision and supporting reasoning |
|---|---|
| 01 (68) | Screened. Four occurrences share one definition. One pinned 24 MiB entry plus a 32 MiB preview fits. The proposed 48 MiB entry would exceed 64 MiB even after preview eviction. Require exact losing draft preservation in race tests. |
| 02 (78) | Repair W02-18. Set 5 kN initial preload for the closed-joint case. With 100/(100+300) stiffness share, 4 kN adds 1 kN to bolt and removes 3 kN clamp. At 2 kN preload the formula stops at 8/3 kN external. Separate this from gauge uncertainty, proof stress and empirical torque. |
| 03 (88) | Screened. Cubic centimetre mass conversion gives 2.7 g. First-order independent uncertainty combines 16 and 10 g to 18.87 g. Material condition and permission decisions must survive substitutions. |
| 04 (98) | Screened. The torn record, stale signing authority, disjoint merge and interrupted activation exercise different failure boundaries. A valid artifact signature alone cannot approve a launcher or project migration. |
| 05 (109) | Repair W05-06. A signed dot product of −1 passes the original upper bound despite parallel lines. Use absolute normalized dot below 1e−8 and reject antiparallel controls. Nesting gives (100−36+4)π. |
| 06 (119) | Screened. The shell leaves 8000−16²×18=3392 mm³. The counterbore removes (25×4+9×6)π mm³. Require positive material connectivity at rib contacts. |
| 07 (129) | Screened. A split at the witness plane requires explicit review. Rational arc weights recover a unit quadrant. A tolerated gap stays separate from the recorded displacement budget. |
| 08 (139) | Repair W08-13. State perpendicular separation of parallel axes. Only then does 0.1+5×0.2² give 0.3 kg·m². Keep drawing scale independent of model distances and RFS offsets diametric. |
| 09 (150) | Repair W09-20. Specify a 47 mm **bore** for the 8.5 mm radial clearance. A 47 mm outer diameter on a 20 mm bore cannot clear the 30 mm journal. The 64 million revolution L10 example yields 1066.67 hours under steady ideal conditions. |
| 10 (160) | Repair W10-20. Specify a 66 mm cavity radius, since 66−62−3=1 mm. The paired gear stages produce −400 and +100 rpm. Gear stress screening needs a compatible form-factor convention. |
| 11 (170) | Screened. Relative freedoms are two for concentric, three for planar and one for keyed sliding. Distinguish repeated stops from conflicting residuals. The spacer gap is 2±0.5 mm. |
| 12 (180) | Repair W12-17. Specify constant velocity 100 mm/s for first contact at 45 mm and 0.45 s. A trajectory with only endpoints specified has no unique contact time. Keep robot simulation separate from physical commands. |
| 13 (190) | Repair W13-05 and W13-19. Use the first bore as datum and give the second bore two orthogonal displacement components, yielding 0.05 mm. Specify the exact 12:1 replay configuration. Restricted search W13-02 instead yields 12.96 and cannot serve as that fixture. |
| 14 (201) | Screened. Quality 24√3/50=0.83138. Euler gives 1/121 after two implicit steps while actual decay is exp(−20). Require separate solution error and residual. |
| 15 (211) | Repair W15-19. External work under quasi-static ramp is the force integral, already ½F_final x = 1 J. Half of that work gives an incorrect 0.5 J. Preserve remote stress evidence when corner peaks diverge. |
| 16 (221) | Repair W16-18. Specify volume fractions in both mixture rules. Reuss inverse 0.6/200+0.4/5 gives 12.048 GPa. Crack intensity is about 6.27759 MPa√m. Neither a coupon model nor fatigue screening qualifies service life. |
| 17 (231) | Screened. Direct recalculation gives 2.65901 mm at one damped period and 0.145366 displacement ratio at r=3. A synthetic 0.15 response satisfies the nominal bound only. |

## Stage and gate sampling

Reviewed the shared record, solid, assembly, solver, scene, signal, production and delivery instructions and examined generated first-stage routing across all 17 weeks. The specialist overrides route W02-17–19 to solver and W04-01–09 to record. The geometry and inspection tracks still require actual metrology, independent reader lineage and transfer of stable references. Two cross-stage risks remain.

- W12-20 signal stages 2 and 7–10 need a real decision witness. Inject an out-of-tolerance pose, measure detection time and false alarms, and replay after robot identity replacement. Preserve 101 samples at 50 Hz including endpoints.
- W14-20 delivery stages should treat the restart checkpoint, mesh digest, boundary map, solver build and node order as the compared artifact. A matching package digest cannot establish a valid restart.

Rendered integration samples 68B.001, 108B.001, 149B.001, 200B.001 and 241B.001. Checked inclusion of each associated target and examined the shared independent return, repair and receiving-main gates. Rendered laptop samples 108.004, 149.004, 200.004 and 241.004 with hardware blocking and rollback instructions. These are prompt checks. No launcher, laptop, integration service or release was exercised. Require an independent rerun of changed rows and their affected stage variants before dispatch.

## Correction review

Rechecked only the twelve first.txt changes from 2001c8475 to working blob 39c49a68d. All ten fixture findings above are resolved at specification level. W09-20 intentionally uses a Ø40 mm bore. The Ø50 collar blocks passage, and removing it leaves (40−30)/2 = 5 mm radial clearance. Both stage concerns now have concrete fixture controls. W12-20 places the first tracking event at zero-based index 1.2 × 50 = 60 and separates replacement history. W14-20 binds solver identity and numerical state to the checkpoint digest. Expanded prompts, implementation and hardware behavior were outside this recheck.
