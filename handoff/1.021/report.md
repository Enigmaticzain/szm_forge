# SZM Forge Verification Handoff — Job `1.021` (Build Independent World Bounds Controls)

- **Job:** `1.021` · Origin `P21` · Owner `Assembly geometry reviewer` · Technical evidence for `4.001`
- **Scope:** `handoff/1.021/` (`handoff/1.021/bounds.py`, `handoff/1.021/report.md`)
- **Defect covered:** `F05` — *Assembly bounds ignore part placement* (`docs/engineering/DEFECTS.md`)
- **Review date:** `2026-12-15` (UTC)
- **Host environment:** Linux `x86_64` (`6.1.158+`), Python `3.11.2`, Git `2.39.5`, `g++` (C++20)

---

## 1. Review Input & PR Drift Check

| Target | Branch / Ref | Pinned SHA | Live Head SHA (checked `2026-12-15`) | Drift |
|---|---|---|---:|---|
| **PR #48** (candidate under review) | `fix/sketch-profile-closure-2026-12-13` (`refs/pull/48/head`) | `86967f4b900bfefca1635a841a4810d6dd13e23f` | `86967f4b900bfefca1635a841a4810d6dd13e23f` | **0 commits** (exact match) |
| **`origin/main`** (pre-fix F05 baseline) | `main` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | **0 commits** (exact match) |

Drift check commands executed:

```bash
git fetch origin refs/pull/48/head:refs/remotes/origin/pr-48
git rev-parse origin/pr-48
gh pr view 48 --json number,headRefName,headRefOid,state,isDraft
```

All conclusions below are strictly tied to PR #48 SHA **`86967f4b900bfefca1635a841a4810d6dd13e23f`** and `origin/main` SHA **`3d753bb174c902f7de9cc3dc02c317d8dab2e944`**.

---

## 2. Executive Summary & Certification Boundary

- **Core world-bounds verification on PR #48 (`86967f4b9`):** **PASS (`104 PASS / 0 FAIL`, exit `0`)** across all independent 8-corner world-space checks, native C++20 `src/Assembly/WorldBounds.hpp` parity (`<= 4.5e-11 mm`), live FastAPI `POST /cad/assembly-report`, `POST /cad/assembly-bounds` (`include_vertices=true` and `false`), vertex-budget fallback, over-the-wire `uvicorn` HTTP (`103 PASS / 0 FAIL`, exit `0`), independent binary STL vertex parsing (`<= 1e-6 mm`), and RFC-8259 malformed input `HTTP 422` controls.
- **Required 1.021 geometry fixtures on PR #48 (`86967f4b9`):**
  1. **Two 10 mm cubes at `x = 0` and `x = 100 mm`:** exact `x = -5.0000…105.0000 mm`, size `[110.0, 10.0, 10.0] mm`, `max_abs_err = 0.000000 mm`.
  2. **Insertion order reversal (`[x=100, x=0]`):** identical world envelope `min = [-5.0, -5.0, -5.0] mm`, `max = [105.0, 5.0, 5.0] mm`, `size = [110.0, 10.0, 10.0] mm`, `max_diff = 0.000000 mm`.
  3. **90° rotated `20 × 10 × 5 mm` block:**
     - `rz = 90°`: world size `[10.0, 20.0, 5.0] mm` (`min = [-5.0, -10.0, -2.5] mm`, `max = [5.0, 10.0, 2.5] mm`), `local_size_mm = [20.0, 10.0, 5.0] mm` preserved, volume unchanged at `1000.0 mm³`.
     - `ry = 90°`: world size `[5.0, 10.0, 20.0] mm`.
     - `rx = 90°`: world size `[20.0, 5.0, 10.0] mm`.
     - `rz = 90°` + `T(30, -15, 7) mm` and compound Euler `(rx=30°, ry=45°, rz=60°) + T(12, -8, 4) mm`: exact match to `T @ Rz @ Ry @ Rx` within 4-decimal rounding (`<= 4.8e-5 mm` JSON, `<= 4.3e-11 mm` C++).
