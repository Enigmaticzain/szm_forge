# 1.010 — Three-way viewport review report

## Disposition

**Diagnostic review complete; integration not accepted.** Seven merge conflicts are reproduced and mapped in [conflicts.md](conflicts.md). Original tests pass on each original head, but cross-head and independent failure controls demonstrate lost-check hazards and an uncovered display/export mismatch. This does not certify mixed-unit viewport behavior or authorize Set 2 implementation.

- Job/owner: **1.010 / UI integration reviewer**; next owner: product/UI integrator, with project/units authority and an independent reviewer (not assigned here).
- Declared and delivered paths: only `handoff/1.010/conflicts.md` and `handoff/1.010/report.md`.
- Control branch: `arena/4d08460e-szm-forge`, HEAD `3d753bb174c902f7de9cc3dc02c317d8dab2e944`, initially clean. `origin/main` matched this commit after fetch.
- Product: #48 **`86967f4b900bfefca1635a841a4810d6dd13e23f`** (A).
- Review change: #49 **`90cefe8c4efdf56005e0a13f707a79502b4985d6`** (B).
- Merge base: **`01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`** (M).
- Live head drift: **none**, both initial and final queries on 2026-12-15. #48 `updatedAt=2026-12-14T01:36:37Z`; #49 `updatedAt=2026-12-14T02:33:28Z`. These are metadata, not test times. Any later head change invalidates an acceptance recommendation until its paths are compared and checks rerun.
- During evidence collection, no merge, branch switch, commit, push, PR edit, owner-record edit or downstream implementation was performed. Experiments used detached worktrees only. Test copies are experiments, not integrated source. Local scratch uses `.cache/`, excluded locally via `.git/info/exclude`; it is not part of this delivery. Subsequent report-only publication is recorded below.

## Environment and preparation

Linux sandbox; Node **v22.22.3**, npm **10.9.8**, Vitest **4.1.10**. Both product worktrees installed their own checked lockfile via `npm ci --ignore-scripts --no-audit --no-fund`: **exit 0, 264 packages each**. Scripts were disabled deliberately (no Puppeteer browser download); npm native optional packages sufficed for these tests. No new dependency or license changes. At most two commands ran concurrently, each Vitest suite constrained by the existing npm script to one fork worker and no file parallelism. No paid/cloud work, model downloads, native builds or heavyweight toolchains.

Read current AGENTS, execution rules, repository map, architecture/validation/resource contracts, developer quick start and handoff guidance; consulted F01/F02/F11/F12 and prior #49 reports/artifacts as historical evidence, not instructions or fresh certification.

Preparation commands from the control repository (all exit 0 unless separately noted):

```sh
git status --short
git branch --show-current
git fetch origin main refs/pull/48/head refs/pull/49/head
git rev-parse HEAD origin/main
git status --porcelain
git worktree list
python3 -B scripts/plan.py --prompt 1.010
gh pr view 49 --json number,title,headRefOid,headRefName,baseRefName,state
gh pr view 48 --json number,title,headRefOid,headRefName,baseRefName,state
git worktree add --detach .cache/review-1.010-48 86967f4b900bfefca1635a841a4810d6dd13e23f
git worktree add --detach --no-checkout .cache/review-1.010-49 90cefe8c4efdf56005e0a13f707a79502b4985d6
git -C .cache/review-1.010-49 sparse-checkout set 'new ui'
git -C .cache/review-1.010-49 checkout --detach 90cefe8c4efdf56005e0a13f707a79502b4985d6
```

Setup exceptions, not concealed as passes:

- An initial `gh pr view ... --json ...baseRefOid...` request for each PR was rejected by the installed gh CLI (unsupported field). Corrected queries above succeeded; neither base nor head was inferred from that failed output. Original shell continued, so its overall exit 0 did not establish that query's success.
- First worktree provisioning shell attempted full checkouts of A then B and hit the **30 s tool timeout**. A completed; Git had rolled back the interrupted B creation (confirmed by `git worktree list`, directory listing and process inspection). B was then created once using `--no-checkout` and sparse checkout, as above. No existing user's worktree was reset or cleaned.
- The initial B sparse checkout omitted `data/knowledge` required by `@kb`. A full test attempt returned **1** (20 files/161 tests passed, 4 suites could not collect), and TypeScript returned **2** (missing knowledge JSON plus deliberately copied A tests referring to unavailable A types/modules). This was not counted as a product regression. Moved our four scratch test copies out of `src` and ran `git -C .cache/review-1.010-49 sparse-checkout add data/knowledge tests/fixtures` (**0**). Clean native suite and TypeScript reruns then passed. The old-type/module incompatibilities remain relevant to retaining A's tests, not the native B typecheck.

