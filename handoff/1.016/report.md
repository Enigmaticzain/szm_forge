# SZM Forge 1.016 — Independent F15 mass-properties review

**Sandbox run date:** 2026-12-16 (UTC) · **Plan:** `agent_plans/sets/1/1.016.md` · **Plan SHA-256:** `420ce4fe1d73c6b9b8c95bc0428d11a5e4cd2cc517a92f3a271db431ec070407`
**Review role:** P16 CAD kernel engineer, independently repeating the P14 multi-density work requested for Set 2 lock 2.002.
**Scope:** F15 mass properties only — open versus closed 2D profiles, exact OpenCascade and mesh paths, translation/nested placement, two-item aggregation, and legacy drawings without a `closed` field.

## Verdict (scoped, not feature certification)

**PASS on the tested PR #51 head for the requested F15 behavior; recommend owner review for lock 2.002 evidence, not merge or Set 3 unlock.** PR #51 at `0b4b565dff9994015572c969d137a73005969695` passed all **18/18** checks in `handoff/1.016/independent_f15.py` in both exact and genuine mesh-only modes (exit `0`). The same script on unmodified comparison PR #48 at `86967f4b900bfefca1635a841a4810d6dd13e23f` passed its 9 valid controls and failed 9 open-profile checks in each mode (exit `1`).

The meaningful baseline failure is reproducible: #48 implicitly closes the open scalene profile and returns HTTP `200` with a false solid measurement (`22608 mm³`); direct, translated, nested, and both two-item routes do the same, and validated document save writes a document JSON. #51 returns HTTP `422` with no solid measurement fields for every one of those cases, preserves saved bytes on refusal, and still accepts legacy drawings that omit `closed`. #51's submitted regression command also reproduces its published **196 exact / 190 mesh** pass counts.

This is technical evidence for the owner to finish 2.002 (including CI, editor/Save review, and full-service gates). It does not certify the CAD feature, close F15 in the product requirements ledger, unlock Set 3, or approve merging either product PR.

## Deliverables and independence

Only these two files are proposed from this review:

| File | SHA-256 | Role |
|---|---|---|
| `handoff/1.016/independent_f15.py` | `4884d9c2de54162de4420ebe408a52ceb77965972458dd3cb0c9f8b6d2a25633` | Self-contained analytic oracle + 18-check A/B runner; stdlib + pinned CAD service dependencies |
| `handoff/1.016/report.md` | Not embedded (self-referential); recorded in the handoff summary | Evidence, exact commands, measurements, limits |

- **Fresh fixture authored before reading PR #51's test:** timestamp `2026-12-16T06:21:25Z`; pre-read script SHA-256 `bf838cce31f921077b055bf035d2bd8d39ebf7a043d77beaf2e7f26108e883b6`; pre-read JSON SHA-256 `110f3d85a930d07c7865c5e8b91f1ff82cd37dc14f69b640f993793502059fb4`. Only after that file and log existed did this reviewer inspect `tests/test_open_sketch_mass.py` or the product patch. The final runner's exact `Fraction` constants were checked equal to that pre-read JSON (exit `0`).
- The runner is self-contained rather than dependent on `/tmp` pre-read artifacts. It uses a **non-rectangular acute scalene triangle** `[[13,-7],[101,11],[37,55]] mm`, height `9 mm`, aluminum `2700 kg/m³`, fractional XY and nested placements, and a second translated triangle with height `4 mm` and steel `7850 kg/m³`. It includes reversed winding, deliberate negative detector controls, backend identity, and source-cleanliness guards.
- **Worktree isolation:** control checkout was used only for plan commands and handoff files. Products were tested in detached worktrees `/tmp/szm-forge-1.016-pr51` and `/tmp/szm-forge-1.016-pr48`. No product branch, `main`, CI workflow, or shared agent file was edited. No shared diff is needed for #51; no new shared fix is proposed.
- For the submitted-test baseline only, PR #51's `tests/test_open_sketch_mass.py` (unchanged blob `67a0cf33f9e92a06f609e9fc99690d315c7b11e0`) was copied into the disposable #48 worktree because the file is new in #51. #48 `cad_service/` was not changed for that run. The independent runner enforces `git status --porcelain -- cad_service` empty in both products. After preserving the submitted-test baseline logs, the copied test was removed; both complete worktrees had empty `git status --porcelain` for the final 18-check runs.

## Provenance and PR drift

