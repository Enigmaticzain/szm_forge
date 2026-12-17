# Assignment 011 — handoff record

**Task** 011 · Expose only buildable catalogue combinations
**Mistakes register** F08 (Open → candidate fix on this branch, reviewer to close)
**Implementation owner** Mechanical catalogue engineer (Arena session)
**Base SHA** `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (current main; no newer accepted integration SHA exists — PR #24 "Assignment 001" is still an open draft and was not used as a base)
**Head SHA** `e6d4c40b562801cf3168f6d4f033b9f3abdaebe6` on `arena/f1692b69-szm-forge`
**Pull request** https://github.com/Enigmaticzain/szm_forge/pull/42 (draft, base `main`)
**Reference** https://github.com/Enigmaticzain/szm_forge/blob/docs/forge-75-day-agent-plan/agent_plans/75-day-plan/assignments/011-expose-only-buildable-catalogue-combinations.md
**Branch** `arena/f1692b69-szm-forge` — isolated branch, single commit, draft PR against `main`

## Reproduction of the reported defect (before the change)

Environment: Linux x86_64 sandbox, Python 3.11.2, `fastapi 0.165.2`, `trimesh 5.2.2`,
`shapely 2.2.0`, `manifold3d 3.5.5`. CadQuery/OCP is **not** installed here, so the
service runs the documented mesh-only fallback (`kernel: manifold`,
`step_capable: false`). Standard-part geometry is produced by the same builders in
both modes, so the catalogue contract is unaffected by the kernel choice.

```
GET  /cad/standard-parts      -> hex_bolt size options: 40 entries
POST /cad/standard-part {"part":"hex_bolt","params":{"size":"1/4-20","length":40}}
                               -> 422 "hex head table covers M3..M36; '1/4-20' unsupported"
POST /cad/standard-part {"part":"hex_bolt","params":{"size":"M8","length":40}}
                               -> 200, 13786 triangles, watertight
