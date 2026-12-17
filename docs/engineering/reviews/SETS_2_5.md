# Sets 2–5 · Integration review

**17 December 2026 · Work returned, combined product still pending**

[Single execution plan](../../../agent_plans/README.md) · [Defect register](../DEFECTS.md) · [Set 5](../../../agent_plans/sets/5) · [Set 6](../../../agent_plans/sets/6)

There is no verified Set 5 handoff SHA in the reviewed GitHub branches. Keep one set running at a time. Finish the shared product before distributing Set 6. All prompts remain accessible. This review changes no approval, branch or application code.

| Revision | What it contains |
|---|---|
| [`2bb0fecd9`](https://github.com/Enigmaticzain/szm_forge/commit/2bb0fecd9decb22cb71b92cb85730fd5831b569f) | Main at review time. Use the latest main as the control checkout for prompts. Several submissions used this older application tree. |
| [`86967f4b9`](https://github.com/Enigmaticzain/szm_forge/commit/86967f4b900bfefca1635a841a4810d6dd13e23f) | Recorded product baseline. It predates the new feature work. |
| [`999b7a9db`](https://github.com/Enigmaticzain/szm_forge/commit/999b7a9db195b078de492828cf5419fbb72f895f) | Combined Set 2 candidate on [#49](https://github.com/Enigmaticzain/szm_forge/pull/49). Start the integration comparison here. Its ancestry includes the viewport and F15 repairs. |

## Evidence by assignment

| Job | Source reviewed | Finding and next check |
|---|---|---|
| 2.001 | [#70](https://github.com/Enigmaticzain/szm_forge/pull/70) · [report](https://github.com/Enigmaticzain/szm_forge/blob/d2abab11f15e88085c774bd82930cb6ac65f68fb/docs/reports/2.001/report.md) | Existing reviewer returned F16/F17 evidence. Keep the revision, picking, off-origin cut and save/reopen controls through conflict resolution. |
| 2.002 | [#69](https://github.com/Enigmaticzain/szm_forge/pull/69) · [exact and mesh qualification](https://github.com/Enigmaticzain/szm_forge/actions/runs/49774872863) | The separate report lacked the exact runtime. Both paths passed the local rerun described below. Repeat against the final combined head with the pinned packages. |
| 3.001 | [#73](https://github.com/Enigmaticzain/szm_forge/pull/73) · `cdae3ab3a` | 26 plate-hole tests passed locally. The PR targets the Set 2 branch. Retain datum-relative holes and feature history when reconciling the CAD workbench. |
| 3.002 | [#72](https://github.com/Enigmaticzain/szm_forge/pull/72) · `ae007f0a2` | 12 sample tests passed. Reconcile the File action with the current editor and build identity. Regenerate the package through its normal build. Preserve the original cube bytes. |
| 3.003 | [candidate patch](https://github.com/Enigmaticzain/szm_forge/blob/24e533db4d7e71cf215e56f9ea53f93f6376af4f/handoff/3.003/candidate.patch) · [report](https://github.com/Enigmaticzain/szm_forge/blob/24e533db4d7e71cf215e56f9ea53f93f6376af4f/handoff/3.003/report.md) | Branch return without a PR at review time. The product patch applies to `999b7a9db`. Use it once. Verify the part inspector in the normal workspace with a real CAD service. |
| 4.001 | [existing world bounds implementation](https://github.com/Enigmaticzain/szm_forge/blob/999b7a9db195b078de492828cf5419fbb72f895f/cad_service/bounds.py) · [independent cases](https://github.com/Enigmaticzain/szm_forge/blob/f8a694aed1f47b10a6e0c3a9b30d33b3b16cdbbb/handoff/1.021/bounds.py) | No distinct 4.001 return found. The existing verifier passed 28/28. The additional audit found nonfinite input and dashboard issues described in F22. |
| 4.002 | [#74](https://github.com/Enigmaticzain/szm_forge/pull/74) · `fef4d6d60` | All 13 submitted tests passed, but a metre-authored cube was wrong by a factor of one billion. Use the inspector resolver and add the comparison below. [CI rejected the report path](https://github.com/Enigmaticzain/szm_forge/actions/runs/49954038291/job/153972706345). |
| 5.001 | [#76](https://github.com/Enigmaticzain/szm_forge/pull/76) · [handoff](https://github.com/Enigmaticzain/szm_forge/blob/1d80cf9928fadd279ee05b4386cb08046ae9d7e4/docs/reports/5.001_BOM_HANDOFF.md) | Six focused BOM tests passed on this branch. Preserve world bounds and plate edits when porting the mass and material grouping. Reconcile mass after changing one occurrence’s density and reopening. |
| 5.002 | [branch return](https://github.com/Enigmaticzain/szm_forge/commit/a2c23509050f916f3a85850996aaecdc5d32c148) · [limitations](https://github.com/Enigmaticzain/szm_forge/blob/a2c23509050f916f3a85850996aaecdc5d32c148/handoff/5.002/README.md) | 26 editor and persistence tests passed on this branch. Its fixed centered hole and separate native probe do not establish a mate on the authored plate. See F21. |
| 5.003 | [#75](https://github.com/Enigmaticzain/szm_forge/pull/75) · `2083e665a` | 17 comparison and workspace tests passed. Verify 240 and 360 RPM at 1440 RPM input, cancel, apply and reopen on the combined build. |

## Integrator handoff

Use this as the return instruction for the existing Set 5 integrator. Keep the original job owners, branch history and IDs. No parallel set is required.

> Fetch current main for AGENTS.md and plan commands. Check each cited remote head for drift. Start an isolated integration worktree from the full Set 2 candidate SHA above. Preserve current main’s governance and reports. Compare each job against its own actual branch parent. Carry forward the product changes and tests in order, using the 3.003 candidate patch only once. Reconcile the conflicts below with both sets of tests. Route the listed defects back to the original owners. Do not overwrite a complete file from an older application tree. Keep edits in review and preserve all prior receipts. Return one combined commit, parent map, test results, failing controls, package identity, independent reviewer and unresolved limits. Report under `docs/reports/5.002/` or the integration PR. Do not change the acceptance record.

A scratch three-way application of the product deltas found **nine conflicting files**. This counts source and test conflicts on the combined candidate. GitHub’s ability to merge a PR into its own target is a different check.

| Job | Conflicts | What the integrator must preserve |
|---|---|---|
| 3.002 | `new ui/src/ModernApp.tsx` | File action, unsaved-project protection, build identity and unit-aware import. |
| 5.001 | `cad_service/assembly_report.py`, `cad_service/main.py`, `tests/test_cad_service_contract.py`, `webui/src/components/CadWorkbench.tsx` | Current placement, feature history, F15 refusals, raw mass summation, revision grouping and dashboard readback. |
| 5.002 | `new ui/src/components/BodyDesign/InteractiveAssemblyEditor.tsx`, `new ui/src/components/BodyDesign/InteractivePartEditor.tsx`, `new ui/src/offline/projectPersistence.ts` and `projectPersistence.test.ts` in the same directory | Authored units, occurrence revisions, real hole references, constrained sketches, joint recovery, stable IDs and invalid-save protection. |

Review scope before porting. The 5.002 branch also edits the part editor, assembly view, persistence and test files beyond the originally assigned product paths. Route those changes through the integrator. Port the 5.002 fixtures with their test references under the existing test tree. Keep the historical source commits intact.

The scratch replay applied source deltas in the order 3.001, 3.002, 3.003, 4.002, 5.001, 5.002, 5.003. It used `git apply --3way` against `999b7a9db`, excluding generated bundles and handoff reports. No conflicts were resolved for production. There was no all-feature build. A narrower overlay of the 3.003 patch, 4.002 and 5.003 passed 44 focused tests. Those counts overlap the individual runs.

## Reproduce the assistant error

On [the submitted assistant code](https://github.com/Enigmaticzain/szm_forge/blob/fef4d6d6011062880eb582247a5d92e30a1441d7/new%20ui/src/ai/partAnswer.ts#L52-L126), pass each box to `answerPartMass` and to `buildPartEvidenceInput` → `buildPartEvidenceRequest` from the inspector patch. Use the same ID, no deformation, a density of 7800 kg/m³ and equal X/Y/Z sizes. Send the inspector payload to `POST /cad/mass-properties`. Multiply returned kilograms by 1000 for grams.

| Stored edge | Inspector and CAD | Assistant observed | Required |
|---|---|---|---|
| 10 mm | 1000 mm³, 7.8 g | 7.8 g | 7.8 g |
| 0.01 m | 1000 mm³, 7.8 g | 7.8 × 10⁻⁹ g | 7.8 g |
| 10 with unknown unit | No request | 7.8 g | Ask for the unit |
| 10 m | 7.8 × 10⁹ g | 7.8 g | 7.8 × 10⁹ g |

The assistant multiplied stored dimensions as millimetres and omitted the unit from its input fingerprint. The records with numeric edge 10 shared the same fingerprint despite different units. Test a unit-only change, late response, missing density and two same-named occurrences. The inspector and answer must use one occurrence-aware resolver. The assistant must remain read-only.

## Replay coverage and limits

- Set 2 at `999b7a9db` passed [1.016–1.020](https://github.com/Enigmaticzain/szm_forge/tree/86c94155b6c5d00e1de2f81e135c75e8aad4eb99/scripts/qualification) on both paths. Each passed 18 profile and 28 persistence checks, the mass oracle and precision controls. The route matrices passed 30 exact and 29 mesh cases. Drilled volume was 35,618.296493 mm³ exact and 35,618.9094 mm³ mesh. Both refused an open triangle with HTTP 422.
- Local exact runtime used CadQuery 2.7.0 and OCP 7.8.1.1.post1. Project pins are 2.8.0 and 7.9.3.1.1. Mesh used trimesh 5.2.2. Separate [CI qualification](https://github.com/Enigmaticzain/szm_forge/actions/runs/49774872863) ran on `8a43f4591`. The CAD service, UI source and test trees are unchanged between those two candidates. [Package retrieval, reinstall and rollback](https://github.com/Enigmaticzain/szm_forge/actions/runs/49807079077/job/153453918618) passed on `999b7a9db`.
- Reproduce focused CAD tests on the cited revisions with `python3 -B scripts/verify_assembly_bounds_018.py`, `python3 -B -m pytest -q tests/test_cad_plate_hole.py` and `python3 -B -m pytest -q tests/test_cad_service_contract.py -k bom`. For the UI use `npm test -- <filter>` in `new ui`. Filters include `mixedUnitExample`, `partEvidence`, `partAnswer`, `AIChatBot.part`, `gearComparison`, `MechanicalWorkspace`, `InteractiveAssemblyEditor.test`, `AssemblyView.test` and `projectPersistence.test`. Use the fixtures from the corresponding branch.
- On a clean combined build, open the example, drill and move a real datum, mate the plates, change material, compare inspector, assistant and BOM, switch ratios, undo, save and reopen. Reject a missing reference and an incompatible nut without partial changes. Rerun the two mass profiles, bounds, unit picking and installed smoke on that exact commit.

**Set 6 handoff** · Once the owner selects the combined commit, run `python3 -B scripts/plan.py --set 6 --base FULL_COMBINED_SHA`. Give all three agents that same commit. The default product SHA cannot supply the new feature inputs. An accessible prompt does not prove that a prerequisite was integrated.