| Item | Pinned / tested | Live head rechecked at report time | Drift |
|---|---|---|---|
| PR #51 (`codex/p13-02-016-open-sketch-guard`) | `0b4b565dff9994015572c969d137a73005969695` | same; OPEN draft; updated `2026-12-14T05:12:21Z` | **None** |
| PR #48 (`codex/p13-01-017-cad-documents`) | `86967f4b900bfefca1635a841a4810d6dd13e23f` | same; OPEN draft; updated `2026-12-14T01:36:37Z` | **None** |
| `origin/main` | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | same after `git fetch origin main` | None |

`git merge-base --is-ancestor <PR48> <PR51>` succeeds (exit `0`). GitHub lists #51 as a single-commit PR based on #48, changing only `cad_service/main.py` and `tests/test_open_sketch_mass.py` (`+152 / -26`). All #51 product conclusions below apply strictly to `0b4b565d…`, and #48 conclusions to `86967f4b…`.

Product file identity:

| Product | `cad_service/main.py` Git blob | SHA-256 |
|---|---|---|
| #48 | `0c62e26f54f62c28eb67094e9467398a70a1e36e` | `118a6e0f6ecc7f0849e3a153567932a8442b80ab32c21f24a6e9a367f42997a9` |
| #51 | `a4a96740a5f76c4ff19375b22a5082b6692d06ab` | `e98cd0f7c36dd5607a34366662716bbd80030b5feb1c030127a07e59306ae3b4` |

## Environment, exact-backend proof, and host disclosure

- Host: Linux `6.1.158+`, x86_64, glibc 2.36, Python `3.11.2`; single-thread `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`.
- Exact venv installed PR #51's `cad_service/requirements.txt` + `requirements-test.txt` (`pytest 9.2.0`): CadQuery `2.8.0`, `cadquery-ocp 7.9.3.1.1` (OCCT runtime `7.9.3.1`), FastAPI `0.165.2`, Starlette `1.10.0`, `httpx2 2.18.1`, trimesh `5.2.2`, manifold3d `3.5.5`, NumPy `2.4.6`, Shapely `2.2.0`.
- Mesh venv installed `cad_service/requirements-mesh.txt` + `httpx2==2.18.1` + `pytest==9.2.0`, deliberately **without CadQuery/OCP**. Product-selected kernel was `manifold`, `STEP_CAPABLE=false`. Asking this runner for `--backend exact` in that venv exits `2` (`OpenCascade did not load`), proving mesh fallback cannot be counted as an exact pass.
- **Host gap and temporary workaround (host-only, no product code changed):** OCP initially failed `ImportError: libGL.so.1`. Debian apt mirrors were outside the sandbox allowlist. Following the prior P16 recipe (`docs/reports/ROADMAP_2026-12-07_PLAN_02_016.md` at `df860764cf11a3f90f653063d2d8b7bb8fb3d56a`), a temporary libglvnd `1.7.0` loader was built under `/tmp/szm-forge-1.016-glbuild`, and exact commands set `LD_LIBRARY_PATH=/tmp/szm-forge-1.016-glbuild/src/GL`. The tree links its build-tree GLdispatch/GLX and the host's `libX11.so.6`/`libXext.so.6` (host X11 exports `XInitThreads` and `XLockDisplay`; temporary `XlibConf.h` sets `XTHREADS=1`, `XUSE_MTSAFE_API=1`). This is an environment adapter, not shipped project code or evidence that Ubuntu CI has the same missing library.
- Download provenance (allowed GitHub/PyPI only): NVIDIA/libglvnd `v1.7.0` archive SHA-256 `073e7292788d4d3eeb45ea6c7bdcce9bfdb3b3eef8d7dbd47f2f30dce046ef98`; xorgproto immutable commit `f61f9a3ee1aa77ebcc67730cda9bfde88e4e9c5f` fetched from surviving mirror `Unilang/xorg-xorgproto` (archive `d15b1d6980ddd0a47f18473b2d1460a3cb4d20c979a7828cad02515fe3370426`); `mirror/libX11` `ff8706a5eae25b8bafce300527079f68a201d27f` (archive `c6e1ed2a906fb9f5abedb9c9c8ef7352fbe62ab67097c60e83f37cd989957489`); `freedesktop-unofficial-mirror/xorg__lib__libXext` `efdcbb7634501e1117d422636a0a75d7ea84b16b` (archive `59ab8d117a42cbe615ecf526dc518fb4247c8c959742216834e8a94d3e3e540c`). Build tools: meson `1.12.1`, ninja `1.13.2`, pkgconf `3.0.7.post0`.
- Exact qualification (`PYTHONPATH=. python -m cad_service.capability`, exit `0`) selected `opencascade` / `exact_brep`, STEP capable. Its 10 mm cube reported `999.9999999999998 mm³` (error `2.274e-13 mm³`), area `599.9999999999999 mm²`; the `15426`-byte STEP export reopened through independent `STEPControl_Reader` + `BRepGProp.VolumeProperties` with the same error and one transferred root. Every exact run below also asserts response `geometry_representation=exact_brep`, `measurement_method=OpenCascade_GProp`, `exact=true` on exact routes.
- Temporary disk footprint (not checked into Git): exact venv `1.9 GB`, mesh venv `149 MB`, GL build `12 MB`, GL sources `34 MB`. These are environment sizes, not a measured product RAM/startup budget.
- **Cloud jobs / quota:** none started; no paid APIs, cloud compute, model downloads, or external datasets used.