```

A full sweep of the unmodified tree over every advertised select option found
**15 unbuildable options**: 14 hex-bolt thread designations (every imperial one
plus none of the metric ones, since only the ~17 mm diameters have head rows)
and `M33` for washers (no DIN 125A row). The reported F08 case is the visible one.

## Implemented functionality

**Catalogue generated from the schema (no second list)**
`cad_service/standard_parts.py` now derives each fastener family's selectable
options from the dimension table its builder reads: `hex_bolt_size_options`,
`hex_nut_size_options`, `washer_size_options`, `shcs_size_options`,
`set_screw_size_options`, `threaded_rod_size_options`, all built on
`_thread_sizes_for()` + `thread_diameter_pitch()`. Per-family generation is
memoised once per call site through `catalog_option_sets()`.

**Inch fastener data instead of an unexplained exclusion**
New tables `HEX_BOLT_HEAD_IMPERIAL` (ASME B18.2.1 finished hex cap screws, basic
values), `HEX_NUT_IMPERIAL` (ASME B18.2.2), `WASHER_B18_22_1` (ANSI/ASME B18.22.1
type A) and `SHCS_IMPERIAL` (ASME B18.3). `build_hex_bolt`, `build_hex_nut`,
`build_washer` and `build_shcs` resolve metric fine designations to their nominal
head (`M8x1` → M8 head) and imperial designations to their inch row, and report
the standard used in `computed.head_standard` / `computed.standard`. Hex-bolt
options go from 40 (14 unbuildable) to 32 (all buildable, 15 of them imperial).
Imperial **threaded-rod** sizes are unchanged and still build (47 sizes).

**One source for numeric windows**
`HEX_BOLT_LENGTH_MM`, `SHCS_LENGTH_MM`, `SET_SCREW_LENGTH_MM`,
`_THREADED_ROD_LENGTH_MM` drive both the catalogue `min`/`max` and the builders'
validation (`_check_length`). A primitive-level bound `_THREAD_LENGTH_LIMIT_MM`
remains for internal thread sections (nut taps are shorter than any rod).

**API surface (`cad_service/main.py`)**
- `GET /cad/standard-parts` — adds `option_sets`, `parameter_ranges`, a
  `contract` block and per-part `option_sets`/`length_window_mm` metadata.
  Existing `catalog`/`presets`/`sources` keys are unchanged.
- `GET /cad/catalog-options` — generated option lists and windows only.
- `GET /cad/catalog-contract` — builds every advertised combination and returns
  the matrix (`combinations_checked`, `failures`, per-row verdict).
- `POST /cad/standard-part` — pre-flight validation, then a structured 422:
  `{"detail": {"error": "unsupported_option|invalid_parameters|unbuildable_combination",
  "message": "...", "part": "...", "hints": [{"parameter", "requested",
  "advertised", "kind", "suggested", "offered", "message"}]}}`. Unadvertised
  designations get the nearest offered values (`difflib` ratio ≥ 0.5); out-of-window
  numbers get the clamped suggestion.
- Oversize gear/sprocket bores (`_bore_hole`) and T-slot centre bores are refused
  with the named limit instead of leaking `extrude error: Vertices must be (n,2)`
  or `'MultiPolygon' object has no attribute 'exterior'`.

**UI (`webui/src/components/CadWorkbench.tsx`, new `standardPartsCatalog.ts`)**
- The catalogue guard is a React-free module so `node --test` can exercise it.
- Select labels show the buildable option count; an option no longer offered is
  kept visible, marked disabled and labelled "not buildable"; Insert is disabled
  with the reason and a "reset to buildable defaults" action.
- `describeLibError` renders the service message + nearest values instead of a
  JSON blob truncated at 220 characters (the previous behaviour).
- `webui/vite.config.ts` proxy target honours `SZM_BACKEND_URL`.

## Verification evidence

All commands run from the repository root unless noted; `PYTHONPATH=.` set for Python.

| # | Command | Result |
|---|---|---|
| 1 | `python3 scripts/forge_dev.py doctor` | base `01ec46730`, branch `arena/f1692b69-szm-forge`, clean tree, no cmake/ctest/ccx in this image |
| 2 | `PYTHONPATH=. python3 -m pytest tests/test_cad_catalog_contract.py -q` | **13 passed**, 32 subtests, 59 s |
| 3 | same suite on the pre-change tree (`git stash`, tests restored) | **11 failed, 1 passed** — the suite is not vacuous |
| 4 | `PYTHONPATH=. python3 -m pytest tests/test_cad_service_contract.py -q` | 8 passed (no regression) |
| 5 | `PYTHONPATH=.:ai_service python3 -m pytest ai_service/tests -q` | 178 passed, 19 skipped (same as base) |
| 6 | `npm --prefix webui run test:catalog` | 9 passed (`node --test`, type stripping) |
| 7 | `npx tsc --noEmit` (webui) | 14 errors, **identical count and set to base** (pre-existing elsewhere; none in the changed files) |
| 8 | `npx vite build` (webui) | success (dist not committed) |
| 9 | `npm --prefix webui/backend test` | 8 passed |
| 10 | `PYTHONPATH=. python3 scripts/verify_catalog_contract.py --out docs/reports/ASSIGNMENT_011_CATALOG_MATRIX.md --json …json` | exit 0; **383 select combinations, 0 failures, 0 non-watertight**; 156 numeric window cases, 10 refused with a named limit, 0 silent failures |
| 11 | live HTTP, `uvicorn cad_service.main:app --port 8011` + `curl` fixture | `1/4-20` bolt 200 (head 11.113/4.140, ASME B18.2.1), `M8` bolt 200, `1/4-20` rod 200 (watertight, 25 920 tris), `1/4-19` → 422 actionable envelope |
| 12 | push + GitHub Actions on `e6d4c40b` | `verify-stack`, `Build C++ Engine`, `Build React Frontend`, `Test Python AI Engine`, `tooling`, `verify-group2`, `Build Full App (Linux x86_64)` **all pass** |
| 13 | independent geometry, `trimesh` on the built mesh (`/tmp/geom_verify.py`) | measured across-flats and head height match the published table to 0.001 mm for all 9 imperial sizes + M8/M16; every mesh watertight |
| 14 | UI chain: `vite` (3000) → `webui/backend` (8020) → `cad_service` (8010) | `GET /api/cad/standard-parts` 200, `POST /api/cad/standard-part` `1/4-20` 200 and `1/4-19` 422 envelope through the proxy; transformed `CadWorkbench.tsx` served by the dev server contains the guard |

Matrix artifact: [`ASSIGNMENT_011_CATALOG_MATRIX.md`](ASSIGNMENT_011_CATALOG_MATRIX.md)
(human table) and [`ASSIGNMENT_011_CATALOG_MATRIX.json`](ASSIGNMENT_011_CATALOG_MATRIX.json)
(machine rows). Unbuildable-option count before: 15 → after: **0**.

## Independent acceptance checks (assignment text)

1. *Each advertised hex-bolt size builds with default valid parameters; 1/4-20
   either builds with the correct head data or is excluded.*
   **Met via correct head data** — all 32 advertised sizes build; 1/4-20 builds
   with ASME B18.2.1 head 11.113 mm A/F × 4.140 mm, cross-checked against the
   published table and measured on the mesh.
2. *A valid 1/4-20 threaded rod and an M8 hex bolt both continue to build. An
   arbitrary invalid designation returns a useful error.*
   **Met** — both 200 and watertight; `1/4-19` returns 422 with
   `error: unsupported_option`, the offered list and "Did you mean 1/4-28,
   1/4-20, 1/2-13?".

## Decisions, assumptions and limits

- **Inch head data chosen over exclusion.** The assignment allows either. Real
  ASME B18.2.1 basic values are used; UNC and UNF designations of one nominal
  diameter share head geometry (true of the standard). Values are basic/nominal,
  not tolerance bands.
- **Fastener families now offer inch sizes** (hex nut, washer, SHCS, set screw)
  because their builders gained verified tables. This widens the catalogue; it
  was not requested but removes the same class of mismatch.
- **`prop_class` remains ISO 898-1** (`8.8` etc.) even for inch bolts. The
  `computed.source` string now says "ISO 898-1 / SAE J429 classes", but a real
  SAE grade mapping (grade 5 / grade 8 proof loads) is **not** implemented. This
  is a known gap for imperial fasteners; the strength numbers are ISO-derived.
- **T-slot `center_bore` max (30 mm) still exceeds the profile web** for a 40 mm
  profile (16.6 mm). It is refused with a named limit rather than narrowed,
  because the bound depends on `size`; tightening the advertised window per
  profile size is left to a follow-up.
- **Gear/sprocket bore windows** (up to 200 / 100 mm) likewise exceed the rim at
  the default module/teeth. Refused with a named limit naming the rim radius.
  Spring `d_wire`/`D_mean`/`free_length`/`coils_active` defaults likewise have
  coupled limits that are only reported, not modelled in the UI.
- **`/cad/catalog-contract` is cached per process** (≈24 s full sweep). Tests do
  not rely on the cache being cold.
- **No browser executed.** Playwright Chromium cannot be downloaded in this
  sandbox (CDN blocked; `ECONNRESET`). UI verification is the dev-server module
  transform, the HTTP proxy path through the real `webui/backend`, and 9 unit
  tests on the component's guard logic. A Chromium click-through of the library
  panel remains an open check for the reviewer.
- **Exact-kernel (CadQuery/OCP) mode not exercised** here; the mesh fallback was
  used. The change is kernel-agnostic (catalogue/schema/validation), but the
  assignment's dependency on 004 (kernel qualification) means a reviewer should
  re-run the sweep on the qualified kernel runtime.
- Prerequisites **003** (reviewed F02/F04 patch) and **004** (kernel runtime) are
  *not* integrated on this base; the F04 left-hand-thread repair is absent here,
  so this branch does not claim it.
- `webui/vite.config.ts` gained an env override; default behaviour is unchanged.
- CI was updated to install the CAD dependencies in the integration job, to call
  the unit test as `npm run test:catalog`, and to compile the guard with the
  project `tsc` (`webui/scripts/catalog-test.mjs`, `tsconfig.catalog.json`) so it
  runs on Node 20. Two earlier revisions of this branch failed `verify-stack`
  for exactly those reasons; the fix is verified on a fresh clone and green in CI.

## Next action for the reviewer

1. `git fetch && git checkout fbfe86b38f7c490bce31260aefebabdff475bdf6`
2. `pip install fastapi trimesh shapely manifold3d numpy pytest httpx2`
3. `PYTHONPATH=. python3 -m pytest tests/test_cad_catalog_contract.py -q`
4. `PYTHONPATH=. curl` the four fixtures in acceptance checks 1–2 against a live
   `uvicorn cad_service.main:app`, and confirm `1/4-19` still fails with guidance.
5. Re-run `scripts/verify_catalog_contract.py` and diff the matrix against
   `docs/reports/ASSIGNMENT_011_CATALOG_MATRIX.json`.
6. Click through the library panel in a browser build before closing F08.