- **Live F05 failure reproduction on `origin/main` (`3d753bb17`):** **FAIL (`39 PASS / 44 FAIL`, exit `1`)**. `POST /cad/assembly-report` ignores both translation (reporting `[-5..5] mm`, width `10.0 mm`, error `100.0 mm` on the two cubes) and rotation (reporting `20 × 10 × 5 mm` instead of `10 × 20 × 5 mm` on the 90° Z-rotated block), and `POST /cad/assembly-bounds` returns `HTTP 404`.
- **Audit findings on PR #48 (`86967f4b9`, `--strict-audit` exit `1`):**
  1. `AssemblyItem` placement fields (`x, y, z, rx, ry, rz`) omit `allow_inf_nan=False`, so non-finite `"x": Infinity` on `POST /cad/assembly-bounds` crashes with unhandled **`HTTP 500`** instead of `HTTP 422`.
  2. `webui/src/components/CadWorkbench.tsx` renders `asmBom.system.bounds` and per-item `world_bounds` vs. `local_size_mm`, **but** the checked-in `webui/dist/index.html` (`13de1f73a`) predates that change (`513c1e0b5`) and lacks `world bounds` / `system.bounds` while `webui/backend/server.js:2738` serves `webui/dist` by default unless rebuilt via `npm --prefix webui run build`.
  3. `src/Assembly/WorldBounds.hpp` passes every C++20 parity check (`<= 4.5e-11 mm`), but has `0` production `.cpp` callers under `src/` (only `tests/test_assembly_world_bounds.cpp` includes it).
- **Certification boundary:** Evidence supports F05 world-bounds correctness on PR #48 (`86967f4b9`) for the **mesh-only kernel (`manifold3d 3.5.5` + `trimesh 5.2.2`)** and standalone C++ header `WorldBounds.hpp`. It does **not** certify the exact OpenCascade/CadQuery B-Rep kernel or live browser rendering of the dashboard assembly report (both **UNAVAILABLE** in this sandbox).

---

## 3. Independent 8-Corner World-Space Reference Method

`handoff/1.021/bounds.py` was written from scratch using **only the Python 3 standard library** (`math`, `struct`, `json`, `subprocess`, `tempfile`, `urllib`). It **never reads, imports, or invokes** `scripts/verify_assembly_bounds_018.py`, `cad_service/bounds.py`, or `tests/test_assembly_world_bounds.cpp`.

For any local axis-aligned box $[\text{lo}, \text{hi}]$ (for a centered `BoxSpec(L, W, H)`, $\text{lo} = (-L/2, -W/2, -H/2)$ and $\text{hi} = (+L/2, +W/2, +H/2)$ in `mm`), the oracle enumerates all eight local corners:

$$C = \{(x, y, z) \mid x \in \{\text{lo}_x, \text{hi}_x\},\; y \in \{\text{lo}_y, \text{hi}_y\},\; z \in \{\text{lo}_z, \text{hi}_z\}\}$$

Each corner $c \in C$ is mapped into the right-handed `assembly_world` frame (`mm`, `deg`) using explicit 3×3 elementary rotation matrices:

$$p_{\text{world}} = R_z(r_z)\, R_y(r_y)\, R_x(r_x)\, c + \begin{bmatrix}x\\y\\z\end{bmatrix}$$

Per-occurrence bounds take the componentwise min/max over the 8 transformed corners; assembly bounds take the order-independent union across all occurrences, and an inclusion invariant verifies that every transformed corner lies inside both its occurrence bounds and the system bounds. For binary STL exports (`/cad/export`), `bounds.py` independently parses the 80-byte header + `uint32` triangle count + 50-byte little-endian `float32` records with `struct.unpack_from` and checks all triangle vertices directly against the 8-corner reference (`tol = 1e-3 mm`).

All experiments against PR #48 (`86967f4b9`) and `origin/main` (`3d753bb17`) run inside ephemeral sparse checkouts under `/tmp` (`git init` + `objects/info/alternates` + `--cone --sparse-index`), leaving `/home/user/szm_forge` unmodified.

