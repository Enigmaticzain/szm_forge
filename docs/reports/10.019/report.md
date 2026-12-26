# 10.019 · Render attributed glTF previews without inventing mechanics — handoff

18 December 2026 · Owner: Viewer engineer · **Not self-approved — awaiting an
independent reviewer.**

## Revisions

| | SHA |
|---|---|
| Base (issued product, == origin/main) | `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` |
| Head (product + tests + fixture + evidence) | `a2e3ebc3234b19f36adfcec1b8fd9a172d4cacfc` |
| Handoff report commit | this file's commit (child of the head above) |

Branch: `arena/6c450794-szm-forge`. `git fetch origin main` confirms
`origin/main == 1f637b3bc…` — no divergence.

## Scope (as written)

Product scope from the brief:

- `new ui/src/components/assets/GltfPreview.tsx`
- `new ui/src/components/assets/GltfPreview.test.tsx`
- `new ui/src/components/assets/gltfMetrics.ts`

Additional declared paths (per plan README "keep test fixtures beside the
approved tests and include the exact fixture path in the agreed scope"):

- `new ui/src/components/assets/fixtures/owned_box0p1_scale2.glb` (owned fixture, 1,632 B,
  sha256 `547fa912b6af5acc4d4d73f981270cdb72f653fe774d6a8b1cd0493a26f78812`)
- `docs/reports/10.019/` (evidence: this report, `provider-result.md`,
  `generate_fixture.mjs`, `integration.patch`)

No shared product file was modified. `package.json` / `package-lock.json`
untouched — zero new dependencies.

## Reproduction (from the product root)

```sh
git fetch origin main
git cat-file -e 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5^{commit}
git worktree add --detach ../review-10.019 a2e3ebc3234b19f36adfcec1b8fd9a172d4cacfc
cd "../review-10.019/new ui"
npm ci --ignore-scripts --no-audit --no-fund
node_modules/.bin/tsc --noEmit
node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/GltfPreview.test.tsx
npm test   # combined replay: existing surrounding suite + the new file
```

`--ignore-scripts` only skips puppeteer's Chrome download (blocked host in
this sandbox); it does not affect the test toolchain.

### Test counts (final head, this machine)

