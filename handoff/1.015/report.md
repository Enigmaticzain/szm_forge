# 1.015 — Hole-feature browser acceptance fixture

## Disposition and scope

**Diagnostic task complete; hole feature not accepted.** The same standalone Playwright fixture ran against both pinned dashboard implementations. It demonstrates working authored UI state on the submission, missing receiver entry points, and an actual undo failure. Geometry, durable revisions and exact bore measurements remain unverified here.

Deliverables only:

- `handoff/1.015/ui_flow.spec.ts` — proposed browser regression/acceptance fixture, separate from production components and existing test discovery.
- `handoff/1.015/report.md` — this evidence and receiver-action map.

Job owner: CAD workflow tester. Next owners: CAD/feature-history integrator for the receiving extrusion model, plus an independent reviewer. This task does **not** implement 3.001, modify its prerequisites, accept a feature, close Set 1 or change owner records.

### Exact revisions and drift

| Input | Full SHA | Live head compared to pin |
|---|---|---|
| Submitted #37 | `a9474cdccfae583483ab2ee634cef691738fd8b6` | Equal at initial and final query; no changed paths |
| Receiver #48 | `86967f4b900bfefca1635a841a4810d6dd13e23f` | Equal at initial and final query; no changed paths |
| Current plan on `origin/main` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | Unchanged after final fetch |
| Previously published report-only branch tip | `7dc91a377c35bbf98c8e161a5ea993fdd77fffce` | Local control was fast-forwarded to this existing remote tip; see preservation note |