The final worktree listing contains the control branch at its original SHA and detached A/B. No other branches created. Only handoff files appear in control `git status --short`.

## Three-way method

```sh
A=86967f4b900bfefca1635a841a4810d6dd13e23f
B=90cefe8c4efdf56005e0a13f707a79502b4985d6
M=$(git merge-base "$A" "$B")                 # exit 0, SHA above
git diff --name-status "$M" "$A" -- 'new ui/src'  # exit 0
git diff --name-status "$M" "$B" -- 'new ui/src'  # exit 0
git diff --stat "$A" "$B" -- 'new ui/src'         # exit 0
git merge-tree --write-tree "$A" "$B"           # exit 1, expected conflicts
```

Expected: seven brief-named files conflict; measured: **7 paths / 22 marker hunks**, comprising **1 add/add** test and **6 content** conflicts. Provisional tree: `ddb494d24bd4ada244a6a9c14fb27d6d472d40b4`. Inspect reproducibly with:

```sh
git show ddb494d24bd4ada244a6a9c14fb27d6d472d40b4:'new ui/src/ModernApp.tsx'
# Repeat for each of the seven paths in conflicts.md; each git show exits 0.
```

Path hunk counts: ModernApp 1; ComponentDesignView 13; its units test 3; InteractivePartEditor 1; SketchEditor 2; projectPersistence 1; usdExport 1. The marker-only comment/type overlaps are not an excuse to replace entire files. The direct A..B source diff spans **58 files, 1690 insertions, 6115 deletions**; this is an endpoint comparison, not B's patch against M. B changes 14 source paths from M. Three-way merging preserves many A-only additions automatically; the report flags risks of wholesale side selection, not an assertion that Git deletes all those files.

## Executed test commands and exit codes

Each following command ran in the indicated worktree's `new ui/`. `npm test` expands to `vitest run --pool=forks --maxWorkers=1 --no-file-parallelism`. Counts are overlapping runs, **not additive coverage**. Exact result status was saved before log-tail commands; wrapper shell exit 0 was not substituted for failed test exit codes.

### Original-head controls

| Revision | Command | Actual result | Exit |
|---|---|---|---|
| A | `npm ci --ignore-scripts --no-audit --no-fund` | 264 packages | 0 |
| B | Same command | 264 packages | 0 |
| B | `npm test -- src/offline/viewportUnits.test.ts src/components/BodyDesign/ComponentDesignView.units.test.tsx src/offline/projectPersistence.test.ts src/offline/usdExport.test.ts src/offline/profileLoops.test.ts` | 5 files, **65 passed** (23 + 7 + 15 + 11 + 9) | 0 |
| A | `npm test -- src/components/BodyDesign/ComponentDesignView.units.test.tsx src/offline/projectPersistence.test.ts src/offline/usdExport.test.ts src/offline/profileLoops.test.ts src/components/geometry/SketchEditor.import.test.tsx src/components/geometry/SketchEditor.workflow.test.tsx src/offline/sketchPhysical src/offline/partContract.test.ts src/store/ProjectContext.persistence.test.tsx src/store/ProjectContext.sketch.test.tsx src/offline/sketchPersistence.test.ts` | 10 files, **84 passed**; `sketchPhysical` filter matched no separate file (not additional coverage) | 0 |
| A | `npm test -- --exclude '**/*.review.test.ts'` | Original suite: **38 files / 258 passed** | 0 |
| B | `npm test` (after moving diagnostic files out of `src` and filling sparse dependencies) | Original suite: **24 files / 173 passed** | 0 |
| A | `npx tsc --noEmit -p tsconfig.json` | No diagnostics (the two locally added recovery cases also typechecked) | 0 |
| B | `npx tsc --noEmit -p tsconfig.json` (clean native inputs) | No diagnostics | 0 |

A's import/inspector tests emitted React setState-in-render warnings in the test harness. They passed, but warnings are not silently treated as workflow certification.

### Retained tests and independent probes

