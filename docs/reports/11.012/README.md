# 11.012 · Replay BOM and missing-density behavior — evidence index

**Assignment:** `agent_plans/sets/11/11.012.md` · **Owner:** Assembly accounting reviewer (PR #130 replay) + independent `[C2]` arithmetic reviewer (continuation)
**Branch / PR:** Continuation `arena/d81f8ab1-szm-forge` (one surviving PR for `[11.012]`; see `return.json`), preserving all evidence from prior draft PR [#130](https://github.com/Enigmaticzain/szm_forge/pull/130) on `arena/90c85e0a-szm-forge` (`876b65004…`, `status: "working"` because `[C2]` was `not-run`). `status` is now `ready` after a separate reviewer independently added line masses; independent replay/approval remains a separate step.
**Scope:** Report-only. Everything added is under `docs/reports/11.012/`. Product files on the PR branch are byte-identical to `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` outside `docs/reports/11.012/` (`git diff 6515c4fb... -- . ':!docs/reports/11.012'` is empty, asserted inside both replay scripts).

## 1. Revisions and identities (kept strictly distinct)

| Role | Value | Meaning |
|---|---|---|
| `base` in `return.json` and Set 11 product source replayed here | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` | **This is the exact product revision that was measured** (clean checkout at `/tmp/szm-product-11.012`, `git status --porcelain` empty after runs). |
| `tested` in `return.json` | SHA of the continuation evidence commit on `arena/d81f8ab1-szm-forge` recorded by `returns.py stamp 11.012` | Its product tree is byte-identical to `6515c4fb` outside `docs/reports/11.012/`, so `base` ≤ `tested` ≤ PR `HEAD`. The prior PR #130 evidence commit `8d610434a257ba033993b4f21de45e4cbd932f28` and report commit `876b65004e71b6b808c8f7d423293d64cff655c0` remain in GitHub history and their committed evidence files were carried over byte-for-byte (verified against `evidence/prior-sha256sums.txt`). |
| Prior blocked checkpoint `tested` | `42915a9e7b954d8f08f38be8b2852bca99a178bc` (branch tip `d3a2d5fec6c3ae6ae9380de5b002201e2889e742`) | Preserved in Git history and copied verbatim to `evidence/prior-return-d3a2d5fe.json`. It had `status: "blocked"` and `product_sha = null` ("PREVIEW ONLY"). The brief on `origin/main` later issued `6515c4fb…` as Set 11 source and explicitly instructs: *"Supersede old instructions to wait for a 10B receipt. Keep the previous evidence."* |
| Prior Linux package source (NOT run here) | `b820db30d80e690c9a2c93386ebfff835a00dc05` | Mentioned in the brief as the commit the prior Linux package was built from. **It is a different identity from `6515c4fb…` and was not executed, downloaded, or verified in this replay.** Nothing in this folder measures the `b820db30…` package binary. |

## 2. Runtime environment actually measured (`evidence/environment.json`)

- **Host:** Linux x86_64 (kernel `6.1.158+`), no real GPU available.
- **CAD sidecar (port `8010`):** `SZM_CAD_Kernel`, kernel `opencascade` (`opencascade_via_cadquery`), representation `exact_brep`, `mass_properties_exact: true`, `step_capable: true`, status `healthy`. Python 3.11.2, **cadquery 2.8.0**, **OCP** package `7.9.3.1.1` (runtime `OCP.__version__` `7.9.3.1`). Mass measurements report `measurement_method: "OpenCascade_GProp"`, `geometry_representation: "exact_brep"`, volume `1000 mm³` per 10×10×10 mm box.
- **Node / UI:** Node `v22.22.3`; `npm ci` run in `new ui`, `webui`, `webui/backend` on `/tmp/szm-product-11.012`. Sidecar document store isolated via `SZM_CAD_DOCUMENT_DIR=/tmp/szm-docs-1112` (not the product's default store).
- **Browser:** Chromium `158.0.8127.0` (runtime from npm `@sparticuz/chromium@158.0.1`, MIT license, used only locally under `/tmp`, never committed or redistributed) with software WebGL2 via ANGLE SwiftShader (`--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader`, `VK_ICD_FILENAMES=/tmp/chromium-webgl/vk_swiftshader_icd.json`). Because WebGL uses software SwiftShader, screenshots are used only to read BOM/evidence text cards, not to qualify GPU rendering. Playwright API used from `new ui/node_modules` (`@playwright/test`); see [External sources](#6-external-sources-and-rights).
- **libGL stub:** `/tmp/glstub-11.012/libGL.so.1` (built via `scripts/build_libgl_stub.sh` on the host without libGL) so OCP can `import` in Python; it is never loaded into Chromium.

## 3. How to re-run (commands and prerequisites)

Paths recorded inside committed `logs/` and `evidence/stock-assembly-accounting.config.mjs` (e.g. `/tmp/szm-product-11.012`, `/tmp/chromium-webgl`, `/tmp/venv-cad`) are the **as-run** sandbox paths, preserved verbatim as provenance. The three scripts at this folder root are relocatable and take environment overrides.

### 3a. Regression battery (`run_regressions.sh`) — exit 0

Requires `SZM_PY` pointing to a Python venv with `cadquery` + `pytest` (here `/tmp/venv-cad/bin/python`), product checkout at `6515c4fb…` with `node_modules` installed in `new ui`, an exact sidecar running (`SZM_CAD_SERVICE_URL`), and `LD_LIBRARY_PATH` including the libGL stub if the host lacks libGL:

```sh
export LD_LIBRARY_PATH=/tmp/glstub-11.012
export SZM_CAD_DOCUMENT_DIR=/tmp/szm-pytest-docs-1112
OUT_LOG_DIR="$PWD/docs/reports/11.012/logs" \
SZM_PRODUCT_ROOT=/tmp/szm-product-11.012 \
SZM_PY=/tmp/venv-cad/bin/python \
SZM_CAD_SERVICE_URL=http://127.0.0.1:8010 \
SZM_REQUIRE_EXACT=1 \
  bash docs/reports/11.012/run_regressions.sh
```

What it runs (`SZM_REQUIRE_EXACT=1` throughout, so exact-kernel tests cannot silently skip):
- **pytest (4 files, `-v -p no:cacheprovider`):** `tests/test_bom_density_replay.py`, `tests/test_cad_service_contract.py`, `tests/test_traceable_materials.py`, `tests/test_finite_placements.py` → **67 passed, 7 subtests passed in 8.28s**, `EXIT_CODE=0` (`logs/regressions-pytest.log`). `test_bom_density_replay.py` passed 3/3 (`15.6 g` initial, `10.5 g` after material change, missing density leaves known mass and rejects complete total).
- **vitest (5 explicit files, verified to report 5 files):** `src/store/ProjectContext.inspection.test.tsx` (13), `src/offline/projectPersistence.test.ts` (27), `src/offline/partContract.test.ts` (11), `src/components/BodyDesign/partEvidence.test.ts` (10), `src/components/viewport/ViewportGuard.test.tsx` (4) → **`Test Files 5 passed (5)`, `Tests 65 passed (65)` (0 skipped)**, `EXIT_CODE=0` (`logs/regressions-vitest.log`).

### 3b. Stock browser spec (`assembly-accounting.spec.ts`) — `1 passed (1.2m)`, exit 0

Unmodified `new ui/tests/e2e/assembly-accounting.spec.ts` on `6515c4fb…` (its log messages carry its authoring tag `[10.014]` because `10.014` authored that spec; it runs unchanged on `6515c4fb` and asserts `15.6 g` → `10.5 g`, missing density, fresh-profile reopen, plus its gearbox study check):

```sh
cd /tmp/szm-product-11.012/new\ ui
SZM_REQUIRE_EXACT=1 SZM_CAD_SERVICE_URL=http://127.0.0.1:8010 SZM_CAD_BASE_URL=http://127.0.0.1:8010 \
LD_LIBRARY_PATH=/tmp/chromium-webgl:/tmp/sparticuz/libs/lib \
VK_ICD_FILENAMES=/tmp/chromium-webgl/vk_swiftshader_icd.json \
  ./node_modules/.bin/playwright test -c /tmp/wt-pr130/docs/reports/11.012/evidence/stock-assembly-accounting.config.mjs
```

Evidence: `logs/stock-assembly-accounting-spec.log` and the config actually used at `evidence/stock-assembly-accounting.config.mjs` (`testDir` in that file points to the as-run path `/tmp/szm-product-11.012/new ui/tests/e2e`). Logged totals: baseline `0.015600000000000003` kg (`15.6 g`), edited `0.010500000000000002` kg (`10.5 g`), fresh-profile reopen `0.010500000000000002` kg, missing-density `mass_kg=null, mass_complete=false, known=0.007800000000000001` kg.

### 3c. Real-UI replay scripts — both exit 0

1. **`replay_new_ui_project.mjs`** (`new ui` Vite app on `http://127.0.0.1:3000`, proxying `/api/cad` to sidecar `8010`):
   - Authors `Box 1` and `Box 2` **via UI buttons/dropdowns** (10×10×10 mm boxes, material `17-4PH Stainless` / `MAT-SS-17-4PH` via `Machine Creation KB`, Box 2 `X = 20 mm`), saves real `.szm-project.json` via `Save project file`, reopens in fresh browser contexts (`B`, `C`, `D`), changes `Box 2` material to `6061-T6 Aluminum` (`MAT-AL-6061-T6`) via dropdown, saves and reopens in fresh profiles, checks `Part evidence` DOM and `/cad/assembly-report` via unmodified helper `new ui/tests/e2e/support/assemblyAccounting.ts`.
   - Run (as executed for the committed `project/`, `evidence/` and `screens/newui-*.png`):
     ```sh
     SZM_REPO_ROOT=/tmp/szm-product-11.012 SZM_NEW_UI_URL=http://127.0.0.1:3000 SZM_CAD_BASE_URL=http://127.0.0.1:8010 \
     SZM_CHROMIUM=/tmp/chromium-webgl/chromium SZM_SWIFTSHADER=1 \
     LD_LIBRARY_PATH=/tmp/chromium-webgl:/tmp/sparticuz/libs/lib VK_ICD_FILENAMES=/tmp/chromium-webgl/vk_swiftshader_icd.json \
     OUT_DIR=/tmp/replay-final/new-ui node docs/reports/11.012/replay_new_ui_project.mjs
     ```
   - Result: `NEW_UI_REPLAY_COMPLETE`, exit `0`, `summary.pageErrors: []`. Playwright tracing zip files were written only to local `/tmp` and **are intentionally not committed**.
2. **`replay_cadworkbench.mjs`** (`webui` CadWorkbench at `http://127.0.0.1:18081` → node backend `http://127.0.0.1:18080` (`/api` proxied to sidecar `8010`)):
   - **Setup-only step:** seed assembly document (two 10 mm cubes `cube-a`/`cube-b`, `x: 0` and `x: 20`, `material_id: MAT-SS-17-4PH`, `density_kg_m3: 7800`) created once via product `POST /api/cad/documents` in isolated sidecar document dir (`documentId` = `2e89d4d6-e413-453f-b760-54df7cbd8c6a`). This is only a starting fixture because CadWorkbench's visible placement inputs move existing items; **every** BOM computation, material edit, `Unknown density` selection, `SAVE AS`, `REOPEN + RECOMPUTE`, `Saved CAD documents` open, and occurrence-inspector read afterwards is done by clicking real UI controls in Chromium.
   - Run (as executed for committed `evidence/cadwb-replay.json`, `project/document-r*.json` and `screens/bom-*.png`):
     ```sh
     SZM_REPO_ROOT=/tmp/szm-product-11.012 SZM_CADWB_URL=http://127.0.0.1:18081 SZM_NODE_BACKEND_URL=http://127.0.0.1:18080 \
     SZM_CAD_DOC_DIR=/tmp/szm-docs-1112 SZM_CHROMIUM=/tmp/chromium-webgl/chromium SZM_SWIFTSHADER=1 \
     LD_LIBRARY_PATH=/tmp/chromium-webgl:/tmp/sparticuz/libs/lib VK_ICD_FILENAMES=/tmp/chromium-webgl/vk_swiftshader_icd.json \
     OUT_DIR=/tmp/replay-final/cadwb node docs/reports/11.012/replay_cadworkbench.mjs
     ```
   - Result: `CADWB_REPLAY_COMPLETE`, exit `0`, `pageErrorCount: 0` (`logs/cadwb-driver.log`).

### 3d. Decimal arithmetic cross-check (`check_measurements.py`) — stdlib only, never imports product code

```sh
python3 -B docs/reports/11.012/check_measurements.py --out docs/reports/11.012/evidence/independent-arithmetic.json
# Positive run: exit 0, prints INDEPENDENT_CHECK_OK
python3 -B docs/reports/11.012/check_measurements.py --expect-edited-g 15.6
# Deliberately wrong expectation control: exit 1 (5 FAIL assertions; log in logs/negative-control-wrong-expected.log)
```

**What this is and is NOT:** `check_measurements.py` is an independent `Decimal` arithmetic cross-check executed by **this same replay agent** over the saved replay JSONs, `.szm-project.json` sizes/material IDs and `new ui` DOM strings. It is **not** the separate reviewer required by criterion `[C2]`; `[C2]` therefore stays `result: "not-run"` in `return.json`.

## 4. Measured results

Densities: steel `MAT-SS-17-4PH` = **7800 kg/m³**; aluminum `MAT-AL-6061-T6` = **2700 kg/m³**. One 10×10×10 mm box has volume **1000 mm³ = 1e-6 m³**, so steel mass = `7800 × 1e-6` = **0.0078 kg = 7.8 g** and aluminum mass = `2700 × 1e-6` = **0.0027 kg = 2.7 g**.

Service floats are IEEE-754 sums (`0.015600000000000003` kg, `0.010500000000000002` kg, unit `0.007800000000000001` / `0.0027000000000000006` kg); comparisons use `1e-12` kg (`< 1e-9` g) tolerance. UI header formats kg to 6 decimals (`0.015600 kg`, `0.010500 kg`) and cells to 4 decimals (`0.0078`, `0.0156`, `0.0027`). Exact `Decimal` values are `0.0156 kg = 15.6 g` and `0.0105 kg = 10.5 g`.

### 4.1 Totals before/after BOM edit, save/reopen and reorder

| Step / surface | State & action | Visible UI result (screenshot / log) | Sidecar `/assembly-report` | `row_id` and occurrence identity |
|---|---|---|---|---|
| **Baseline — `webui` CadWorkbench r1** (`S1_initial_r1_two_steel_7800`) | Doc `2e89d4d6-e413-453f-b760-54df7cbd8c6a` rev `1`, two 10 mm steel cubes at `x=0` and `x=20` | Header **`Bill of materials · 2 items · 0.015600 kg`**; row `["box-a · MAT-SS-17-4PH","2","0.0078","0.0156"]`; per-item inspector `Occurrence mass 0.007800 kg`, `BOM row 2× · 0.0156 kg` (`screens/bom-s1-15.6g.png`) | `total.mass_kg = 0.015600000000000003` (**15.6 g** = **0.0156 kg**), `mass_complete: true`, 1 row qty 2, `geometry_revision` identical | Steel `row_id` **`8d535a45543fa3d38c3ff54175bffe76920dbfd03d5c011c11b506d323de0780`**; occurrence IDs **`cube-a`**, **`cube-b`** (world positions `(0.0,0.0,0.0)` and `(20.0,0.0,0.0)` mm) |
| **Edit — `webui` CadWorkbench unsaved** (`S2_unsaved_edit_box-b_aluminum_2700`) | `Material for box-b` `<select>` → `MAT-AL-6061-T6` | Old BOM card **immediately removed from DOM** on edit (`Assembly changed · unsaved`, 0 BOM cards). Click `📋 BOM & mass` → header **`Bill of materials · 2 items · 0.010500 kg`**, rows `["box-a · MAT-SS-17-4PH","1","0.0078","0.0078"]` and `["box-b · MAT-AL-6061-T6","1","0.0027","0.0027"]`; box-b inspector `Occurrence mass 0.002700 kg` (`screens/bom-s2-10.5g.png`) | `total.mass_kg = 0.010500000000000002` (**10.5 g** = **0.0105 kg**), `mass_complete: true`; steel row `0.0078 kg` (`7.8 g`) + aluminum row `0.0027 kg` (`2.7 g`) (`0.0027000000000000006`) | Steel `row_id` **`8d535a45…` unchanged**; new aluminum `row_id` **`bf26bd36a23548a2542227eabe56bc2f855b23f9a2d65b697b2b43884484407e`**; occurrence IDs still **`cube-a`, `cube-b`** (`item_to_bom_row` maps `0 → 8d535a45…`, `1 → bf26bd36…`) |
| **Save r2 + reopen — `webui`** (`S3`, `S4`, `S5`) | UI `SAVE AS r2` → `PUT` `expected_revision: 1` → HTTP 200 rev `2`; UI `REOPEN + RECOMPUTE` (`S4`); **fresh browser context B** via `Saved CAD documents` select (`S5`) | `Saved … revision 2`, `Reopened … revision 2`; header `Bill of materials · 2 items · 0.010500 kg` in both `S4` and `S5` (`screens/bom-s4-reopen-r2-10.5g.png`, `bom-s5-fresh-profile-10.5g.png`) | `S4` request `{document_id, expected_revision: 2}`, response `revision: 2`, `mass_kg = 0.0105 kg` (`0.010500000000000002`, **10.5 g**), `mass_complete: true` | `row_id`s `8d535a45…` and `bf26bd36…` unchanged; occurrence IDs `cube-a`/`cube-b` unchanged. Project files: `project/document-r1-two-steel-cubes.json`, `document-r2-edited-aluminum.json` |
| **`new ui` UI-authored baseline → edit → fresh profile reopen** | Boxes authored via `new ui` UI (Part IDs **`obj_1797869623273`** = Box 1, **`obj_1797869627192`** = Box 2). Saved before → opened in fresh context B → baseline; `Box 2` material changed via dropdown to `6061-T6 Aluminum` → saved `bom-11.012-edited.szm-project.json`; reopened in **fresh profile C** | `Part evidence` DOM `Mass` strings: baseline **`7.8 g` + `7.8 g` = 15.6 g**; after edit **`7.8 g` + `2.7 g` = 10.5 g**; after fresh-profile C reopen of edited saved file **`7.8 g` + `2.7 g` = 10.5 g** (`screens/newui-box1-steel-7.8g.png`, `newui-box2-alu-2.7g.png`). `Density: 7800 kg/m³` / `2700 kg/m³`, `Method: OpenCascade_GProp` | Baseline `0.015600000000000003` kg (**15.6 g**); edited and reopened **`0.010500000000000002` kg** (**10.5 g** = **0.0105 kg**), `mass_complete: true` | `rowIdsEdited == rowIdsReopened` (`8d535a45…` and `bf26bd36…`; `steelRowIdStableAcrossBaselineEditReopen: true`, `aluminumRowIdStableAcrossSaveReopen: true`). Project `partContract` occurrence `instanceId`s **`occ-obj_1797869623273`** and **`occ-obj_1797869627192`** identical in before, edited and reopened `.szm-project.json` (`occurrenceInstanceIdsBaseline == Edited == Reopened`). `materialRevisions` edited `[1, 2]`, reopened `[1, 2]`. Files: `project/bom-11.012-{before,edited,reopened}.szm-project.json`. (`new ui` helper builds report items with `label = partId`, so sidecar default positional `occurrence_id` strings like `occurrence-1` are positional; the durable project occurrence IDs are the `partContract` `instanceId`s above and `label` carries the stable `partId`.) |
| **Reorder (`new ui` + CadWorkbench `S9`)** | (1) `new ui`: reversed `bodyParts` order in saved `.szm-project.json` (`[p2, p1]`) and reopened in fresh context D; permuted service `spec.items` order. (2) CadWorkbench: item list `[box-b, box-a]` sent to `/api/cad/assembly-report` while `box-b` is unknown. | Reordered saved project reopened cleanly in fresh context D with parts in new order | Both `new ui` permuted and reopened swapped `bodyParts` report **`0.010500000000000002` kg = 10.5 g** (`mass_complete: true`); per-item masses still `7.8` and `2.7` g. CadWorkbench permuted unknown case stays incomplete (see 4.2) | Each material's `row_id` follows material/geometry/density, not list position (`8d535a45…` steel, `bf26bd36…` aluminum unchanged in `new ui` reorder) |

**How `row_id` works (source-traced on `6515c4fb`):** `row_id` hashes geometry revision (item geometry spec only), `material_id`, `material_grade` and `density` — so changing `box-b` from steel (`7800`) to aluminum (`2700`) keeps `box-a`'s steel `row_id` (`8d535a45…`) identical while `box-b` moves to a new aluminum `row_id` (`bf26bd36…`), and placement, item `id`, list order and unknown material do not mutate an unchanged row's `row_id`.

### 4.2 Unknown density → visible incomplete accounting, never fabricated (C3)

Three distinct missing-density paths were measured on `6515c4fb`:

1. **`webui` CadWorkbench — real UI `Unknown density` option (`selectOption('unknown')` on `Material for box-b`):**
   - Immediately on change: old complete `0.010500 kg` BOM card is **removed from DOM** (`Assembly changed · unsaved`).
   - After clicking `📋 BOM & mass` (unsaved `S7`, after UI `SAVE AS r3` + `REOPEN + RECOMPUTE` `S8`, and in another **fresh browser context C** opening stored `revision 3` `S10`; `screens/bom-s7-unknown-unsaved.png`, `bom-s8-reopened-r3-unknown.png`, `bom-s10-fresh-r3-unknown.png`):
     - Header exactly: **`Bill of materials · 2 items · mass unavailable (unknown density)`**
     - Amber banner: **`Unknown density: item indices 1`**
     - Visible rows (unknown row listed **first**):
       - `["box-b · unknown", "1", "—", "—"]` (unit kg **`—`**, total kg **`—`**)
       - `["box-a · MAT-SS-17-4PH", "1", "0.0078", "0.0078"]` (steel row still shown: `0.0078 kg` = `7.8 g` per item / row)
     - No `0.010500`, `0.0105` or `0.0027` appears anywhere in the card, and **no `COM [...]` line** is rendered (`hasCom: false`).
   - Sidecar JSON (`total`):
     - `mass_kg: null`, **`mass_complete: false`**, `known_mass_kg: 0.007800000000000001` (**`0.0078` kg = `7.8` g** — only the known portion is reported in `known_mass_kg`, never in `mass_kg`), `unknown_density_item_indices: [1]`.
     - Item 1 (`cube-b` / `box-b`): `mass_kg: null`, `density_kg_m3: null`, `density_status: "unknown"`, `material_id: "unknown"`, `inertia_kg_m2: null`.
     - Item 0 (`cube-a` / `box-a`): `mass_kg: 0.007800000000000001` (`7.8 g`), `density_kg_m3: 7800`, `density_status: "unverified_material"`, `mass` not invented beyond its measured density.
     - `system.center_of_mass_mm: null` (`center_of_mass_mm` assembly system COM is null when mass distribution is unknown).
     - Per-item inspector for `box-b` (`S7`): `box-b item 2/2 World position (20.0, 0.0, 0.0) mm Local dims 10.0 × 10.0 × 10.0 mm World extents 10.0 × 10.0 × 10.0 mm Occurrence ID cube-b Occurrence mass — Material unknown BOM row 1× · —` — mass is **`—`**, not `0`.
   - Stable IDs under missing density: steel `row_id` **`8d535a45…`** is still unchanged (`steelRowIdUnchangedEverywhere: true` across `S1`, `S2`, `S4`, `S5`, `S7`); unknown row has its own distinct `row_id` **`3669b8b497c6d378e6d7a65248b9a19bf947e1efe4d9a09ef6029bc43252fc5d`** (`unit_mass_kg: null`, `total_mass_kg: null`); occurrence IDs remain `cube-a`, `cube-b`.
   - Reorder with unknown density (`S9`): items `[box-b (unknown), box-a (steel)]` → HTTP 200, `mass_kg: null`, `mass_complete: false`, `unknown_density_item_indices: [0]` (index tracks position `0` instead of `1`), `known_mass_kg` still `0.0078 kg` (`7.8 g`).
   - Saved revisions via UI: `1 → 2 → 3` (`project/document-r3-unknown-density.json` saved at r3).

2. **`new ui` replay helper omitting item `density_kg_m3` (`H.assemblyReportForProject(request, reopenedProject, [p2Id])`) on the reopened saved edited project:**
   - Helper builds item 2 with `material_id: "MAT-AL-6061-T6"` and **omits `density_kg_m3`** (`new ui/tests/e2e/support/assemblyAccounting.ts:196`).
   - Response (`evidence/evidence-missing-density-report.json`): `total.mass_kg: null`, `total.mass_complete: false`, `total.known_mass_kg: 0.007800000000000001` kg (**`0.0078` kg = `7.8` g**), `total.unknown_density_item_indices: [1]`, `system.center_of_mass_mm: null`.
   - Item masses `[0.007800000000000001, null]` kg (`7.8` g and unknown). Item 1 has `density_kg_m3: null`, `density_status: "unknown"`, `mass_kg: null` — **providing `material_id` alone does not fabricate `2700` density when `density_kg_m3` is omitted from the report request.**
   - BOM rows: unknown row listed **first** with `item_labels: ["obj_1797869627192"]`, `row_id` **`4ec9826ae5a86eb6b9d0bb81ddd27f1ec64ee7b3d7141c6b3673641f5169f8ca`**, `unit_mass_kg: null`, `total_mass_kg: null`, `density_kg_m3: null`; steel row second `row_id` `8d535a45…`, `total_mass_kg: 0.0078` kg.

3. **`new ui` visible Part evidence after clearing Box 2 material dropdown to `Select material` (`""`) on the reopened tab:**
   - DOM `role="status"` text (exact string asserted and captured in `screens/newui-box2-no-material-mass-unavailable.png`):
     **`No material selected; select a material to calculate mass. Volume 1000 mm³ Mass — Density: Unavailable Density source: Not available Method: Not measured Confidence: Unavailable …`**
   - Visible mass is **`Mass —`** (not `0 g`) and density is **`Density: Unavailable`**. `Part evidence` in `new ui` is per-part (it does not render an assembly BOM total card; the assembly BOM total card is in `webui` CadWorkbench above).

### 4.3 Deliberately invalid cases — rejected while retaining last good state (`[negative]`)

Measured on saved **r2** in CadWorkbench (fresh context B, `S6_negative_cases_on_r2`, full details in `evidence/cadwb-replay.json`):

1. **UI non-finite/blank placement:** input `X (mm) for cube-b` (value `'20'`) filled `""` and blurred → visible error **`Enter a finite placement. Previous value retained.`**, input value back to **`'20'`**, and last good BOM card still shows **`Bill of materials · 2 items · 0.010500 kg`** (`lastGoodBomHeaderKept: true`).
2. **API rejections via browser-origin `fetch('/api/cad/assembly-report')` (11 cases, all matched expected status):**
   - HTTP **422**: top-level `density_kg_m3` = `0`; = `-5`; = `30000` (above 25000 limit); `item_densities` override `density_kg_m3` = `0`, `-100`, `25001`; item spec `density_kg_m3` = `0` or `-1`; both `spec` and `document_id` given; neither given.
   - HTTP **409** (`RevisionConflict`): stale `expected_revision: 1` against stored `revision: 2`.
   - After all 11 probes (with no valid edit in between): stored document revision still **`2`**, stored `spec` **deep-equal** to before (`specUnchanged: true`), and on-disk sidecar file `<docId>.json` **sha256 unchanged** (`diskFileSha256Before` = `bb9199a2b94f2b927e8608812e1e919de8298bcb66ba59fa7424e16122f86e5c`, `diskFileUnchanged: true`; this sha is measured right before the negative probes and no `openDocument` runs between that measurement and the post-probe sha check, so it proves the negative requests themselves wrote nothing), and visible BOM still `0.010500 kg`.
3. **Negative control on our own `Decimal` checker:** `python3 -B docs/reports/11.012/check_measurements.py --expect-edited-g 15.6` fails with exit code `1` (5 `FAIL` lines for expecting 15.6 g after edit while measured sums are `10.5` g; `logs/negative-control-wrong-expected.log`). The correct expectation exits `0`.

### 4.4 Independent addition summary (`evidence/independent-arithmetic.json`)

All 10 checks in `independent-arithmetic.json` have `"pass": true`:
- `S1_initial_r1_two_steel_7800`: item dimensional sum (`1000 mm³ × 1e-9 m³/mm³ × 7800 kg/m³ × 2`) = `0.015600 kg` = `15.6 g`; BOM row sum `unit_mass_kg × quantity` = `0.0156 kg` (`15.600` g); header `0.015600 kg`.
- `S2`, `S4`, `S5` (edited unsaved, reopened r2, fresh profile r2): item dimensional sum = `0.010500 kg` (`7.8 + 2.7` g = **`10.5` g**), BOM row sum = `0.0105 kg` (**`10.5` g**), service total `0.0105` kg (IEEE float `0.010500000000000002`), header `0.010500 kg`.
- `S7`, `S8`, `S10` (unknown density unsaved, reopened r3, fresh context r3): dimensional sum and BOM row sum are both **`None` (incomplete)**, partial known mass **`0.0078` kg (`7.8` g)**, header `mass unavailable (unknown density)`, unknown row `—`/`—`, no COM line.
- `szm_project_bodyParts_independent_sum_g`: computes mass directly from `bodyParts` size (`10 × 10 × 10 mm`) × density of `materialId` in `bom-11.012-edited.szm-project.json` → line masses `['7.800000', '2.700000']` g, sum **`10.5` g**.
- `new_ui_dom_mass_grams_added`: parses `Mass X g` from `new ui` Part evidence DOM strings → baseline `['7.8', '7.8']` sum **`15.6` g**, reopened edited `['7.8', '2.7']` sum **`10.5` g**.
- `stable_ids_across_edit_save_reopen`: all ID/revision checks true.

### 4.5 Separate reviewer's independent line-mass addition (`[C2]`)

A separate reviewer session (not the author of `check_measurements.py` or PR #130's return) wrote `independent_reviewer_c2.py` from scratch using only Python stdlib `Decimal`. It does **not** import product code, `check_measurements.py`, or `evidence/independent-arithmetic.json`; it recomputes every line mass from raw saved specs, visible BOM table cells and sidecar reports:

```sh
python3 -B docs/reports/11.012/independent_reviewer_c2.py
# independent-reviewer-c2: 56/56 passed, 0 failed; edited total observed 10.500000 g vs expected 10.5 g
python3 -B docs/reports/11.012/independent_reviewer_c2.py --expect-edited-g 15.6
# NEG_EXIT=1, 9/56 failed (deliberately wrong edited-total expectation)
```

Four independent addition methods all agree:
- **A (saved CadWorkbench document specs, dimensional `volume_mm3 × 1e-6 × density`):** r1 `['7.8','7.8']` → **`15.6 g`**, r2 `['7.8','2.7']` → **`10.5 g`**, r3 unknown item leaves total incomplete with known `7.8 g`.
- **B (visible BOM cells `qty × unit kg`):** S1 `2 × 0.0078 = 0.0156 kg` (`15.6 g`), S2/S4/S5 `0.0078 + 0.0027 = 0.0105 kg` (`10.5 g`), matching the visible headers `0.015600 kg` / `0.010500 kg`; S7/S8/S10 show `mass unavailable (unknown density)`, `—`/`—` unknown row, no COM and `7.8 g` known line.
- **C (saved `new ui` `.szm-project.json` `bodyParts` and `partContract`):** before `15.6 g`, edited and fresh-context reopened `10.5 g` with identical instance IDs and material revisions `[1,2]`.
- **D (sidecar report `items` and `bom` sums vs `total.mass_kg`, within `1e-9 g` IEEE-754 tolerance):** `15.6 g` baseline, `10.5 g` edited, and missing density `total.mass_kg = null`, `mass_complete = false`, `known_mass_kg = 7.8 g`, `unknown_density_item_indices = [1]`.
- **E (stable BOM row IDs):** steel `8d535a45…` unchanged on S1/S2/S4/S5; aluminum `bf26bd36…` unchanged on S2/S4/S5.

Full results: `evidence/independent-reviewer-c2.json`, `evidence/independent-reviewer-c2.txt` and `evidence/independent-reviewer-c2-negative.txt` (failing control).

## 5. Scope, side notes and what remains open

- **Strictly report-only:** `/tmp/szm-product-11.012` remained at `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` with `git status --porcelain` empty after every suite (verified). On both PR #130's branch and the continuation branch, all commits touch **only** `docs/reports/11.012/**`. `agent_plans/record.json` and product code/tests/fixtures/registries/skills are untouched.
- **Committed-log caveat:** `.gitignore` ignores `*.log`, so the original `logs/*.log` and `evidence/playwright-pin-verification.log` from the PR #130 run are **as-run local provenance and are not committed**; their verbatim hashes are retained in `evidence/prior-sha256sums.txt`. The measured counts and results are recorded in `return.json` and this README, and the independent `[C2]` reviewer's pass and failing-control outputs are committed as `.txt` files.
- **Transient harness observations (not product defects, recorded in `return.json` `defects` for transparency):**
  - During development of the two drivers, earlier attempts exposed test-script issues we fixed before the clean runs recorded here: (a) closing Playwright `BrowserContext` B right after S5 closed `pageB` needed for S6–S9; (b) comparing raw `<doc>.json` sha256 before vs after `openDocument`/`REOPEN` failed because sidecar `openDocument` refreshes cached `derived_results.measured_at` (timestamp and `25`→`25.0` float formatting) on disk without bumping `revision` or changing `spec` — so reopen comparison checks `spec` + `revision`, and sha256 is measured immediately around negative probes; (c) an early vitest filter string used wrong path `src/components/BodyDesign/ViewportGuard.test.tsx` (vitest silently matched 4 files, 61 passed) and an earlier 5-file run without `SZM_CAD_SERVICE_URL` had `64 passed | 1 skipped`. The canonical reruns show `5 passed (5)` / `65 passed (65)` with `0` skipped and `SZM_REQUIRE_EXACT=1`.
  - While authoring `independent_reviewer_c2.py`, three script typos (`dim_lines_g` vs `dims_line_g`, step label `S10_fresh_profile_r3_unknown`, and missing `partContract` in the earliest saved project) caused exit 1 before the clean 56/56 pass; all three were fixed in the committed script and are harness-only errors, not product defects.
  - Sidecar `S2`/`S7` report `revision` is `None` in `assembly-report` response for **unsaved** assembly `spec` (expected: no document is saved yet); saved reopen `S4`/`S8` reports `revision` `2`/`3` and document-scoped BOM requests send `expected_revision`.
  - `cadwb-replay.json` step records `revision` from response; `summary.negativeSummary.diskFileUnchangedAfterNegatives` is `true` (`S6` measured before r3 was saved).
  - In `cadwb-replay.json`, `summary.negativeSummary.diskFileUnchangedAfterNegatives` is `true` (it carries the `S6` pre-r3 sha comparison result above).
- **Resolved item:**
  - **`[C2] A separate reviewer independently adds line masses.`** — now **PASS** via `independent_reviewer_c2.py` (section 4.5), written and run by a separate reviewer session that did not author PR #130's replay or its `check_measurements.py`. Independent GitHub replay/approval on the final PR head is still required by the completion procedure.
- **Remaining limits (never claimed as passed):**
  - Prior Linux package `b820db30d80e690c9a2c93386ebfff835a00dc05` was **not** run or verified (distinct from issued Set 11 source `6515c4fb…`; brief does not require it as replay base).
  - Screenshots used Chromium software SwiftShader WebGL2 (no hardware GPU here); physical/device/desktop AppImage packaging not run.

## 6. External sources and rights

- **Playwright** pinned commit **`bc164873ac80976fdef1f27fa9ca05a376ab712b`** (license **Apache-2.0**), as listed in brief `Reuse` (`page.ts` `locator`, `tracing.ts` `start`) and `docs/engineering/REUSE.md:84–85`:
  - Inspected read-only earlier from GitHub API; verified blob hashes match `REUSE.md` (`page.ts` blob `a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01`, `tracing.ts` blob `f4152f85eacf68f6f983959e10ed1553f24a55e0` — recorded in prior `evidence/prior-return-d3a2d5fe.json`).
  - Used **only by calling Playwright APIs** (`chromium.launch`, `locator`, `getByRole`, `selectOption`, `fill`, `tracing.start`/`stop`) from product's installed `new ui/node_modules/@playwright/test`. **No Playwright source code was copied, modified or redistributed in this repository**; scripts in this folder are original replay drivers written for 11.012.
- **Chromium / SwiftShader runtime** (`npm @sparticuz/chromium@158.0.1`, **MIT** license: Copyright © 2018 Alix Axel, © 2022 Kyle McNally — `LICENSE` read locally in `/tmp/sparticuz/package/LICENSE`): installed/used **only** in `/tmp` to launch Chromium headless with software WebGL2; **not committed or redistributed**.
- **Reference densities (17-4 PH stainless `7800 kg/m³`, 6061-T6 aluminum `2700 kg/m³`):** from product `new ui` machine-creation material records (`MAT-SS-17-4PH`, `MAT-AL-6061-T6` in product's materials KB) and confirmed by `Part evidence` DOM `Density: 7800 kg/m³` / `2700 kg/m³` and sidecar `density_kg_m3` fields; independent dimensional arithmetic `volume_mm³ × 1e-9 × density_kg_m³` uses only those numbers and SI units (no external proprietary tables imported).
- **Internal network restrictions encountered:** `cdn.playwright.dev`, Azure artifact `17266345051` and `deb.debian.org` were unreachable from this sandbox. No Playwright browser download, Debian `.deb` download or external artifact download was relied on, and no reference hashes from `docs/reports/10B.001/progress.md` are claimed as measured here.

## 7. File index in this folder

- `README.md` — this index.
- `return.json` — stamped `ready` return (`base` = `6515c4fb…`, `tested` = evidence commit SHA; `[C1]`–`[C3]` and `[negative]` all `pass`).
- `check_measurements.py` — first reviewer's stdlib `Decimal` cross-check with `--expect-edited-g` negative control.
- `independent_reviewer_c2.py` — separate reviewer's standalone stdlib `Decimal` line-mass addition for `[C2]`, with its own deliberately failing control.
- `run_regressions.sh` — reproducible pytest (4 files) + vitest (5 files) runner with `SZM_REQUIRE_EXACT=1`.
- `replay_new_ui_project.mjs` — `new ui` real-UI replay driver (committed unmodified after its passing run).
- `replay_cadworkbench.mjs` — `webui` CadWorkbench real-UI replay driver (committed unmodified after its passing run).
- `project/` — real `.szm-project.json` files (`bom-11.012-{before,edited,reopened}.szm-project.json`) and CadWorkbench saved documents (`document-r1-two-steel-cubes.json`, `document-r2-edited-aluminum.json`, `document-r3-unknown-density.json`).
- `evidence/` — full replay reports (`cadwb-replay.json` ~101 KB with every request body, response JSON, visible BOM cells, banners and inspector texts; `new-ui-replay.json`), `evidence-{baseline,after,missing-density}-report.json` sidecar responses, `independent-arithmetic.json` (first reviewer's `Decimal` results), `independent-reviewer-c2.json` / `.txt` / `-negative.txt` (separate reviewer's 56/56 pass and exit-1 failing control), `environment.json` (sidecar/kernel/browser versions + clean tree proof), `stock-assembly-accounting.config.mjs` (as-run Playwright config), `prior-return-d3a2d5fe.json` (verbatim prior blocked return), and `prior-sha256sums.txt` (verbatim PR #130 manifest including ignored `*.log` files).
- `screens/` — 10 screenshots read and checked from the recorded passing runs (CadWorkbench `bom-s1`, `s2`, `s4`, `s5`, `s7`, `s8`, `s10` and `new ui` Part evidence `newui-*`).
- `sha256sums.txt` — SHA-256 manifest of every committed evidence/script/project/screen file in this folder except `return.json` and itself (verified with `sha256sum -c sha256sums.txt`).
- `logs/` are **not committed** because `.gitignore` ignores `*.log`; see the committed-log caveat above.