## Analytic oracle, units, and tolerances

For CCW vertices `(13,-7), (101,11), (37,55)` mm:

- Shoelace area `A = |det((88,18),(24,62))| / 2 = (88×62 - 24×18)/2 = 2512 mm²`.
- Base volume `V = A h = 2512×9 = 22608 mm³`; exact mass `m = ρ·(V×10⁻⁹ m³/mm³) = 0.0610416 kg`.
- Base centroid `(151/3, 59/3, 9/2) mm = (50.333333…, 19.666666…, 4.5) mm`.
- Prism surface area is `2A + perimeter×h`; its three unequal side lengths use `math.hypot` (and `math.fsum` in the final runner). Only irrational square roots/area use floating point; volume, mass, centroids, and bounds use exact `Fraction` arithmetic.

| Profile / aggregate | Expected volume `mm³` | Expected area `mm²` | Expected mass `kg` | Expected centroid `mm` | Expected AABB min → max `mm` |
|---|---:|---:|---:|---|---|
| Base, CCW, `h=9`, Al | 22608 | 7129.739703815403 | 0.0610416 | (50.333333…, 19.666667…, 4.5) | (13,−7,0) → (101,55,9) |
| Reversed winding | 22608 | same | 0.0610416 | same | same |
| XY translated by (137.25, −84.5) | 22608 | same | 0.0610416 | (2251/12, −389/6, 9/2) = (187.583333…, −64.833333…, 4.5) | (150.25,−91.5,0) → (238.25,−29.5,9) |
| Nested placement (translate XY 13.25, −14.75; `z=13.75`) | 22608 | same | 0.0610416 | (63.583333…, 4.916666…, 18.25) | (26.25,−21.75,13.75) → (114.25,40.25,22.75) |
| Second item: translated, `h=4`, steel | 10048 | 5959.884312806846 | 0.0788768 | (187.583333…, −64.833333…, 2) | (150.25,−91.5,0) → (238.25,−29.5,4) |
| Two items on `/cad/mass-properties`, common Al density | 32656 | 13089.624016622249 | 0.0881712 | (92.5641025641…, −6.333333…, 3.7307692308…) | (13,−91.5,0) → (238.25,55,9) |
| Two items on `/cad/assembly-report`, per-item Al + steel | 32656 | 13089.624016622249 (sum of item areas) | `87449/625000 = 0.1399184` | `(426793/3342, −46736/1671, 3443/1114)` = (127.7058647516…, −27.9688809096…, 3.0906642729…) | same |

The two multi-item APIs have different contracts: `/cad/mass-properties` accepts one common density (default `2700 kg/m³`) and concatenates meshes even on an OCP host; `/cad/assembly-report` uses each item's material/density and measures exact B-Reps per item on an OCP host. Both sum volumes **without overlap correction**; this review's two items do not overlap.

**Tolerances actually enforced by the final runner:** quantities carry `mm`, `mm²`, `mm³`, `kg`. Each comparison uses `error <= max(abs_floor, rel_floor×|expected|)`:

| Measurement mode | Quantity kind | Absolute floor | Relative floor |
|---|---|---:|---:|
| exact | volume / area / position (including bounds) | `1e-6` (`mm³` / `mm²` / `mm`) | `1e-9` |
| exact | mass | `1e-9 kg` | `1e-9` |
| mesh | volume / area | `1e-3` (`mm³` / `mm²`) | `1e-8` |
| mesh | position (including bounds) | `1e-4 mm` | `1e-8` |
| mesh | mass | `1e-6 kg` | `1e-8` |