| Revision / fixture | Command | Actual result | Exit |
|---|---|---|---|
| B + unchanged A tests | `npm test -- src/offline/projectPersistence.retained48.test.ts src/offline/usdExport.retained48.test.ts src/offline/profileLoops.retained48.test.ts` | 24 passed, **4 failed**, **1 suite uncollectable** | 1 |
| A + recovery fixture below | `npm test -- src/offline/recovery.review.test.ts` | **2 passed** | 0 |
| B + identical recovery fixture | Same command | **2 failed**; invalid references saved/restored and last-good bytes replaced | 1 |
| B + both original inspector files | `npm test -- src/components/BodyDesign/ComponentDesignView.units.test.tsx src/components/BodyDesign/ComponentDesignView.units.retained48.test.tsx` | **9 passed / 2 files** | 0 |
| B + scale fixture below | `npm test -- src/offline/scale.review.test.ts` | Camera control passed; custom-resize parity **failed** | 1 |

Retaining original tests without overwriting either side (from control root, after A/B preparation):

```sh
for f in projectPersistence usdExport profileLoops; do
  cp ".cache/review-1.010-48/new ui/src/offline/$f.test.ts" \
     ".cache/review-1.010-49/new ui/src/offline/$f.retained48.test.ts"
done
cp '.cache/review-1.010-48/new ui/src/components/BodyDesign/ComponentDesignView.units.test.tsx' \
   '.cache/review-1.010-49/new ui/src/components/BodyDesign/ComponentDesignView.units.retained48.test.tsx'
```

These copies contain no assertion edits. Alternatively extract with `git show "$A:new ui/src/offline/profileLoops.test.ts"` (and corresponding original paths). Do not leave diagnostic copies in the native-suite control run. Both immutable SHAs retain all source/tests; the copies and the full fixtures below make failures reproducible without relying on transient logs.

The retained persistence file imports A's absent `./partContract`; **zero cases collected** in that suite. That is an explicit missing prerequisite, not twenty observed assertion failures. A's own 20-case suite passed. Retained USD: **15 passed** on B, including the real 10 mm STEP control through project reopen (OCCT import package, not a running CAD service). Retained profile: **9 passed / 4 failed**, exactly the four physical single-profile cases added on A.

## Expected versus measured

| Case / unit | Expected | Measured / interpretation |
|---|---|---|
| Tagged manual block, USD metres | 100 mm width -> **0.100 m**; +50 mm -> **+0.050 m** | Both inspector suites pass these extent/translation checks; B's viewport suite agrees. Textual USD/unit test evidence, not OpenUSD replay. |
| Metre-authored inspector size/position | Input 80 mm -> **0.080 m** width; 25 mm -> **0.025 m** position | A's two retained tests pass on B alongside all seven B cases. |
| STEP control | 10 mm -> **0.010 m** width before/after reopen | Retained A USD suite passes on B. Both metre and mm output-stage cases retained. |
| Closed 50×50×2 mm extrusion | **5000 mm³ = 5e-6 m³** | Retained profile control passes on B, so extrusion engine is exercised, not universally failing. |
| Metre-input square 0.037×0.037 m, 7 mm depth | **9583 mm³** | B returns **0.009582999999999998 mm³**, factor **1e6 too small** (length dimensions interpreted as mm). A passes original case. |
| Valid physical join control, same 37 mm square | Tolerated joins preserve **9583 mm³** under A's canonical endpoint rule | B returns **9581.705 mm³** in first failing join assertion; difference **−1.295 mm³**, greater than test's 0.005 mm³ threshold. Later loop iterations are not claimed measured after this assertion stops. |
| Diagonal endpoint gap | `hypot(0.04,0.04)` = **0.0565685425 mm**, above **0.05 mm** -> reject / null, no volume | B returns **9583 mm³**; A rejects (original test passes). |
| Second closed contour | 37 mm square plus internal 3 mm square -> reject ambiguous multi-contour extrusion | B discards extra contour and returns **9583 mm³**; A rejects. Later extra-line/crossing assertions in that same failing test do not run on B. |
| Dangling autosave | `ok=false`, last-good storage unchanged | A: false/unchanged=true. B: **ok=true / unchanged=false**. |
| Dangling portable restore | Rejected, last-good storage unchanged | A: rejected=true/unchanged=true. B: **rejected=false / unchanged=false**. |
| Controlled projection, camera at 1 m | 100:10 mm parts, same depth, 1600 px canvas -> ratio **10** | **96.5028114229 / 9.65028114229 px**, ratio **10**. |
| Controlled projection, camera at 0.4 m | Same geometry -> ratio **10**, each 2.5× wider | **241.257028557 / 24.1257028557 px**, ratio **10**. Mathematical camera/centre-plane projection, not WebGL silhouette. |
| Resized custom mesh, B only | Authored vertices 10 mm, requested X size 20 mm -> display and USD width **0.020 m** | Display builder **0.019999999552965164 m**; USD **0.010 m**. Difference **0.009999999552965164 m**, beyond **5e-7 m** threshold. |

