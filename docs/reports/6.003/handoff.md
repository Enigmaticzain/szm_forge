# 6.003 Handoff — Inspect a Bolt in an Editable Axial Section

- **Task**: `6.003` · Set 6 · Fastener geometry engineer · Origin: `SECTION` · Inputs: `5.001`
- **Branch**: `arena/bf934dfd-szm-forge`
- **Base commit (`main`)**: `1210168c92e41c690a2d3568bb72335bcbf074e5`
- **Tested product candidate**: `999b7a9db195b078de492828cf5419fbb72f895f` (via detached worktree, subsequently removed; `cad_service/standard_parts.py` matches `approved_product_sha` `86967f4b900bfefca1635a841a4810d6dd13e23f`)
- **Related PR/branch checks**:
  - `3.003` (`24e533db4:handoff/3.003/candidate.patch`) — overlaid cleanly on `999b7a9db` + `6.003` with zero conflicts (`5` Vitest files, `30/30` tests passed, `tsc --noEmit` exit `0`).
  - `5.001` (`1d80cf992`, PR `#76`, all 7 GitHub checks `SUCCESS`; `assembly_report.py` already shares `sha256(item.spec.model_dump(mode="json"))` on `999b7a9db`) — `hex_bolt` `geometry_revision` unchanged when `thread_section` is attached (`6be5ebaeda92dbb824e19c55186c16a27eb3d8b1e92789ae11437029b0d0f494` for `M8×40` RH).
- **Runtime capability**: `KERNEL=manifold`, `STEP_CAPABLE=False` (`libGL.so.1` absent via `ctypes.CDLL`, so `cadquery-ocp` exact B-Rep cannot load in this sandbox). No mesh is presented as exact B-Rep.

---

## 1. Summary of Working Change

1. **`cad_service/standard_parts.py`** (strictly inside reserved scope):
   - Extracted shared `_helix_phase_sign(left_hand)` (`+1` RH, `-1` LH) and `_helix_turn_center_z(turn_index, pitch, angle_deg, left_hand)` so `_helical_sweep` and axial-section sampling use the exact same helix convention.
   - Fixed **F04** on `main` (`1210168c9`): `_helical_sweep` now advances `zc` in `+Z` for both hands, negates `theta` via `_helix_phase_sign(left_hand)`, and flips face winding when `left_hand=True` (already fixed on `86967f4b9`/`999b7a9db`).
   - Added positive/finite and supported coarse/fine metric pitch validation in `thread_diameter_pitch` on `main` (HTTP `422` for `M8x1.001`, `M8x0`, `M8x-1`, `M8xNaN`, `M8xinf`, unknown sizes; normalizes whitespace and Unicode `×` → `x`), matching `86967f4b9`/`999b7a9db`.
   - Added `PROFILE_ANGLE_DEG`, `THREAD_SECTION_SCHEMA = "szm.thread-axial-section/1"`, `THREAD_SECTION_ANGLES_DEG = (0, 45, 90, 135, 180, 225, 270, 315)` (all `spt=16` station multiples), and `left_hand` / `display` / `starts: Literal[1]` support on `ThreadSpec`, `FastenerSpec`, `build_hex_bolt`, `build_shcs`, `build_set_screw`, and `CATALOG["Fasteners"]` (on `999b7a9db`, these spec/catalog fields already exist and are left untouched in `product-999b7a9db.patch`).
   - Added `thread_axial_section(...)` deriving clipped `(z, r)` upper/lower half-plane polylines directly from `_thread_profile` + `_helix_phase_sign` (supports both the 8 default angles and arbitrary finite `angle_deg`), plus:
     - `_measure_axial_slice(...)`: measures pitch, crest positions/spacings, major/minor diameter, depth, included flank angle, crest/root widths, opposite-side offset, and signed crest shift directly from the serialized polyline vertices (never echoing nominal constants).
     - `_measure_mesh_axial_check(...)`: independent cross-check slicing the generated display mesh via `trimesh.intersections.mesh_plane` (pure NumPy, zero `scipy` dependency) at `0°` and `90°`.
     - Deterministic 64-hex SHA-256 `fingerprint` over schema, dimensions, window, angles, and profile samples.
     - Explicit `simplified: True`, `representation` (`helical_simplified` or `simplified_envelope`), `nominal` vs `measured` separation, `disclaimers`, and pinned `cq_warehouse.IsoThread` `reference_comparison` (for external `iso` threads).
   - Attached `computed["thread_section"]` on `thread_solid`, `build_hex_bolt`, `build_shcs`, and `build_set_screw` via the existing `POST /cad/standard-part` route (omitted when `thread="none"`, omitted on `washer`/`hex_nut`).
