# 2.001 · Normalize mixed-unit viewport operations — return report

**Job** 2.001 · Desktop geometry engineer · **Return** 16 December 2026
**Approved product (baseline)** `86967f4b900bfefca1635a841a4810d6dd13e23f`
**Reviewed pin (evidence SHA)** `8a43f4591851ccfb8272c0096625f5563aef1d23` (plan pin, PR #49 head at dispatch)
**Current PR #49 head** `999b7a9db195b078de492828cf5419fbb72f895f` (advanced during the job — delta reported below)
**Control checkout** `arena/5f7f6396-szm-forge` @ `8df67e1105ad6a3b106d992fb52c2044e8bbcd29`
**Review worktree** `../review-2.001-8a43f4591` (detached at the pin)

## Result

**Pass on the pinned candidate; no product edits made.** The plan's instruction applies verbatim: *if the current implementation passes, preserve its tested SHA and supply the evidence without a redundant edit*. Selection, distance, placement and editing agree with exported dimensions for mixed imported/manual parts at the pin. F16 and F17 fail on their documented baselines and pass on the candidate. No new fix was required, so none is claimed.

All product evidence below is byte-identical at the current PR head: `git diff --stat 8a43f4591851ccfb8272c0096625f5563aef1d23..999b7a9db195b078de492828cf5419fbb72f895f -- "new ui" scripts/assignment007-browser-demo.mjs tests/` is empty.

## Review-head delta (required by the brief)

PR #49 moved from the pin to `999b7a9d` while this job ran. The new head is a **merge** with parents `8a43f459` (pin) and `8df67e110` (current main), plus one fix commit: *fix: verify uploaded artifact by exact ID with bounded retry; reconcile current control* — the scoped F19 workflow repair (integrator-owned scope; workflow files are outside both worker scopes). Relative to the pin the delta is main's #68 brief/handoff/repo-guard updates and the workflow change; **no product, test, demo or fixture path changes**. Evidence recorded at the pin carries over unmodified. F19 package retrieval, byte comparison, reinstall and rollback remain with the integrator.

## Skill, sources and rights

- Applied **szm-feature-reconstruction** and the **debug-issue** procedure from the brief: captured the failing case first (below), located the divergence, then verified the fix location — the F16 divergence is the autosave reconcile path in `partContract.ts` (`reconcileContractWithBodyShapes` replaces out-of-sync placement without incrementing `occurrence.revision`, per the 1.007 report), repaired in the candidate so inspector edits now bump the revision; the F17 divergence is the original #49 CSG result transform re-centring the operand, repaired in the candidate's world-frame CSG path.
- **Upstream reuse (as pinned in the brief):** Three.js `Raycaster.setFromCamera` / `Box3.expandByObject` (MIT, vendored at `codes/three.js-dev`, LICENSE present) — used through the product's own `InteractivePartEditor` picking path, no new vendoring; OpenUSD `UsdGeom.GetStageMetersPerUnit` (Apache-2.0) via `usd-core==26.11` from PyPI — verification tool only, installed in an isolated `/tmp/usd-venv`, never a runtime dependency.
- Rights decision: no new third-party code enters the tree; all checks reuse in-tree tests plus SHA-pinned Set 1 controls executed as review harnesses.

## Environment (sandbox constraints and workarounds)

- Playwright cannot download browser binaries here (network allowlist). Per the brief's fallback rule this is recorded as an environment limitation, and the checks were rerun in a working Chromium environment: prebuilt Chromium `158.0.8127.0` extracted from the `@sparticuz/chromium` npm package (not added to project dependencies) with its AL2023 library bundle at `/tmp/al2023/lib`. Two untracked review configs (`new ui/playwright.review.config.ts`, `new ui/playwright.controls.config.ts`) point Playwright at it; they must never be committed.
- `usd-core==26.11` installed into `/tmp/usd-venv` (Python 3.11).
- Disk: the repo's vendored `codes/` tree (4.2 GB per checkout) filled the 21 GB volume when the third worktree was created; the two repro worktrees were converted to cone sparse checkouts excluding `codes/` (clean `git status`, all product paths present). Product checks do not read `codes/`.
- Vite dev server on `:3000` inside the sandbox; browser and server both local (no localhost cross-boundary calls).

## Commands and exit codes (all from the review worktree at the pin unless noted)

| # | Command | Exit | Result |
|---|---|---:|---|
| 1 | `npx tsc --noEmit -p tsconfig.json` (in `new ui`) | 0 | clean |
| 2 | `npm test` (vitest, `new ui`) | 0 | **42 files / 306 tests passed** |
| 3 | `npx vite build` (`new ui`) | 0 | built; pre-existing warnings only |
| 4 | `node scripts/assignment007-browser-demo.mjs` (`CHROME_PATH=/tmp/chromium`, `SZM_BASE_URL=http://127.0.0.1:3000`) | 0 | mixed-unit browser demo complete |
| 5 | `python export.py --suite --scene-usda artifacts/assignment-007/scene.usda --square-control tests/fixtures/metrology/square_100mm.usda` (1.008 control, `/tmp/usd-venv`) | 0 | **8/8 cases behaved as expected** |
| 6 | `npx playwright test --config=playwright.controls.config.ts` (1.006 control) | 0 | **2/2 passed** |
| 7 | `npx playwright test --config=playwright.review.config.ts project-file` (1.005 flow) | 0 | **3/3 passed** |
| 8 | `npx vitest run src/offline/placementRevision.test.ts src/offline/p09/boolean.test.ts` (candidate) | 0 | **14/14 passed** |
| 9 | 1.007 control on **baseline** `86967f4b`: `SZM_1_007_SHA=86967f4b… npm --prefix 'new ui' test -- --root .. --config 'new ui/vite.config.ts' ../handoff/1.007/placement.test.ts` | **1** | **F16 reproduced** (expected failing control) |
| 10 | 1.009 control (byte-identical to the in-tree file) dropped into **viewport parent** `90cefe8c` at `new ui/src/offline/p09/boolean.test.ts`: `npx vitest run src/offline/p09/boolean.test.ts` | **1** | **F17 reproduced: 5 failed / 7 passed of 12** (expected failing control) |
| 11 | `python3 -B scripts/plan.py --check` (control checkout) | 0 | 169 jobs / 67 sets verified |
| 12 | `python3 -B scripts/repo_guard.py --base 8df67e1105ad6a3b106d992fb52c2044e8bbcd29 --head <return-commit> --scope docs/reports/2.001` | 0 | report-only return |

## Required follow-up results

### 1.010 — seven conflict resolutions vs `90cefe8c` and `86967f4b`

`git diff --numstat` of the pin against each parent, per conflicted path (paths under `new ui/src/`):

| Path | Δ vs #48 `86967f4b` | Δ vs #49 parent `90cefe8c` | Resolution kept |
|---|---|---|---|
| `ModernApp.tsx` | **identical** | +135/−25 | Receiving #48: `applyDxfImport`, missing-unit prompt, physical-mm DXF handoff; single `lengthUnit: 'm'` tag at `confirmImport` |
| `components/BodyDesign/ComponentDesignView.tsx` | +93/−20 | **identical** | #49 viewport/inspector policy: metres display boundary, warning-before-edit, `mixedUnitBooleanGate` |
| `components/BodyDesign/ComponentDesignView.units.test.tsx` | +148/−21 | **identical** | #49's 7-case file kept at its path |
| `components/BodyDesign/ComponentDesignView.units.retained48.test.tsx` | new (+49) | new (+49) | **byte-identical** to #48's original `units.test.tsx` (both SHA-256 `001a7f3b15d98c87…`) — both add/add inventories preserved unmodified |
| `components/BodyDesign/InteractivePartEditor.tsx` | +162/−80 | +20/−18 | #49 display paths plus a small reconciliation; type authority `LengthUnit` flows from `partContract.ts` through `viewportUnits.ts` (the brief's "when 005 lands" import is already wired) |
| `components/geometry/SketchEditor.tsx` | **identical** | +715/−98 | Receiving #48 physical sketch/workflow implementation (`createSketchExtrusion`, `runExtrude`, validated engine result) with one unit tag per creation site |
| `offline/projectPersistence.ts` | **identical** | +93/−9 | Receiving #48 codec: optional `partContract`/`sketch` sections, `findDanglingJointEndpoint` before write, validation-before-restore |
| `offline/usdExport.ts` | +16/−7 | +6/−2 | Blended: shared unit authority (`authoredUnitGeometry`, `METRES_PER_UNIT`, `resolveLengthUnit` from `viewportUnits`), one scale, legacy stage-coordinate behaviour retained, resized custom meshes scaled through the same authored-size rule as the display frame |

Regression gates from the conflict map — all present and green in run 2 (counts: `it(` / `it.each`):

- Receiving occurrence contract: `partContract.test.ts` (11), `placementRevision.test.ts` (2), `ProjectContext.persistence/sketch` tests — pass.
- Recovery: `projectPersistence.test.ts` (**23**) — all 20 #48 names present; 14 of 15 #49 names present and the 15th (`reads the original v1 autosave…`) subsumed byte-for-byte-in-spirit by the superset `reads historical v1 autosaves and safely warns for malformed snapshots` (same valid-load + `bodyParts:{}` assertions plus `null`/`[null]` cases). E2E `project-file.spec.ts › rejects dangling joint endpoints…` passes in Chromium.
- USD: `usdExport.test.ts` **15 cases** (13 `it` + `it.each(['m','mm'])` = 15, matching #48's inventory), including the real STEP save/reopen control and both stage units; resized custom-mesh display/export agreement covered by `viewportUnits.test.ts › uses the production STEP adapter and keeps a resized mesh in display/export agreement` (the conflict report's "extra uncovered failure" is now covered).
- Sketch closure: `profileLoops.test.ts` (13), `SketchEditor.import.test.tsx` (5), `SketchEditor.workflow.test.tsx` (2), `dxfFixtures` (6), `dxfSketchWorkflow` (12), `metrologyDxfImport` (2) — pass. F15's Python route matrix belongs to 2.002 per the register and was not re-run here.
- Both original units-test files run together: 9 tests pass (7 + 2).

### 1.005 — editable row scoped to Material BOM

- Source: `MaterialSelectionView.tsx` carries `role="region" aria-label="Material BOM"`; `project-file.spec.ts` clicks `getByRole('region', { name: 'Material BOM' }).getByText('Box 1')` — the reviewed `selection.diff` is applied exactly.
- TypeScript (exit 0), unit suite (306 pass), and the save/reopen browser flow (run 7: **3/3**, including *creates a part, shares it with assembly, and reopens its project in a fresh browser*) all pass against prebuilt Chromium.

### 1.006 + 1.008 — two unclipped equal-depth zooms

Equal-depth pair (mirrored ±120/√2 mm offsets), real pointer events through `onPointerDown`/`Raycaster`/`onSelect`, probe injected into the Vite response only:

| Zoom | world width manual / imported | projected px manual / imported | px ratio | unclipped | selected IDs |
|---|---|---|---|---|---|
| d = 1.50 m | 0.10000000149 m / 0.00999999978 m | 80.2596 / 8.0242 | **10.0022** | both | `obj_1797428056801`, `import_1797428057986` — correct |
| d = 0.75 m | same | 164.6228 / 16.4476 | **10.0089** | both | same IDs — correct |

Calibration 0.55328 → 1.10657 px/mm (×2.000 across the zoom halving, asserted). Physical 100 mm / 10 mm widths verified separately from the pixel ratios; depths equal to <1e-5 m. Projected pixel widths are recorded separately from world widths as the brief requires; the demo's own silhouette pixels (110.474/11.067 = 9.982 far, 943.350/88.835 = 10.619 near) are recorded as supplementary — the near figure reproduces the documented historical clipped view, which is why the acceptance zooms are the 1.006 controls.

Historical wheel replay reproduced as designed (far view unclipped, near view clipped; the control asserts the clipping rather than hiding it).

OpenUSD (run 5, `evidence/1.008-usd-suite.json`): **8/8** — scene at `metersPerUnit=1` PASS (0.100/0.010 m), same scene rescaled to `metersPerUnit=0.001` PASS (100/10 stage units → same physical widths), spoofed `extent` metadata ignored PASS, square control on mm stage PASS, and four corruption controls fail exactly as required: mm-coords relabelled m (100 m), m-coords relabelled mm, missing `metersPerUnit`, square relabelled m. Input SHA-256 unchanged before/after.

### 1.007 / F16 — occurrence revision (baseline fails, candidate passes)

Same control file on both trees (import paths aside; content diff is the four `../../new ui/src/…` import lines only):

| Check | Expected | Baseline `86967f4b` | Candidate `8a43f459` |
|---|---|---|---|
| Revisions after +50 mm, −25 mm | 1 → 2 → 3 | **1 → 1 → 1 (fail, exit 1)** | **1 → 2 → 3 (pass, exit 0)** |
| Saved + reopened net | +0.025 m | 0.025 m (coords OK) | 0.025 m |
| Undo / redo | 0.05 / 0.025 m | correct | 0.05 / 0.025 m |
| Occurrence IDs through undo/redo/reopen | stable `occ-*` | present, stuck at rev 1 | `occ-occurrence-metre-target`, `occ-occurrence-metre-sibling` stable; reopened target rev 5 (undo and redo each recorded a revision), sibling rev 1 |
| Sibling | untouched | 0.140 m, rev 1 | 0.140 m, rev 1 through reopen |
| Manual mm control | 25 mm / 140 mm | pass | pass |

Baseline failure line: `AssertionError: expected { afterPlus: 1, afterMinus: 1 } to deeply equal { afterPlus: 2, afterMinus: 3 }`.

### 1.009 / F17 — placement proposal after integration (baseline fails, candidate passes)

Control `1.009-boolean.test.ts` is **byte-identical** to the in-tree `new ui/src/offline/p09/boolean.test.ts`.

| Tree | Result | Divergence |
|---|---|---|
| Viewport parent `90cefe8c` | **5 failed / 7 passed of 12** (exit 1) | `lifecycle valid cut` stored world `minMm.x = −50` (expected 0), bbox centre ≈ (0,0,0) instead of (50,−30,20); the same −50 persists through save/reopen. Failing set: off-origin cut, symmetric m/mm, origin placement, lifecycle, save/reopen |
| Candidate `8a43f459` | **12/12 passed** (exit 0) | — |

Candidate before/after measurements (from the run's `[1.009]` evidence logs):

- Off-origin mm/m cut: expected min x = 0 → **stored/display world min x = −7.45e-7 mm** (float32 epsilon, ≈ 0 mm), volume **992000.0444948679 mm³** vs analytic 992000, centroid 49.6774193606 vs 49.6774193548, displayWorld == storedWorld.
- Lifecycle: before volume 1000000.0447 → after valid cut 992000.0445 → **after refused cut byte-identical** (alert: `Boolean cancelled: "Legacy cube" has no recorded length unit, so the operands cannot be placed in one frame. Both parts were left unchanged.`, `hookCalls: 0`, part table / project DOM / localStorage unchanged) → undo restores 1000000.0447 → reopen after undo identical; reopened IDs `["manual","imported-tool","legacy","sibling"]`.
- Save/reopen (localStorage + portable file): cut persists at min x = 0, volume 992000.0000000006 mm³; sibling stays at bounds (−135…−105, 55…95, −60…−10), volume 59999.998 mm³ across every step.
- All 12 controls covered: passing control, no-op/cavity detector, untyped-operand gate, off-origin mm/m, symmetric m/mm, origin placement, lifecycle (valid → refused → undo → reopen), localStorage + portable reopen, named refusal before CSG (bytes preserved), swapped-order refusal without undo history, real-hook defence-in-depth, fail-closed when the hook is unavailable.

## Independent acceptance checks (plan §Acceptance)

1. **10:1 at both zooms matching USD** — world widths 0.1/0.01 m at d = 1.50 m and d = 0.75 m (unclipped, equal depth, correct picked IDs; px ratios 10.0022/10.0089 recorded separately) match the app's USD export (0.100/0.010 m at `metersPerUnit=1`, verified independently with OpenUSD at both stage scales). **Pass.**
2. **Metre-tagged +50 mm inspector move changes the stored coordinate by 0.05** — demo: stored 0 → **0.05**, delta exactly 0.05 (also `ComponentDesignView.units.test` and `viewportUnits.test › moving a metre-tagged part 50 mm in the inspector stores 0.05`). **Failed mixed-unit operation preserves both sources** — refusal names the untagged part, hook never runs, and part table / project DOM / localStorage / saved bytes are unchanged (demo + jsdom real-handler test + `p09/byte-preservation` controls). **Pass.**

Additional brief checks: CSG across authoring units incl. off-origin operands and failed cuts (1.009, above); independent off-origin Boolean regression retained; legacy unknown-unit objects warn before editing and keep historical numbers (`unit not recorded` readout, warning text captured in the demo); manual 100 mm + imported 10 mm cubes traced through rendering and translation (demo `measured-extents` → readout 100.0/10.0 mm, stored authored numbers 100 mm and 0.009999999776482582 m, USD 0.1/0.01 m).

## Return deliverables

Both required deliverables already exist in the pinned tree and were replayed here rather than rebuilt:

- **Shared viewport conversion and picking tests:** `new ui/src/offline/viewportUnits.ts` + `viewportUnits.test.ts` (24 tests: display frame, 10:1 extents, USD agreement, two-zoom projection, picking, inspector/gizmo inverse conversion, boolean gate, legacy warning, custom-mesh resize) — green in runs 2 and 8.
- **Mixed-unit browser demonstration with measured extents:** `scripts/assignment007-browser-demo.mjs` — replayed end-to-end (run 4, exit 0); evidence in `docs/reports/2.001/evidence/` (`demo-evidence.json`, `scene.usda`, `1.008-usd-suite.json`, zoom/legacy screenshots, historical project fixture). The full eight-screenshot set also lives in the review worktree at `artifacts/assignment-007/` (tracked at the pin; the worktree was restored to clean after the replay).

**No product diff is proposed.** The tested SHA is preserved; no second implementation was created and neither the viewport work nor the F15 repair was applied twice.

## Baseline versus result (summary)

| Control | Baseline | Candidate (pin) |
|---|---|---|
| F16 occurrence revisions | `86967f4b`: 1 → 1 → 1, exit 1 | 1 → 2 → 3, +0.025 m, IDs/sibling stable, exit 0 |
| F17 off-origin cut | `90cefe8c`: 5/12 fail, min world X −50 mm | 12/12, min world X ≈ 0 mm (−7.45e-7), volume 992000.0445 mm³, exit 0 |
| Unit suite / tsc / build | n/a (baseline lacks the viewport work) | 306 tests, tsc 0, build 0 |
| Browser demo / picking / USD suite | n/a | demo 0, picking 2/2, USD 8/8, save-reopen 3/3 |

## Resource costs, assumptions, skipped checks, open items

- **Costs:** three review worktrees (one full, two cone-sparse excluding `codes/`), `npm ci` ×3 (264 packages, cached), one pip venv (`usd-core`), one npm package extraction (Chromium); ~45 minutes wall clock; local parallelism bounded at one test worker throughout; no paid APIs, no large downloads beyond the allowlisted registries.
- **Assumptions:** prebuilt Chromium 158 is an acceptable substitute for Playwright's pinned browser (recorded environment failure of the normal install path); the demo's jsdom-cited refusal proof is acceptable alongside the browser refusal path wiring, because the real-handler jsdom test and the byte-preservation controls are both in the green suite.
- **Skipped / not run:** the remaining e2e specs beyond `project-file.spec.ts` (not in this brief); Python CAD route matrices (F15 → 2.002); packaged desktop / AppImage / CI runs and F19 package retrieval (integrator); native CMake/CTest (unavailable in this sandbox, as in Set 1).
- **Observed, not investigated:** the pre-existing React `setState`-during-render warning under inspector edits (also noted by 1.007; unchanged behaviour, no test impact).
- **Open for the integrator:** verify F19 on the final combined SHA (new head already carries the scoped workflow repair); run both Set 2 jobs together on one descendant of the approved base; reconcile main's maintenance changes; record this return in the plan acceptance command — this return does not update any acceptance record.

## Files in this return

Located at `docs/reports/2.001/` rather than the Set 1 `handoff/2.001/` convention: `scripts/repo_guard.py` (and the repository-hygiene CI job, which runs it without `--scope`) reject any new top-level root outside `APPROVED_NEW_ROOTS`, and `handoff/` is not among them; changing that policy requires a separate maintainer-reviewed scope. `docs/reports/` is an existing root with report precedent (`SET_2_INTEGRATION_CANDIDATE.md`, `assignment-001/`), so the return lives here. The plan's `handoff/2.001/` reservation applies to out-of-scope product diffs, of which this return has none.

```
docs/reports/2.001/report.md                 this report
docs/reports/2.001/evidence/demo-evidence.json    browser demo measurements (run 4)
docs/reports/2.001/evidence/1.008-usd-suite.json  OpenUSD 8/8 suite result (run 5)
docs/reports/2.001/evidence/scene.usda            exported scene measured by the suite
docs/reports/2.001/evidence/historical-no-unit.szm-project.json  legacy-untagged fixture
docs/reports/2.001/evidence/03-zoom-level-1-far.png / 04-zoom-level-2-near.png / 07-legacy-unit-warning.png
```