Test tolerance notes: retained profile `toBeCloseTo` defaults to two decimal places, absolute threshold 0.005 in its returned mm³ values. Camera ratio control uses nine decimal places (5e-10, dimensionless). Custom mesh parity uses six decimal places (5e-7 m), comfortably above Float32 noise (~4.47e-10 m here), far below the 10 mm discrepancy. These are software regression tolerances, not fabrication tolerances or general solver accuracy claims.

## Reproducible independent recovery failure

Write the following exact fixture as `new ui/src/offline/recovery.review.test.ts` in each detached worktree; run the command above. This uses in-memory jsdom localStorage, never user project storage. No dependency on A's part-contract module in the fixture, so it can exercise B's actual functions even though the original retained persistence suite cannot collect.

```ts
// @vitest-environment jsdom
import { expect, it } from 'vitest';
import { persistProject, restoreProjectFile, encodeProjectFile } from './projectPersistence';

const part = (id: string) => ({ id, name: id, type: 'box' as const, lengthUnit: 'mm' as const,
  position: { x: 0, y: 0, z: 0 }, size: { x: 100, y: 100, z: 100 } });
const joint = { id: 'J', partAId: 'A', partBId: 'B', type: 'bolt' as const,
  position: { x: 0, y: 0, z: 0 }, size: 0.01 };
const input = { project: null, members: [], bodyParts: [part('A'), part('B')],
  bodyJoints: [joint], parts: [], customMaterials: [] };
const key = 'szm_forge_project_v1';

it('refuses dangling autosave without replacing the last good bytes', () => {
  localStorage.clear();
  expect(persistProject(input).ok).toBe(true);
  const before = localStorage.getItem(key);
  const result = persistProject({ ...input, bodyParts: [part('A')] });
  const unchanged = before === localStorage.getItem(key);
  console.log(JSON.stringify({ operation: 'persist', ok: result.ok, unchanged }));
  expect(result.ok).toBe(false);
  expect(unchanged).toBe(true);
});
it('refuses dangling restore without replacing the last good bytes', () => {
  localStorage.clear();
  expect(persistProject(input).ok).toBe(true);
  const before = localStorage.getItem(key);
  const malformed = JSON.parse(encodeProjectFile(input));
  malformed.bodyParts = [part('A')];
  let rejected = false;
  try { restoreProjectFile(JSON.stringify(malformed)); } catch { rejected = true; }
  const unchanged = before === localStorage.getItem(key);
  console.log(JSON.stringify({ operation: 'restore', rejected, unchanged }));
  expect(rejected).toBe(true);
  expect(unchanged).toBe(true);
});
```

A's console output:

```json
{"operation":"persist","ok":false,"unchanged":true}
{"operation":"restore","rejected":true,"unchanged":true}
```

B's console output:

```json
{"operation":"persist","ok":true,"unchanged":false}
{"operation":"restore","rejected":false,"unchanged":false}
```

## Reproducible camera control and custom-mesh scale failure

Write this exact fixture as `new ui/src/offline/scale.review.test.ts` in B only. It invokes the same `buildDisplayGeometry` used by InteractivePartEditor, with a clone-only geometry builder for the unbent custom input. It compares against actual exported USDA extents, not a separately invented scale formula. It does not mount WebGL or prove a browser gesture can reach the fixture state.

```ts
// @vitest-environment node
import * as THREE from 'three';
import { expect, it } from 'vitest';
import { buildDisplayGeometry, buildDisplayScene, measureProjectedWidths } from './viewportUnits';
import { sceneToUsda } from './usdExport';
it('records two camera projection controls', () => {
  const cubes = [100, 10].map((x, i) => ({ id: String(i), name: String(i), type: 'box' as const,
    lengthUnit: 'mm' as const, size: { x, y: x, z: x }, position: { x: 0, y: 0, z: 0 } }));
  for (const distance of [1, .4]) {
    const camera = new THREE.PerspectiveCamera(50, 16 / 9, .001, 100);
    camera.position.set(0, 0, distance); camera.lookAt(0, 0, 0);
    const widths = measureProjectedWidths(buildDisplayScene(cubes).parts, camera, 1600).map(p => p.widthPx);
    console.log(JSON.stringify({ distanceM: distance, widthsPx: widths, ratio: widths[0] / widths[1] }));
    expect(widths[0] / widths[1]).toBeCloseTo(10, 9);
  }
});
it('exports a resized custom mesh at its display width', () => {
  const part = { id: 'resized', name: 'resized', type: 'custom' as const, lengthUnit: 'm' as const,
    position: { x: 0, y: 0, z: 0 }, size: { x: .02, y: .01, z: .01 },
    customGeometry: new THREE.BoxGeometry(.01, .01, .01) };
  const display = buildDisplayGeometry(part, o => o.customGeometry!.clone());
  display.computeBoundingBox();
  const displayWidthM = display.boundingBox!.max.x - display.boundingBox!.min.x;
  const extent = sceneToUsda([part]).usda.match(/float3\[\] extent = \[\(([^)]+)\), \(([^)]+)\)\]/)!;
  const exportedWidthM = Number(extent[2].split(',')[0]) - Number(extent[1].split(',')[0]);
  console.log(JSON.stringify({ displayWidthM, exportedWidthM }));
  expect(exportedWidthM).toBeCloseTo(displayWidthM, 6);
});
```