---

## 4. Exact Commands & Exit Codes

### Environment setup for live CAD service checks (ephemeral mesh-only venv)

Host system Python `3.11.2` does not have `fastapi`, `numpy`, `trimesh`, `shapely`, `manifold3d`, or `httpx` installed. To execute live FastAPI checks against PR #48 (`86967f4b9`) and `origin/main` (`3d753bb17`), an isolated throwaway venv was created outside the repository with the exact pinned versions from PR #48's `cad_service/requirements-mesh.txt` (excluding CadQuery/OCP) plus `httpx`:

```bash
python3 -m venv /tmp/szm_1021_venv
/tmp/szm_1021_venv/bin/pip install --no-cache-dir \
  fastapi==0.165.2 manifold3d==3.5.5 numpy==2.4.6 shapely==2.2.0 \
  trimesh==5.2.2 uvicorn==0.55.0 mapbox-earcut==2.1.0 httpx
```

Installed versions verified: `numpy 2.4.6`, `trimesh 5.2.2`, `fastapi 0.165.2`, `httpx 0.29.0`, `manifold3d 3.5.5`, `shapely 2.2.0`, `uvicorn 0.55.0`, `mapbox-earcut 2.1.0`.

### Execution matrix

| # | Command | Target / Mode | Summary | Exit Code |
|---:|---|---|---|---:|
| 1 | `python3 -B handoff/1.021/bounds.py` | PR #48 (`86967f4b9`), bare system Python (oracle + neg controls + C++20 `WorldBounds.hpp` + static audit) | `PASS=49 FAIL=0 AUDIT_WARN=2 UNAVAILABLE=4` | **`0`** |
| 2 | `python3 -B handoff/1.021/bounds.py --service-python /tmp/szm_1021_venv/bin/python` | PR #48 (`86967f4b9`), full suite incl. live FastAPI TestClient (`/cad/assembly-report`, `/cad/assembly-bounds`, STL `/cad/export`, budget fallback, 422 controls) | `PASS=104 FAIL=0 AUDIT_WARN=3 UNAVAILABLE=3` | **`0`** |
| 3 | `python3 -B handoff/1.021/bounds.py --url http://127.0.0.1:18021` (against `uvicorn cad_service.main:app` on PR #48 checkout) | PR #48 (`86967f4b9`), over-the-wire TCP/HTTP JSON + binary STL | `PASS=103 FAIL=0 AUDIT_WARN=3 UNAVAILABLE=3` | **`0`** |
| 4 | `python3 -B handoff/1.021/bounds.py --service-python /tmp/szm_1021_venv/bin/python --strict-audit` | PR #48 (`86967f4b9`), promotes `AUDIT_WARN` (`x=Infinity` HTTP 500 & stale `webui/dist/index.html`) to `FAIL` | `PASS=104 FAIL=2 AUDIT_WARN=1 UNAVAILABLE=3` | **`1`** |
| 5 | `python3 -B handoff/1.021/bounds.py --target main --service-python /tmp/szm_1021_venv/bin/python` | **`origin/main` (`3d753bb17`) live F05 reproduction** | `PASS=39 FAIL=44 AUDIT_WARN=1 UNAVAILABLE=0` | **`1`** |
| 6 | `python3 -B handoff/1.021/bounds.py --target f05-local-bug` | Zero-dep meaningful failure control (simulates F05 untransformed bounds) | `PASS=3 FAIL=26 AUDIT_WARN=0 UNAVAILABLE=0` | **`1`** |
| 7 | `python3 -B handoff/1.021/bounds.py --target wrong-euler` | Zero-dep meaningful failure control (`Rx @ Ry @ Rz` instead of `Rz @ Ry @ Rx`) | `PASS=25 FAIL=4 AUDIT_WARN=0 UNAVAILABLE=0` | **`1`** |
| 8 | `python3 -B handoff/1.021/bounds.py --target wrong-tr` | Zero-dep meaningful failure control (`R @ (p + t)` instead of `(R @ p) + t`) | `PASS=19 FAIL=10 AUDIT_WARN=0 UNAVAILABLE=0` | **`1`** |

---

## 5. Exact Inputs & Expected vs. Measured Results (PR #48 `86967f4b9`)

All lengths are in **`mm`**, angles in **`deg`**, and volumes in **`mm³`**. All `/cad/assembly-report` requests passed `density_kg_m3 = 7850.0`.

### 5.1 Required 1.021 & F05 geometry fixtures

| Fixture & Exact Input | Expected World Min / Max (`mm`) | Expected World Size (`mm`) | PR #48 `/cad/assembly-report` Measured (`mm`) | PR #48 `/cad/assembly-bounds` (`v` / `b`) Max Err (`mm`) | C++ `WorldBounds.hpp` Max Err (`mm`) | Binary STL `/cad/export` Max Err (`mm`) | Volume (`mm³`) | Status |
|---|---|---|---|---:|---:|---:|---:|---|
| **`origin_single_cube_control`** *(passing control)*: 1× Box `10×10×10` @ `(0,0,0)` | `[-5, -5, -5]` / `[5, 5, 5]` | `[10, 10, 10]` | `[-5, -5, -5]` / `[5, 5, 5]` · `[10, 10, 10]` | `0.0` / `0.0` | `0.00e+00` | — | `1000.0` | **PASS** |
| **`two_cubes_x_minus5_to_105`** *(F05 core)*: Box `10×10×10` @ `(0,0,0)` + Box `10×10×10` @ `(100,0,0)` | `[-5, -5, -5]` / `[105, 5, 5]` | `[110, 10, 10]` | `[-5, -5, -5]` / `[105, 5, 5]` · `[110, 10, 10]` | `0.0` / `0.0` | `0.00e+00` | `0.000000` (`24` tris) | `2000.0` | **PASS** |
| **`two_cubes_insertion_reversed`**: `[cube_b @ (100,0,0), cube_a @ (0,0,0)]` | `[-5, -5, -5]` / `[105, 5, 5]` | `[110, 10, 10]` | `[-5, -5, -5]` / `[105, 5, 5]` · `[110, 10, 10]` | `0.0` / `0.0` | `0.00e+00` | `0.000000` (`24` tris) | `2000.0` | **PASS** |
| **`block_20x10x5_rz_90deg`**: Box `20×10×5` @ `(0,0,0)`, `rz=90°` (`local_size=[20,10,5]`) | `[-5, -10, -2.5]` / `[5, 10, 2.5]` | `[10, 20, 5]` | `[-5, -10, -2.5]` / `[5, 10, 2.5]` · `[10, 20, 5]` | `1.8e-15` / `1.8e-15` | `1.78e-15` | `0.000000` (`12` tris) | `1000.0` | **PASS** |
| **`block_20x10x5_ry_90deg`**: Box `20×10×5` @ `(0,0,0)`, `ry=90°` | `[-2.5, -5, -10]` / `[2.5, 5, 10]` | `[5, 10, 20]` | `[-2.5, -5, -10]` / `[2.5, 5, 10]` · `[5, 10, 20]` | `8.9e-16` / `8.9e-16` | `8.88e-16` | — | `1000.0` | **PASS** |
| **`block_20x10x5_rx_90deg`**: Box `20×10×5` @ `(0,0,0)`, `rx=90°` | `[-10, -2.5, -5]` / `[10, 2.5, 5]` | `[20, 5, 10]` | `[-10, -2.5, -5]` / `[10, 2.5, 5]` · `[20, 5, 10]` | `8.9e-16` / `8.9e-16` | `8.88e-16` | — | `1000.0` | **PASS** |
| **`block_20x10x5_rz_90deg_translated`**: Box `20×10×5` @ `(30,-15,7)`, `rz=90°` | `[25, -25, 4.5]` / `[35, -5, 9.5]` | `[10, 20, 5]` | `[25, -25, 4.5]` / `[35, -5, 9.5]` · `[10, 20, 5]` | `0.0` / `0.0` | `0.00e+00` | — | `1000.0` | **PASS** |
| **`block_20x10x5_compound_euler_30_45_60`**: Box `20×10×5` @ `(12,-8,4)`, `rx=30°, ry=45°, rz=60°` | `[3.7504, -18.5205, -6.3698]` / `[20.2496, 2.5205, 14.3698]` | `[16.4993, 21.0411, 20.7395]` | `[3.7504, -18.5205, -6.3698]` / `[20.2496, 2.5205, 14.3698]` · `[16.4993, 21.0411, 20.7395]` | `4.77e-5` / `4.77e-5` *(4-dp JSON rounding)* | `4.27e-11` | `0.000001` (`12` tris) | `1000.0` | **PASS** |
| **`linear_pattern_4_cubes_dx25`**: Box `10×10×10`, `linear count=4 dx=25` | `[-5, -5, -5]` / `[80, 5, 5]` | `[85, 10, 10]` | `[-5, -5, -5]` / `[80, 5, 5]` · `[85, 10, 10]` | `0.0` / `0.0` | `0.00e+00` | — | `4000.0` | **PASS** |
| **`polar_pattern_4_blocks_r40`**: Box `20×10×5`, `polar count=4 r=40 start_deg=0°` | `[-50, -50, -2.5]` / `[50, 50, 2.5]` | `[100, 100, 5]` | `[-50, -50, -2.5]` / `[50, 50, 2.5]` · `[100, 100, 5]` | `0.0` / `0.0` | `0.00e+00` | `0.000000` (`48` tris) | `4000.0` | **PASS** |
| **`local_offset_then_rz_90deg`**: `Translate(Box 10³, x=10)` placed at `rz=90°` | `[-5, 5, -5]` / `[5, 15, 5]` | `[10, 10, 10]` | `[-5, 5, -5]` / `[5, 15, 5]` · `[10, 10, 10]` | `8.9e-16` / `8.9e-16` | `8.88e-16` | — | `1000.0` | **PASS** |
| **`nested_assembly_rotated_rz_90deg`**: Two-cube subassembly @ `(10,20,0)`, `rz=90°` | `[5, 15, -5]` / `[15, 125, 5]` | `[10, 110, 10]` | `[5, 15, -5]` / `[15, 125, 5]` · `[10, 110, 10]` | `7.1e-15` / `7.1e-15` | `7.11e-15` | — | `2000.0` | **PASS** |
| **`polar_tilted_rx90_start30`**: Box `20×10×5` @ `(5,-5,2)`, `rx=90°`, `polar count=4 r=30 start_deg=30°` | `[-30.8910, -40.8910, -3.0000]` / `[40.8910, 30.8910, 7.0000]` | `[71.7820, 71.7820, 10.0000]` | `[-30.8910, -40.8910, -3.0000]` / `[40.8910, 30.8910, 7.0000]` · `[71.7820, 71.7820, 10.0000]` | `3.23e-5` / `3.23e-5` *(4-dp JSON rounding)* | `4.49e-11` | — | `4000.0` | **PASS** |
| **`sphere_r10_rz45_tightness_control`**: Sphere `r=10` @ `rz=45°` *(non-box vertex vs. 8-corner containment)* | Vertex tight `≈ [20, 20, 20]` inside 8-corner box `[28.2843, 28.2843, 20]` | Tight `<=` conservative | Tight `[19.9996, 19.9996, 20.0000]` | `v=[19.9996, 19.9996, 20.0]` / `b` err `3.56e-5` (`[28.2843, 28.2843, 20.0]`) | — | — | — | **PASS** |

Additional PR #48 (`86967f4b9`) controls verified:
- **Order-invariance parity (`/cad/assembly-report` forward vs. reversed two cubes):** `max_diff = 0.000000 mm` (**PASS**).
- **Vertex-budget fallback (`_MAX_BOUNDS_VERTICES = 1` on two cubes):** both occurrences cleanly fall back to `transformed_local_boxes` with `size = [110.0, 10.0, 10.0] mm`, `max_abs_err = 0.000000 mm` (**PASS**).
- **Legacy field parity (`system.bbox_min_mm`, `bbox_max_mm`, `bbox_size_mm`):** matches `system.bounds` on all 13 box-exact fixtures (**PASS**).
- **Inclusion invariant:** every transformed corner of every occurrence lies inside both per-item `world_bounds` and `system.bounds` on all fixtures (**PASS**).
- **C++ empty AABB control:** default-constructed `SZM::Geometry::AABB::IsValid() == false` (**PASS**).

---

## 6. Passing Control & Meaningful Failures

### 6.1 Passing Control
- **`origin_single_cube_control`** (single `10 × 10 × 10 mm` cube at `(0, 0, 0)` with zero rotation): passes on **both** `origin/main` (`3d753bb17`, `size = [10, 10, 10] mm`, `max_abs_err = 0.0 mm`) and PR #48 (`86967f4b9`, `size = [10, 10, 10] mm`, `max_abs_err = 0.0 mm`), confirming that local-vs-world discrepancies only emerge under non-identity placements and that the origin case is not regressed.

### 6.2 Meaningful Failure 1 — Live F05 Reproduction on `origin/main` (`3d753bb17`)

Running `python3 -B handoff/1.021/bounds.py --target main --service-python /tmp/szm_1021_venv/bin/python` exits **`1`** (`PASS=39 FAIL=44`) and reproduces F05 directly on `origin/main` (`cad_service/main.py:739-741`, `lo, hi = mesh.bounds`):

| Fixture (`origin/main` `3d753bb17`) | Expected World Size (`mm`) | Measured `/cad/assembly-report` Size (`mm`) | Measured Min / Max (`mm`) | Max Abs Error (`mm`) | Corners Contained? | `/cad/assembly-bounds` HTTP |
|---|---|---|---:|---:|---|---:|
| `two_cubes_x_minus5_to_105` | `[110.0, 10.0, 10.0]` | `[10.0, 10.0, 10.0]` | `[-5,-5,-5]` / `[5,5,5]` | **`100.0000`** | **No** | **`404`** |
| `two_cubes_insertion_reversed` | `[110.0, 10.0, 10.0]` | `[10.0, 10.0, 10.0]` | `[-5,-5,-5]` / `[5,5,5]` | **`100.0000`** | **No** | **`404`** |
| `block_20x10x5_rz_90deg` | `[10.0, 20.0, 5.0]` | `[20.0, 10.0, 5.0]` | `[-10,-5,-2.5]` / `[10,5,2.5]` | **`10.0000`** | **No** | **`404`** |
| `block_20x10x5_ry_90deg` | `[5.0, 10.0, 20.0]` | `[20.0, 10.0, 5.0]` | `[-10,-5,-2.5]` / `[10,5,2.5]` | **`15.0000`** | **No** | **`404`** |
| `block_20x10x5_rx_90deg` | `[20.0, 5.0, 10.0]` | `[20.0, 10.0, 5.0]` | `[-10,-5,-2.5]` / `[10,5,2.5]` | **`5.0000`** | **No** | **`404`** |
| `block_20x10x5_rz_90deg_translated` | `[10.0, 20.0, 5.0]` | `[20.0, 10.0, 5.0]` | `[-10,-5,-2.5]` / `[10,5,2.5]` | **`35.0000`** | **No** | **`404`** |
| `linear_pattern_4_cubes_dx25` | `[85.0, 10.0, 10.0]` | `[10.0, 10.0, 10.0]` | `[-5,-5,-5]` / `[5,5,5]` | **`75.0000`** | **No** | **`404`** |
| `polar_pattern_4_blocks_r40` | `[100.0, 100.0, 5.0]` | `[20.0, 10.0, 5.0]` | `[-10,-5,-2.5]` / `[10,5,2.5]` | **`90.0000`** | **No** | **`404`** |
| `nested_assembly_rotated_rz_90deg` | `[10.0, 110.0, 10.0]` | `[110.0, 10.0, 10.0]` | `[-5,-5,-5]` / `[105,5,5]` | **`120.0000`** | **No** | **`404`** |

### 6.3 Meaningful Failure 2 — Zero-Dependency Oracle Sensitivity Controls

Built-in broken transform modes verify that `bounds.py` fails loudly (exit **`1`**) without requiring any third-party packages:
- `--target f05-local-bug` (`PASS=3 FAIL=26`, exit `1`): detects `100.0000 mm` X-error + `16` corner-inclusion violations on two cubes, and `10.0000 mm` error + `16` corner-inclusion violations on the 90° Z-rotated `20 × 10 × 5 mm` block.
- `--target wrong-euler` (`PASS=25 FAIL=4`, exit `1`): detects `7.3378 mm` Z-size error on `block_20x10x5_compound_euler_30_45_60` (`13.4017 mm` vs. `20.7395 mm`) and `14.8205 mm` error on `polar_tilted_rx90_start30`.
- `--target wrong-tr` (`PASS=19 FAIL=10`, exit `1`): detects `45.0000 mm` translation-frame error on `block_20x10x5_rz_90deg_translated` (center shifted to `(15, 30, 7)` instead of `(30, -15, 7)`) and `80.0000 mm` error on `polar_pattern_4_blocks_r40`.

### 6.4 Meaningful Failure 3 — Malformed HTTP Input Controls on PR #48 (`86967f4b9`)

| Input sent to PR #48 (`86967f4b9`) | Expected HTTP | Observed HTTP | Status |
|---|---:|---:|---|
| `POST /cad/assembly-bounds` with `items: []` | `422` | **`422`** | **PASS** |
| `POST /cad/assembly-bounds` with `BoxSpec(length=0)` | `422` | **`422`** | **PASS** |
| `POST /cad/assembly-report` with `BoxSpec(length=-5)` | `422` | **`422`** | **PASS** |
| `POST /cad/assembly-bounds` with `ItemPattern(count=1)` | `422` | **`422`** | **PASS** |
| `POST /cad/assembly-bounds` with `17 × 64 = 1088 > 1024` expanded items | `422` | **`422`** | **PASS** |
| `POST /cad/assembly-bounds` with non-finite `AssemblyItem.x = Infinity` | `422` | **`500`** (`ValueError: Out of range float values are not JSON compliant`) | **AUDIT_WARN** (`FAIL` under `--strict-audit`, exit `1`) |

---

## 7. F05 Closure Coverage & Secondary Audit Findings on PR #48 (`86967f4b9`)

| F05 Close Criterion (`docs/engineering/DEFECTS.md`) | PR #48 (`86967f4b9`) Result | Notes |
|---|---|---|
| Each transformed part lies inside reported world-space bounds | **PASS** | Verified across all 14 fixtures (per-item and system bounds, 8-corner inclusion invariant, and STL vertices) |
| Two 10 mm cubes at `x = 0` and `100 mm` → `x = -5…105 mm`, width `110 mm` | **PASS** | Exact `0.000000 mm` error across `/cad/assembly-report`, `/cad/assembly-bounds`, STL, and C++ `WorldBounds.hpp`; order-invariant on reversal |
| Rotated non-cubic part (`20 × 10 × 5 mm` at 90°) | **PASS** | Exact `10 × 20 × 5` (`rz=90°`), `5 × 10 × 20` (`ry=90°`), `20 × 5 × 10` (`rx=90°`), `local_size_mm=[20,10,5]` preserved, volume `1000.0 mm³` |
| Repeated pattern (linear & polar) | **PASS** | 4-cube linear (`85 × 10 × 10 mm`) and 4-block polar (`100 × 100 × 5 mm` + tilted `rx=90°, start=30°`) all match 8-corner oracle |
| Single part at origin | **PASS** | Exact `[-5,-5,-5]..[5,5,5] mm`, size `[10,10,10] mm` |
| Show corrected dimensions in dashboard assembly report | **PARTIAL / UNAVAILABLE LIVE** | `webui/src/components/CadWorkbench.tsx:2123-2157` renders `asmBom.system.bounds` and per-item `world_bounds`/`local_size_mm`, **but** checked-in `webui/dist/index.html` (`13de1f73a`) omits it, and live Playwright browser verification is unavailable in this sandbox |

### Proposed Outside-Scope Diffs (not applied; outside `handoff/1.021/`)

1. **Reject non-finite placement/pattern floats at schema boundary (`cad_service/main.py`):**

```diff
--- a/cad_service/main.py
+++ b/cad_service/main.py
@@ -257,17 +257,18 @@
+FiniteFloat = Annotated[float, Field(allow_inf_nan=False)]
+NonNegativeFiniteMM = Annotated[float, Field(ge=0.0, allow_inf_nan=False)]
+
 class ItemPattern(BaseModel):
     mode: Literal["polar", "linear"] = "polar"
     count: int = Field(2, ge=2, le=64)
-    radius: float = Field(0.0, ge=0)
-    start_deg: float = 0.0
-    dx: float = 0.0
-    dy: float = 0.0
-    dz: float = 0.0
+    radius: NonNegativeFiniteMM = 0.0
+    start_deg: FiniteFloat = 0.0
+    dx: FiniteFloat = 0.0
+    dy: FiniteFloat = 0.0
+    dz: FiniteFloat = 0.0
 
 class AssemblyItem(BaseModel):
     label: str = ""
     spec: "Spec"
-    x: float = 0.0
-    y: float = 0.0
-    z: float = 0.0
-    rx: float = 0.0  # deg
-    ry: float = 0.0
-    rz: float = 0.0
+    x: FiniteFloat = 0.0
+    y: FiniteFloat = 0.0
+    z: FiniteFloat = 0.0
+    rx: FiniteFloat = 0.0  # deg
+    ry: FiniteFloat = 0.0
+    rz: FiniteFloat = 0.0
```

2. **Rebuild checked-in `webui/dist/` bundle** (or stop serving stale `webui/dist/index.html` from source checkouts without running `npm --prefix webui run build`) so `webui/backend/server.js:2738` serves the updated `CadWorkbench.tsx` world-bounds view out of the box.
3. **Wire `src/Assembly/WorldBounds.hpp` into native assembly/interference producers** (`src/Assembly/InterferenceCheck.cpp` / assembly builders) if native C++ clash broad-phase relies on world-space `PartInstance::BoundingBox`.

---

## 8. Unavailable Checks

| Check | Status | Reason & Compensation |
|---|---|---|
| Exact B-Rep kernel (`cadquery` / `OCP` / OpenCascade + STEP round-trip) | **UNAVAILABLE** | Not installed in sandbox (`libGL.so.1` / `cadquery-ocp` absent); live service checks ran on the mesh-only fallback (`manifold3d 3.5.5` + `trimesh 5.2.2`, `STEP_CAPABLE=False`). |
| Live browser rendering of dashboard assembly report (`CadWorkbench.tsx`) | **UNAVAILABLE** | Playwright / headless Chromium not installed in sandbox; verified statically in `CadWorkbench.tsx` and audited against checked-in `webui/dist/index.html`. |
| Host `cmake` / `ctest` runner (`tests/assembly_bounds/CMakeLists.txt`) | **UNAVAILABLE** | `cmake` and `ctest` binaries are not installed on host; compensated by compiling an independent C++20 driver directly against `src/Assembly/WorldBounds.hpp` with `g++ -std=c++20 -O2 -Wall -Wextra`. |
| Host system Python live FastAPI checks (without venv) | **UNAVAILABLE** | System `/usr/bin/python3` lacks `fastapi`/`numpy`/`trimesh`/`manifold3d`/`shapely`/`httpx`; running `python3 -B handoff/1.021/bounds.py` reports `UNAVAILABLE=4` cleanly while running all 49 stdlib + C++20 + static checks; compensated via ephemeral `/tmp` mesh venv matching pinned `cad_service/requirements-mesh.txt` and live `uvicorn` `--url`. |
