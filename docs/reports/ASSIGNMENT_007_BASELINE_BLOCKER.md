# Assignment 007: baseline and prerequisite blocker

**Status: blocked; no viewport functionality implemented. Do not merge as completion.** This branch contains a numerical baseline test, not a mixed-unit solution or an independent review.

## Base and prerequisites

- Task branch `arena/4c5c9dc6-szm-forge`, based on `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`; `git fetch origin main` found the same SHA. Thus no difference from the assignment planning baseline. The older execution file names PR #16's `97e8582...`; current main includes later accepted commits through PR #20.
- No accepted SHA for assignment 003 or 005 was identified in current main or the visible PR list. PR #19's unmerged mechanical catalogue contract (`94dedc1a7d486eb9f59e5480f6d33af0b23b2753`) is not the assignment 005 desktop project/occurrence contract. PR #7 is an unmerged integration candidate, not evidence that 003 or 005 was accepted. PR #22 is an unmerged UI path rename, so the active main path remains `new ui/`.
- Inspected the [003 reviewed mailbox](https://github.com/Enigmaticzain/szm_forge/blob/docs/forge-75-day-agent-plan/agent_plans/75-day-plan/baselines/SZM-Forge-reviewed-CAD.mbox): SHA-256 `a96d8411da4090671b86966a8f76c0c627839f50030edb9348bb921922d93416` as specified. `git apply --check` succeeds on main, consistent with missing changes. Its `lengthUnit` field is used **only as a test input** here. This does not replace 003 integration, its checks, or the 005 canonical contract. The reviewed mailbox is not applied.
- Main's `SceneObject` and `PersistedSceneObject` lack unit metadata, and the codec explicitly reconstructs fields. STEP import creates metre-scaled geometry; the primitive editor authors size 100, while USD writes raw numbers with a stage-level unit. This baseline cannot reliably distinguish legacy mm from metres. Inventing a new serialization/migration interpretation before 003/005 risks destructive unit changes and violates the roadmap gate.

## Numerical reference and observed baseline

`new ui/src/offline/mixedUnitBaseline.test.ts` uses a synthetic Three.js 10 mm cube fed through the **production** OCCT-mesh-to-geometry adapter, plus a 100 mm primitive. `lengthUnit` represents the reviewed mailbox's prospective tags; main ignores them. The independent analytical reference is 100 mm = 0.100 m, 10 mm = 0.010 m, and 50 mm = 0.050 m, ratio 10:1. Position and geometry are authored numbers, not changed in the fixture.

| Probe | Expected | Observed at base |
|---|---|---|
| STEP mesh adapter | 0.010 m width | approximately 0.010 m (Float32, tolerance 1e-7) |
| USD metre stage, 100 mm object translated 50 mm | width 0.100 m, translate 0.050 m | width 100 m, translate 50 m; 10 mm control width 0.010 m |
| Part editor sync approximation | ratio 10 | approximately 1,000,000 (100 vs 0.0001 scene units) |
| Assembly editor sync approximation | ratio 10 | approximately 10,000 (100 vs 0.01 scene units) |

The two geometry checks reproduce the current source's scaling rules using `createBendedGeometry`, `THREE.Mesh`, and `Box3`; they do **not** mount the editor, drive controls, measure pixels at two zoom levels, or test picking. In particular, current part-editor synchronization scales custom geometry by `size` unless `isPreScaled`; assembly avoids this. Their source-level duplication can go stale: replace these probes with actual component/browser integration tests after the viewport boundary is implemented. The adapter fixture does not parse a STEP file; the existing stepImport suite separately covers an actual STEP and WASM. The three `.fails` cases encode outstanding failures, not acceptance. Remove expected-failure markers after implementing and update probes to use production transforms, not copied rules.

## Commands and results

In `new ui/`, Node v22.22.3, npm 10.9.8; Linux x86_64 sandbox, 2 CPUs, ~3.8 GiB RAM. No new production dependency: existing lockfile installs Three.js 0.185.1 (MIT, https://github.com/mrdoob/three.js) and occt-import-js 0.0.23 (LGPL-2.1, https://github.com/kovacsv/occt-import-js). Existing attribution/licenses remain intact.

- `python3 scripts/forge_dev.py doctor` (repo root): exit 0; clean base, CMake/CTest and code-review-graph unavailable.
- `PUPPETEER_SKIP_DOWNLOAD=1 npm ci --no-audit --no-fund`: exit 0, ~9 s; no browser downloaded.
- `npm test -- src/offline/stepImport.test.ts src/offline/usdExport.test.ts src/offline/projectPersistence.test.ts`: exit 0, 32 passed, ~2.4 s (before new test).
- `npm test -- src/offline/mixedUnitBaseline.test.ts`: exit 0, 1 passed and 3 **expected failures**, ~1.7 s.
- Negative probe: copy the baseline test with `sed 's/it\.fails(/it(/g'` to `src/offline/mixedUnitAcceptanceProbe.test.ts`, run `npm test -- src/offline/mixedUnitAcceptanceProbe.test.ts`, remove the temporary file. Exit 1: 3 failed, 1 passed; the two measured ratios and USD discrepancy are above. This is a test of the existing numerical code paths, not independent acceptance.
- `npm test`: first run exit 1 because it raced with removal of the temporary probe above; after the probe was removed reran unchanged, exit 0, 23 files, 141 passed and 3 expected failures, ~18 s. jsdom emits pre-existing canvas `getContext` not-implemented messages.
- `npx tsc --noEmit --pretty false`: exit 0, ~11 s.
- `npm run build`: exit 0, ~15 s; pre-existing unresolved grid asset and Node module externalization warnings. Generated tracked `dist/index.html` was restored to its clean pre-build state and is not part of this change.
- `python3 scripts/agent_handoff.py --task 007`: exit 0 (repo root). This report fills in its template; commit/head is available from git/PR rather than embedding a self-referential SHA.

## Next owner / acceptance gaps

Release owner: identify, accept, and integrate 001/003/005 and provide exact SHAs and the contract/migration decisions. Then implement the normal component and assembly scene boundary, persistence-safe tagged/legacy behavior, common-unit picking/measurement, inspector and gizmo inverse transforms, and safe boolean behavior without consuming operands on failure. Cover snapping, bending/deformation and custom geometry rather than double scaling. The 50 mm inspector edit on a metre-tagged part must change stored coordinate by 0.05 m; warn before editing unknown units. Verify both USD stage units and save/reopen without converting authored numbers.

No mixed-unit browser demonstration, two-zoom pixel extents, picking/selection, measurement, inspector/gizmo, boolean failure preservation, legacy warning, or independently reviewed result has been delivered. No browser was available on PATH and no browser was installed; a browser test on a real accepted integration SHA is still mandatory. No OpenUSD runtime verification or independent second-agent review was performed. This baseline alone must not be treated as an implemented feature or used to unlock dependent work.