Bounds use the same position tolerance; there is no separate hidden AABB allowance. The pre-read script recorded tighter provisional numeric floors before route serialization was inspected. Before executing the product matrix, the final runner adopted the quantization-aware floors above (exact volume/area/positions 6 decimals and mass 9; mesh volume/area/positions 4 decimals and mass 6, with conservative volume/area ceilings). **No analytic expected value changed, and the categorical open contract was never relaxed:** HTTP **422** plus recursive absence of solid measurements/payload. Synthetic leaks containing volume, bounds, COM, and a solid payload must all be caught by the detector control.

Largest closed-measurement error/tolerance pairs across #51 and #48 passing controls, grouped by each comparison's recorded `measurement_mode` (the common-density multi-item route is `mesh` even on an exact host):

| Quantity | Exact max error / tolerance | Mesh max error / tolerance |
|---|---|---|
| Volume | `0 / 2.2608e-5 mm³` | `0 / 1e-3 mm³` |
| Area | `1.846e-7 / 7.12974e-6 mm²` | `1.662225e-5 / 1e-3 mm²` |
| Centroid | `3.333333e-7 / 1e-6 mm` | `3.333333e-5 / 1e-4 mm` |
| Mass | `1.388e-17 / 1e-9 kg` (floating-point noise) | `4.0e-7 / 1e-6 kg` |

## Exact commands and exit codes

Plan/control commands (control checkout, both exit `0`):

```bash
python3 agent_plans/plan.py --prompt 1.016
python3 agent_plans/forge_dev.py doctor
```

Independent 18-check matrix (all four runs use the identical runner SHA above; JSON and console logs were saved under `/tmp/szm-forge-1.016-logs/independent-<pr>-<backend>.{json,log}`):

```bash
# Substitute PRODUCT=/tmp/szm-forge-1.016-pr48 SHA=86967f4b900bfefca1635a841a4810d6dd13e23f for baseline.
LD_LIBRARY_PATH=/tmp/szm-forge-1.016-glbuild/src/GL OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /tmp/szm-forge-1.016-venv-exact/bin/python -B handoff/1.016/independent_f15.py \
  --product-root /tmp/szm-forge-1.016-pr51 --expected-sha 0b4b565dff9994015572c969d137a73005969695 \
  --backend exact --output /tmp/szm-forge-1.016-logs/independent-pr51-exact.json

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /tmp/szm-forge-1.016-venv-mesh/bin/python -B handoff/1.016/independent_f15.py \
  --product-root /tmp/szm-forge-1.016-pr51 --expected-sha 0b4b565dff9994015572c969d137a73005969695 \
  --backend mesh --output /tmp/szm-forge-1.016-logs/independent-pr51-mesh.json
```

| Command | Product | Exact | Mesh |
|---|---|---:|---:|
| Independent runner | #51 `0b4b565d…` | **18/18 PASS**, 2.81 s, **exit 0** | **18/18 PASS**, 0.68 s, **exit 0** |
| Independent runner | #48 `86967f4b…` | **9 PASS / 9 FAIL**, 2.94 s, **exit 1** | **9 PASS / 9 FAIL**, 0.71 s, **exit 1** |
| `pytest -B -p no:cacheprovider -q -rs tests/test_open_sketch_mass.py` (from product root, `PYTHONPATH=.`) | #51 | **6 passed**, 2.74 s, **exit 0** | **6 passed**, 0.51 s, **exit 0** |
| Same submitted test copied unchanged into #48 | #48 | **5 failed, 1 passed**, 2.82 s, **exit 1** | **5 failed, 1 passed**, 0.63 s, **exit 1** |
| Six-file regression below | #51 | **196 passed + 13 subtests**, 8.48 s, **exit 0** | **190 passed + 8 subtests, 6 skipped**, 4 Shapely deprecation warnings, 4.76 s, **exit 0** |

#51 regression command (run from `/tmp/szm-forge-1.016-pr51`, with the same venv/PYTHONPATH/thread/GL settings by mode):