2. **`tests/test_thread_section.py`**:
   - 20 parametrized pytest checks covering `M8 × 1.25` crest spacing, polyline-vs-label consistency, pitch/profile switches (`M8x1`, `M10x1.25`, `M12 trapezoidal`, `M12 acme`, and clamped-root `M2 trapezoidal`), hand reversal at `45°`/`90°`/`30°` + F04 watertightness, invalid pitch/argument rejections (`422`), `mesh_plane` cross-check, `cq_warehouse` ISO 68-1 delta, `thread="none"` / `display="simplified"` / other fasteners, fingerprint determinism, and `FastenerSpec` revision stability.
   - Runs identically on both `1210168c9` (`main`) and `999b7a9db`.
3. **`new ui/src/components/BodyDesign/ThreadSection.tsx`**:
   - Dismissible axial section inspector calling `POST /api/cad/standard-part` (with `AbortController` + monotonic sequence guard against stale responses; optional `fetcher` / `endpoint` props for standalone embedding).
   - Strictly **zero hard-coded substitute thread geometry**: draws SVG polygons/polylines exclusively from `computed.thread_section.slices`. On loading, HTTP `422`, client `<= 0` rejection, network error, or `coverage="none"`, clears any prior section and renders an honest alert/status without drawing an SVG.
   - Controls: fastener (`hex_bolt`, `shcs`, `threaded_rod`), supported size preset, editable `Major Ø (mm)` & `Pitch (mm)`, `Length (mm)`, `Profile` (`iso`, plus `trapezoidal`/`acme` on `threaded_rod`), `Handedness` (`RH`/`LH`), `Geometry` (`helical`/`simplified`), `Coverage` (`partial`/`full`/`none`), primary & comparison cutting-plane angles (`φ`), and optional `ISO 68-1 d₁` reference line toggle.
   - Displays **Nominal inputs** and **Measured (section samples)** in separate cards, labels `Simplified — not qualified` / `Simplified envelope`, and never renders `proof_load_kN` or `min_uts_load_kN` or claims tolerance/fit ratings.
4. **`new ui/src/components/BodyDesign/ComponentDesignView.tsx`**:
   - Minimal 4-hunk addition: `FASTENER INSPECT` / `THREAD SECTION` button below `DUPLICATE SHAPE` in the left sidebar and `{threadSectionOpen && <ThreadSection onClose={...} />}` overlay. Leaves `Props`, undo history, `parts` state, and the right-hand inspector (`3.003` Part Evidence slot) completely untouched.
5. **`new ui/src/components/BodyDesign/ThreadSection.test.tsx`**:
   - 7 Vitest/RTL tests covering helper formatting/error parsing, `M8×1.25` vertex-count fidelity & load-rating omission, hand reversal across `90°` and `45°`, pitch switch to `M8x1`, invalid pitch rejection (`422` and `<= 0`) with SVG cleared, network failure / `simplified` / `coverage="none"`, and `ComponentDesignView` sidebar entry without mutating `parts`.
