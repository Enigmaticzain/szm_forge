# 1.006 — perspective projection and ray picking

**Status:** diagnostic evidence, not feature acceptance. Owner: 3D picking tester; independent reviewer: not yet assigned. No product files changed. Only proposed outputs are `handoff/1.006/picking.spec.ts` and this report. The downstream 2.001 implementation was not started.

## Revisions and provenance

- Control/plan: `3d753bb174c902f7de9cc3dc02c317d8dab2e944` (`origin/main`, clean when `python3 -B scripts/plan.py --prompt 1.006` ran, exit 0).
- Review product: PR [#49](https://github.com/Enigmaticzain/szm_forge/pull/49), pinned **and current** head `90cefe8c4efdf56005e0a13f707a79502b4985d6` (checked before and after testing); drift from pinned head: **none**, changed paths: **none**.
- Comparison product: PR [#48](https://github.com/Enigmaticzain/szm_forge/pull/48), pinned **and current** head `86967f4b900bfefca1635a841a4810d6dd13e23f`; drift from pinned head: **none**, changed paths: **none**. This is not a claim that the two PRs are equivalent: their merge base is `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`; `git diff --shortstat 86967f4b900bfefca1635a841a4810d6dd13e23f 90cefe8c4efdf56005e0a13f707a79502b4985d6` reports 410 files changed, 3,945 insertions, 44,434 deletions. In particular, #49 is not the #48 integration baseline. This experiment ran on #49 only; no acceptance recommendation is made for either PR.
- Prior evidence inspected: `docs/reports/ASSIGNMENT_007_MIXED_UNITS.md`, `scripts/assignment007-browser-demo.mjs`, and `artifacts/assignment-007/evidence.json` at #49; F02 and the 2.001 brief on current main. PR #49's test STEP file is `occt-import-js` 0.0.23's `test/testfiles/cube-10x10mm/Cube 10x10.stp`, SHA-256 `d9022a4f2d38577451ccb9b6c6b4381d1405e21c28d65b151694e80fecb1d993`. Its adjacent `source.txt` points to a GrabCAD model; redistribution rights of that upstream model are not established here. The file is used in place from the installed dependency, not included in this handoff.

## Method and controls

Chromium `158.0.8127.0`, headless Linux x86-64, SwiftShader/ANGLE; Node `v22.22.3`, npm `10.9.8`, `@playwright/test` 1.62.1, Three.js 0.185.1, `occt-import-js` 0.0.23. Browser window 1600 × 1000 CSS px, DPR 1; editor viewport x=220, y=176.5, width=1380, height=773.5 CSS px. Camera: Three.js **PerspectiveCamera**, vertical FOV 50°, near 0.001 m, far 100 m; direction from `(0.35, 0.25, 0.35)` toward origin. Scene display units are metres.

The fixture uses normal UI creation for the 100 mm manual box and real STEP import for the 10 mm box, then uses inspector fields to position them. The manual box is at `(84.852814, 0, -84.852814)` mm and the imported box at `(-84.852814, -5, 84.852814)` mm. The -5 mm Y correction accounts for the imported geometry's offset local center; without it the centers differed in depth by 2.254 mm. Their centers then share depth within 0.00001 m, separated along camera-right. The test sets exact camera distances 1.5 m and 0.75 m; this is camera dolly, not a UI wheel test. Each projected bounding box corner must be inside all six NDC clipping planes and in front of the camera. It verifies rendered geometry world widths and the app's mm readout independently of screen widths. It checks the actual DOM element at each click is the canvas, deselects via an empty canvas click, then sends real browser pointer clicks through the product's `onPointerDown` → `THREE.Raycaster` → `onSelect` path and checks the selected ID. The clear step is necessary: the selected part's transform gizmo can intercept a later click.

The fixture instruments the Vite-transformed response for `InteractivePartEditor.tsx` in the browser test route. It exposes the existing camera, mesh map, selected-ID ref and camera controls solely for measurement and deterministic framing; it does **not** replace the selection or raycast handler or edit product source. Pixel widths are projected **geometry bounding-box corners**, not screenshot silhouette measurements. A horizontal 100 mm segment in the camera-facing plane at the origin provides px/mm calibration; finite 3D cubes have depth and projected widths are not exactly 100 or 10 times this value. `unclipped` asserts all eight corners, not merely the center.

## Measured results

Expected physical X widths: 0.100 m and 0.010 m; observed `0.10000000149 m` and `0.00999999978 m` respectively (float32 precision). The UI readout was 100.000 mm and 10.000 mm.

| Camera distance / center depth | Calibration (CSS px/mm) | Projected box widths (manual / import, CSS px) | Ratio | NDC X ranges manual / import | Selected IDs from actual clicks |
|---|---:|---:|---:|---|---|
| 1.500 m / 1.500000000, 1.50000000005 m | 0.553283 | 80.259642 / 8.024169 | 10.002237 | `[0.038938, 0.155256]` / `[-0.102046, -0.090417]` | `obj_1797343445696` / `import_1797343446688` |
| 0.750 m / 0.750000000, 0.75000000005 m | 1.106566 | 164.622770 / 16.447554 | 10.008952 | `[0.076740, 0.315323]` / `[-0.204401, -0.180563]` | `obj_1797343445696` / `import_1797343446688` |

Y and Z bounds also pass the unclipped assertion at both distances. IDs are generated per run; the fixture compares against the current mesh IDs, not these literal examples. The 2× change in calibrated px/mm passes. Physical width assertions use `toBeCloseTo(..., 6)` metres; the projected width control merely requires a ratio between 9 and 11, not exact 10. This is a **passing control**, not evidence of every point on both meshes being selectable.

## What 10.62 actually measures

The historical replay uses exactly the earlier demo's positions: manual `(442, 0, -442)` mm, import `(-442, 0, 442)` mm, without imported-center correction, and the same six +260 then twelve −220 wheel deltas and pauses. It repeats the same reported numbers:

| Historical state | Camera distance m | Center depths manual / import m | Cal. px/mm | Projected AABB widths px | Ratio | Horizontal NDC bounds |
|---|---:|---:|---:|---:|---:|---|
| far | 1.234339 | 1.234339 / 1.232084 | 0.672363 | 110.473967 / 11.066768 | 9.982496 | manual `[0.530514, 0.690621]`, import `[-0.618254, -0.602215]` |
| near | 0.318667 | 0.318667 / 0.316413 | 2.604359 | 943.350443 / 88.835417 | **10.619080** | manual `[1.859495, 3.226670]`, import `[-2.442257, -2.313510]` |

At near zoom **both complete projected bounds lie outside the viewport** (NDC X must be between −1 and +1). Their center positions are x=2537.94 px and x=−729.54 px, outside the canvas's x=220…1600 px. They cannot be measured as visible on-screen silhouettes at that zoom. The demo defines a screenshot scanner but never calls it; it calls `_measureViewportWidths`, which projects each mesh's local bounding-box corners and takes their minimum/maximum X **without clipping**. Thus **10.62 is a perspective projection of off-screen bounds, not a measured visible pixel ratio**. Clipping invalidates the reported visual comparison, but clipping does not numerically generate the 10.62: the hook does not clip its projected bounds. Perspective, finite unequal box depths, the lateral positions and the 2.254 mm center-depth mismatch affect that projected ratio. The unchanged 0.1 m / 0.01 m measured world widths and the separate centered controls do not support interpreting 10.62 as a 6.2% physical scale defect in this test. This does not rule out scale defects in other paths.

## Reproduction (isolated worktree only)

From a clean checkout containing this handoff, with the fetched Git objects and npm registry access. The browser package is an optional test runner (~73 MB compressed), not a product dependency. To use an already installed compatible Chromium instead, set `CHROME_PATH` and any required libraries instead of downloading it. Commands below copy only the fixture into the disposable worktree; do not commit that copy. `PUPPETEER_SKIP_DOWNLOAD` prevents the dependency installer downloading a second browser.

```bash
ROOT="$PWD"
git fetch origin main refs/pull/48/head refs/pull/49/head
python3 -B scripts/plan.py --prompt 1.006
git worktree add --detach "$ROOT/.arena/replay-1006" 90cefe8c4efdf56005e0a13f707a79502b4985d6
cd "$ROOT/.arena/replay-1006/new ui"
PUPPETEER_SKIP_DOWNLOAD=1 npm ci --no-audit --no-fund
cp "$ROOT/handoff/1.006/picking.spec.ts" tests/e2e/picking-1006.spec.ts

# One way to obtain the exact Linux browser used here:
mkdir -p "$ROOT/.arena/browser-1006"
cd "$ROOT/.arena/browser-1006"
npm pack @sparticuz/chromium@158.0.1 --silent
tar xzf sparticuz-chromium-158.0.1.tgz
node -e "const fs=require('fs'),z=require('zlib'); for(const n of ['chromium','swiftshader.tar','al2023.tar']) fs.createReadStream('package/bin/'+n+'.br').pipe(z.createBrotliDecompress()).pipe(fs.createWriteStream(n));"
chmod +x chromium
tar xf swiftshader.tar
mkdir -p al2023 && tar xf al2023.tar -C al2023
export CHROME_PATH="$PWD/chromium" LD_LIBRARY_PATH="$PWD/al2023/lib:$PWD"
"$CHROME_PATH" --version
cd "$ROOT/.arena/replay-1006/new ui"
# Playwright starts Vite on port 3000. Use a free port 3000; no backend needed.
npx playwright test tests/e2e/picking-1006.spec.ts --project=chromium --reporter=line
# Deliberately demand the historical near bounds be visible; expected exit 1:
STRICT_UNCLIPPED=1 npx playwright test tests/e2e/picking-1006.spec.ts --project=chromium --reporter=line --grep 'historical zoom'
# Optional false hypothesis, projected 3-D boxes must be exactly 10:1; expected exit 1:
STRICT_RATIO=1 npx playwright test tests/e2e/picking-1006.spec.ts --project=chromium --reporter=line --grep 'equal-depth'
```

Observed commands used an already running Vite server, `SZM_PLAYWRIGHT_BASE_URL=http://localhost:3000`, and the same browser environment. `npm ci` exit 0; `npm pack`/decompression and Chromium version exit 0; Vite started successfully. Default Playwright command exit **0**, 2 tests passed (34.2 s); a second run with Playwright starting Vite itself also exited **0**, 2 tests passed (35.2 s). `STRICT_UNCLIPPED=1` exit **1**, near bounds expected all `true`, received `false` for both: this is the meaningful reproducible failure of the original comparison's visibility prerequisite, not a failed product-selection claim. `STRICT_RATIO=1` exit **1**, expected 10 within 0.0005, received 10.00223665 even in the unclipped control; that intentionally false assertion demonstrates the danger of equating 3-D projected bounds with metric ratios. An initial npm install of the browser into the product tree failed with npm `edgesOut` (exit 1); the documented `npm pack` path succeeded. An early test failed due to the imported center offset; a subsequent initial import click was intercepted by the previously selected transform gizmo. Both fixture errors were addressed as described above, and neither is represented as a product defect.

## Limits / next review

No desktop renderer, physical GPU, independent metrology reader, persistence/reopen, arbitrary rotations, overlaps, occlusion, tiny edge hits, CSG, gizmo movement or #48 browser replay was tested. The STEP local-center correction and the test's instrumentation are tied to these exact inputs and #49 SHA. `elementFromPoint` only excludes overlays at the sampled centers. The `worldWidthM` is a Three.js rendered-geometry bound, not independent STEP metrology. Changes to either PR head require path-drift reporting and rerunning on the new head before any recommendation; integration with #48 remains unverified. Independent review and combined set validation remain required.