PR links identify inputs, **not** fresh green CI: [#37](https://github.com/Enigmaticzain/szm_forge/pull/37), [#48](https://github.com/Enigmaticzain/szm_forge/pull/48).

The control checkout initially presented the two earlier 1.010 reports as untracked at `3d753bb...`, although the remote session branch already contained their published commit. Both local files were compared byte-for-byte with `7dc91a377...` and were identical. Staging those identical paths allowed `git merge --ff-only origin/arena/4d08460e-szm-forge` to restore the existing branch history without resetting, switching branches, deleting, modifying or losing either report. The new task changes only `handoff/1.015/`. Experiments used two detached worktrees; no product code edits were made, and both product worktrees ended clean.

### Fixture identity

SHA-256 of both the delivered file and the exact copy executed for both final runs:

```text
43bf09be9bbaa96d05d1c48b682f4794bea9614bda68de66eaa69112372d69fa
```

The fixture requires `SZM_HOLE_TESTED_SHA` to avoid revisionless evidence. It does not verify Git over the browser; the runner must check the worktree SHA as in the commands below. If either PR head changes, compare its pin-to-new-head paths and rerun on the new revision before recommending acceptance.

## What was actually exercised

The relevant product is **`webui/`**, not the desktop `new ui/` shell. `webui/src/App.tsx` renders `CadWorkbench` for `activeView='cad-workbench'`. Both tests use the real dashboard, loading screen and CAD navigation. No component mount harness, request interception, fake CAD response, DOM injection, seeded project, private React-state writes or production selector changes were used.

The fixture has three explicitly separated levels:

1. **Passing controls:** navigate to the real workbench; establish generic CAD actions; independently verify toolbar Undo/Redo perform view navigation.
2. **Authored UI-state checks:** diameter 9 → 11 mm, feature-tree reselection, suppression/unsuppression and required feature undo/redo. These do not claim a drilled solid, backend command or mesh correctness.
3. **Opt-in exact-service gate:** a real OCCT service, bore readout after recompute, resize/diameter change, reselection, suppression, and save/reopen after a fresh page reload. This tier was explicitly **skipped**, not passed. It requires `SZM_HOLE_EXACT=1` and `SZM_HOLE_DISPOSABLE=1`; it writes a uniquely named document, so the service must use a disposable `SZM_CAD_DOCUMENT_DIR`.

The skipped exact-service case is a proposed flow, not an executed/qualified acceptance path. In particular, the receiver's existing save caption is `SAVE AS rN` whereas the submission uses `SAVE REVISION`; the exact-service case intentionally targets the submitted plate surface. The integrator must map the document save action to the final receiver UX without changing the substantive identity/revision/reopen assertions.

## Selectors and responsible production paths

Selectors below are observed source/DOM contracts, not invented receiver affordances. Feature accessible names concatenate display name and stable ID (for example `Hole · through allhole-1`); the fixture uses a regex plus the child `[title]` identity and `aria-pressed` rather than a pixel coordinate or list index.

| Action | Selector in fixture | Submission #37 | Receiver #48 |
|---|---|---|---|
| Enter dashboard CAD | `getByRole('button', {name: /CAD WORKBENCH/})` | Present | Present |
| Generic workbench control | Exact buttons `Box`, `Sketch extrude`, `/BUILD PART/`, `SAVE NEW`; `getByLabel('Saved CAD documents')` | Present | Present |
| Begin feature plate | Exact button `Plate + hole` | `CadWorkbench.tsx` `Kind`/`KINDS`, plate state from `newPlate` | **Missing** from `Kind` and `KINDS` (lines 26–37) |
| Drill current saved sketch | Exact button `Drill centered Ø9 mm hole` (documented, not exercised by this fixture) | `CadWorkbench::drillSketch` lines 351–359; action near 1441 | **Missing**; no receiver equivalent |
| Diameter and plate dimensions | Exact labels `Diameter (mm)`, `Width X (mm)`, `Height Y (mm)`, `Thickness (mm)` | `PlateFeatures.tsx::dimension`/`editHole`, lines 65–76, 90–96, 113–115, 128 | **Missing hole inspector**. `Extrusion thickness (mm)` is not hole diameter. |
| Select extrusion/datum/hole | Role button names `/Plate extrusion.*extrude-1/`, `/Center · X\/Y midplanes.*center-1/`, `/Hole · (through all|suppressed).*hole-1/`; `[title]`, `aria-pressed` | `PlateFeatures::row` lines 98–106, rows 118–120; `onSelect=setSelectedFeature` in CadWorkbench | **Missing feature tree, selectedFeature state and datum/hole identity mapping** |
| Suppress just hole | Exact `Suppress hole` / `Unsuppress hole` | `PlateFeatures::editHole({suppressed: ...})`, lines 129–130 | **Missing hole-scoped command**. Existing `SUPPRESS` is extrusion-wide, not equivalent. |
| Recompute/measure | Exact `Recompute plate` | `editPlate` invalidates derived state; `build` line 802 measures and exports actual CAD spec | **Missing plate/hole build adapter**; generic Build and exact extrusion recompute already exist and must be retained |
| Measured reselection | `getByLabel('Selected bore')`, expected text `hole-1/wall · Ø11 mm · center (60, 30, 3) mm` | CadWorkbench bore effect lines 754–772 and readout near 1997, based on service `props.bore` | **Missing bore metadata consumption and measured-wall selection overlay** |
| Feature undo/redo | `Control+z`, then `Control+Shift+z`, with focus on hole feature row, not input | **No model transaction/history handler**. Required test fails. | **No model transaction/history handler**; flow cannot reach it because plate entry is absent |
| View undo/redo control | Exact titles `Undo view change` / `Redo view change` | Header lines 97/110 → App `handleUndoView` line 52 | Same; navigation, not feature history |
| Fresh-page restore | `CAD document name`, `Saved CAD documents`, `REOPEN + RECOMPUTE`, then same feature IDs/readout | Saved `kind='plate'` hydration branch near CadWorkbench line 499 | `applyDocumentToEditor` line 492 handles extrusion/sketch/etc., **not plate history or hole selection** |

### Exact receiver gaps and contract constraints

1. `PlateFeatures.tsx` does not exist on #48. Receiver `baseSpec`/`specFor`, plate-kind selection and saved-spec hydration cannot construct or restore the submitted `Plate` graph. There is no diameter action, `center-1` datum row or `hole-1` row to select.
2. Receiver `CadWorkbench::recomputeExtrusion` (lines 649–687) calls `POST /api/cad/documents/{id}/extrusion` with `{expected_revision, thickness, direction, suppressed}`. Its `exact-extrusion-controls` fieldset (1781–1805) supports whole-extrusion suppression and +Z/−Z/symmetric direction. **Do not reinterpret this as hole suppression**, which should leave the plate solid and only remove the cut.
3. The receiver's service `Spec` union in `cad_service/main.py` includes `ExtrusionSpec` but not the submission's plate type; `cad_service/plate.py` is absent. This is static contract evidence, not a measured HTTP rejection in this review. A UI-only transplant would not supply a working feature command.
4. The submission wraps a positive rectangular `SketchSpec` inside `Plate`, with `history.extrusion_id`, center datum and through-hole features. The receiver already has an exact extrusion contract and revision-aware operations. The feature-history owner must adapt to that model, preserve stable IDs, units and revisions, and retain current conflict/recovery behavior. This brief does **not** authorize replacing receiver files or creating a parallel project authority.
5. Both products' toolbar undo mutates **view history**. Leaving/re-entering CAD can unmount local state; a reset to default diameter after navigation is not undo. True model undo needs a documented command/transaction boundary, inverse operation, redo behavior and invalidation/revision rules. The fixture deliberately tries to undo suppression first and does not accept a native text-field undo as success.
6. The submission selects the measured wall by tree feature ID and constructs a highlight from bore metadata; no general viewport face-picking workflow was established. The fixture checks **tree reselection**, not ray-picked topological identity.

No production diff is proposed: this assignment returns a separate proposed test fixture and action inventory. Implementing adapters or undo here would start the locked downstream job.

## Measured outcomes

Same 7-test fixture, same browser/config, one worker, retries 0. No `test.fail()`/expected-failure annotation converts missing receiver actions into green checks. Counts are not additive across revisions.

| Check | #37 submission | #48 receiver |
|---|---|---|
| Workbench control | Pass | Pass |
| Toolbar Undo/Redo is view navigation | Pass | Pass |
| Diameter 9 → 11 mm, stable `hole-1` | Pass | Fail: missing `Plate + hole` |
| Reselect extrusion → hole, datum → hole | Pass: `aria-pressed` follows selection; diameter remains 11 mm, ID remains `hole-1` | Fail at missing entry, **not** a measured downstream reselection failure |
| Suppress/unsuppress hole | Pass: label/flag toggles and diameter remains 11 mm | Fail at missing entry; existing extrusion suppression was not substituted |
| Feature undo, then redo | **Fail:** Ctrl+Z does not unsuppress hole | Fail at missing entry; no receiver feature-undo gesture reached |
| Exact-kernel/bore/persistent reopen | **Skipped**, real service not provisioned | **Skipped**, real service not provisioned |
| Final totals | **5 passed / 1 failed / 1 skipped, exit 1**, 184.394 s | **2 passed / 4 failed / 1 skipped, exit 1**, 188.482 s |

### Passing control and meaningful failure

The real workbench and view-navigation controls passed on **both** products, so receiver failure is not just a broken URL, loading screen or missing dashboard. The submission then successfully edits the same real `PlateFeatures` control exercised by its own CadWorkbench.

The submission's pre-undo suppression check establishes `Unsuppress hole` is visible, `hole-1` selected, diameter 11 mm. After Ctrl+Z, the captured DOM evidence is:

```json
{
  "testedSha": "a9474cdccfae583483ab2ee634cef691738fd8b6",
  "diameterMm": 9,
  "selectedHoleId": "hole-1",
  "selected": "true",
  "suppressed": true
}
```

The required result for undoing the **last model action** is diameter **11 mm**, suppressed **false**, still in CAD with the same ID. Observed: suppressed remains **true** while diameter returns to **9 mm**. Native form editing history can undo the input even after focus moves to a button; it does not reverse the last suppression transaction. The test first asserts `Suppress hole` returns and fails after its 4 s assertion timeout. The remaining second undo/redo assertions do not run and are **not claimed measured**.

On the receiver, `openPlate` fails at `getByRole('button', {name:'Plate + hole', exact:true})` after 4 s, with `Missing plate/hole creation action`. Four tests encounter the same blocker independently; they are not evidence of four separately reached geometry defects.

### Units and numerical expectations

| Quantity | Expected | Measured status |
|---|---|---|
| Initial authored plate | 100 × 60 × 6 mm; Ø9 mm | Real submission input values asserted, passed |
| Edited diameter | Ø11 mm | Real input value asserted, passed |
| Stable authored identity | `extrude-1`, `center-1`, `hole-1` in the same plate | Rows found; selected hole ID and `aria-pressed` asserted |
| Initial cut volume | `(100×60 − π×4.5²)×6` = **35,618.296492589 mm³**; removed **381.703507411 mm³** | Analytical expectation only; no real service measurement here |
| Width-resized, diameter-edited plate | 120 × 60 × 6 mm, Ø11 mm; center **(60,30,3) mm**; volume **42,629.800933373 mm³** | Proposed exact-service assertions, **not run** |
| Suppressed hole after resizing | Full plate **43,200 mm³**, no bore readout | Proposed exact-service assertion, **not run** |
| Unchanged datum after diameter-only change | Center remains **(50,30,3) mm** on the original plate | Expected but no exact measurement here |

Inputs are asserted as exact authored strings/IDs, not fabrication metrology. The opt-in volume readout comparison uses `en-US` formatting to 6 decimal places (display quantization 1e-6 mm³); bore text also checks the formatted diameter and center. This is a **UI readout regression**, not an independent geometry tolerance or kernel qualification. Independent exported geometry measurement remains required even if the opt-in case later passes.

## Reproduction: exact preparation and commands

Environment: Linux sandbox, Python **3.11.2**, Node **v22.22.3**, npm **10.9.8**, Playwright **1.52.0**, npm `@sparticuz/chromium` **133.0.0**, browser reports **133.0.6943.0**, SwiftShader/ANGLE. One browser worker at a time; no CAD or AI service, native build, model download, paid API or cloud execution. `forge_dev.py doctor` reports cmake/ctest unavailable; this browser fixture does not require them.

Read the current plan/execution rules, architecture and validation/resource contracts, repository map and source. Prior `docs/reports/ASSIGNMENT_015_HANDOFF.md` and `webui/scripts/verify-plate-hole.cjs` at #37 were inspected for submitted selectors/workflow; their claimed backend/export measurements are **not replayed results of this review**.

Control commands (exit 0 unless noted):

```sh
git status --short --untracked-files=all
git fetch origin main
git rev-parse HEAD origin/main
git fetch origin refs/pull/37/head refs/pull/48/head
gh pr view 37 --json number,title,headRefOid,state,headRefName
gh pr view 48 --json number,title,headRefOid,state,headRefName
python3 -B scripts/plan.py --prompt 1.015
python3 scripts/forge_dev.py doctor
git worktree list
```

The plan issued Set 1 / 1.015, receiver #48. All work stays on the existing session branch; product worktrees are detached:

```sh
printf '\n/.cache/\n' >> .git/info/exclude
mkdir -p .cache
git worktree add --detach --no-checkout .cache/review-1.015-37 a9474cdccfae583483ab2ee634cef691738fd8b6
git -C .cache/review-1.015-37 sparse-checkout set 'new ui' data/knowledge tests/fixtures
git -C .cache/review-1.015-37 checkout --detach a9474cdccfae583483ab2ee634cef691738fd8b6
git -C .cache/review-1.015-37 sparse-checkout add webui
git worktree add --detach --no-checkout .cache/review-1.015-48 86967f4b900bfefca1635a841a4810d6dd13e23f
git -C .cache/review-1.015-48 sparse-checkout set 'new ui' data/knowledge tests/fixtures
git -C .cache/review-1.015-48 checkout --detach 86967f4b900bfefca1635a841a4810d6dd13e23f
git -C .cache/review-1.015-48 sparse-checkout add webui
```

All setup commands above exited 0. The initial `new ui` sparse selection was broadened once the actual dashboard path was confirmed; no desktop dependencies were installed. In each detached worktree's `webui/`, run:

```sh
npm ci --ignore-scripts --no-audit --no-fund
```

Both exited **0**, 109 packages each, using their own committed lockfiles. There are no production dependency/pin changes.

External runner dependencies (all npm traffic; no forbidden browser-download host):

```sh
mkdir -p .cache/1.015-runner
npm install --prefix .cache/1.015-runner --ignore-scripts --no-audit --no-fund --save-exact \
  @playwright/test@1.52.0 @sparticuz/chromium@133.0.0
```

Exit **0**, 23 packages. Playwright is Apache-2.0; the Chromium packaging is MIT and bundles upstream browser notices. Tools, binaries, traces, screenshots and generated data stay outside Git in ignored scratch. No library/binary is distributed by this handoff. Provisioning a browser is not evidence of CAD runtime availability.

Initial Chromium launch returned **1** for missing `libnss3.so` (also `libnssutil3.so`/`libnspr4.so`). The already downloaded Chromium package contains the needed runtime library bundle. Extract it without system installs:

```sh
node - <<'JS'
const {default:lf}=require('./.cache/1.015-runner/node_modules/@sparticuz/chromium/build/lambdafs');
lf.inflate('./.cache/1.015-runner/node_modules/@sparticuz/chromium/bin/al2023.tar.br')
  .then(console.log).catch(e=>{console.error(e);process.exitCode=1});
JS
```

Exit **0**, extracted `/tmp/al2023`. An earlier ESM attempt used the wrong default-export shape (`lambdafs.inflate is not a function`, exit 1); the CommonJS command above is the corrected one. Browser startup with `LD_LIBRARY_PATH=/tmp/al2023/lib` then returned **0**, browser **133.0.6943.0**. The first exploratory two-page script crashed after closing its first context with the package's `--single-process` flag (exit 1); removing that flag fixed it (exit 0, both workbenches loaded with no page errors). Final runner also removes `--disable-web-security`; no browser security bypass is needed for the UI/API origin.

Create **only in scratch** `.cache/1.015-runner/playwright.config.mjs` with this exact configuration (not a production config change):

```js
import { defineConfig } from '@playwright/test';
import chromium from '@sparticuz/chromium';
const executablePath = await chromium.executablePath();
export default defineConfig({
  testDir: '.', testMatch: 'ui_flow.spec.ts', workers: 1, fullyParallel: false,
  retries: 0, timeout: 45000, expect: { timeout: 4000 },
  outputDir: process.env.SZM_HOLE_OUTPUT ?? './results',
  reporter: [['line'], ['json', { outputFile: process.env.SZM_HOLE_JSON ?? './results.json' }]],
  use: {
    baseURL: process.env.SZM_HOLE_BASE_URL, locale: 'en-US',
    viewport: { width: 1920, height: 1080 }, screenshot: 'only-on-failure',
    trace: 'retain-on-failure', launchOptions: {
      executablePath, args: chromium.args.filter(a => !['--disable-web-security', '--single-process'].includes(a)),
    },
  },
});
```

Run the real Vite servers as managed background processes, binding preview-safe hosts. From submission `webui/`:

```sh
npm run dev -- --host 0.0.0.0 --port 3015 --strictPort
```

From receiver `webui/`:

```sh
npm run dev -- --host 0.0.0.0 --port 3016 --strictPort
```

Both started successfully and listened on 0.0.0.0. Existing Vite config already permits `.e2b.app` preview hosts. Test-runner loopback URLs below are server-side browser automation inside the sandbox, not browser-facing application API URLs; production UI still uses relative `/api/...` URLs. No backend listens on the configured port 8000; bootstrap health/catalog/document requests fail honestly through the existing proxy. None is replaced with synthetic data.

Copy the unchanged delivered fixture into the runner so it resolves the runner's `@playwright/test`, without installing anything or modifying tests in the product:

```sh
cp handoff/1.015/ui_flow.spec.ts .cache/1.015-runner/ui_flow.spec.ts
sha256sum handoff/1.015/ui_flow.spec.ts .cache/1.015-runner/ui_flow.spec.ts
node .cache/1.015-runner/node_modules/@playwright/test/cli.js test \
  --config .cache/1.015-runner/playwright.config.mjs --list
.cache/review-1.015-48/webui/node_modules/.bin/tsc --noEmit --strict --skipLibCheck \
  --moduleResolution bundler --module esnext --target es2022 \
  --typeRoots .cache/review-1.015-48/webui/node_modules/@types \
  .cache/1.015-runner/ui_flow.spec.ts
```

Copy/checksum, discovery and scoped strict TypeScript all returned **0**; discovery lists **7 tests**. This does not claim the whole dashboard has a clean TypeScript build.

### Final measured browser commands

Run sequentially **from `.cache/1.015-runner/`** with process tools to retain the true exit code. No shell `|| true`, no expected-failure marking:

```sh
LD_LIBRARY_PATH=/tmp/al2023/lib \
SZM_HOLE_TESTED_SHA=a9474cdccfae583483ab2ee634cef691738fd8b6 \
SZM_HOLE_BASE_URL=http://127.0.0.1:3015 \
SZM_HOLE_OUTPUT=./final37 SZM_HOLE_JSON=./final37.json \
node node_modules/@playwright/test/cli.js test --config playwright.config.mjs
# exit 1: 5 passed, 1 failed, 1 skipped

LD_LIBRARY_PATH=/tmp/al2023/lib \
SZM_HOLE_TESTED_SHA=86967f4b900bfefca1635a841a4810d6dd13e23f \
SZM_HOLE_BASE_URL=http://127.0.0.1:3016 \
SZM_HOLE_OUTPUT=./final48 SZM_HOLE_JSON=./final48.json \
node node_modules/@playwright/test/cli.js test --config playwright.config.mjs
# exit 1: 2 passed, 4 failed, 1 skipped
```

Actual managed command wrappers captured `rc=$?; echo PLAYWRIGHT_EXIT=$rc; exit "$rc"`; both returned **1** in process results. Raw traces/JSON are scratch, not handoff dependencies: `final37.json`, `final48.json`, plus each failed test's `test-failed-1.png`, `error-context.md` and `trace.zip`. Authored state is attached as JSON by the fixture, including the undo output quoted above. These generated files are intentionally uncommitted; the fixture, pins, commands and representative measurements are retained here.

A first foreground run reached the 180 s tool timeout before its completed JSON reported 194.741 s, with the same 5/1/1 result. That tool timeout was **not** counted as a product failure or an observed exit code. After checkpointing that reproduction, the final fixture was improved to skip the unavailable exact-service tier **before** opening an unnecessary page. Both final runs above used the identical delivered hash and completed with captured exit codes. The failed undo assertion itself is a 4 s timeout after successful workbench setup, not the tooling timeout.

To execute the currently unverified service tier later, provision a real compatible OCCT service/dashboard proxy with a disposable document directory and set `SZM_HOLE_EXACT=1 SZM_HOLE_DISPOSABLE=1` in addition to the revision/base URL variables. Run the **whole fixture**, not just the service case: its passing readouts cannot compensate for the separate undo failure.

Final read-only checks (exit 0):

```sh
git fetch origin main
python3 -B scripts/plan.py --prompt 1.015
gh pr view 37 --json headRefOid,updatedAt
gh pr view 48 --json headRefOid,updatedAt
git -C .cache/review-1.015-37 status --short
git -C .cache/review-1.015-48 status --short
git diff --check
```

## Limits, acceptance gates and publication

- No exact CAD runtime/backend was provisioned. No real mass/mesh request, bore highlight measurement, STEP/STL export metrology or durable document save/reopen was executed. The service-tier test is visibly skipped once per run. It must not be cited as acceptance or as measured numerical output.
- No production Vite build, full dashboard/desktop suite, AppImage/native install or CI run was triggered. Browser-loaded source and fixture typechecking are narrower evidence.
- UI-tier diameter/suppression checks are authored state only, not kernel recomputation. Missing receiver entry actions block downstream interaction; no fake plate was injected to make them pass.
- No general viewport-face ray picking, topology persistence or arbitrary plate geometry/directions was verified. The submitted default rectangle, positive thickness and one center datum/hole scope is preserved.
- Source #37's earlier full-service browser script is implementer evidence, not independent acceptance by this run. Its no-mock real-service measurements were not copied into this report as our results.
- No new production dependencies, schema, endpoints, shared components, plan files or owner records were edited. Both detached product worktrees were clean after testing. Resource use was bounded to two Vite servers and one browser worker, stopped after evidence collection.
- The task branch already has draft [PR #58](https://github.com/Enigmaticzain/szm_forge/pull/58) for the earlier 1.010 report. Publish this review as a separate scoped commit on the **same existing branch**, preserving 1.010 verbatim, and add a PR comment identifying the new files/results. Do not create or switch branches, self-approve, mark the feature accepted, or merge. Publication success is reported separately, not assumed by this plan.

**Next action:** independent reviewer checks this fixture/report against the pinned revisions; integration owner maps hole diameter/tree selection/suppression and a real undo command onto the receiver's existing revisioned extrusion model, reruns the unchanged substantive assertions on the new combined SHA, and obtains real-service, fresh-profile persistence and independent geometry evidence before acceptance. This diagnostic return does not unlock Set 3.