6. **`docs/reports/6.003/product-999b7a9db.patch`**:
   - Exact, tested 5-file delta applying cleanly to `999b7a9db195b078de492828cf5419fbb72f895f` (`2,760 insertions, 6 deletions`; reverse-check verified clean).

---

## 2. Skill Actions

- **`szm-feature-reconstruction`**:
  - Audited `_thread_profile`, `_helical_sweep`, and `thread_solid` against model coordinates: `+Z` advances from thread tip (`z=0`) toward shank/head (`z=+length`); radial plane `φ` lies in the XY plane (`+R` along `(cos φ, sin φ)`, `-R` along `φ + 180°`).
  - Checked motion/handedness: RH sweeps `+θ` (CCW viewed from `+Z`), LH sweeps `-θ` (CW viewed from `+Z`). Verified sign reversal shifts crests by `±P/8` at `45°` and `±P/4` at `90°` while keeping axial pitch magnitude `P` unchanged.
  - Checked projected depth and scale: verified Forge's `iso` profile is flat-root (`h = 0.6134*P`, no `R = H/6` fillet), and that `_measure_axial_slice` detects clamped flanks truthfully (e.g. `M2 trapezoidal` measures `23.11°` vs nominal `30.0°`).
- **`anatomy-mechanical-visualization`**:
  - External example files are absent; reused repo-local SVG + Tailwind `forge-*` dark drafting palette (`new ui/src/index.css`).
  - Enforced strictly **isotropic 1:1 scale** (`scale = min(plotW / spanZ, plotH / spanR)`) so 60°/30°/29° flank angles render geometrically true without aspect distortion.
  - Applied layered cut-section styling: solid dark steel fill + diagonal 45° hatch `<pattern>` on the exact closed section polygon, crisp outer contour stroke, dash-dot centerline at `r=0`, root guides, amber dashed comparison-plane overlay, witness-line dimension callouts anchored directly to measured polyline crest/radius coordinates (`P`, `Δz`, `Ø_maj`, `Ø_min`, `α`), coordinate-axis legend, and compact end-view plane indicator with `RH CCW→+Z` / `LH CW→+Z`.
  - Audited SVG text offsets to avoid overlap (`Δz` placed at `oy - 40` above `P` at `oy - 27`; `PAD_L = PAD_R = 78`).

---

## 3. Upstream Source Inspection & Reuse Decision

- **Repository**: `https://github.com/gumyr/cq_warehouse`
- **Pinned revision**: `a57bb7a24762d367d66369f280a24c38a64e73dd`
- **Verified blobs**:
  - `LICENSE` (`d645695673349e3947e8e5ae42332d0ac3164cd7`) — **Apache License 2.0** (Copyright 2021 Gumyr).
  - `src/cq_warehouse/thread.py` (`ea3f309e84a2dd489ff5190fbe7f24c6c2c31903`, matches `REUSE.md`) — `IsoThread` (line 408) defines `h_parameter = (P/2)/tan(30°) = (√3/2)*P`, `min_radius = (d - 2*(5/8)*H)/2`, external `apex_width = P/8`, `root_width = 3*P/4`, `end_finishes=("fade","square")`; `Thread` offsets `root_radius` by `-0.001 mm` external (`+0.001 mm` internal) for OCCT boolean overlap and sweeps via `cq.Wire.makeHelix(..., lefthand=not self.right_hand)`.
  - `src/cq_warehouse/fastener.py` (`a13d6983933784dbfef7695ddc251d337e131a38`, matches `REUSE.md`) — `Screw` (line 1241) exposes `size`, `length`, `fastener_type`, `hand="right"|"left"`, `simple=True`.
- **Decision**: **Reference-only comparison; do not import or vendor.** `cq_warehouse` requires CadQuery/OCCT (unavailable in this mesh-only runtime because `libGL.so.1` is missing), and `6.003` explicitly scopes a simplified generator-derived axial section. Pinned formulas and revision metadata are recorded for independent comparison inside `reference_comparison` and `tests/test_thread_section.py`.

