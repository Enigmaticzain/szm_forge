# 1.008 · Measure exported world widths with OpenUSD

- **Job ID:** `1.008` (Set 1 · technical evidence for `2.001`)
- **Owner:** Exchange engineer
- **Scope:** `handoff/1.008/` (`export.py`, `report.md` only)
- **Verdict:** **PASS for the isolated OpenUSD measurement check on the pinned SHAs.** Both stage scales (`metersPerUnit = 1` and `metersPerUnit = 0.001`) yield world widths of **0.100 m** (`Box_1`) and **0.010 m** (`Cube_10x10`) independently of authored `extent` metadata, and metre-label corruptions fail with exit code `1`. This is isolated diagnostic evidence only; it does **not** certify `2.001`, merge either PR, or approve any product change.

---

## 1. Revisions, worktrees, and drift check

All product inspections ran in detached worktrees outside the active checkout so `arena/5bb794b8-szm-forge` and both PR branches remained untouched.

| Ref | Branch | Pinned SHA | Fetched head SHA | Drift | Worktree |
| --- | --- | --- | --- | --- | --- |
| `origin/main` (plan control) | `main` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | None | `/home/user/szm_forge` (`arena/5bb794b8-szm-forge`) |
| PR [#49](https://github.com/Enigmaticzain/szm_forge/pull/49) (`refs/pull/49/head`) | `arena/43769201-szm-forge` | `90cefe8c4efdf56005e0a13f707a79502b4985d6` | `90cefe8c4efdf56005e0a13f707a79502b4985d6` | None | `/tmp/szm-pr49` (detached) |
| PR [#48](https://github.com/Enigmaticzain/szm_forge/pull/48) (`refs/pull/48/head`) | `fix/sketch-profile-closure-2026-12-13` | `86967f4b900bfefca1635a841a4810d6dd13e23f` | `86967f4b900bfefca1635a841a4810d6dd13e23f` | None | `/tmp/szm-pr48` (detached) |

- Merge-base of PR #48 and PR #49: `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` (PR #49 has two commits ahead of that base: `e1523bf06`, `90cefe8c4`).
- `git merge-base` between `3d753bb174c902f7de9cc3dc02c317d8dab2e944` and either PR head: none (history consolidated in `3d753bb17`).
- Relevant USD differences between PR #48 (`86967f4b9`) and PR #49 (`90cefe8c4`):
  - `artifacts/assignment-007/scene.usda` (and sibling evidence/screenshots) added on PR #49 only.
  - `new ui/src/offline/usdExport.ts`: PR #49 replaces the inline `0.001` factor and `!part.lengthUnit` check with `METRES_PER_UNIT` and `resolveLengthUnit` imported from `./viewportUnits` (17-line delta; identical `m`/`mm` stage scaling formula).
  - `new ui/src/offline/usdExport.test.ts`: **3 accepted USD tests present on PR #48 are absent on PR #49** (`-78` lines), including `it.each(['m', 'mm'])`, the 10 mm STEP round-trip test, and the legacy untagged warning test, because PR #49 branched prior to #40/#48.
  - `scripts/verify_assignment_003_usd.py` and `tests/fixtures/metrology/square_100mm.usda` exist on PR #48 only (not on PR #49 or `main`).
  - PR #49 checks in only a `metersPerUnit = 1` (`m`-stage) USDA export (`artifacts/assignment-007/scene.usda`); no `metersPerUnit = 0.001` (`mm`-stage) artifact is checked in on PR #49.

---

## 2. Exact inputs and environment

| Input / Artifact | Source | SHA-256 | Notes |
| --- | --- | --- | --- |
| `artifacts/assignment-007/scene.usda` | PR #49 `90cefe8c4` | `3a06353195b7ce2cbf060f0d8ab1922f3b1ef4fe35a780cc123e148e13512761` | `metersPerUnit = 1`, `upAxis = "Y"`, `defaultPrim = "Scene"`, parts `/Scene/Box_1` and `/Scene/Cube_10x10`. Unchanged before/after run. |
| `tests/fixtures/metrology/square_100mm.usda` | PR #48 `86967f4b9` | `dccc281e4157437830c68766f8555e830cd0ea6615f3563583d101d74905083c` | `metersPerUnit = 0.001`, `upAxis = "Z"`, `defaultPrim = "Scene"`, mesh `/Scene/Square_100mm`. Unchanged before/after run. |
| `handoff/1.008/export.py` | This handoff | `426fedea7433f2387581204de2631bde18ef50c9f53c59f4955306c454bf9537` | Standalone OpenUSD measurement & test-matrix script. |

Derived temporary variants generated via OpenUSD APIs in `/tmp/szm-1008-fixtures/` (kept outside Git; originals verified byte-identical via SHA-256):

| Variant | SHA-256 | Transformation from source |
| --- | --- | --- |
| `scene_stage_mm.usda` | `b00d099092daaffc6886e3f6648bd1c29106831c4d376100f58cc7e856808347` | `scene.usda` rescaled to `metersPerUnit = 0.001` (`points`, `extent`, and `xformOp:translate` × `1000`). |
| `scene_spoofed_extent.usda` | `a691ee1a23c2a936e3693c216329aadb45f137a45fc92495d478f4302cfd692c` | `scene.usda` with authored `extent` × `1000` only; `points`, `xformOp:translate`, and `metersPerUnit = 1` untouched. |
| `scene_mm_relabelled_m.usda` | `917ecebcd82d1e93804184f15bbf33e340badb5c64078d96e86977a79f09d951` | `scene_stage_mm.usda` with `metersPerUnit` relabelled `0.001 -> 1` (F02 metre-label corruption). |
| `scene_m_relabelled_mm.usda` | `7b84a8ea9a2c02dbeba0b7fdb5056595b65ec7dcd5a2f223d1b214e82dc44350` | `scene.usda` with `metersPerUnit` relabelled `1 -> 0.001` (inverse label corruption). |
| `scene_missing_metersPerUnit.usda` | `16e444de2ec5ae87eefd7930c9e6bf0bbed16b3c607230ce65b95231167c4cf2` | `scene.usda` with `metersPerUnit` metadata cleared (OpenUSD silently defaults to `0.01 m/unit`). |
| `square_100mm_relabelled_m.usda` | `14bb4849e769411efb7b8c4126b983733a543c1df9f2e6b1d6d00eba828e7cff` | `square_100mm.usda` with `metersPerUnit` relabelled `0.001 -> 1`. |

Note: `artifacts/assignment-007/evidence.json` on PR #49 records `usd-export.file = "szm_forge_scene.usda"`, `metersPerUnit = "1"`, `widthsMetres = [0.1, 0.01]`, `ratio = 10`, matching the committed `artifacts/assignment-007/scene.usda`.

### Environment and dependencies

- **Host:** Linux, 2 CPUs, 3.8 GiB RAM, 5.1 GiB free disk on `/`.
- **Python:** `3.11.2` (`/usr/bin/python3`); isolated verification venv `/tmp/szm-usd-venv` (not added to repo dependencies).
- **OpenUSD:** `usd-core==26.11` (`Usd.GetVersion()` = `(0, 26, 11)`, license `LicenseRef-TOST-1.0`, 27.5 MB wheel, matching the pin in PR #48 `tests/fixtures/metrology/README.md:54`). Verification tool only — not a SZM Forge runtime dependency.
- **Node:** `v22.22.3`; `git`, `g++`, `node`, `npm` present; `cmake`, `ctest`, `code-review-graph`, `ccx`, `ngspice` absent (`python3 scripts/forge_dev.py doctor`).

---

## 3. Measurement method and tolerances

`handoff/1.008/export.py` computes world bounds **independently of authored `extent` metadata**:

1. Opens the stage with `pxr.Usd.Stage.Open`.
2. Checks `stage.HasAuthoredMetadata("metersPerUnit")` and verifies `UsdGeom.GetStageMetersPerUnit(stage)` is finite and `> 0`.
3. Under each target prim, traverses active `UsdGeom.Mesh` prims, validates `faceVertexCounts`/`faceVertexIndices` topology and finite `points`, transforms every face-referenced vertex by `UsdGeom.XformCache(Default).GetLocalToWorldTransform(mesh_prim)` in `float64` (`Gf.Vec3d`), and scales by `metersPerUnit` to obtain world coordinates in **metres (`m`)**.
4. Reports `signed_volume_m3` for triangulated meshes as a secondary sanity value.
5. Authored `extent` metadata and `UsdGeom.BBoxCache(..., useExtentsHint=True)` are collected **only** as `diagnostic_*` fields (never used for pass/fail width measurement unless `--check-extent` is explicitly passed).
6. Fails closed with exit code `2` when `pxr` is unavailable, and exit code `1` on any missing/invalid stage or failed assertion.

**Tolerances:**
- World span / centre: `1e-7 m` (`0.0001 mm`, matching PR #48 `scripts/verify_assignment_003_usd.py`). Rationale: `scene.usda` stores `point3f` (`float32`), introducing rounding of `1.49e-9 m` for `0.100 m` (`±0.05f`) and `2.24e-10 m` for `0.010 m` (`±0.005f`), well inside `1e-7 m` while catching any unit-scale error (`10×`–`1000×`) immediately.
- Width ratio (`Box_1 / Cube_10x10`): `1e-5` (measured `float32` error is `3.73e-7`).
- Explicit `metersPerUnit` check (when `--expect-stage-units` is passed): `1e-12 m/unit`.

---

## 4. Commands and exit codes

All commands executed from `/home/user/szm_forge` unless noted.

| # | Command | Expected | Exit code | Result |
| --- | --- | --- | --- | --- |
| 0 | `git fetch origin main refs/pull/48/head:refs/remotes/origin/pr-48 refs/pull/49/head:refs/remotes/origin/pr-49 && git rev-parse origin/main origin/pr-48 origin/pr-49` | Exact pinned SHAs | `0` | No drift |
| S | `/tmp/szm-usd-venv/bin/python handoff/1.008/export.py --suite --scene-usda /tmp/szm-pr49/artifacts/assignment-007/scene.usda --square-control /tmp/szm-pr48/tests/fixtures/metrology/square_100mm.usda --write-fixtures-dir /tmp/szm-1008-fixtures --json /tmp/szm-1008-suite.json` | 8/8 cases behave as expected (4 PASS, 4 FAIL) | `0` | `PASS` (8/8 behaved as expected; inputs unchanged) |
| 1 | `/tmp/szm-usd-venv/bin/python handoff/1.008/export.py --usda /tmp/szm-pr49/artifacts/assignment-007/scene.usda --expect Box_1=0.100 --expect Cube_10x10=0.010 --expect-center Box_1=0.442,0,-0.442 --expect-center Cube_10x10=-0.442,0.005,0.442 --expect-ratio Box_1/Cube_10x10=10.0 --expect-stage-units m` | `PASS` | `0` | `PASS` |
| 2 | `/tmp/szm-usd-venv/bin/python handoff/1.008/export.py --usda /tmp/szm-1008-fixtures/scene_stage_mm.usda --expect Box_1=0.100 --expect Cube_10x10=0.010 --expect-center Box_1=0.442,0,-0.442 --expect-center Cube_10x10=-0.442,0.005,0.442 --expect-ratio Box_1/Cube_10x10=10.0 --expect-stage-units mm` | `PASS` | `0` | `PASS` |
| 3 | `/tmp/szm-usd-venv/bin/python handoff/1.008/export.py --usda /tmp/szm-pr48/tests/fixtures/metrology/square_100mm.usda --expect Square_100mm=0.100,0.100,0.000 --expect-stage-units mm` | `PASS` (passing control) | `0` | `PASS` |
| 4 | `/tmp/szm-usd-venv/bin/python handoff/1.008/export.py --usda /tmp/szm-1008-fixtures/scene_mm_relabelled_m.usda --expect Box_1=0.100 --expect Cube_10x10=0.010 --expect-ratio Box_1/Cube_10x10=10.0` | `FAIL` (without `--expect-stage-units`, physical widths alone must reject) | `1` | `FAIL` (6 span checks failed: `100.0 m` and `10.0 m`) |
| 5 | `/tmp/szm-usd-venv/bin/python handoff/1.008/export.py --usda /tmp/szm-1008-fixtures/scene_spoofed_extent.usda --expect Box_1=0.100 --expect Cube_10x10=0.010` | `PASS` (extent ignored) | `0` | `PASS` (`0.100 m`, `0.010 m`; `BBoxCache` diagnostic = `100.0 m`, `10.0 m`) |
| 6 | `/tmp/szm-usd-venv/bin/python handoff/1.008/export.py --usda /tmp/szm-1008-fixtures/scene_spoofed_extent.usda --expect Box_1=0.100 --expect Cube_10x10=0.010 --check-extent` | `FAIL` (strict extent consistency mode) | `1` | `FAIL` (`Box_1.extent_matches_vertices` diff `49.950 m`, `Cube_10x10` diff `9.990 m`) |
| 7 | `/usr/bin/python3 handoff/1.008/export.py --usda /tmp/szm-pr49/artifacts/assignment-007/scene.usda` | Fail closed without `pxr` | `2` | `MISSING_DEPENDENCY` |
| 8 | `/usr/bin/python3 -m py_compile handoff/1.008/export.py` | Syntax valid | `0` | `PY_COMPILE_OK` |

---

## 5. Expected vs measured results (with units)

### Suite matrix (`export.py --suite`)

| Case | Stage `metersPerUnit` (`m/unit`) | Authored? | Prim | Expected span (`m`) | Measured vertex-derived span (`m`) | Abs error X (`m`) | Diagnostic `BBoxCache` span (`m`) | Signed volume (`m³`) | Case exit / status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `scene_stage_m` | `1.0` | Yes | `Box_1` | `0.100 × 0.100 × 0.100` | `0.100000001 × 0.100000001 × 0.100000001` | `1.49e-9` | `0.100000001` | `1.000000e-3` | `0` / **PASS** |
| `scene_stage_m` | `1.0` | Yes | `Cube_10x10` | `0.010 × 0.010 × 0.010` | `0.0099999998 × 0.0099999998 × 0.0099999998` | `2.24e-10` | `0.0099999998` | `9.999999e-7` | `0` / **PASS** |
| `scene_stage_mm` | `0.001` | Yes | `Box_1` | `0.100 × 0.100 × 0.100` | `0.09999999999999998 × 0.1 × 0.09999999999999998` | `2.78e-17` | `0.1` | `1.000000e-3` | `0` / **PASS** |
| `scene_stage_mm` | `0.001` | Yes | `Cube_10x10` | `0.010 × 0.010 × 0.010` | `0.010000000000000009 × 0.01 × 0.010000000000000009` | `8.67e-18` | `0.01` | `1.000000e-6` | `0` / **PASS** |
| `scene_spoofed_extent_ignored` (control) | `1.0` | Yes | `Box_1` | `0.100 × 0.100 × 0.100` | `0.100000001 × 0.100000001 × 0.100000001` | `1.49e-9` | **`100.0`** (fooled) | `1.000000e-3` | `0` / **PASS** |
| `scene_spoofed_extent_ignored` (control) | `1.0` | Yes | `Cube_10x10` | `0.010 × 0.010 × 0.010` | `0.0099999998 × 0.0099999998 × 0.0099999998` | `2.24e-10` | **`10.0`** (fooled) | `9.999999e-7` | `0` / **PASS** |
| `control_square_100mm_stage_mm` (control) | `0.001` | Yes | `Square_100mm` | `0.100 × 0.100 × 0.000` | `0.1 × 0.1 × 0.0` | `0.0` | `0.1 × 0.1 × 0.0` | `0.0` (2D sheet) | `0` / **PASS** |
| `corruption_mm_coords_relabelled_m` (failure) | `1.0` | Yes | `Box_1` | `0.100 × 0.100 × 0.100` | **`100.0 × 100.0 × 100.0`** | `99.9` | `100.0` | `1.000000e+6` | `1` / **FAIL** |
| `corruption_mm_coords_relabelled_m` (failure) | `1.0` | Yes | `Cube_10x10` | `0.010 × 0.010 × 0.010` | **`10.0 × 10.0 × 10.0`** | `9.99` | `10.0` | `1.000000e+3` | `1` / **FAIL** |
| `corruption_m_coords_relabelled_mm` (failure) | `0.001` | Yes | `Box_1` | `0.100 × 0.100 × 0.100` | **`0.000100000001 × 0.000100000001 × 0.000100000001`** | `0.0999` | `0.000100000001` | `1.000000e-12` | `1` / **FAIL** |
| `corruption_m_coords_relabelled_mm` (failure) | `0.001` | Yes | `Cube_10x10` | `0.010 × 0.010 × 0.010` | **`9.9999998e-6 × 9.9999998e-6 × 9.9999998e-6`** | `0.00999` | `9.9999998e-6` | `9.999999e-16` | `1` / **FAIL** |
| `corruption_missing_metersPerUnit` (failure) | `0.01` (default) | **No** | `Box_1` | `0.100 × 0.100 × 0.100` | **`0.00100000001 × 0.00100000001 × 0.00100000001`** | `0.0990` | `0.00100000001` | `1.000000e-9` | `1` / **FAIL** |
| `corruption_missing_metersPerUnit` (failure) | `0.01` (default) | **No** | `Cube_10x10` | `0.010 × 0.010 × 0.010` | **`9.9999998e-5 × 9.9999998e-5 × 9.9999998e-5`** | `0.00990` | `9.9999998e-5` | `9.999999e-13` | `1` / **FAIL** |
| `corruption_square_100mm_relabelled_m` (failure) | `1.0` | Yes | `Square_100mm` | `0.100 × 0.100 × 0.000` | **`100.0 × 100.0 × 0.0`** | `99.9` | `100.0 × 100.0 × 0.0` | `0.0` | `1` / **FAIL** |

- **World centres (`scene_stage_m`):**
  - `Box_1`: expected `(0.442, 0.000, -0.442) m`, measured `(0.44200000166893005, 0.0, -0.44200000166893005) m` (err `1.67e-9 m`).
  - `Cube_10x10`: expected `(-0.442, 0.005, 0.442) m`, measured `(-0.44200000166893005, 0.004999999888241291, 0.44200000166893005) m` (local mesh spans `y ∈ [0, 0.01] m`; err `1.67e-9 m` in X/Z, `1.12e-10 m` in Y).
- **World centres (`scene_stage_mm`):**
  - `Box_1`: `(0.442, 0.0, -0.442) m` (err `0.0 m`).
  - `Cube_10x10`: `(-0.442, 0.005, 0.442) m` (err `0.0 m`).
- **Width ratio (`Box_1 / Cube_10x10`, expected `10.0`):**
  - `scene_stage_m`: `10.000000372529039` (`PASS`, err `3.73e-7`).
  - `scene_stage_mm`: `9.99999999999999` (`PASS`, err `1.07e-14`).
  - `corruption_mm_coords_relabelled_m`: `10.0` (`PASS` on ratio alone — **a 10:1 ratio cannot detect a global metre-label corruption; absolute checks in metres are required**).

### Cross-checks against PR #48 scripts

| Script (PR #48 `86967f4b9`) | Target | Exit | Observed output & finding |
| --- | --- | --- | --- |
| `scripts/verify_assignment_003_usd.py` | PR #49 `artifacts/assignment-007/scene.usda` | `1` | `AssertionError: (0.44200000166893005, 0.0, -0.44200000166893005)` — fails because PR #48's script hard-codes `manual_center[0] == 0.05` (from Assignment 003's fixture layout). |
| `scripts/verify_assignment_003_usd.py` | `scene_spoofed_extent.usda` | `1` | `AssertionError: (100.0, 100.0, 100.0)` — empirically confirms PR #48's `BBoxCache`-based script follows spoofed `extent` metadata rather than actual mesh vertices. |
| `scripts/check_metrology.py --usd ... --usd-unit mm` | PR #48 `square_100mm.usda` | `1`* | USD section had **0 discrepancies** (`meters_per_unit: 0.001`, `world_bounds_mm: [[0.0, 0.0, 0.0], [100.0, 100.0, 0.0]]`). *Overall exit `1` solely because `ezdxf` and `new ui/node_modules/occt-import-js` are absent in this sandbox (DXF/STEP pack checks failed closed). |
| `scripts/check_metrology.py --usd ... --usd-unit mm` | `square_100mm_relabelled_m.usda` | `1` | Rejected with 3 USD discrepancies: `usd.meters_per_unit` (`0.001` vs `1.0`), `usd.world_bounds_mm[1][0]` (`100` vs `100000.0`), `usd.world_bounds_mm[1][1]` (`100` vs `100000.0`). |

---

## 6. Unavailable checks and limitations

- **`new ui` Vitest / TypeScript / live `sceneToUsda(..., { units: 'mm' })` execution:** unavailable because `new ui/node_modules` is not installed on `main`, PR #48, or PR #49 (no `three`, `vitest`, or `tsc`). The `mm`-stage USDA tested in `scene_stage_mm` was therefore produced by OpenUSD-rescaling PR #49's actual `artifacts/assignment-007/scene.usda` (`×1000` with `metersPerUnit = 0.001`) alongside PR #48's checked-in `mm`-stage fixture `square_100mm.usda`, rather than re-running TypeScript `sceneToUsda` directly.
- **PR #48 `check_metrology.py` DXF/STEP checks:** unavailable (`ezdxf` and `occt-import-js` absent); USD check executed directly and recorded separately above.
- **C++ / native / solver / browser tooling:** `cmake`, `ctest`, `ccx`, `ngspice`, and Playwright Chromium are not available in this sandbox (not required for this isolated OpenUSD check).
- **Geometry scope:** `scene.usda` contains pure `xformOp:translate` ops and triangulated box meshes without rotation, scale, instancing, or `xformOp:transform`. `export.py` supports arbitrary `XformCache` local-to-world matrices for measurement, while `write_stage_variant` intentionally fails closed on unsupported `xformOp` types.
- **What this does not certify:** viewport rendering/ray picking (`1.005`, `1.006`), project persistence (`1.007`), off-origin booleans (`1.009`), or combined `2.001` acceptance.

---

## 7. Notes for `2.001` integration (no edits made here)

1. When combining PR #49 onto PR #48, restore the 3 dropped USD tests in `new ui/src/offline/usdExport.test.ts` (including `it.each(['m', 'mm'])`, the 10 mm STEP round-trip, and the untagged legacy warning) and run `sceneToUsda` for both `units: 'm'` and `units: 'mm'` directly in a Node environment with `new ui/node_modules`.
2. Consider replacing `UsdGeom.BBoxCache` in `scripts/verify_assignment_003_usd.py` with vertex-derived world bounds (matching `scripts/check_metrology.py` and `handoff/1.008/export.py`) so spoofed `extent` metadata cannot fool the check.
3. No changes were proposed to `main`, PR #48, PR #49, `agent_plans/`, or `agent_plans/record.json`.