```bash
# Exact run as executed (from /tmp/szm-forge-1.016-pr51):
LD_LIBRARY_PATH=/tmp/szm-forge-1.016-glbuild/src/GL PYTHONPATH=. \
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /tmp/szm-forge-1.016-venv-exact/bin/python -B -m pytest -p no:cacheprovider -q -rs \
  tests/test_open_sketch_mass.py tests/test_cad_mass_properties.py \
  tests/test_plate_extrusion.py tests/test_cad_document_persistence.py \
  tests/test_cad_service_contract.py tests/test_sketch_plate_013.py

# Mesh run as executed (same directory and test list, no GL loader):
PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  /tmp/szm-forge-1.016-venv-mesh/bin/python -B -m pytest -p no:cacheprovider -q -rs \
  tests/test_open_sketch_mass.py tests/test_cad_mass_properties.py \
  tests/test_plate_extrusion.py tests/test_cad_document_persistence.py \
  tests/test_cad_service_contract.py tests/test_sketch_plate_013.py
```

An initial attempt at only that six-file command exited `2` at collection because this reviewer's sparse worktree omitted existing `cad_kernel/`; `git sparse-checkout add cad_kernel` restored the tracked package, and the table records the complete rerun. No product or test source was modified to fix it.

## Independent observations — passing controls and expected versus measured

Representative #51 values (the same closed values also passed on #48). Single-item `/cad/mass-properties` returns and is checked for `surface_area_mm2` in both modes; multi-item area is checked on `/cad/mass-properties`. `/cad/assembly-report` is checked for per-item volume/mass/world COM plus total volume/mass/system COM; its area entry in the oracle table is an analytic reference sum, not a response assertion.

| Case | Exact measured | Mesh measured | Result |
|---|---|---|---|
| Base closed scalene volume / mass | `22608 mm³`, `0.0610416 kg` | `22608 mm³`, `0.061042 kg` (quantized; within `4e-7 kg`) | PASS both |
| Base closed area / centroid | `7129.739704 mm²`, `(50.333333,19.666667,4.5) mm` | `7129.7397 mm²`, `(50.3333,19.6667,4.5) mm` | PASS both |
| Reversed CCW → CW winding | same positive volume/mass/centroid | same positive volume/mass/centroid | PASS both |
| Fractional XY translation | `22608 mm³`; centroid `(187.583333,-64.833333,4.5) mm` | `22608 mm³`; centroid `(187.5833,-64.8333,4.5) mm` | PASS both; volume/area unchanged |
| Nested XY + `z=13.75` placement | `22608 mm³`; centroid `(63.583333,4.916667,18.25) mm` | `22608 mm³`; centroid `(63.5833,4.9167,18.25) mm` | PASS both |
| Two items, `/cad/mass-properties`, common Al | mesh route on OCP too: `32656 mm³`, `13089.624 mm²`, `0.088171 kg`, COM `(92.5641,-6.3333,3.7308) mm` | same mesh values | PASS both vs mesh contract oracle |
| Two items, `/cad/assembly-report`, Al + steel | exact B-Rep: `32656 mm³`, `0.1399184 kg`, COM `(127.7058644183,-27.9688805763,3.0906642729) mm` | mesh: `32656 mm³`, `0.1399184 kg`, COM `(127.7058647516,-27.9688809096,3.0906642729) mm` | PASS both vs exact rational oracle |
| Legacy open read + existing editor `/cad/documents/{id}/extrusion` | document read `200`; editor extrude `422` | document read `200`; editor extrude `422` | PASS on #48 and #51 (existing editor behavior) |
| Legacy closed without `closed` key | defaults to closed; `22608 mm³` | defaults to closed; `22608 mm³` | PASS on #48 and #51 |
| Negative controls in runner | wrong expected volume rejected; synthetic leaked `volume_mm3` rejected | same | PASS |

Additional #51 independent persistence results: open validated save returns `422 geometry_build_failed` and writes **zero** JSON files; saved open measurement returns `422` and leaves both document JSON and lock SHA-256 byte-identical; saved open direct read remains `200` with explicit `closed=false` and no `measurement` field. Successful closed save/reload is separately covered by the passing `test_cad_document_persistence.py` regression suite.

## Reproducible F15 failure on comparison #48 and fix behavior on #51

Every refused #51 response has `detail="open sketch perimeter: close the profile before extrusion"` (wrapped as `geometry_build_failed` for document routes) and HTTP `422`. The runner recursively rejects recognized measurement, volume, mass, COM/centroid, inertia, bounds/bounding-box, solid/mesh, and STEP/STL/OBJ payload keys in error bodies.