### Independent Comparison: `cq_warehouse.IsoThread` vs Forge `_thread_profile("iso")`

Both share major diameter `d`, `60°` included flank angle, and `apex_width = P/8`. They differ on minor diameter: `cq_warehouse` targets ISO 68-1 basic `d₁ = d - (5/4)*H` (`root_width = 0.75*P`, plus `-0.001 mm` radial OCCT offset in `Thread`), whereas Forge uses flat-root `h = 0.6134*P` (a proxy for ISO external bolt minor `d₃ = d - (17/12)*H` without the `R = H/6` root fillet).

| Size | `P` (mm) | `H` (mm) | `cq_warehouse` `d₁` (mm) | Forge `d_min` (mm) | Forge − `d₁` (mm) | Exact ISO `d₃` (mm) | Forge − `d₃` (mm) | `apex_w` (mm) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M6 × 1.0 | 1.00 | 0.866025 | 4.917468 | 4.773200 | −0.144268 | 4.773131 | +0.000069 | 0.12500 |
| M8 × 1.25 | 1.25 | 1.082532 | 6.646835 | 6.466500 | −0.180335 | 6.466413 | +0.000087 | 0.15625 |
| M8 × 1.0 | 1.00 | 0.866025 | 6.917468 | 6.773200 | −0.144268 | 6.773131 | +0.000069 | 0.12500 |
| M10 × 1.5 | 1.50 | 1.299038 | 8.376202 | 8.159800 | −0.216402 | 8.159696 | +0.000104 | 0.18750 |
| M10 × 1.25 | 1.25 | 1.082532 | 8.646835 | 8.466500 | −0.180335 | 8.466413 | +0.000087 | 0.15625 |

---

## 4. Before / After Values (`1210168c9` vs Candidate)

| Check | Before (`1210168c9`) | After (`arena/bf934dfd-szm-forge`) |
|---|---|---|
| `thread_solid("M8", 10, left_hand=True)` (F04) | Extents `[6.4465, 6.4465, 10.0]` mm, `256` faces (ridge swept into `-Z` and trimmed off) | Extents `[8.0, 8.0, 10.0]` mm, `4608` faces, watertight (`True`) |
| `POST /cad/standard-part` `hex_bolt` `left_hand=True` | Silently dropped; identical `11488` tris to RH | Accepted; RH/LH crest shifts opposite (`+0.3125` vs `−0.3125` mm at `90°`) |
| `POST /cad/standard-part` `M8x1.001` | Accepted `200` on `threaded_rod` (`6182` tris) | Rejected `422`: `unsupported metric pitch 1.001 mm for M8` |
| `POST /cad/standard-part` `M8x0` | `thread_diameter_pitch` returned `(8.0, 0.0)` | Rejected `422`: `thread diameter and pitch must be positive and finite` |
| `computed["thread_section"]` | Absent | Present (`szm.thread-axial-section/1`) on external threaded parts; omitted when `thread="none"` |
| `new ui` fastener axial section entry | None | `THREAD SECTION` button in `ComponentDesignView` opening live SVG inspector |

---

## 5. Clean-Process Live Replay & Fingerprints

Executed two separate clean `uvicorn cad_service.main:app` processes (`ports 18101` and `18102`, `env = {PATH, PYTHONDONTWRITEBYTECODE=1, HOME=/tmp}`) sending real HTTP `POST /cad/standard-part` requests. Both replays matched byte-for-byte (`REPLAY_1_EQUALS_REPLAY_2: True`).

