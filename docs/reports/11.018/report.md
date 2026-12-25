# 11.018 · Replay attributed glTF previews — report

**Task:** [11.018](../../../agent_plans/sets/11/11.018.md) · report-only independent replay of 10.019
**Branch point / tested revision:** `d460619d3b59452c34334a6e7846a3cb313b80fb` (main tip when branched)
**Issued Set 11 source:** `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (recorded for identity; this sandbox checkout is shallow at the branch point, so the replay ran on the branch-point tree, which carries the integrated 10.019 preview code)
**Prior Linux package build:** `b820db30d80e690c9a2c93386ebfff835a00dc05` (distinct identity, preserved per brief)

No previous 11.018 report, branch or PR existed (checked local tree, `gh pr list --search 11.018`, remote refs). This report starts the record; no product files were edited.

## Fixture (owned, no third-party payload)

- Path: `new ui/src/components/assets/fixtures/owned_box0p1_scale2.glb`
- sha256: `547fa912b6af5acc4d4d73f981270cdb72f653fe774d6a8b1cd0493a26f78812` — identical to the `sha256` asserted in `GltfPreview.test.tsx` (`makeRecord`)
- Size: 1632 bytes; GLB v2; generator `szm-forge 10.019 owned fixture generator`
- Structure (independent Python parse, `struct`/`json` only — no THREE):
  - scene → node `scale2-root` with `scale [2,2,2]` → node `box-0p1m` (mesh 0)
  - POSITION accessor 0: `min [-0.05,-0.05,-0.05]`, `max [0.05,0.05,0.05]` → local size 0.1 m per axis
  - **Independent expectation: 0.1 m × 2 = 0.200 m = 200.0 mm** on every axis

## Measurements (three independent paths, same answer)

1. **Mandated suite (run twice, stable):**
   `cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/GltfPreview.test.tsx`
   → **24 passed / 24**, exit 0, both runs (2026-12-24T17:38Z, node v22.22.3, vitest 4.1.10, three 0.185.1).
   Includes the jsdom + WebGL2-shim browser harness with the real `THREE.WebGLRenderer`
   and `GLTFLoader`: readout `200.0 × 200.0 × 200.0 mm`, `renderer.info.memory.geometries ≥ 1`
   while open.
2. **Surrounding regression:** `vitest run src/components/assets/` → **43 passed / 43**
   (GltfPreview 24 + SurfaceSample 19), exit 0.
3. **Standalone THREE measurement (scratch script, removed after run):**
   `GLTFLoader.parseAsync` on the fixture bytes → `Box3.setFromObject` world size
   `0.2 × 0.2 × 0.2 m → 200.0 mm`. **Negative control:** same scene with root scale forced
   to 1 measures `100.0 mm` — the 200 mm result is caused by the scale-2 parent, not hardcoded.

## Replay protocol results

| Protocol step | Evidence | Result |
|---|---|---|
| 1. Import and remove repeated previews | Suite test `repeated open/close cycles leave no growing geometry count`: 3 cycles, live geometries 1 while open → 0 after close, `renderer.info.memory.geometries` 0 after close, canvas removed, per-cycle resources `[1,1,1]` | pass |
| 2. Reject missing required extension | Suite tests (pure gate + panel): `VENDOR_MADE_UP` in `extensionsRequired` → error code `missing-required-extension`, `GLTFLoader.parse` never called, no size readout; supported-required control (`KHR_texture_transform`) passes the gate | pass |
| 3. Confirm no growing geometry count | Same disposal test as step 1; `disposeObject3D` + `forceContextLoss` on close/unmount | pass |

## Acceptance checks

- **[C1] 0.1 m node under scale 2 measures 200 mm; preview alone cannot enable simulation** — pass.
  200.0 mm on all three measurement paths above. Visual-only: frozen-record test proves the panel
  never writes eligibility (any write would throw), `simulationEnabled(...) === false`, no
  checkbox/switch/enable-simulation control exists in the panel, badge `Visual only` rendered.
- **[C2] Separate reviewer repeats scale and disposal** — pass for this replay: 11.018 is the
  independent repeat of 10.019's proofs on `d460619…`, with measurements reproduced twice plus a
  standalone path. A further independent replay on the PR head is still required before merge
  (see `return.json: remaining`); never self-approved.
- **[C3] Attribution remains visible for the loaded preview** — pass. Suite asserts
  `gltf-source-link` href `docs/reports/10.019/report.md`, identity `owned/box0p1-scale2 @ r1`,
  and the link stays mounted while the preview is ready (also present in the error state UI).
- **[negative] Deliberately invalid case rejected, last good state retained** — pass.
  Missing-required-extension, `rights-denied`, `texture-budget-exceeded` and `unapproved-origin`
  (fetch never issued) all reject with typed codes; the recovery test loads a valid fixture
  after a rejection with no error residue, and the scale-1 control (100.0 mm) proves the
  measurement discriminates.

## Defects

None observed in the product code on this revision. Environment limits (not product defects):
sandbox has no GPU browser (puppeteer Chrome download blocked; the jsdom+WebGL2-shim harness is
the same harness 10.019 used), and the checkout is shallow so `returns.py board` cannot verify
the Set 11 source commit locally.

## Commands to reproduce

```sh
git fetch --no-tags origin main   # branch point d460619d3b59452c34334a6e7846a3cb313b80fb
(cd "new ui" && PUPPETEER_SKIP_DOWNLOAD=true npm ci --no-audit --no-fund)
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/GltfPreview.test.tsx)
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/)
python3 -B scripts/returns.py check 11.018
```

Raw numbers: [measurements.json](measurements.json).
