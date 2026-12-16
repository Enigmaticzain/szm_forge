# 1.024 · Independent STEP Exchange Checks — Evidence Report

- **Job ID:** `1.024` (Set 1 · Technical evidence for locked downstream job `6.001` · Origin: `P24`)
- **Owner role:** CAD exchange reviewer
- **Date (UTC):** `2026-12-16`
- **Status / Certification:** **Isolated verification harness only — does NOT certify STEP exchange.** `complete_coverage: false` (native `OCP`/`cadquery` exact STEP export and headless `FreeCADCmd` are unavailable in this Linux sandbox because `libGL.so.1`, Python 3.12, and `FreeCADCmd` are absent).
- **Declared scope / deliverables (only files modified):**
  - `handoff/1.024/exchange.py` — standalone, stdlib-first independent STEP (ISO-10303-21) checker and 23-case verification harness.
  - `handoff/1.024/report.md` — this report.
- **Next owner:** Release owner / integrator (Set 1 review and close decision; downstream implementation belongs to locked job `6.001` and was not started).

---

## 1. Git Context, Target SHA, and PR #48 Drift Check

### 1.1 Control checkout vs. isolated product worktree

| Role | Path | Branch / Ref | Commit SHA | Tree SHA | Working tree |
|---|---|---|---|---|---|
| Control repo (plan & handoff) | `/home/user/szm_forge` | `arena/ac56bb82-szm-forge` (base `origin/main`) | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | — | Clean before edits; contains only `handoff/1.024/{exchange.py,report.md}` on return |
| Isolated product worktree | `/tmp/szm_forge_pr48` | Detached `HEAD` (PR #48) | `86967f4b900bfefca1635a841a4810d6dd13e23f` | `a47ff477d175814a097c3e418a10571e999038ce` | Clean (`git status --short` empty; temporary gitignored symlink `new ui/node_modules/occt-import-js -> /tmp/szm_occt/node_modules/occt-import-js` added for `check_metrology.py` / `pytest`, removed after tests) |

Note: `origin/main` (`3d753bb174c902f7de9cc3dc02c317d8dab2e944`) does not contain `tests/fixtures/metrology/`. Running `exchange.py --suite` from `main` without `--repo` or `--pack-dir` fails closed with exit code `2` and prompts for `--repo`/`--pack-dir` pointing at PR #48.

### 1.2 PR #48 drift check

- **PR:** `https://github.com/Enigmaticzain/szm_forge/pull/48` (`OPEN`, draft)
- **Branches:** `fix/sketch-profile-closure-2026-12-13` → `recovery/fix-f11-f12-2026-12-13`
- **Pinned SHA (from `agent_plans/sets/1/1.024.md`):** `86967f4b900bfefca1635a841a4810d6dd13e23f`
- **Live PR #48 `headRefOid` (checked via `gh pr view 48` & `git fetch origin refs/pull/48/head`):** `86967f4b900bfefca1635a841a4810d6dd13e23f`
- **Commit timestamp:** `2026-12-13T22:48:03Z` (PR `updatedAt`: `2026-12-14T01:36:37Z`)
- **Drift:** **Zero drift** (0 commits ahead/behind pinned SHA). All product conclusions below are tied strictly to `86967f4b900bfefca1635a841a4810d6dd13e23f`.
- **PR #48 commits (3):** `519947825`, `bad1e5484`, `86967f4b9`.
- **PR #48 changed files (17):**
  1. `.github/workflows/full-build-release.yml`
  2. `agent_plans/75-day-plan/MISTAKES.md`
  3. `cad_service/main.py`
  4. `cad_service/requirements-mesh-test.txt`
  5. `new ui/src/offline/geometry.ts`
  6. `new ui/src/offline/profileLoops.ts`
  7. `new ui/src/offline/profileLoops.test.ts`
  8. `scripts/check_sketch_profiles.py`
  9. `scripts/smoke_desktop_linux.sh`
  10. `scripts/smoke_downloaded_release.sh`
  11. `scripts/smoke_packaged_web.sh`
  12. `src/Geometry/Sketch/Sketch2D.cpp`
  13. `src/Geometry/Sketch/Sketch2D.hpp`
  14. `src/WebAPI/FastAPIBridge.cpp`
  15. `tests/fixtures/metrology/README.md`
  16. `tests/test_install_desktop_linux.py`
  17. `tests/test_sketch_plate_013.py`

---

## 2. Environment, Resource Limits, and Temporary Dependencies

- **Host:** Linux `x86_64`, 2 CPUs, ~3.4 GiB free / 3.8 GiB RAM, ~14 GiB disk available.
- **System runtimes:** Python `3.11.2` (`/usr/bin/python3`; no `python3.12` installed), Node `v22.22.3`, npm `10.9.8`.
- **Missing host tools/libraries:** `libGL.so.1`, `libEGL*`, `libOSMesa*`, `FreeCADCmd`/`freecadcmd`, `gmsh`, `DRAWEXE`, `cmake`, `ctest`, `conda`, `mamba`, `uv`. All 23 probed Python CAD/scientific packages (`OCP`, `cadquery`, `build123d`, `FreeCAD`, `trimesh`, `numpy`, `scipy`, `fastapi`, `pytest`, `ezdxf`, `pxr`, etc.) are absent from system Python.
- **Outbound network allowlist:** `github.com`, `registry.npmjs.org`, `pypi.org` only (no OS package apt mirror). Per `AGENTS.md` and `docs/engineering/RESOURCE_BUDGET.md`, no heavyweight toolchain was installed and **no fake `libGL.so.1` stub** was created.
- **Temporary isolated installs (under `/tmp`, never committed, cleaned up after run):**
  - `/tmp/szm_occt` (~12 MB): `occt-import-js@0.0.23` installed with `--ignore-scripts --no-audit --no-fund`.
    - **License:** `LGPL-2.1`.
    - **Integrity:** `sha512-RFfYQXYFX5C1mB1Aywm0ShcUKzXOr/VzTnlzhBSDJOR6YCAPt1HYCzeXWg1vwwjn/cUxwqRNhhtf1dlewoZYCQ==` (matches `new ui/package-lock.json` on `86967f4b9`).
    - **Upstream URL discrepancy (minor doc note):** `occt-import-js@0.0.23`'s `package.json` declares `github:kovacsv/occt-import-js`, whereas `tests/fixtures/metrology/README.md` cites `niclv/occt-import-js`.
    - **Embedded kernel:** `dist/occt-import-js.wasm` (7,604,031 bytes) bundles **Open CASCADE 7.6** compiled to WASM.
  - `/tmp/szm_venv_mesh` (~218 MB): Python 3.11.2 venv populated with `cad_service/requirements-mesh.txt` plus `httpx2==2.18.1`, `ezdxf==1.4.3`, `pytest==8.4.2`.
    - **Reproducible pin failure on Python 3.11:** `pip install -r cad_service/requirements-mesh-test.txt` exited `1` because `scipy==1.18.1` requires Python `>=3.12` (whereas `cad_service/RUNTIME.md` targets Python 3.12). `scipy` was omitted from the temporary venv; this gap is logged explicitly below.

---

## 3. Exact Inputs and Fixture Provenance

All reference values and tolerances are read directly from `SZM-MET-002-v1` (CC0-1.0) at `86967f4b900bfefca1635a841a4810d6dd13e23f` (and independently cross-checked against analytic formulas). `handoff/1.024/exchange.py` **never imports** `scripts/generate_metrology_fixtures.py` or `scripts/check_metrology.py`.

| Input | Provenance | Size (B) | SHA-256 | Notes |
|---|---|---:|---|---|
| `tests/fixtures/metrology/manifest.json` | Committed (`86967f4b9`) | 4,756 | `5d55ce764de4c01527ddf55c5ca4e5b73b9cff266a994158609386f1dc2f6047` | `SZM-MET-002-v1`, `schema_version: 1`, `length_unit: "mm"` |
| `tests/fixtures/metrology/cad_service_cases.json` | Committed (`86967f4b9`) | 814 | `2c7fe39f6a84c534c9a9e530919e80909a0ebb5a48971acbc4c20e5f86297ead` | `control` and `drilled` JSON `spec` payloads |
| `tests/fixtures/metrology/cube_10mm.step` | Committed (`86967f4b9`) | 5,868 | `469cef0c6f3aa8de66b481ce9cd7c20ace90c61b1f970d9fdf49200fb9bf7e8a` | Matches `manifest.json` SHA-256; AP214, `SI_UNIT(.MILLI.,.METRE.)`, `[0,0,0]`–`[10,10,10]` mm, `1000` mm³ |
| `plate_control_100x60x6.step` | `synthetic_from_manifest` (generated in temp dir) | 6,009 | `6abec6f2e5730946cc521464ce06a924395cf59d63e69da9c5246db78d4f00ad` | **No plate `.step` is committed in `tests/fixtures/metrology/`.** Built from `manifest.json` plate spec; NOT `cad_service` output |
| `plate_drilled_100x60x6_D9.step` | `synthetic_from_manifest` (generated in temp dir) | 7,906 | `4565a0886ef175e2258f53f696291bb891f2e8ed27478cf58e9447d4d79a4445` | AP214, 2 semicircular `CYLINDRICAL_SURFACE` half-faces (`same_sense=.F.`, 8 faces total); NOT `cad_service` output |
| `plate_drilled_inch_equiv.step` | `synthetic_from_manifest` (generated in temp dir) | 8,487 | `714421fb40cc06ba8a370eb0eeaa35d30198094ef0c44f75a7a90524f8aafcde` | Same drilled plate with coordinates divided by `25.4` and `CONVERSION_BASED_UNIT('INCH', 25.4 mm)` |
| `ai_service/geometry_output/plate.step` | Legacy repo asset (`86967f4b9`) | 45,162 | `5c5b15b1ffbbdfa0a5b5970188c53ac6da2623613cf39dfb427408c981d3dd86` | `build123d` / OCCT 7.9, 14 faces, `200×100×5` mm, 8× Ø `6.0` mm holes (`SEAM_CURVE`) — **not** the metrology fixture |
| `occt-import-js/.../cube-units/cube-mm.step` | Third-party test file (`occt-import-js@0.0.23`) | — | `cb8a3f7931e8d99c2fce42b6d3f3932c913a2c3c5e566cd4a547d20cef72c0c4` | FreeCAD assembly (`Part` → `Cube` via `NAUO`), 1000 mm cube in `mm` |
| `occt-import-js/.../cube-units/cube-in.step` | Third-party test file (`occt-import-js@0.0.23`) | — | `e98c309bf845ed521d0d7c45e672fe7f42287328a4a04720ed120558b8c6d4d1` | FreeCAD assembly, 2 matching `INCH` contexts (`#19`, `#366`), 1000 mm cube in `inch` |
| `occt-import-js/.../cube-units/cube-m.step` | Third-party test file (`occt-import-js@0.0.23`) | — | `e8beb5f6b6123ad09097f988f31a178181ef1f8916734aeb0afa642c0e19af0f` | FreeCAD assembly, 1000 mm cube in `m` |

### 3.1 Dimension axis mapping & tolerances (`manifest.json`)

- **Axis mapping:** `length_mm` = X extent, `width_mm` = Y extent, `thickness_mm` = Z extent (also reported as `extents_mm = [X, Y, Z]` and `bounds_mm = [[xmin, ymin, zmin], [xmax, ymax, zmax]]`).
  - Cube: `10 × 10 × 10` mm, `[0, 0, 0]`–`[10, 10, 10]` mm, `1000.0` mm³.
  - Control plate: `length_mm = 100` (X), `width_mm = 60` (Y), `thickness_mm = 6` (Z), `[-50, -30, 0]`–`[50, 30, 6]` mm, `36000.0` mm³.
  - Drilled plate: same outer bounds, through-hole Ø `9.0` mm (`r = 4.5` mm) centered at `(0, 0, 3)` mm along Z, axial span `6.0` mm, analytic volume `36000 − π × 4.5² × 6 = 35618.29649258884` mm³ (manifest delta `0.0` mm³).
- **Tolerances (`VALIDATION_FRAMEWORK.md` rule `max(abs_tol, rel_tol * |expected|)`):**
  - Exact readers (`part21`, `ocp`, `freecad`): length `1e-6` mm, volume `1e-5` mm³ (`rel_tol = 1e-9`).
  - Tessellated reader (`occt_js`, `linearDeflectionType: 'bounding_box_ratio'`, `linearDeflection: 1e-4`, `angularDeflection: 0.05` rad): length `0.25` mm, volume `1e-4` mm³ (planar-only) or `3.0` mm³ (drilled/curved).

---

## 4. Reader Architecture & Independence Disclosure (`docs/engineering/SOURCES.md`)

| Reader | Implementation | Status in this run | Method | Exposes declared unit? | Shares OCCT lineage? | Notes / limits |
|---|---|---|---|---|---|---|
| `part21` | Pure-Python stdlib ISO-10303-21 lexer/parser + analytic B-Rep evaluator | **Available (ran)** | Exact | **Yes** | **No** | Strict grammar, comment/string handling, complex entities, duplicate/dangling `#id`, non-finite rejection, `SI_UNIT` & `CONVERSION_BASED_UNIT` (typed `LENGTH_MEASURE(...)` and bare factor), matching multi-context assemblies, `ITEM_DEFINED_TRANSFORMATION`, exact circular arc AABB extrema, Green's-theorem planar + Gauss-divergence cylindrical volume, coaxial hole merging, edge orientation `[1, 1]` manifold check. Explicitly flags unsupported surfaces (B-spline, conical, spherical, toroidal) and returns `volume_mm3: null` rather than approximating. |
| `occt_js` | Node `occt-import-js@0.0.23` (`ReadStepFile`, `linearUnit: 'millimeter'`) + area-weighted normal covariance & Kåsa 2D circle fit on interior `brep_faces` | **Available (ran)** | Tessellated | **No** (`declared_unit_exposed_by_reader: false`) | **Yes** (OCCT 7.6 WASM) | Same npm package used by `new ui/src/offline/stepImport.ts`, and same kernel family as `cad_service`'s `cadquery-ocp` 7.9.3. Does not expose `FileUnits`, `IFSelect_ReturnStatus`, or `BRepCheck`. |
| `ocp` | Native Python `OCP.STEPControl` + `BRepCheck_Analyzer` + `BRepBndLib.AddOptimal_s` + `BRepGProp` | **Unavailable** | Exact | Yes | Yes (OCCT) | `libGL.so.1` not loadable and `OCP` not installed. Required for full `BRepCheck` on arbitrary surfaces (fillets, splines, cones). |
| `freecad` | Headless `FreeCADCmd` / `freecadcmd` (`Part.read`) | **Unavailable** | Exact | No | Yes (OCCT wrapper) | Binary not in `PATH`. |

Because `occt_js`, `ocp`, and `freecad` all derive from Open CASCADE, `part21` provides the non-OCCT cross-check for Part 21 syntax, unit declarations, and planar/cylindrical metrology. `part21` does **not** replace a full independent B-Rep kernel (e.g. Parasolid/ACIS/CGM) for freeform surfaces.

---

## 5. Exact Commands Executed and Exit Codes

All commands were executed from `/home/user/szm_forge` on `2026-12-16` with `P48=/tmp/szm_forge_pr48`, `OJS=/tmp/szm_occt`, `VM=/tmp/szm_venv_mesh`.

| # | Command | Exit code | Outcome summary |
|---:|---|---:|---|
| 1 | `PYTHONPATH=/tmp/szm_forge_pr48 /tmp/szm_venv_mesh/bin/python -m cad_service.capability` | `2` | `step_capable: false`, `selected_backend: "manifold"`, `representation: "triangulated_solid"`, `libGL.so.1` missing, `cadquery` missing; mesh fallback ok (`1000.0` mm³, watertight, 12 tris, `trimesh 5.2.2`, `manifold3d_available: true`). |
| 2 | `/tmp/szm_venv_mesh/bin/python /tmp/szm_forge_pr48/scripts/check_metrology.py --pack-dir /tmp/szm_forge_pr48/tests/fixtures/metrology` | `0` | `ok: true` (`cube_10mm.step` `[0,0,0]`–`[10,10,10]` mm, `999.9999999999999` mm³; DXFs `100.0`, `10000.0`, `645.16` mm²). |
| 3 | `PYTHONPATH=/tmp/szm_forge_pr48 /tmp/szm_venv_mesh/bin/python -m pytest /tmp/szm_forge_pr48/tests/{test_metrology_oracle,test_exact_primitive_exports,test_cad_capability_probe}.py -k "not usd" -rs --tb=short -q` | `0` | `12 passed, 6 skipped, 3 deselected, 67 warnings in 10.80s`. See Section 9 for all 6 skipped and 3 deselected test names. |
| 4 | `/tmp/szm_venv_mesh/bin/python -m pip install --no-cache-dir -r /tmp/szm_forge_pr48/cad_service/requirements-mesh-test.txt` | `1` | Failed: `scipy==1.18.1` requires Python `>=3.12` (host is `3.11.2`). |
| 5 | `/tmp/szm_venv_mesh/bin/python -B handoff/1.024/exchange.py --suite --cad-service --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt --write-fixtures /tmp/szm_syn_fixtures --json /tmp/exchange_full.json --quiet` | `0` | `23/23` suite cases matched expected pass/fail, `cad_service.ok: true`, `occt_js_meter_crosscheck.ok: true`, **`reader_crash_count: 3`**, **`tolerant_reader_observation_count: 2`**, `complete_coverage: false`. |
| 6 | `python3 -B handoff/1.024/exchange.py --suite --readers part21 --repo /tmp/szm_forge_pr48 --quiet` | `0` | Bare system Python 3.11.2 (zero pip packages, no Node): `23/23` passed, `reader_crash_count: 0`, `tolerant_reader_observation_count: 0`. |
| 7 | `python3 -B handoff/1.024/exchange.py --suite --strict-reader-crashes --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt --quiet` | `1` | `20/23` passed, `3` failed — flags the 3 uncaught `occt-import-js@0.0.23` WASM traps (`malformed_syntax_garbage`, `malformed_duplicate_id`, `malformed_nonfinite_coord`). |
| 8 | `python3 -B handoff/1.024/exchange.py --suite --require-reader ocp --repo /tmp/szm_forge_pr48` | `2` | `error_code: "required_reader_unavailable"` (`libGL.so.1` not loadable; `OCP` missing). |
| 9 | `python3 -B handoff/1.024/exchange.py --suite --readers part21` *(cwd = `main`, no `--repo`)* | `2` | `error_code: "missing_input"` (missing `tests/fixtures/metrology/manifest.json`). |
| 10 | `python3 -B handoff/1.024/exchange.py --check /tmp/szm_forge_pr48/tests/fixtures/metrology/cube_10mm.step --expect cube --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt` | `0` | **Passing control** (`cube_10mm.step`). |
| 11 | `python3 -B handoff/1.024/exchange.py --check /tmp/szm_syn_fixtures/plate_drilled_100x60x6_D9.step --expect plate_drilled --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt` | `0` | **Passing control** (synthetic drilled plate, Ø `9.0` mm). |
| 12 | `python3 -B handoff/1.024/exchange.py --check /tmp/szm_syn_fixtures/plate_drilled_inch_equiv.step --expect plate_drilled --expect-unit inch --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt` | `0` | **Passing unit-conversion control** (inch-authored drilled plate). |
| 13 | `python3 -B handoff/1.024/exchange.py --check /tmp/cube_m_corrupt.step --expect cube --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt` | `1` | **Meaningful failure (unit corruption):** `part21` flags `declared_unit:unit_mismatch` + 7 dimension/volume discrepancies; `occt_js` flags 7 dimension/volume discrepancies (`10000` mm, `1e12` mm³). |
| 14 | `python3 -B handoff/1.024/exchange.py --check /tmp/cube_trunc.step --expect cube --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt` | `2` | **Meaningful failure (malformed):** `part21` `missing_exchange_footer`; `occt_js` `step_read_failed`. |
| 15 | `python3 -B handoff/1.024/exchange.py --check /tmp/szm_forge_pr48/ai_service/geometry_output/plate.step --expect plate_drilled --repo /tmp/szm_forge_pr48 --occt-js-dir /tmp/szm_occt` | `1` | **Meaningful failure (wrong geometry):** legacy `200×100×5` mm, 8-hole plate rejected against `100×60×6` mm, 1-hole spec (`hole_count:mismatch` + bounds/volume). |
| 16 | `python3 -B handoff/1.024/exchange.py --inspect <file> --occt-js-dir /tmp/szm_occt` on `cube-{mm,in,m}.step` and `ai_service/geometry_output/plate.step` | `0` (all 4) | Cross-checked real FreeCAD & build123d/OCCT 7.9 files (Section 6.4). |

---

## 6. Expected vs. Measured Results

### 6.1 Passing controls & unit-conversion control

| Case | Expected (unit, L×W×T mm, V mm³, hole Ø mm) | `part21` measured (exact) | `occt_js` measured (tessellated) | Verdict |
|---|---|---|---|---|
| `cube_10mm_control` *(committed)* | `mm`, `10×10×10`, `1000.0`, none | `mm`, `10.0×10.0×10.0`, `1000.0` (err `0.0`), 6 faces, manifold, 0 holes | `unit: n/a`, `10.0×10.0×10.0`, `999.9999999999999` (err `1.14e-13`), 12 tris, welded manifold, 0 holes | **PASS** |
| `plate_control_synthetic` *(synthetic)* | `mm`, `100×60×6`, `36000.0`, none | `mm`, `100.0×60.0×6.0`, `36000.0` (err `0.0`), 6 faces, manifold, 0 holes | `unit: n/a`, `100.0×60.0×6.0`, `36000.0` (err `0.0`), 12 tris, welded manifold, 0 holes | **PASS** |
| `plate_drilled_synthetic` *(synthetic)* | `mm`, `100×60×6`, `35618.29649258884`, 1× Ø `9.0` (span `6.0`, through, center `[0,0,3]`) | `mm`, `100.0×60.0×6.0`, `35618.29649258883` (err `7.28e-12`), 8 faces, manifold, 1× Ø `9.0` (span `6.0`, through, `[0,0,3]`) | `unit: n/a`, `100.0×60.0×6.0`, `35618.336040180846` (err `+0.0395`, tol `3.0`), 1024 tris, welded manifold, 1× Ø `9.0` (max radial residual `4.44e-15` mm, span `6.0`, through) | **PASS** |
| `plate_drilled_inch_valid` *(synthetic)* | `inch`, `100×60×6`, `35618.29649258884`, 1× Ø `9.0` (through) | `inch` (`25.4` mm), `99.9999999999998×59.99999999999978×6.000000000000003`, `35618.29649258864` (err `2.0e-10`), 1× Ø `9.000000000000018` (through) | `unit: n/a`, `99.9999999999998×59.99999999999978×6.000000000000003`, `35618.33604018067` (err `+0.0395`), 1024 tris, 1× Ø `9.0` (residual `1.07e-14` mm, through) | **PASS** |
| `occt_js` `linearUnit='meter'` cross-check | `cube_10mm.step` → `[0.01, 0.01, 0.01]` m | — | `[0.01, 0.01, 0.01]` m | **PASS** |

### 6.2 Length-unit corruptions (expected FAIL)

| Case | Mutation | `part21` measured | `occt_js` measured | Caught? |
|---|---|---|---|---|
| `cube_unit_corrupt_metre` | `SI_UNIT(.MILLI.,.METRE.)` → `SI_UNIT($,.METRE.)` | `m`, `10000×10000×10000` mm, `1.0e12` mm³ | `10000×10000×10000` mm, `999999999999.9999` mm³ | **Yes (both)** |
| `cube_unit_corrupt_inch` | `mm` → `CONVERSION_BASED_UNIT('INCH', 25.4 mm)` | `inch`, `254×254×254` mm, `16387063.999999998` mm³ | `254×254×254` mm, `16387064.000000002` mm³ | **Yes (both)** |
| `plate_unit_corrupt_metre` | drilled plate `mm` → `m` | `m`, `100000×60000×6000` mm, `35618296492588.83` mm³, Ø `9000.0` mm | `100000×60000×6000` mm, `35618336040182.18` mm³, Ø `9000.0` mm | **Yes (both)** |
| `plate_unit_corrupt_cm` | drilled plate `mm` → `cm` | `cm`, `1000×600×60` mm, `35618296.49258883` mm³, Ø `90.0` mm | `1000×600×60` mm, `35618336.040180676` mm³, Ø `89.99999999999999` mm | **Yes (both)** |
| `cube_unit_corrupt_bad_inch_factor` | `'INCH'` with bogus `10.0` mm factor | `inch`, `100×100×100` mm, `1000000.0` mm³ + warning: `'INCH' at #9 evaluates to 10 mm (expected 25.4 mm)` | `100×100×100` mm, `999999.9999999999` mm³ (no warning) | **Yes (both)** |
| `cube_unit_missing` | Remove `#9` from `GLOBAL_UNIT_ASSIGNED_CONTEXT` | **FAIL** `missing_length_unit` | **Silently accepted!** `ok=true`, `10×10×10` mm, `999.9999999999999` mm³ | **Strict `part21` only** *(finding)* |
| `cube_unit_ambiguous` | Attach both `#9` (`mm`) and `#201` (`m`) to `#12` | **FAIL** `ambiguous_length_unit` | **Silently picked `m`!** `ok=true`, `10000×10000×10000` mm, `999999999999.9999` mm³ | **Strict `part21` fails closed; `occt_js` mis-scales 1000×** *(finding)* |

### 6.3 Malformed STEP & wrong-geometry controls (expected FAIL)

| Case | Size (B) | `part21` result | `occt_js` result |
|---|---:|---|---|
| `malformed_empty_file` | 0 | `FAIL empty_file` | `FAIL step_read_failed` (clean `{success: false}`) |
| `malformed_not_step_stl` | 27 | `FAIL missing_semicolon` | `FAIL step_read_failed` |
| `malformed_empty_data` | 199 | `FAIL no_solids` | `FAIL step_read_failed` |
| `malformed_truncated` | 2,934 | `FAIL missing_exchange_footer` | `FAIL step_read_failed` |
| `malformed_dangling_ref` (`#148->#99999`) | 5,870 | `FAIL dangling_entity_ref` | `FAIL step_read_failed` |
| `malformed_syntax_garbage` (`(10.,@BROKEN)`) | 5,869 | `FAIL syntax_error` | **`FAIL reader_wasm_trap`:** `RuntimeError: null function or function signature mismatch` *(finding)* |
| `malformed_duplicate_id` (dup `#17`) | 5,868 | `FAIL duplicate_entity_id` | **`FAIL reader_wasm_trap`:** `RuntimeError: null function or function signature mismatch` *(finding)* |
| `malformed_nonfinite_coord` (`NaN`) | 5,868 | `FAIL nonfinite_number` | **`FAIL reader_wasm_trap`:** `RangeError: Maximum call stack size exceeded` *(finding)* |
| `malformed_cadexporter_stub` *(literal `CADImporter.cpp:281-297`)* | 519 | `FAIL missing_length_unit` *(also points `#20 MANIFOLD_SOLID_BREP` to `AXIS2_PLACEMENT_3D #13` with no `CLOSED_SHELL`)* | `FAIL step_read_failed` |
| `plate_wrong_hole_8mm` | 7,904 | `100×60×6` mm, `35698.40710525537` mm³, Ø `8.0` mm (caught vs `9.0` mm) | `35698.438352736346` mm³, Ø `7.999999999999999` mm (caught) |
| `plate_missing_hole` | 6,009 | `36000.0` mm³, 0 holes (caught vs 1) | `36000.0` mm³, 0 holes (caught) |
| `plate_wrong_thickness_8mm` | 7,911 | `100×60×8` mm, `47491.061990118455` mm³, Ø `9.0` mm, span `8.0` mm (caught vs `6.0` mm) | `100×60×8` mm, `47491.11472024235` mm³, Ø `9.0` mm, span `8.0` mm (caught) |

### 6.4 Real third-party & legacy repo STEP cross-checks (`--inspect`)

| File | `part21` (exact, non-OCCT) | `occt_js` (OCCT 7.6 WASM) | Notes |
|---|---|---|---|
| `cube-units/cube-mm.step` | `mm`, `1000.0³` mm, `1.0e9` mm³, manifold, `Part -> Cube` (`NAUO #372`) | `1000.0³` mm, `999999999.9999999` mm³, manifold | Agreement |
| `cube-units/cube-in.step` | `inch`, `999.9999999999877³` mm, `999999999.999963` mm³, manifold | `999.9999999999877³` mm, `999999999.9999632` mm³, manifold | 2 matching `INCH` contexts (`#19`, `#366`) handled cleanly |
| `cube-units/cube-m.step` | `m`, `1000.0³` mm, `1.0e9` mm³, manifold | `1000.0³` mm, `999999999.9999999` mm³, manifold | Agreement |
| `ai_service/geometry_output/plate.step` | `mm`, `200×100×5` mm, `[-100,-50,0]`–`[100,50,5]`, `98869.0266447076` mm³, 14 faces, manifold, **8× Ø `6.0` mm** | `200×100×5` mm, `98869.14382276182` mm³, 8108 tris, manifold, **8× Ø `6.0` mm** | Analytic `100000 − 8π·3²·5 = 98869.02664470767` mm³ (err `7e-11` mm³ on `part21`; `+0.117` mm³ on `occt_js`). Proves `part21` handles OCCT 7.9 `SEAM_CURVE` + `FACE_BOUND(..., .F.)` + `ADVANCED_FACE(..., .F.)`. |
| `ai_service/geometry_output/{assembly,shaft}.step` | `ok=true`, `unsupported_surfaces=['CONICAL_SURFACE']`, `volume_mm3=None` | — | Fail-closed on unsupported surface types (no fabricated volume). |
| `ai_service/geometry_output/bracket.step` | `ok=false`, `error_code='unsupported_curve'` | — | Fail-closed on complex curve entity. |

### 6.5 `cad_service` live route probe (`--cad-service`, mesh fallback mode)

Executed against `/tmp/szm_forge_pr48` with an isolated temp `DocumentStore` (`KERNEL = "manifold"`, `STEP_CAPABLE = false`):

- **`control` (`100×60×6` mm):**
  - `POST /cad/export/capabilities` → `200`, `exports.step.supported: false`, `reason_code: "exact_kernel_unavailable"`.
  - `POST /cad/mass-properties` → `200`, `exact: false`, `geometry_representation: "triangulated_solid"`, `volume_mm3: 36000.0` (expected `36000.0`, error `0.0` mm³), bounds `[-50,-30,0]`–`[50,30,6]`.
  - `POST /cad/export` (`format: "step"`) → `501`, `code: "exact_kernel_unavailable"`, `capability: "exact_step_export"`.
- **`drilled` (`100×60×6` mm, Ø `9` mm hole):**
  - `POST /cad/mass-properties` → `200`, `exact: false`, `volume_mm3: 35618.9094` (expected `35618.29649258884`, error `+0.6129` mm³ ≤ `3.0` mm³ tessellation tolerance).
  - `POST /cad/export` (`format: "step"`) → `501`, `code: "exact_kernel_unavailable"`.
- **Mesh-native standard part (`{"kind": "thread", "size": "M8", "length": 20}`):**
  - `POST /cad/export` (`format: "step"`) → `501`, `reason_code: "mesh_native_definition"`.
- **Editable `DocumentStore` survival:**
  - `POST /cad/documents` → `201` (`revision: 1`, `unit: "mm"`, `coordinate_frame: "definition-local"`).
  - After `POST /cad/export` (`501`) and `POST /cad/documents/{id}/export` (`404` — route not implemented), on-disk JSON was byte-identical (`65fda0a48aef3e83dc15da6662ccc71ad8af3049cf9347d737831a8a1a73981e` before and after) and `GET /cad/documents/{id}` matched the created record verbatim.

---

## 7. Concrete Product Findings & STEP Surface Gaps (for `6.001`)

1. **`occt-import-js@0.0.23` throws uncaught WASM traps on malformed STEP (`new ui/src/offline/stepImport.ts:153-160`):**
   - `parseStepBytes` calls `occt.ReadStepFile(content, { linearUnit: 'millimeter' })` with no `try/catch`, despite its doc comment promising a human-readable error. On `malformed_syntax_garbage` and `malformed_duplicate_id`, `ReadStepFile` threw `RuntimeError: null function or function signature mismatch`; on `malformed_nonfinite_coord`, it threw `RangeError: Maximum call stack size exceeded`. All three passed `looksLikeStep` (lines `162-167`), which only checks `head.includes('ISO-10303-21')` in the first 256 bytes.
   - Follow-up probe: calling `ReadStepFile` on valid `cube_10mm.step` on the **same** `occt-import-js` instance immediately after each trap still returned `success=true, meshes=1` (so we did not observe permanent instance poisoning on those three cases), though `stepImport.ts` only clears `occtPromise` if `init()` rejects (line `146`), not after a trap. `6.001` should guard `ReadStepFile` with a pre-parse check, `try/catch`, human-readable messaging, and WASM Worker isolation / instance reset on `WebAssembly.RuntimeError` or `RangeError`.
2. **Silent unit fallback/override in `occt-import-js`:**
   - When `LENGTH_UNIT` is removed (`cube_unit_missing`), `occt-import-js` silently returns `ok=true` assuming millimetres (`10×10×10` mm). When both `mm` and `m` are attached to one context (`cube_unit_ambiguous`), it silently picks `m` and outputs a `10000×10000×10000` mm cube (1000×). Because `occt-import-js` does not expose `FileUnits`, `stepImport.ts` (and any `6.001` importer) must inspect `GLOBAL_UNIT_ASSIGNED_CONTEXT` directly before trusting the imported scale.
3. **No committed plate STEP fixture in `tests/fixtures/metrology/`:**
   - `SZM-MET-002-v1` commits `cube_10mm.step` only; the plate exists solely as dimensions in `manifest.json` and JSON payloads in `cad_service_cases.json`. `6.001` should export `control` and `drilled` plates through `cad_service` on a Python 3.12 + `libgl1` host and verify them with `exchange.py --check ... --require-reader ocp` (and consider committing checksummed reference plate STEP files via owner decision).
4. **Disconnected / stub STEP surfaces across the repository at `86967f4b9`:**
   - `cad_service/main.py`: `POST /cad/export` takes a raw `spec` (not a stored document ID), runs uncached `exporters.export` without verifying unit/schema or returning a transfer report, and exposes **no** `/cad/import` or `/cad/documents/{id}/export` (`404`).
   - `new ui/src/ModernApp.tsx:298-308`: imported STEP meshes become `type: 'custom'`, `lengthUnit: 'm'`, discarding original STEP bytes, B-Rep, declared unit, schema, and provenance. `projectPersistence.ts` v1 saves `customGeometryJson` and may drop it (`droppedCustomGeometry`). `new ui` has **no** STEP export; `UnifiedGeometryWorkspace.tsx:151-156` import/export buttons have no `onClick` handler.
   - `webui/src/components/CadWorkbench.tsx:1063-1105`: `downloadStep` posts raw `spec` to `/api/cad/export` (with `source_revision` or `'unsaved'`) rather than a server-validated revisioned document export.
   - `src/CAD/CADImporter.cpp:281-297`: `CADExporter::ExportToSTEP` writes a hardcoded stub (`#20 = MANIFOLD_SOLID_BREP('SZM_Solid', #13)` pointing to `AXIS2_PLACEMENT_3D`, no `CLOSED_SHELL`, no units); `STEPLoader::ParseHeader` returns hardcoded `entityCount = 1024`.
   - `ai_service/external_engine_bridge.py`: `POST /cad/export` is a `# TODO: Integrate PythonOCC` stub returning `/tmp/exported_model.<fmt>`, and `/step/assembly/parse` is registered twice (lines `1024` and `1129`).
5. **`requirements-mesh-test.txt` Python 3.12 pin gap:** `scipy==1.18.1` blocks installation on Python 3.11.2.
6. **Known upstream defect F15 (`docs/engineering/DEFECTS.md`):** `POST /cad/mass-properties` ignores `SketchSpec.closed`; keep in mind when exporting sketch-based plates in `6.001`.
7. **Doc typo:** `tests/fixtures/metrology/README.md` references `niclv/occt-import-js` instead of `kovacsv/occt-import-js`.

---

## 8. Required Editable Source Checks (Gate List for `6.001`)

Before `6.001` can claim STEP exchange is safe for users, every check below must pass on a verified Python 3.12 + `libgl1` + browser build:

1. **Byte-identical document survival across export (exact mode, HTTP `200`):** Exporting a saved `DocumentStore` document to STEP must leave its JSON record byte-identical (`before_sha256 == after_sha256`), `revision` unchanged, `spec` (parametric/sketch/boolean tree) intact, `unit: "mm"`, and `coordinate_frame: "definition-local"`.
2. **Revisioned export route & staleness binding:** Add/verify `POST /cad/documents/{id}/export` (or reject mismatched `expected_revision` / `source_revision` with `409`). Returned STEP must carry provenance linking `(document_id, revision, sha256, schema, declared_unit, kernel_version, representation: exact_brep)` so an exported file cannot silently be paired with a stale or unsaved edit.
3. **Post-export edit & re-export reactivity:** After exporting the `100×60×6` mm drilled plate, edit `thickness_mm` (`6 → 8` mm) or `hole_diameter_mm` (`9 → 8` mm), verify `revision` increments, derived mass/mesh caches invalidate, and re-export yields `47491.061990118455` mm³ (`6 → 8`) or `35698.40710525537` mm³ (`Ø 9 → 8`) with zero stale bytes served.
4. **Optimistic locking during export/save:** Concurrent write with stale `expected_revision` fails cleanly without corrupting the document or mixing revision `N` geometry with revision `N+1` metadata.
5. **Non-destructive STEP import (authoritative source preservation):** Importing a STEP file into a workspace must **never** overwrite, delete, or flatten existing parametric `DocumentStore` specs or scene parts into `type: 'custom'` meshes. If a STEP is imported as an external reference/body, record `source_kind`, `source_sha256`, `declared_unit`, `file_schema`, `import_representation` (`triangulated_mesh` vs `exact_brep`), and retain the original STEP artifact (or explicitly state in the UI and manifest that it is a read-only tessellated import, not an editable B-Rep).
6. **Save/reload round-trip without silent drops:** In `new ui` (`projectPersistence.ts`), saving and reopening a project containing an imported STEP body alongside an editable parametric part must never set `droppedCustomGeometry` silently; if oversized/stripped, surface an explicit error/status and verify the editable parametric part still opens and re-exports unchanged.
7. **Import unit & malformed-file gate (fail closed, no state mutation):** Importing a STEP with missing `LENGTH_UNIT`, ambiguous `LENGTH_UNIT`, bogus conversion factor, or malformed syntax/duplicate ID/`NaN` must reject cleanly (no uncaught WASM `RuntimeError`/`RangeError`), leave `bodyParts` / `DocumentStore` untouched (same count, IDs, revisions, hashes), and keep the next valid import working.
8. **Part-contract alignment (`cad_service/part_contract.py`):** Imported/exported parts preserve immutable definition vs. occurrence separation (`NAUO` / `ITEM_DEFINED_TRANSFORMATION` placements and `PRODUCT` names) and explicit unit conversion between `cad_service` (`mm`) and `new ui` scene coordinates (`m`) without applying `×0.001` twice.
9. **Mesh-native & stub refusal:** Mesh-native specs (e.g. `kind: "thread"` M8) still return `501 mesh_native_definition` even when `STEP_CAPABLE=true`. Stubs (`CADExporter::ExportToSTEP`, `ai_service/external_engine_bridge.py` `/cad/export`) are either replaced with verified exact exports or return explicit `501` / error instead of fake STEP bytes or dummy paths.

---

## 9. Unavailable Checks, Skipped Tests, and Assumptions

### 9.1 Unavailable / not-run checks

- **Native `OCP` / `cadquery` STEP export (`cad_service` exact mode):** Unavailable (`libGL.so.1` missing, `cadquery`/`cadquery-ocp` not installed, Python 3.12 absent, apt mirrors outside network allowlist). Consequently, **live STEP bytes emitted by `cad_service` at `86967f4b9` were NOT tested in this run**; `plate_control` and `plate_drilled` STEP files are synthetic AP214 fixtures generated from `manifest.json`.
- **Reader `ocp` (`STEPControl_Reader` + `BRepCheck_Analyzer`):** Unavailable (`--require-reader ocp` exits `2`).
- **Reader `freecad` (`FreeCADCmd`):** Unavailable (not installed).
- **OpenUSD (`pxr`) checks:** Not installed; the 3 USD tests in `test_metrology_oracle.py` were deselected with `-k "not usd"`:
  1. `test_reference_pack_and_usd_reader`
  2. `test_metre_label_on_100mm_usd_fails_with_measured_world_bounds`
  3. `test_usd_world_transform_not_only_authored_extent`
- **`new ui` Vitest / browser tests (`stepImport.test.ts`, `metrologyFixture.test.ts`):** Not run (only `occt-import-js@0.0.23` was installed in `/tmp/szm_occt`, not the full `new ui` devDependencies / Vitest / Chromium stack).
- **`scipy==1.18.1` (from `requirements-mesh-test.txt`):** Not installed (requires Python `>=3.12`; host is `3.11.2`).

### 9.2 Skipped tests in `pytest -rs` (6 total)

All 6 skips were in `/tmp/szm_forge_pr48/tests/test_cad_capability_probe.py` with reason `exact OpenCascade kernel not available in this runtime`:

1. `test_real_kernel_passes` (line `54`)
2. `test_probe_rejects_five_millimetre_cube_for_ten_millimetre_request` (line `58`)
3. `test_step_round_trip_rejects_wrong_size_file` (line `63`)
4. `test_step_round_trip_rejects_failed_write` (line `68`)
5. `test_step_round_trip_rejects_file_without_shape` (line `78`)
6. `test_aggregate_reports_unavailable_when_probe_fails` (line `93`)

### 9.3 Exact-runtime rerun command (for Python 3.12 + `libgl1` CI / host)

```bash
python3.12 -B handoff/1.024/exchange.py \
  --suite --cad-service --strict-reader-crashes \
  --require-reader ocp --require-reader occt_js \
  --repo /path/to/pr48-worktree \
  --occt-js-dir "/path/to/pr48-worktree/new ui" \
  --json /tmp/exchange-exact-report.json
```

### 9.4 Assumptions & limitations

- `part21` evaluates single-level `ITEM_DEFINED_TRANSFORMATION` assembly transforms and planar/cylindrical/circular B-Rep geometry (including full-circle `SEAM_CURVE` and split-arc cylinders). Deep multi-level nested assemblies, `SHELL_BASED_SURFACE_MODEL`, and non-planar/non-cylindrical surfaces (`CONICAL_SURFACE`, `SPHERICAL_SURFACE`, `TOROIDAL_SURFACE`, `B_SPLINE_SURFACE`) are intentionally flagged instead of approximated.
- `plate_drilled_100x60x6_D9.step` represents the bore with two semicircular cylindrical half-faces (matching the `6+2=8` face count); `part21` and `occt_js` were additionally verified against the real OCCT 7.9 `SEAM_CURVE` encoding in `ai_service/geometry_output/plate.step`.
- CI links: none triggered during this isolated run; draft PR URL is attached in the handoff message upon push.
