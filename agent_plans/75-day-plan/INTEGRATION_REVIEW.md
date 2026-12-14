# Integration review · 14 December 2026

[Assignment board](ASSIGNMENT_BOARD.md) · [24 parallel jobs](PARALLEL.md) · [Original session report](SESSION_REPORT_2026-12-14.md) · [Mistakes register](MISTAKES.md)

**Decision for this review** · Continue isolated checks and targeted repairs. Preserve the architecture agent's branch. No general assignment launch or merge. Recheck these heads before reusing a finding.

## How the branches fit together

| Input | Commit inspected | Result against the approved product |
| --- | --- | --- |
| [#48 · product](https://github.com/Enigmaticzain/szm_forge/pull/48) | `86967f4b900bfefca1635a841a4810d6dd13e23f` | 115 commits ahead of the inspected main, `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. [Linux build](https://github.com/Enigmaticzain/szm_forge/actions/runs/49174704825) is evidence only for this product. |
| [Decisions and evidence](https://github.com/Enigmaticzain/szm_forge/commit/62c65fc68bfc74d971c2d8df0ee62d724863c758) | `62c65fc68bfc74d971c2d8df0ee62d724863c758` | Seven commits on main. A direct merge conflicts in README, MISTAKES, release.json and schedule.csv under the plan. The same plan on #48 differed in just 12 paths. |
| [#50 · governance](https://github.com/Enigmaticzain/szm_forge/pull/50) | `e4df09db1e44cf8d3b82e22f50e53faf4570fec7` | Git found zero path conflicts. Two task tests fail once the 150-assignment registry exists. |
| [#49 · 007](https://github.com/Enigmaticzain/szm_forge/pull/49) | `90cefe8c4efdf56005e0a13f707a79502b4985d6` | Seven conflicted UI paths. Two hosted jobs failed at the same assertion. |
| [#37 · 015](https://github.com/Enigmaticzain/szm_forge/pull/37) | `a9474cdccfae583483ab2ee634cef691738fd8b6` | Conflicts in `cad_service/documents.py`, `cad_service/main.py` and `webui/src/components/CadWorkbench.tsx`. The submitted model and approved extrusion model have different ownership of history. |
| [#51 · 016 proposal](https://github.com/Enigmaticzain/szm_forge/pull/51) | `0b4b565dff9994015572c969d137a73005969695` | Based on #48. Independent review of the fix and full 016 evidence remain outstanding. |

Reproduce the Git comparison in a disposable clone with both commits fetched. `git merge-tree --write-tree --name-only PRODUCT OTHER` writes temporary objects, leaving the index, worktree and branches intact. Exit 1 signals conflicts. Count only the paths between the resulting tree ID and the first blank line. No build was inferred from these comparisons.

The plan copy in `4c0b9d0ebecd404f4de0540a3bc0aec50d0c5570` exactly matches the source plan. Every accepted row refers to the approved product. I verified the recorded revisions, dependency order and file identities. This review did not independently repeat every earlier acceptance test. The original report's 136 remaining assignments include three under review and three blocked. Of the 130 waiting, zero were dispatchable. The original session report is preserved as a historical snapshot.

## For the architecture owner of #50

The new `scripts/forge_dev.py` routes every `tasks` invocation through the numeric dispatcher if the file exists. Roadmap batch `00B` then exits 2 with “Choose a three-digit ID from 001 to 150”. The unqualified list also switches format. The same tests passed on #50 alone, then both failed in isolated source extracts of #50 with the plan from #48, and again with the recorded decisions.

```sh
python3 -B -m unittest \
  scripts.test_forge_dev.ForgeDevTests.test_task_readiness_reads_current_roadmap_batch_without_claiming_it \
  scripts.test_forge_dev.ForgeDevTests.test_task_listing_reports_planned_ids
python3 -B scripts/forge_dev.py tasks --card 00B
python3 -B scripts/forge_dev.py tasks --card 016
python3 -B scripts/forge_dev.py tasks --prompt 015
```

Smallest tested change in a disposable copy of `task_readiness`, using its existing `re` import:

```diff
-    if dispatcher.is_file():
+    if dispatcher.is_file() and re.fullmatch(r"[0-9]{3}", card or prompt or ""):
```

This preserves the default roadmap listing. Explicit numeric IDs use the dispatcher. Run `python3 -B agent_plans/75-day-plan/dispatch.py` for the numerical overview. With this change, the two tests above plus `test_task_readiness_delegates_to_existing_dispatcher` and `test_task_readiness_does_not_infer_when_registry_is_absent` passed. 00B displayed its roadmap, 016 displayed In review, and 015 refused with exit 2. Add a regression exercise with both registries present and both listing modes. Check missing registry, invalid IDs, and a blocked prompt. The change is a proposal for the architecture owner. No change was pushed to #50. The full combined architecture suite and release workflow remain untested.

## For the viewport owner of #49

[Linux job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199221125/job/151352534594) and [React job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199236289/job/151352584609) passed the 24 unit-test files on the #49 line, then failed Chromium at `new ui/tests/e2e/project-file.spec.ts:36`. `getByText('Box 1', { exact: true })` matches the measurements panel and the editable row. Give the editable row a stable accessible target or scope the test to the part list. Avoid positional selectors. Retain assertions for measurements, materials, assembly view and fresh-browser reopen. Run the entire test, including later text selectors.

Preserve the following receiver behavior while resolving the seven paths under `new ui/src/`.

| Path | What must survive |
| --- | --- |
| `ModernApp.tsx` | Shared scene identities and a single conversion at the display boundary |
| `components/BodyDesign/ComponentDesignView.tsx` | Scene picking, material selection and transforms with tagged and untagged inputs |
| `components/BodyDesign/ComponentDesignView.units.test.tsx` | Both sides added tests. Preserve both sets of assertions and run them on the result. |
| `components/BodyDesign/InteractivePartEditor.tsx` | 50 mm editor move on an m-tagged part persists as 0.05 m |
| `components/geometry/SketchEditor.tsx` | Preserve #48 physical joins, invalid-profile refusals and import scale |
| `offline/projectPersistence.ts` | Keep 005 part and occurrence revisions, unknown-unit behavior and 008 safe recovery |
| `offline/usdExport.ts` | Preserve the 003 physical scale and stage units in exported world coordinates |

Reuse `offline/partContract.ts` as the authority for units. Compare 100 mm and 10 mm under the same camera plane, with independent ray picking. #49 reports projected ratios 9.98 and 10.62. The second differs from 10 by 6.2%. Check projection, depth and clipping before concluding whether geometry or the demonstration is at fault. Measure USD world bounds separately. Do not mark 007 passed based on the 10:1 exported ratio alone.

## For the CAD owners of 015 and 016

**015.** Bring the datum and recompute behavior from #37 into the existing `ExtrusionSpec` document and revision model. Avoid adding a second document store. Compare the source fixture with a separately authored receiver case. At 100 × 60 × 6 mm a centered Ø9 mm through-hole leaves `36000 − π × 4.5² × 6` mm³. Change width to 120 mm and thickness to 8 mm. Check the new datum, through depth, suppression, missing datum, revision conflict and restore after reopen. A representation adapter is still required.

**016.** The real regression suite is `tests/test_cad_mass_properties.py`. Run [the independent F15 probe](check_f15.py) with the product checkout as the working directory. Point PROBE to the absolute path in this coordination checkout. Use Python 3.12 with the corresponding `cad_service/requirements-test.txt` or `cad_service/requirements-mesh-test.txt` in separate environments. For pytest suites, install pytest alongside those requirements. The probe writes only to a temporary document store.

```sh
"$EXACT_PYTHON" -B -m cad_service.capability
"$EXACT_PYTHON" -B "$PROBE" --backend exact
"$MESH_PYTHON" -B "$PROBE" --backend mesh
```

| HTTP case | #48 on both backends | #51 on both backends |
| --- | --- | --- |
| Closed triangle, 100 × 60 mm by 6 mm | 200, 18,000 mm³ | 200, 18,000 mm³ |
| Same input explicitly open, directly or inside translate or assembly | 200, 18,000 mm³ in each case | 422 with no volume in each case |
| Editor extrusion of the open drawing | 422, file unchanged | 422, file unchanged |
| Saved open drawing measurement | 200, 18,000 mm³, persisted JSON changed | 422, saved JSON byte-identical |

The probe exited 1 on #48 and 0 on #51 on each backend. The six new regression tests gave five failures and a passing control before the change. With the fix, the combined focused suites below passed 196 tests and 13 subtests in exact mode. The pinned mesh environment passed 190 and 8 subtests with six exact-only skips. No full desktop rebuild for #51 is claimed.

```sh
python -B -m pytest -p no:cacheprovider -q -rs tests/test_open_sketch_mass.py tests/test_cad_mass_properties.py tests/test_plate_extrusion.py tests/test_cad_document_persistence.py tests/test_cad_service_contract.py tests/test_sketch_plate_013.py
```

**004 real-library recheck.** The host resolved the system `libGL.so.1.7.0`. On #48, CadQuery 2.8.0 and OCP 7.9.3.1.1 reopened the 10 mm STEP cube at 999.9999999999998 mm³, absolute error 2.27 × 10⁻¹³ mm³. The exact metrology, plate and mass suite passed 26 tests and nine subtests. The first setup exhausted temporary disk space. A fresh environment with a shared package cache restored the dependencies. The first metrology run lacked the Node OCCT reader and OpenUSD. Reusing the matching UI lockfile installation and adding `usd-core==26.11` resolved those six failures. This check covers headless geometry and STEP, with graphical hardware, AR/VR, measurement access and engineering qualification still separate.
