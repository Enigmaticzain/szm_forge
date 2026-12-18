# Engineering review through Set 7 and integration checks for Set 8

18 December 2026 · [One execution plan](../../../agent_plans/README.md) · [Open errors and repair owners](../DEFECTS.md#f23--mixed-unit-example-loses-its-coordinate-frame) · [Earlier test details](SETS_2_5.md)

**Decision.** Accept Set 2 for Linux development and the plate and live part measurement work in Set 3. Keep 3.002 pending. Review credit for later jobs is recorded below. A later job can enter the ordered ledger after its predecessors and the product that contains their changes are verified. No product merge, external asset permission, hardware validation or production release follows from this review.

The reviewer compared GitHub main `1210168c92e41c690a2d3568bb72335bcbf074e5`, 97 branch heads and the PRs through #85. [#84](https://github.com/Enigmaticzain/szm_forge/pull/84) integrates the earlier work through Set 5. It supersedes the earlier advice to independently reconstruct nine conflicts. Its [head](https://github.com/Enigmaticzain/szm_forge/commit/6c89ea7b9f2013a88797ccb5a8ef85075208d378) is a repair reference. Use the current combined Set 9 handoff for the next batch. Set 9 was in progress at review. A missing return means no separate auditable submission was located in that snapshot.

## Set 2 decision

Both receipts use [999b7a9db195b078de492828cf5419fbb72f895f](https://github.com/Enigmaticzain/szm_forge/pull/49), descended from `86967f4b9`. GitHub reported 12 passes and a skipped publication step. The [Linux job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49807079077/job/153453918618) passed the downloaded-file comparison, reinstall and rollback on this exact SHA. Retain F19 as a regression case on every new package.

- **2.001 accepted.** [Independent result](https://github.com/Enigmaticzain/szm_forge/blob/d2abab11f15e88085c774bd82930cb6ac65f68fb/docs/reports/2.001/report.md) and [qualification](https://github.com/Enigmaticzain/szm_forge/actions/runs/49774872863). Two calibrated picking controls, three project-file cases, eight USD cases and fourteen revision/boolean checks passed. The older parent reproduced the off-origin failure. `git diff --exit-code 8a43f4591 999b7a9db -- cad_service tests 'new ui/src' webui/src` returned no changes. The new unit failure below comes from a later example producer.
- **2.002 accepted.** The partial #69 return was supplemented by independent exact and mesh runs on this head. Replayed 1.016 through 1.020 using the commands and package distinctions in [the previous review](SETS_2_5.md). Both runs passed all five suites, including 18 open-profile checks per backend. The drilled reference is 35,618.29649258884 mm³. Exact returned 35,618.296493 mm³ and the mesh approximation 35,618.9094 mm³. The selected exact runtime used CadQuery 2.7.0 and OCP 7.8.1.1.post1. Retest the packaged pins. The separate bounds audit failed and remains F22.

## Sets 3 to 5

| ID | Decision and evidence | Required follow-through |
|---|---|---|
| 3.001 | Accept the [plate return](https://github.com/Enigmaticzain/szm_forge/pull/73) at `cdae3ab3a`. All 26 focused plate tests passed. | Retain datum edits, suppression and reference loss in the joint replay. |
| 3.002 | Hold. Both `open-example.spec.ts` tests fail on #84. See F23. | 10.003 restores authored units and physical offsets. 10.010 retests the workflow. |
| 3.003 | Accept the resolver and component at [67ee5ea33](https://github.com/Enigmaticzain/szm_forge/commit/67ee5ea330d31e039a39e8d4cd0b0843d4e227ee). 26 focused UI tests including example and evidence plus one independent live probe passed. | Preserve evidence on the installed path in 11.001. This receipt covers explicit primitives. Unsupported STEP solids must remain unavailable until measured. |
| 4.001 | Partial. Prior bounds verifier 28/28. No separate corrective head found for F22. | 10.001 and 10.006 verify finite inputs, live dashboard and transforms. |
| 4.002 | Reject the current mass answer. F20 reproduced on #84 with a real call to `answerPartMass`. | 10.004 removes the duplicate calculation. |
| 5.001 | Credit the BOM service checks in #84. | 10.014 compares per-occurrence mass and totals after an edit and reopen. |
| 5.002 | Hold. [The combined editor](https://github.com/Enigmaticzain/szm_forge/blob/6c89ea7b9f2013a88797ccb5a8ef85075208d378/new%20ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx#L466-L503) still draws a centered hole at local (0,0). | 10.005 binds the feature and the mate. |
| 5.003 | Credit the isolated comparison and workspace tests. | 10.014 checks cancel, apply and persisted RPM in the integrated desktop. |

For the live probe, launch `uvicorn cad_service.main:app` on loopback. In Vitest call `createPartEvidenceResolver` with that service's `/cad/mass-properties` endpoint and an explicit 7800 kg/m³ material. Resolve the same mm-authored box at two revisions with sizes (10,10,10) and (20,10,10). Both POSTs returned 200. `OpenCascade_GProp` gave 1,000 and 2,000 mm³ and 7.8 and 15.6 g. The Set 3 combined revision passed 62 Python tests and 13 subtests. On #84 the same command passed 68 and 13.

```sh
python3 -B -m pytest -q tests/test_cad_service_contract.py tests/test_cad_plate_hole.py tests/test_cad_mass_properties.py tests/test_open_sketch_mass.py
cd 'new ui'
node_modules/.bin/tsc --noEmit
node_modules/.bin/vitest run --pool=forks --maxWorkers=1 --no-file-parallelism mixedUnitExample partEvidence partAnswer AIChatBot.part gearComparison MechanicalWorkspace AssemblyView.test InteractiveAssemblyEditor.test projectPersistence.test
node_modules/.bin/playwright test open-example --project chromium
```

#84 passed TypeScript and 93 tests in those ten UI files. For Chromium we used an executable-path override and a dedicated local port. The first attempt with a symlinked external OCCT dependency failed to load the module. With OCCT local to the UI, the example opened and the two assertions failed as documented in F23. GitHub reported [frontend E2E](https://github.com/Enigmaticzain/szm_forge/actions/runs/50130664679/job/154576803225) and [Linux Workshop UI](https://github.com/Enigmaticzain/szm_forge/actions/runs/50130655084/job/154576770415) failures. Job summaries identify the failing steps. The remote log archive was inaccessible, so identical root causes are unconfirmed.

## Sets 6 through 8

All of these later PRs started from the control tree. Do not merge those snapshots as a substitute for the integrated product.

| ID | Evidence at reviewed head | Decision and receiving job |
|---|---|---|
| 6.001 | Existing STEP code and earlier exchange controls. No separate 6.001 return found. | F24. 10.011 must locate an updated return first or complete the exact round trip. |
| 6.002 | [#79](https://github.com/Enigmaticzain/szm_forge/pull/79) `20f9a07a9`. Seven inspector tests passed. The report describes a local fallback and simulated service availability. | F25. 10.007 and 10.001 bind real occurrences, stale state and service values. |
| 6.003 | [#78](https://github.com/Enigmaticzain/szm_forge/pull/78) `2b1027880`. 20 Python and seven UI checks passed. The supplied product patch applied to #84 in isolation. The overlay passed 20 Python and 21 section and evidence UI tests. | Accept isolated section evidence. 10.008 preserves both panels and requires a real service replay with the combined editor. |
| 7.001 | [#80](https://github.com/Enigmaticzain/szm_forge/pull/80) `c0249c22b`. Service contract went from 5 pass / 3 fail on the parent to 4 pass / 4 fail. Only the v0 migration assertion was newly red. | F26. 10.012, 10.009 and 10.001 cover service, storage and integration. |
| 7.002 | [#82 Linux run](https://github.com/Enigmaticzain/szm_forge/actions/runs/50055303481/job/154311880547) `151e0e090`. Verified the checks annotation against the exact head. Network namespace had no external interfaces. Fixture restored. Cold API 783 ms, UI cold 3662 ms, app peak 20.7 MB, tree peak 2168.5 MB. Deliberate regression failed as required. | Accept the branch benchmark only. 10.002 and 10.024 repeat it on the actual package. |
| 7.003 | [#81 replay](https://github.com/Enigmaticzain/szm_forge/blob/8f6c59f988a247f5302d0b6c721dfca06803c200/docs/reports/7.003/replay-log.md). Strict mode failed at S3. Default reported three passes and one skip with the service up. | Accept the failure report. F27 remains open. 10.010 requires the complete connected workflow. |
| 8.001 | [#85](https://github.com/Enigmaticzain/szm_forge/pull/85) `ab6bd780f`. Nine contract checks passed and the same three parent failures remained. | 10.013 retests contact on the integrated exact and approximate paths. |
| 8.002 | [#83](https://github.com/Enigmaticzain/szm_forge/pull/83) `f28a00340`. Four recovery and fourteen persistence and component tests passed. | 10.009 must preserve the newer unit, mate, recovery and invalidation contracts. |

## Integration evidence

On a clean export of #84, `git apply --check` of the individual PR diffs relative to `1210168c9`, excluding `docs/reports`, found overlapping edits in #79, #80, #82, #83 and #85. #81 and the #78 portable patch applied independently. This checks patch portability only. The combination needs a new build. Compare with `git diff 1210168c9...HEAD -- . ':!docs/reports'` on each original head. Record what Set 9 has already incorporated. Preserve newer work and route shared edits through the designated writer. Do not copy a whole older file over a newer implementation.

Capture the exact worktree SHA, command, expected and actual values, first failure, package digest and independent rerun in the corresponding job report. Use separate ordered receipts for recovered work. An integration SHA can earn credit for several jobs if the reviewer actually tested those jobs there. Promote only a descendant containing all the accepted work. Keep missing evidence open even if all PR checks are green.