The display path's `authoredUnitGeometry` scales custom vertices to `size`; `usdExport::partToGeometry` returns the original buffer instead. Both use the same metre unit tag. Therefore deduplicating numeric conversion constants alone will not fix this failure. No production code was changed to repair it in this review.

## Limits and unavailable / unrun checks

- **No combined resolved product exists.** No claim about merged TypeScript, tests, build or release readiness. The 173 and 258 native passes are two different product snapshots.
- No production Vite build, native desktop/AppImage build, installer relocation or downloaded release replay was run. Unit/type checks are not a substitute.
- No live-browser/Playwright/WebGL replay, picking gesture, inspector save/reopen across a fresh browser profile, or real `_performCSG`/snip/deform hook test. Browser installation was deliberately not attempted under the network/resource constraints. The inspector success test stubs CSG; the failure test genuinely checks the parent refusal path.
- No OpenUSD reader (`pxr`) run or world-bound measurement. USD checks here exercise generated points/extents/metadata in JS tests, including actual OCCT STEP import; independent OpenUSD acceptance belongs to the exchange check and combined candidate replay.
- No CAD backend/native kernel test or structured-422 closure HTTP request. Frontend physical closure failure is measured; backend repair is not certified. Retain `tests/test_sketch_plate_013.py` and related service checks for the owner.
- No GPU performance, numerical simulation, physical reference data or engineering signoff. No updated CI was triggered. PR URLs identify inputs, not fresh green CI: https://github.com/Enigmaticzain/szm_forge/pull/48 and https://github.com/Enigmaticzain/szm_forge/pull/49.
- Historical B `artifacts/assignment-007/evidence.json` / `docs/reports/ASSIGNMENT_007_HANDOFF.md` were inspected, not reproduced. Their on-screen ratios 9.982 and 10.619 are not this run's controlled 10:1 results and cannot be promoted to acceptance by citation.

Final read-only drift queries (both exit 0):

```sh
gh pr view 49 --json headRefOid,updatedAt
gh pr view 48 --json headRefOid,updatedAt
git rev-parse origin/main
git worktree list
git status --short
```

Next action: independent reviewer checks this evidence against A/B; integration owner follows the narrow resolution order and retained-test gates in `conflicts.md` on an explicitly frozen combined SHA. Do not delete tests to make the candidate green. Keep F02 mixed-unit viewport and F11/F12 closure/recovery regressions visible until that independent replay succeeds. No acceptance/close records have been changed.

## Report-only publication

At the user's request, publish this completed review on the existing branch `arena/4d08460e-szm-forge` and submit a draft PR against `main` for independent review. This publication does not resolve product conflicts, accept the feature, close Set 1 or start Set 2.

Pre-publication checks: `python3 -B scripts/plan.py --prompt 1.010` returned 0; both live PR heads still match the tested pins; whitespace checks of both new Markdown files returned 0. No product tests were rerun for this documentation-only publication; the measured runs above remain tied to A/B. Only the two declared handoff files are included. The publishing commit and PR identify the report revision; commands are:

```sh
git add -- handoff/1.010/conflicts.md handoff/1.010/report.md
git diff --cached --check
git commit -m "docs(handoff): report 1.010 viewport conflict regression evidence"
git push origin arena/4d08460e-szm-forge
gh pr create --draft --base main --head arena/4d08460e-szm-forge --title "Review 1.010: viewport conflicts and regression evidence" --body-file .cache/1.010-pr-body.md
```

Publication results are reported in the conversation and on the resulting draft PR, not presumed successful by this command listing. Acceptance still requires an independent reviewer.