| Case | HTTP | Representation | Measured `P` (mm) | Measured `Ø_maj` / `Ø_min` (mm) | Measured `α` (°) | Shift `0→45°` / `0→90°` (mm) | `mesh_plane` `P` / `sh90` (mm) | Fingerprint (prefix) |
|---|---:|---|---:|---|---:|---|---|---|
| `hex_bolt` `M8` `L=40` RH | 200 | `helical_simplified` | 1.250000 (`[1.25, 1.25, 1.25]`) | 8.0000 / 6.4665 | 59.999964 | +0.15625 / +0.3125 | 1.250001 / +0.312500 | `4aebaf524a4d` |
| `hex_bolt` `M8` `L=40` LH | 200 | `helical_simplified` | 1.250000 (`[1.25, 1.25, 1.25]`) | 8.0000 / 6.4665 | 59.999964 | −0.15625 / −0.3125 | 1.250001 / −0.312501 | `46b15c88f9b6` |
| `hex_bolt` `M8x1` `L=40` RH | 200 | `helical_simplified` | 1.000000 (`[1.0, 1.0, 1.0, 1.0]`) | 8.0000 / 6.7732 | 60.000048 | +0.12500 / +0.2500 | 1.000000 / +0.250000 | `7ce585233028` |
| `hex_bolt` `M10x1.25` `L=40` RH | 200 | `helical_simplified` | 1.250000 (`[1.25, 1.25, 1.25]`) | 10.0000 / 8.4665 | 59.999964 | +0.15625 / +0.3125 | 1.250008 / +0.312501 | `d754848854e8` |
| `threaded_rod` `M12` `trapezoidal` | 200 | `helical_simplified` | 1.750000 (`[1.75, 1.75, 1.75]`) | 12.0000 / 9.7500 | 30.000015 | +0.21875 / +0.4375 | 1.746485 / +0.437504 | `ee15703fd7a9` |
| `threaded_rod` `M12` `acme` | 200 | `helical_simplified` | 1.750000 (`[1.75, 1.75, 1.75]`) | 12.0000 / 10.2500 | 28.999953 | +0.21875 / +0.4375 | 1.750019 / +0.437504 | `dce6e06fd5bc` |
| `threaded_rod` `M2` `trapezoidal` | 200 | `helical_simplified` | 0.400000 (`[0.4, 0.4, 0.4]`) | 2.0000 / 1.1000 | 23.109151 *(clamped)* | +0.05000 / +0.1000 | 0.400000 / +0.100000 | `6fe818792e4e` |
| `hex_bolt` `M8` `display=simplified` | 200 | `simplified_envelope` | — | 8.0000 / — | — | — | — | `a5f0d720c4a8` |
| `hex_bolt` `M8` `thread=none` | 200 | *(omitted)* | — | — | — | — | — | — |
| `hex_bolt` `M8x1.001` | 422 | error | — | — | — | — | — | `unsupported metric pitch 1.001 mm for M8` |
| `hex_bolt` `M8x0` | 422 | error | — | — | — | — | — | `thread diameter and pitch must be positive and finite` |

---

## 6. `5.001` Material / Density Revision Check & Shared-Path Notes

- On `999b7a9db` (`POST /cad/assembly-report`), `M8×40` RH `hex_bolt` resolves `geometry_revision = 6be5ebaeda92dbb824e19c55186c16a27eb3d8b1e92789ae11437029b0d0f494` (verified identical to canonical `sha256` of `FastenerSpec.model_dump(mode="json")`), `bom_row_id = a5014b15cfef7656f092fdf01c16bd5dcfb7c02fce8e867f9ebd59a9db939a59`, `volume_mm3 = 2560.084129`, `mass_kg = 0.020097` at `7850 kg/m³` and `0.020481` at `8000 kg/m³` (with `geometry_revision` unchanged). `M8×40` LH resolves distinct `geometry_revision = 1d1861e3612a5f653f9d929f103504b06ab20b496b7ec05ef150847fba766f27` and matching mass `0.020097 kg`.
- On `999b7a9db`, `part_record.revision` resolves `forge-cad-thread-data-v1:b6dd32f50b80c04799ddc1d8` (RH) and `forge-cad-thread-data-v1:00ab4661c372c835ed461d9a` (LH).
- **Shared paths (not modified)**:
  - `cad_service/main.py`: on `1210168c9` (`main`), `POST /cad/standard-part` filters `req.params` to `entry["params"]` keys, so `starts: 2` sent over HTTP is dropped unless `allowed.add("starts")` is added (already present on `86967f4b9`/`999b7a9db`, which rejects `starts: 2` with `422`). Direct Python calls (`ThreadSpec`, `FastenerSpec`, `thread_solid`, `build_hex_bolt`, `thread_axial_section`) reject `starts != 1` on both trees.
  - `new ui/vite.config.ts`: proxies `/api` → `http://127.0.0.1:8000` (where `webui/backend/server.js` forwards `/api/cad/*` → `/cad/*`), matching `3.003`'s `/api/cad/mass-properties` convention. Standalone `new ui` dev sessions without `webui/backend/server.js` must forward `/api/cad/*` to `cad_service`.