| Command | Files | Passed | Failed | Skipped |
|---|---|---|---|---|
| focused `GltfPreview.test.tsx` (the brief's command) | 1 | **24** | 0 | 0 |
| `npm test` (full surrounding suite + new file) | 23 | **164** | 0 | 0 |
| `tsc --noEmit` | — | 0 errors | — | — |

Integration-patch replay (below): apply → `tsc` clean → focused 24/24 → revert,
exit 0 at every step.

`python3 -B scripts/repo_guard.py --base 1f637b3bc… --head a2e3ebc3… --scope …`
→ `7 changed paths, 7 additions, 0 findings`.

## Before and after evidence

**Before (base `1f637b3bc`)** — the behavior did not exist; nothing to repair:

```sh
git grep -il "gltf" 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5 -- "new ui/src"   # empty
git grep -in "GltfPreview\|gltfMetrics" 1f637b3bc… -- "new ui"                 # empty
ls "new ui/src/components/assets"                                              # absent
```

Comparison against the cited older work before porting (brief requirement):

- Set 9 handoff PR #87 head `5b1f7992c0324054ddebbedf292a5506ab6217ec`:
  `git grep -il "GltfPreview\|gltfMetrics\|GLTFLoader" 5b1f7992c… -- "new ui/src"`
  → empty (its files are `cad_service/*`, `webui/…CadWorkbench.tsx`,
  `new ui/src/offline/dxfImport.*`, tests — no preview code). Nothing ported.
- Repair reference #84 head `6c89ea7b9f2013a88797ccb5a8ef85075208d378`:
  same grep → empty. No glTF path exists there either.
- Conclusion: this is new construction on the issued SHA, not a re-application
  of an older PR. The only nearby working path is the Three.js viewport stack,
  which was traced and reused (see skill action).

**After (head `a2e3ebc3`)** — the four brief proofs, all executed by the test
file (names are the actual `it` titles):

1. **0.1 m node under a scale-2 parent measures 200 mm** — two independent
   paths agree: `measureBounds` on a hand-built scene reports
   `size = 0.2000000 m` (float32 geometry, |Δ| ≈ 3e-9 m) and the full
   loader+renderer path over the owned fixture displays
   `200.0 × 200.0 × 200.0 mm` with `report.sizeM.x ≈ 0.2`. Controls at 100 mm
   and 10 mm also asserted.
2. **Reject a missing required extension** — `extensionsRequired:
   ["VENDOR_MADE_UP"]` → typed `missing-required-extension` alert,
   `GLTFLoader.parse` spy **not called**, no size readout. Non-vacuity control:
   the same fixture with required `KHR_texture_transform` (supported) loads and
   measures 200 mm. Note: three's GLTFLoader only `console.warn`s on unknown
   required extensions (`GLTFLoader.js` loadExtensions switch, three@0.185.1);
   the rejection is implemented independently in `gateGltfBytes` *before* the
   loader runs.
3. **Repeated open and dispose leaves no growing geometry count** — three
   open/close cycles in the overlay harness: while open each cycle has exactly
   1 live geometry registered with the real renderer
   (`renderer.info.memory.geometries ≥ 1`), after each close live count is 0,
   `renderer.info.memory.geometries` is 0, and the canvas is gone from the
   document. `perCycle` stays `[1, 1, 1]` — nothing accumulates.
4. **Preview alone cannot enable simulation** —
   `defaultEligibility() = {preview:true, collision:false, dynamics:false,
   manufacture:false}`; the record is `Object.freeze`d in the test (any write
   would throw), the panel exposes no checkbox/switch/"enable simulation"
   control, and `simulationEnabled(eligible)` stays false after a successful
   render.

Additional executed controls: unsupported-but-optional extension renders with
the badge visible; unapproved remote origin → `unapproved-origin` with `fetch`
spy **zero calls**; approved origin + stubbed network → loads 200 mm;
`rights.view: "denied"` → `rights-denied` with loader untouched; texture
budget (288 B payload vs 100 B budget) → `texture-budget-exceeded`; malformed
GLB → `malformed-glb`; external buffer URI → `external-resource`; a rejected
input followed by a valid load recovers cleanly; unit disagreement
(`metres_per_unit: 0.001`, `up: Z`) is surfaced as diagnostics while the size
stays in glTF metres (never silently re-scaled).

## Source decision

| Source | Symbol / call site | Decision |
|---|---|---|
| Three.js (installed `three@0.185.1`, MIT — `codes/three.js-dev/LICENSE`) | `Box3.expandByObject(object, precise)` via `setFromObject` in `measureBounds` | **Reused API.** Vendored blob `codes/three.js-dev/src/math/Box3.js` verified `git hash-object` = REUSE pin `a5fba35e5898b042ad6027b3283c3aa690bf430c`. World-transform walk gives the 200 mm proof. |
| Three.js | `new THREE.WebGLRenderer({antialias, alpha})`, `GLTFLoader.parse(bytes, …)` | **Reused API** — the same renderer/loader call style as `ViewportThree.tsx` / `InteractivePartEditor.tsx` (`new THREE.WebGLRenderer` call sites traced at base). |
| Forge `ViewportGuard` / `detectWebGLSupport` (`new ui/src/components/viewport/ViewportGuard.tsx`) | preflight + containment wrapper around the panel | **Reused implementation** — no second guard written. |
| Three.js `GLTFLoader.js` loadExtensions() | warns on unknown required extension, does not reject | **Behavior rejected** — the preview must refuse; rejection lives in `gateGltfBytes`. |
| Anatomy-mechanical-visualization skill | `IsometricGearViewer` SVG/isometric renderer | **Read; port rejected** — an SVG isometric engine cannot render attributed glTF PBR assets; its true-scale/identity readout principle is honored instead (mm readout, Y-up/metres note, identity line). |
| Khronos Toy Car (CC0-1.0, pinned rev `6927e3f…`) | README extension list + legal section; real 5.4 MB GLB | **Studied, result recorded separately** in `provider-result.md`. README blob verified against REUSE pin `d0071221…`. **Payload not committed.** |

Licensing: three.js MIT (already a declared dependency; no code copied into our
files beyond normal API use); Toy Car CC0-1.0 — study only, no redistribution
exercised; no other third-party content enters the tree. Fixture is fully
owned (generator committed: `node docs/reports/10.019/generate_fixture.mjs`,
deterministic bytes).

## Skill action (szm-feature-reconstruction + anatomy-mechanical-visualization)

- **Trace:** base has no glTF path (grep evidence above); traced the active
  renderer path `ViewportThree.tsx → new THREE.WebGLRenderer → render loop` and
  the WebGL containment path `ViewportGuard → detectWebGLSupport`.
- **Reproduce missing behavior:** before editing, the missing behavior was
  "no mountable glTF preview, no measurement, no extension gate" — recorded as
  the empty greps; the first failing signal in-session was the harness
  proving `GLTFLoader` warns instead of rejecting (source read at
  `node_modules/three/examples/jsm/loaders/GLTFLoader.js:534`) and the
  cross-realm `instanceof ArrayBuffer` refusal, both fixed before the suite
  went green.
- **Reuse decision:** applicable API (Box3/GLTFLoader/WebGLRenderer), permitted
  implementation (ViewportGuard), independent comparison (Toy Car gate run);
  rejected behavior named in the table above.

## Browser-harness note (what is real and what is not)

The mandated test command runs vitest in the jsdom environment. WebGL does not
exist there, so the test file installs a minimal WebGL2 context shim on
`HTMLCanvasElement.prototype.getContext` (harness-only, ~120 lines, restored in
`afterAll`). Everything above the shim is the product's real code:
`THREE.WebGLRenderer` executes its actual context initialization, capability
queries, shader/program creation, scene traversal, draw call and
`renderer.info` accounting; `GLTFLoader` parses the real GLB bytes; the shim
only answers GL queries. What this does **not** establish: on-screen pixels on
a GPU (see remaining defects).

## Exact integration steps

1. Apply the proposed registration diff (shared file, owned by the integrator —
   not applied in this branch):

   ```sh
   git apply docs/reports/10.019/integration.patch   # git apply --check verified
   ```

   It adds an optional `assetPreview?: { record, source }` prop and an `ASSET`
   overlay button to `new ui/src/components/ViewportShell.tsx`, mounting
   `GltfPreview` in a `role="dialog"` overlay. No existing caller changes
   required (prop is optional). When the asset adapters land (11.002 /
   12.004), the caller supplies a full contract record — the panel reads only
   `provider/package_id/revision/path/sha256/source/attribution/rights/eligible`.

2. Replay (verified on this head):

   ```sh
   git apply docs/reports/10.019/integration.patch &&
   (cd "new ui" && node_modules/.bin/tsc --noEmit &&
     node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/GltfPreview.test.tsx) &&
   git checkout -- "new ui/src/components/ViewportShell.tsx"   # revert; integrator re-applies deliberately
   ```

   Observed: apply OK · tsc 0 errors · 24/24 passed · revert OK.

3. Regenerate the owned fixture if ever needed:
   `node docs/reports/10.019/generate_fixture.mjs` (prints bytes + sha256;
   must remain `547fa912…`).

## Remaining defects and unverified claims

1. **No GPU-pixel verification in this sandbox.** No Chromium/Firefox binary is
   installed and browser downloads (playwright CDN, puppeteer storage host)
   are outside the allowed hosts, so a real-browser screenshot replay was not
   run. The renderer's JavaScript pipeline is exercised (see harness note);
   on-screen rasterization stays open for the independent reviewer's browser
   replay. The WebGL shim is visible in the test file — it is not hidden in
   product code.
2. **Provider asset not rendered.** ToyCar.glb was gated for real
   (`provider-result.md`) but not rendered: jsdom has no image decoder, so its
   8 textures cannot load here. Size/axes of the Toy Car are unmeasured.
3. **Static preview.** One render per load; no orbit controls or animation —
   motion is explicitly not claimed.
4. **`ViewportShell` registration is proposed, not shipped** (integration.patch
   applies clean but is reverted in this branch; shared-file owner decides).
5. **No persistence** — the preview holds no project state; reopen/recovery
   checks are not applicable to this component (nothing to reopen). Project
   persistence remains covered by 10.009.
6. Environment: `npm ci --ignore-scripts` (puppeteer Chrome download blocked);
   no other toolchain installed; total added bytes in-tree ≈ 1.6 kB fixture +
   sources.

## Not claimed

No simulation, collision, mass, dynamics or manufacture capability is added or
enabled. No third-party payload is committed. No acceptance record was
updated — independent review required.
