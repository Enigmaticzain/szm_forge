# 10.021 handoff — keep NVIDIA appearance separate from engineering properties

**Job:** 10.021 · Material library engineer · Set 10 (batch 10.015–10.022)
**Date:** 2026-12-18 (UTC)
**Dispatch:** `python3 -B scripts/plan.py --context 10.021` from the control checkout of `origin/main`.
**Base (issued product):** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` — `origin/main` at dispatch, equals this branch's merge point.
**Submission commit (product + tests + registration patch):** `6d9b5a7378cd2ad4e9dde07f5a7bd08e0e2fca68`. This report follows in a second commit on the same branch; both are in the PR.
**Working branch:** `arena/349b4ad2-szm-forge` — one isolated checkout for this session; no other branch was created, switched or pushed.
**Inputs verified on the base:** `2.002` (`docs/reports/2.002/mass_properties_review.md`, `docs/reports/2.002/analytic_oracle.py`), `docs/engineering/reviews/SET_7.md`, `docs/engineering/DEFECTS.md`, `docs/engineering/REUSE.md#asset-discovery-and-physical-models`, `agent_plans/README.md#asset-contract`, both linked skills.
**Reviewer:** not assigned. A reviewer other than the author must replay this revision before acceptance. This handoff does not self-approve and does not touch `agent_plans/record.json` or any acceptance record.

## Outcome

`new ui/src/components/assets/` now ships a selectable surface sample for the existing material UI:

- **Appearance stored separately.** `surfaceMetadata.ts` holds `SurfaceAppearance` (appearance id, provider, package id, revision, base color, roughness, metalness, normal convention, texture color space, per-map license + evidence, rights, eligibility, diagnostics) and `EngineeringMaterial` (material id, **its revision**, density) as disjoint records. `bindSurface(appearanceId, material)` produces a binding whose `appearanceId`, `materialId` and `materialRevision` update independently; the appearance record contains no density/mass key at all (asserted).
- **One small owned fixture, offline.** A 32 × 32 brushed-steel PNG, 1311 bytes, embedded as base64 with its SHA-256 recorded (`f68e97976844318988bd8283072b9cc272fc6b1a22a89bd93df2b7a651cfcd43`). The test hashes the decoded bytes before use. No network is required to render it.
- **A separate provider result.** `surface-provider-nvidia-physicalai-metal` records the NVIDIA PhysicalAI-SimReady-Materials metadata at pinned revision `v0.2.0` / `8f80fbd1e5e2fe1d861a1a7589748341f216d17d` with MIT-0 terms and evidence links. **No third-party payload is committed**: every provider map is `path: null` / `sha256: null`, `payloadPath` is null, and `eligible.preview` is false.
- **Three required proofs, all covered by tests:**
  1. steel-looking shader (owned fixture, metalness 1.0) on the bundled aluminium `MAT-AL-6061-T6` (2700 kg/m³) → `cube-mass` shows **2.7 g** for the 10 mm cube; switching appearances never changes material id, revision or mass;
  2. removing the engineering material → mass shows **unknown** with an explicit reason while the appearance stays selected;
  3. a missing map renders a **visible fallback** badge (`map-fallback-*`), including all four provider slots and the owned sample's absent normal map.

## Before evidence (captured before editing)

Control checkout at `1f637b3bcbd6`, `new ui/node_modules` installed with `PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm ci --no-audit --no-fund` (264 packages, no browser downloads).

```sh
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/SurfaceSample.test.tsx)
```

**Before:** exit **1** — `No test files found, exiting with code 1` (filter `src/components/assets/SurfaceSample.test.tsx`). The capability did not exist.

Caller trace (`git grep` / `git log --all`):

- The active caller for a material sample is `new ui/src/components/MaterialLibrary.tsx` → `fetchMaterials()` (`services/forgeApi.ts`) → bundled fallback `getAllMaterials()` / `getMaterialById()` (`offline/materials.ts`) → `data/knowledge/materials.json` (48 entries, `MAT-AL-6061-T6` = 2700 kg/m³).
- `git log --all --oneline -- 'new ui/src/components/assets'` is empty: the reserved directory never existed in any revision.
- No prior `SurfaceSample` implementation exists; a case-insensitive grep across the last 40 revisions matched only vendored Babylon.js PBR shader sources under `codes/` (third-party tree, rejected as a reuse source).
- Nothing in the mass path was broken: `cubeMass` was built against the same ρ·V convention the accepted 2.002 oracle uses (see independent checks).