---

## 7. Failure Handling & Limits

- **No substitute geometry**: `ThreadSection.tsx` draws strictly from `computed.thread_section.slices` and clears stale SVG output on every error, client rejection, offline failure, or `thread="none"`.
- **No tolerance/fit/load claims**: section badges and disclaimers clearly mark the profile simplified; `proof_load_kN` and `min_uts_load_kN` are intentionally excluded from the section inspector.
- **Mesh-slice chord faceting**: `mesh_check` slices the triangulated `spt=16` display mesh (`trimesh.intersections.mesh_plane`). For non-integer turn lengths (e.g., `M8×1.25`, `b=22 mm`), the 0° plane crosses slightly off a helical sweep station, yielding chord `Ø_maj = 7.924 mm` vs exact generator profile `8.000 mm`; this is reported honestly rather than hidden.
- **Environment limits**:
  - `libGL.so.1` absent → `STEP_CAPABLE=False`; `test_exact_cube_volume_and_step_round_trip_when_kernel_available` skipped (`1 skipped`).
  - Host Python is `3.11.2`; `requirements-mesh-test.txt` pins `scipy==1.18.1` (requires Python `>=3.12`). All 20 `6.003` tests ran and passed **without** `scipy`. `scipy==1.15.3` was then installed into `/tmp/szm-cad-mesh` (outside the repo) solely to execute `999b7a9db`'s `test_mesh_hand_pitch_and_simplified_display` (`trimesh.Trimesh.body_count`).

---

## 8. Remaining Detailed Profile Work for `15.001`

1. Rounded root fillet (`R = H/6` external, `R = H/8` internal) and true ISO 68-1 / ISO 965-1 basic vs design profile (`d₁` vs `d₃`, `D₁`, `D₂`).
2. Pitch, major, and minor diameter tolerance-class geometry & limits (e.g., `6g`, `6H`, `4g6g`, fundamental deviations `es`/`EI`) and fit-pair clash/clearance verification.
3. Internal thread axial section (nuts, tapped holes) replacing the `0.08 mm` radial mesh-cut allowance (`NUT_DISPLAY_CLEARANCE_MM`).
4. Thread runout, chamfered lead-in, and fade/square end finishes (analogous to `cq_warehouse` `end_finishes`).
5. Exact analytic B-Rep/STEP helical thread export under OCCT (replacing `spt=16` faceted display proxy where `STEP_CAPABLE=True`).
6. Multi-start (`starts > 1`) lead/pitch separation and arbitrary imperial/unified (UN/UNC/UNF) custom pitch support in the UI.
7. Adaptive `spt` station alignment or warning when `trapezoidal` / `acme` root clamping (`0.48*P`) alters the actual flank angle (e.g., `M2 trapezoidal`).
8. Optional standalone `POST /cad/thread-section` endpoint on `cad_service/main.py` if arbitrary interactive angles outside the 8 pre-sampled stations are needed in the UI without rebuilding the 3D bolt mesh.

---

## 9. Resource Footprint (`RESOURCE_BUDGET.md`)