| Open input / operation | #48 exact observed | #48 mesh observed | #51 exact + mesh observed |
|---|---|---|---|
| Direct scalene `closed=false` | `200`: `22608 mm³`, `0.0610416 kg`, COM `(50.333333,19.666667,4.5)`, `exact_brep` | `200`: `22608 mm³`, `0.061042 kg`, COM `(50.3333,19.6667,4.5)`, `triangulated_solid` | **422**, no solid fields |
| Direct fractional XY translation, `closed=false` | `200`: `22608 mm³`; COM `(187.583333,-64.833333,4.5)` | `200`: `22608 mm³`; COM `(187.5833,-64.8333,4.5)` | **422**, no solid fields |
| Nested placement, `closed=false` | `200`: `22608 mm³`; COM `(63.583333,4.916667,18.25)` | `200`: `22608 mm³`; COM `(63.5833,4.9167,18.25)` | **422**, no solid fields |
| Two items, open first / open second, `/cad/mass-properties` | both orders `200`: `32656 mm³`, common-density mass `0.088171 kg`, false solid | same false `200` both orders | **422** both orders, no solid fields |
| Two items, open first / open second, `/cad/assembly-report` | both orders `200`: `32656 mm³`, `0.1399184 kg`, exact system COM, false solids | both orders `200`: same total/mass, mesh system COM | **422** both orders, no solid fields |
| Saved open document → measure | `200` false measurement **and rewrites document JSON** (`updated_at` stamp), SHA-256 changes | same false measurement **and JSON byte change** | **422**, document JSON + lock SHA-256 unchanged |
| Validated save of open document | `201`, revision 1, document JSON exists | `201`, revision 1, document JSON exists | **422**, zero JSON files written |

This is the concrete F15 defect: an open perimeter was silently treated as a closed prism, yielding plausible-looking mass and COM. #51's `_require_closed_profile()` validates `SketchSpec.closed is True` before either builder's implicit closure (`Polygon(outline)` or `cq.Workplane(...).polyline(...).close()`), and extrusion validation reuses that guard. Legacy `None` remains readable as closed rather than rejected by the new open guard.

## F15 coverage map and residual limits

| F15 / plan requirement | Evidence |
|---|---|
| Open must not report volume/mass/COM; status 422 | Direct/translated/nested + both multi-item routes in both item orders, exact and mesh, 18-check runner; submitted 6-test parity |
| Closed profiles still measure | Fresh scalene, reversed winding, fractional translation, nested placement, legacy missing-`closed` document |
| Exact and mesh paths | OCP `7.9.3.1` exact B-Rep asserted; separate no-OCP manifold/trimesh venv asserted; exact request in mesh venv exits 2 |
| Multi-item open and closed | `/cad/mass-properties` and `/cad/assembly-report`; distinct common-density vs per-item-density oracles |
| Legacy documents | Open remains readable and editor extrusion still refuses on both products; saved open measurement refuses without rewrite on #51; closed legacy defaults still measure; validated open save writes no JSON |
| PR pin / fresh fixture / independent runner | SHA and pre-read timestamp/hashes above; zero drift at report time |
| Regression scope | #51 six-file suite: 196 exact / 190 mesh, reproducing author's counts independently |

**Unavailable or deliberately not run (none blocks the scoped F15 conclusion):**

1. **SciPy-dependent mesh tests were not installed/run on this Python 3.11 host:** unchanged `requirements-mesh-test.txt` pins `scipy==1.18.1`, which has no Python 3.11 distribution on PyPI. The focused mesh runtime installed `requirements-mesh.txt` + `httpx2==2.18.1` + `pytest==9.2.0`, which covers every test in the six-file command. Mesh mode's 6 skips are explicitly CadQuery/OCCT-only tests; exact mode runs them (0 skips).
2. **No real Ubuntu CI run, browser/editor click-through, or UI Save E2E was performed here.** Those belong to the #51 checks and lock 2.002 UI evidence. Mesh response contracts and document routes were tested in-process with Starlette `TestClient`.
3. **No downstream feature work:** no shell/offset/FEM/STEP schema expansion, clash overlap subtraction, or Set 3 work was started. The two-item check is non-overlapping aggregation only.
4. The temporary host GL loader is not a repository/CI dependency fix; Ubuntu CI's own environment and #51 GitHub checks must independently remain green before owner acceptance.

**Handoff recommendation to 2.002 owner:** use #51 `0b4b565dff9994015572c969d137a73005969695` as the technical F15 fix candidate, verify live head again and require its CI plus editor/Save evidence before merging into #48 and closing lock 2.002. Keep PR #48's behavior documented as the reproducible baseline defect, not an accepted fallback.