## Set 9 handoff comparison (per brief)

Fetched `refs/pull/87/head` = `5b1f7992c0324054ddebbedf292a5506ab6217ec` (the owner's single Set 9 job, 9.001 drawing handoff). It descends from `1210168c9` (#77, pre-#86) and changes drawing work only: `cad_service` drawing export, `new ui/src/offline/dxfImport.ts`, `webui` button, `tests/fixtures/drawing/*`, `docs/reports/9.001/handoff.md`. `git diff --stat <base> origin/pr-87 -- 'new ui/src/components/assets' 'new ui/src/components/MaterialLibrary.tsx'` is empty, and a content grep of that diff for `SurfaceSample|MaterialLibrary|appearance|shader` matches only the brief text itself. **Nothing to port.** The working path on the control tree (bundled material authority + MaterialLibrary) is already correct, so per the brief a regression alone sufficed and the sample was built fresh on the issued base — the PR was never used as a starting point in isolation.

## Skill actions

**szm-feature-reconstruction** (read from the control checkout, per the skill):

1. Reproduced the nearest existing path first and saved the failing measurement (vitest exit 1, above) before editing.
2. Traced `MaterialLibrary` → `fetchMaterials` → `getAllMaterials`/`getMaterialById` → `data/knowledge/materials.json`; the graph MCP is unavailable, so symbols were traced with `git grep -n -F` per the skill's documented fallback.
3. **Reused** the existing material authority: `resolveEngineeringMaterial()` in `surfaceMetadata.ts` calls `getMaterialById()` (`new ui/src/offline/materials.ts`) for density and name — no second store, no duplicated material table. Stable project IDs (`MAT-AL-6061-T6`, `MAT-STEEL-4140`, `MAT-SS-304`) and per-material revisions (`r1`) are kept beside the binding.
4. Pinned external files were fetched over the API, hashed with the git blob algorithm and compared to `REUSE.md` before use (table below).

**anatomy-mechanical-visualization:** applied its scale/axes/identity discipline to the sample's test cube: the preview is an isometric SVG drawn at a declared 4 px/mm with an X/Y/Z axes triad, and the test asserts `data-edge-mm=10` and `data-px-per-mm=4` against the physical coordinates. The skill's `IsometricGearViewer` was **rejected** as unnecessary — there is no mechanism geometry in this brief; the reference-only skill assets under `/home/szm7226/...` were not read (documented as reference paths in the skill, unavailable here and not required).

## Reuse — pinned sources inspected, decision, terms

| Source at pinned revision | Blob / version verified | Terms | Decision |
|---|---|---|---|
| NVIDIA PhysicalAI-SimReady-Materials [README @ `8f80fbd1`](https://github.com/NVIDIA-Omniverse/PhysicalAI-SimReady-Materials/blob/8f80fbd1e5e2fe1d861a1a7589748341f216d17d/README.md#L29) (index: overview, categories, attribute groups) | git blob `a2911dd958d0df3d0b361b69a9688435aca5a2ed` — **exact match** to the `REUSE.md` pin | MIT-0 ([LICENSE.md](https://github.com/NVIDIA-Omniverse/PhysicalAI-SimReady-Materials/blob/8f80fbd1e5e2fe1d861a1a7589748341f216d17d/LICENSE.md), fetched) | **Index + terms used as metadata only.** Category counts, attribute names and requirements recorded in the provider record and diagnostics. **Payload rejected:** release-asset download blocked (below); third-party bytes never committed. |
| usd-wg/assets [`Teapot_Materials.usd`](https://github.com/usd-wg/assets/blob/091bb5c6f8eb665ad4cf9d6c10025cecc07eda88/full_assets/Teapot/Teapot_Materials.usd) @ pinned `091bb5c6` (the permitted UsdShade definition inspected — see below) | git blob `fbd87042514eab63b90782ea218dbc04fdf0af9a` | Apache-2.0 (`LICENSE`, checked) | **Inspected as data, no code copied.** Used to map UsdShade color spaces (`UsdUVTexture`, `sourceColorSpace="raw"` vs default sRGB) onto the per-slot `colorSpace` field. |
| OpenPBR [`open_pbr_aluminum_brushed.mtlx`](https://github.com/AcademySoftwareFoundation/OpenPBR/blob/v1.1/examples/open_pbr_aluminum_brushed.mtlx) @ `v1.1` | git blob `faaf1cc4956b44598ccffbad65b38e574dc071b6` | Apache-2.0 (ASWF, checked) | **Reference only.** Confirms the OpenPBR 1.1 attribute vocabulary (`base_color`, `base_metalness`, `specular_roughness`, `specular_roughness_anisotropy`, document colorspace `lin_rec709`). Its values were **not** copied into the provider record — the provider sample reports `unknown` instead. |
| pint [`UnitRegistry`](https://github.com/hgrecco/pint/blob/bbbb2451b8ffc5d65f6a1ae90f5e2b7ca7aa2703/pint/registry.py#L509) | pint **0.25.3** installed in an isolated `/tmp` venv (not added to the product) | BSD (package metadata) | **Independent comparison only.** Unit-checked the mass conversion; no product dependency added. |
| Forge `getMaterialById` / `getAllMaterials` (`new ui/src/offline/materials.ts`) | this repo, base `1f637b3b` | repo license | **Reused** as the single engineering density authority (call site: `resolveEngineeringMaterial` in `surfaceMetadata.ts`). |
| Vendored `codes/Babylon.js-master` PBR shaders | n/a | vendored third-party tree | **Rejected:** historical vendored engine code, not the Forge material UI, license obligations not worth a dependency for a metadata card. |

Licensing decision: everything shipped is this repository's own code plus one self-generated 1311-byte texture. Provider/MIT-0 and OpenPBR/usd-wg Apache-2.0 material is cited as metadata with links; no third-party bytes are in the tree. The attribution and evidence fields (`TextureTerms`) carry the required credit lines in the UI itself.

## Integration inspection — NVIDIA index, UsdShade mapping, unsupported features

**Material index (README @ `8f80fbd1`, blob verified):** 1,705 appearance materials in 15 categories (Metal 609, Plastic 146, Stone 114, …), distilled from NVIDIA vMaterials, authored as USD `UsdShade` materials built on **OpenPBR 1.1** with MaterialX shader graphs, textures shipped as `.jpg`, requirements OpenUSD 24.08 + MaterialX 1.38.10-OpenPBR, semantics labels (`OpenPBR_Ver = 1.1`, `vMaterial_Ver = 2.2`) and SimReady non-visual sensor attributes. Attribute groups: Base (`base_weight`, `base_color`, `base_diffuse_roughness`, `base_metalness`), Specular (`specular_roughness`, `specular_ior`, `specular_roughness_anisotropy`, …), Transmission, Subsurface, Fuzz, Coat, Thin Film, Emission, Geometry, UV Controls (`uvtiling`, `uvoffset`).

**Payload attempt (unavailable dependency, kept visible):** the category data ships only as GitHub Release assets (v0.2.0, 2026-06-12, 16 zips; smallest Skin.zip 7.4 MB). `curl -L` on the release URL returns HTTP 302 to `release-assets.githubusercontent.com`, which is outside this sandbox's allowed hosts (`curl` exit 35, SSL connect error). No payload was fetched from any other route, and none is committed. This is recorded in the provider record's diagnostics and in the verdict below.

**One permitted UsdShade definition inspected:** the NVIDIA package itself is unreachable, so under the brief's "if available" clause the inspected definition is the pinned usd-wg/assets `Teapot_Materials.usd` (Apache-2.0, already in `REUSE.md`): `UsdPreviewSurface` with `inputs:diffuseColor` connected to `UsdUVTexture.outputs:rgb` (color map, default sRGB → linear on read), `inputs:metallic` ← ARM.b and `inputs:roughness` ← ARM.g from a second `UsdUVTexture` carrying `token inputs:sourceColorSpace = "raw"` (data maps, no conversion), UVs via `UsdPrimvarReader_float2` on `st`.

**Mapping used for `SurfaceAppearance`:**

| Shading concept | NVIDIA PhysicalAI (README) | UsdShade reference (Teapot) | Field in `surfaceMetadata.ts` |
|---|---|---|---|
| base color | `base_color` (Base group) | `inputs:diffuseColor` ← texture rgb, sRGB default | `baseColorHex` + `maps[baseColor].colorSpace = 'srgb'` |
| roughness | `specular_roughness` (Specular group) | `inputs:roughness` ← ARM.g, `sourceColorSpace="raw"` | `roughness` + `maps[roughness].colorSpace = 'linear'` |
| metalness | `base_metalness` (Base group) | `inputs:metallic` ← ARM.b, raw | `metalness` + `maps[metalness].colorSpace = 'linear'` |
| normal convention | dedicated normal processing with **R/G/B flip controls to switch DirectX ↔ OpenGL** encodings | (Teapot has no normal map; base class carries `geometry_normal_scale`) | `normalConvention: 'opengl' \| 'directx' \| 'unspecified'` (payload default unverified → `'unspecified'`) |
| texture color space | `.jpg` textures; color vs data distinction as above | `UsdUVTexture inputs:sourceColorSpace` | per-slot `colorSpace: 'srgb' \| 'linear'` |

**Unsupported shading features (reported, not modelled):** transmission (weight/color/depth/scatter/dispersion/abbe), subsurface (weight/color/radius/scatter anisotropy), fuzz, coat (weight/color/roughness/ior/darkening/anisotropy/normal scale), thin film (weight/ior/thickness), emission, specular anisotropy, `base_diffuse_roughness`, `specular_ior`, `geometry_opacity` / `geometry_thin_walled`, `uvtiling`/`uvoffset`, MaterialX graph structure itself, and the SimReady non-visual sensor attributes. These are listed verbatim in the provider record's `diagnostics` so the UI shows them as unsupported rather than silently dropping them.

## Changed paths (scope)

Scoped product paths, all new, nothing else in the product touched:

- `new ui/src/components/assets/surfaceMetadata.ts` — records, registry, `bindSurface`, `cubeMass`, `formatMass`, `resolveMap`, `toSurfaceExchangeRecord` (asset-contract shape, never persisted), embedded owned fixture.
- `new ui/src/components/assets/SurfaceSample.tsx` — `useSurfaceSample` hook + `<SurfaceSample />` component (appearance panel, engineering panel, map fallbacks, isometric cube preview).
- `new ui/src/components/assets/SurfaceSample.test.tsx` — 19 tests (below).

Evidence directory (per plan rule 3): `docs/reports/10.021/` — this report and `registration.patch`.

## Registration for the shared caller (outside scope — for the integrator)

`new ui/src/components/MaterialLibrary.tsx` is a shared file outside this brief's reserved paths, so it was **not** modified in the product. The exact registration diff is [`registration.patch`](./registration.patch) (adds one import and renders `<SurfaceSample />` in the selected material's detail pane, after the thermal card). It was applied temporarily during development: `tsc --noEmit` passed **with** the registration (exit 0), then the file was restored so the branch contains only in-scope paths. `git apply --check` on the stored patch passes (exit 0).

Replay command for the integrator:

```sh
git apply --check docs/reports/10.021/registration.patch && git apply docs/reports/10.021/registration.patch
(cd "new ui" && node_modules/.bin/tsc --noEmit)
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/SurfaceSample.test.tsx)
# keep the registration only if the combined review accepts it; otherwise:
git checkout -- "new ui/src/components/MaterialLibrary.tsx"
```

## Reproduction and test counts

Focused command from the brief (run from the product root):

```sh
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/components/assets/SurfaceSample.test.tsx)
```

| Check | Command | Exit | Result |
|---|---|---|---|
| Before (capability missing) | focused vitest @ `1f637b3b` | 1 | `No test files found` |
| After (focused) | focused vitest @ `6d9b5a73` | 0 | **19 passed, 0 failed, 0 skipped** |
| Types | `node_modules/.bin/tsc --noEmit` | 0 | no diagnostics (also exit 0 with the registration applied) |
| Combined replay — existing surrounding suite + normal user action | `node_modules/.bin/vitest run --pool=forks --maxWorkers=1 --no-file-parallelism` | 0 | **23 files, 159 passed, 0 failed, 0 skipped** (the 19 new tests include the normal user actions: select sample → read mass, remove material, restore material) |
| Registration patch | `git apply --check docs/reports/10.021/registration.patch` | 0 | applies cleanly |
| Scope/hygiene | `python3 -B scripts/repo_guard.py --base 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5 --head 6d9b5a7378cd2ad4e9dde07f5a7bd08e0e2fca68 --scope "new ui/src/components/assets" --scope "docs/reports/10.021"` | 0 | `4 changed paths, 4 additions, 0 findings` |
| Repo doctor | `python3 scripts/forge_dev.py doctor` | 0 | branch `arena/349b4ad2-szm-forge`, base `1f637b3bc`, dirty paths = this job's two write roots |

The 19 focused tests, by area: sample rendering and user actions (6), separation invariants + rejected input (3), owned fixture (2), provider result (3), asset-contract record (2), hook in an isolated overlay (1), cube geometry/mass math (2). **Skips: 0.** No test is `.skip`ped and no `TODO` is counted as a pass.

## Independent acceptance evidence

1. **Independent unit comparison (pint 0.25.3, BSD, isolated venv):** `10 mm` cube at `2700 kg/m³` → `2.7000000000000006 g`; at `7850 kg/m³` → `7.850000000000001 g`; `0.0027 kg → 2.7 g`. Matches the UI's `2.7 g` / `7.85 g` and the TS `cubeMass` results (`toBeCloseTo(2.7, 9)`).
2. **Named input 2.002:** `python3 docs/reports/2.002/analytic_oracle.py` (exit 0) prints `10_mm_cube_mass_kg=0.0078` at 7800 kg/m³ and `mass_kg=0.2826` for the 100 × 60 × 6 mm plate at 7850 kg/m³ — the same ρ·V SI convention `cubeMass` implements (appearance is not an argument of that function, by construction).
3. **Failing control (no corruption of prior work):** `selectAppearance('does-not-exist')` keeps the previous appearance, binding and `2.7 g` mass and records `unknown appearance id: does-not-exist` (test *“rejects an unknown appearance id without corrupting prior state”*). The pre-edit failing measurement above is the second control.
4. **Persistence:** `SurfaceSample` holds session-local React state only — no storage key is written, so there is nothing to reopen in another process; this is stated as **not applicable**, not as tested. `MaterialLibrary`'s favorites key is untouched by this job.
5. **Unavailable dependency stays visible:** the NVIDIA payload host block (curl exit 35) is reported in this verdict, in the provider record's diagnostics, and as `eligible.preview: false` with visible fallbacks in the UI — never as a pass.

## Remaining defects and limits

- No `DEFECTS.md` F-number is claimed closed by this job (F20–F28 belong to their named repair jobs; none of them is this file set).
- The provider sample shows `unknown` for base color / roughness / metalness because no payload was inspected; its normal-convention default is unverified until a payload is available (10.015 is the ingestion job).
- No Playwright/e2e run in this job; the component is exercised through Testing Library in the focused suite and the combined suite.
- The registration into `MaterialLibrary.tsx` is proposed, not applied — the integrator owns that shared file (exact diff + replay above).
- Focused suite and full suite were run once at the submission commit; an independent reviewer must repeat them from a clean state on the combined SHA (never self-approved).

## Exact integration steps for the reviewer/integrator

1. On the combined SHA, apply `docs/reports/10.021/registration.patch` after `git apply --check`.
2. Run the combined replay: focused SurfaceSample vitest command above, `tsc --noEmit`, and the full `vitest run --pool=forks --maxWorkers=1 --no-file-parallelism` suite; record pass/fail/skip counts against the table above (expected: 19 focused, 159 total, 0 skips at this base).
3. In the UI, open the Material Library, select an aluminium material, and confirm the three proofs visually: 2.7 g with the steel fixture selected, `unknown` after *remove engineering material*, and yellow fallback tiles for the NVIDIA sample's maps.
4. Keep appearance and engineering records separate in any future merge: do not move density onto `SurfaceAppearance` or shading parameters onto `EngineeringMaterial`.
5. Hand this revision to an independent reviewer; acceptance is recorded only through the owner's `scripts/plan.py --accept` flow.