- `/tmp/szm-cad-mesh` (outside repo, Python 3.11.2 venv): `294M` (`fastapi 0.165.2`, `manifold3d 3.5.5`, `numpy 2.4.6`, `shapely 2.2.0`, `trimesh 5.2.2`, `uvicorn 0.55.0`, `mapbox-earcut 2.1.0`, `httpx 0.28.1`, `pytest 8.4.2`, plus `scipy 1.15.3` for `999b7a9db`'s `body_count` test).
- `new ui/node_modules/` (gitignored, `npm ci`, browser downloads skipped): `329M` (264 packages).
- `docs/reports/6.003/`: `~140K` (`product-999b7a9db.patch` + `handoff.md`).
- Detached worktree `/tmp/szm-product-999b7a9db`: removed and pruned (`git worktree remove --force && git worktree prune`).

---

## 10. Changed Files

- `cad_service/standard_parts.py`
- `tests/test_thread_section.py`
- `new ui/src/components/BodyDesign/ComponentDesignView.tsx`
- `new ui/src/components/BodyDesign/ThreadSection.tsx`
- `new ui/src/components/BodyDesign/ThreadSection.test.tsx`
- `docs/reports/6.003/product-999b7a9db.patch`
- `docs/reports/6.003/handoff.md`

---

## 11. Commands & Exit Codes

| Command | Tree | Exit | Result |
|---|---|---:|---|
| `/tmp/szm-cad-mesh/bin/python -B -m pytest tests/test_thread_section.py tests/test_cad_service_contract.py tests/test_server.py -v` *(no scipy)* | `1210168c9` | 0 | `31 passed, 1 warning` (4.72s) |
| `npx vitest run` | `1210168c9` (`new ui`) | 0 | `23 test files, 147 passed` (18.91s) |
| `npx vitest run src/components/BodyDesign/ThreadSection.test.tsx && npx tsc --noEmit && npx vite build` *(after final `ComponentDesignView` edit)* | `1210168c9` (`new ui`) | 0 | `7 passed`, `tsc` clean, `dist/index.html` `12,438.43 kB` *(restored tracked `new ui/dist/index.html` afterward to stay in reserved scope)* |
| Dual clean-process `uvicorn` HTTP replay (`18101` vs `18102`) | `1210168c9` | 0 | `REPLAY_1_EQUALS_REPLAY_2: True` (11/11 cases) |
| `/tmp/szm-cad-mesh/bin/python -B -m pytest tests/test_thread_section.py tests/test_cad_thread_contract.py tests/test_cad_catalog_contract.py tests/test_cad_service_contract.py -v` *(no scipy)* | `999b7a9db` | 1 | `64 passed, 1 skipped, 1 failed` (`test_mesh_hand_pitch_and_simplified_display` missing `scipy`) |
| `pip install "scipy>=1.14,<1.16"` + `pytest ...::test_mesh_hand_pitch_and_simplified_display -v` | `999b7a9db` | 0 | `1 passed` (`scipy 1.15.3`, `pip check` clean) |
| `POST /cad/assembly-report` M8 RH/LH material/density check | `999b7a9db` | 0 | `200`, `geometry_revision` unchanged (`6be5ebaeda...`) |
| `npx vitest run src/components/BodyDesign/ThreadSection.test.tsx && npx tsc --noEmit` | `999b7a9db` + `6.003` | 0 | `7 passed`, `tsc` clean |
| `git apply 3.003/candidate.patch && npx vitest run src/components/BodyDesign/ && npx tsc --noEmit` | `999b7a9db` + `6.003` + `3.003` | 0 | Zero conflicts; `5 files, 30 passed`, `tsc` clean |
| `python3 -B scripts/repo_guard.py --base 1210168c92e41c690a2d3568bb72335bcbf074e5 --head HEAD --scope ...` | `1210168c9..HEAD` | 0 | `7 changed paths, 5 additions, 0 findings` |
