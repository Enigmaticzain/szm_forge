# 1.018 — SI mass and transformed inertia, with F15 regression check

## Result

**Mesh-backend mass properties match the independent oracle on both pinned heads. F15 reproduces on PR #48 and is refused on PR #51. This is evidence only, not certification or acceptance.** The exact OpenCascade/GProp backend could not be exercised in this sandbox; that portion of the requested two-backend comparison remains unavailable.

No product, plan, or owner-record files were changed. Deliverables are limited to `handoff/1.018/mass_oracle.py` and this report. The earlier `handoff/1.007` files were left untouched.

## Revisions, drift, and prior handoffs

- Plan/control revision: `3d753bb174c902f7de9cc3dc02c317d8dab2e944` (`origin/main` at planning time). The initial control checkout's only dirty paths were the untracked `handoff/1.007/placement.test.ts` and `handoff/1.007/report.md` from the prior job; both matched the already-pushed branch blobs and were preserved. No other dirty paths or worktrees existed at start.
- PR #48 comparison product: **`86967f4b900bfefca1635a841a4810d6dd13e23f`**.
- PR #51 F15 review: **`0b4b565dff9994015572c969d137a73005969695`**; its parent is the pinned #48 SHA.
- GitHub reported the same #48 and #51 head SHAs before and after testing. **No review-head drift; no changed paths caused by drift.** The #51 change relative to its #48 parent is confined to `cad_service/main.py` and `tests/test_open_sketch_mass.py`.
- The repository and GitHub PR searches found no earlier `handoff/1.016`, `handoff/1.017`, or `handoff/1.018` submission. The existing product regression `tests/test_cad_mass_properties.py` was inspected and run; it is not used as the independent reference.
- Experiments used separate detached worktrees at each exact SHA. The oracle was copied into the worktrees as an untracked test-only file; it was not added to either product diff.

## Independent SI derivation

The assigned part is a uniform box, centered on its local origin, with `a = 0.100 m`, `b = 0.060 m`, `c = 0.006 m` and input density `rho = 7,850 kg/m^3`.

- Volume: `V = abc = 3.6000000e-5 m^3 = 36,000 mm^3`.
- Total external surface area: `A = 2(ab + ac + bc) = 0.01392 m^2 = 13,920 mm^2`.
- Mass: `m = rho V = 0.2826 kg`.
- Center of mass before placement: `(0, 0, 0) m`.
- Body-axis central inertia is integrated directly from `Ixx = integral rho*(y^2 + z^2) dV` and cyclic permutations; odd cross terms vanish for the centered, uniform box:

  | Component | Expected central inertia |
  | --- | ---: |
  | `Ixx` | `8.5627800e-5 kg*m^2` |
  | `Iyy` | `2.3634780e-4 kg*m^2` |
  | `Izz` | `3.2028000e-4 kg*m^2` |

The placed case translates by **`(23.5, -17.25, 41) mm`** and rotates **`+30 degrees about Z`**. Its expected world center of mass is `(0.0235, -0.01725, 0.041) m`. The API declares `inertia_origin: center_of_mass` and `inertia_axes: world_xyz`, so translation changes the centroid but is not added to the central tensor. The independent reference rotates the tensor as `Rz * I_body * Rz^T`; it also reports a separate parallel-axis tensor about the world origin for frame clarity.

Expected central tensor after rotation, in `kg*m^2`:

```text
[[ 1.2330780000e-4, -6.5263674429e-5,  0.0000000000e+0],
 [-6.5263674429e-5,  1.9866780000e-4,  0.0000000000e+0],
 [ 0.0000000000e+0,  0.0000000000e+0,  3.2028000000e-4]]
```

`mass_oracle.py` implements these calculations using only Python's standard library, independently of the CAD kernel, trimesh, NumPy, or service tolerance metadata. API-comparison tolerances are fixed in the oracle: mesh geometric outputs (`mm^3`, `mm^2`, `mm`) `1e-4` in their reported units, mass `1e-6 kg`, tensor `1e-12 kg*m^2`; exact path, if available, geometric outputs `1e-6` in their reported units, mass `1e-9 kg`, tensor `1e-12 kg*m^2`.

### Exact API inputs

The box request is:

```json
{"spec":{"kind":"box","length":100,"width":60,"height":6},"density_kg_m3":7850}
```

The placed request wraps the same box in one assembly item:

```json
{"spec":{"kind":"assembly","items":[{"label":"analytic-prism","spec":{"kind":"box","length":100,"width":60,"height":6},"x":23.5,"y":-17.25,"z":41,"rx":0,"ry":0,"rz":30}]},"density_kg_m3":7850}
```

The F15 open-profile case is the three-point triangle `[[0,0],[100,0],[100,60]]` mm, `height: 6` mm, `closed: false`, density `7850 kg/m^3`. The positive control is identical except `closed: true`.

## Expected versus measured — mesh fallback

The service returned `measurement_method: mesh_integration`, `geometry_representation: triangulated_solid`, `exact: false` on both heads. Values below were independently checked on both #48 and #51 unless stated otherwise.

| Quantity | Expected | PR #48 measured | PR #51 measured | Result |
| --- | ---: | ---: | ---: | --- |
| Box volume | `36,000 mm^3` (`3.6e-5 m^3`) | `36,000.0 mm^3` | `36,000.0 mm^3` | pass |
| Total surface area | `13,920 mm^2` (`0.01392 m^2`) | `13,920.0 mm^2` | `13,920.0 mm^2` | pass |
| Box mass | `0.2826 kg` | `0.2826 kg` | `0.2826 kg` | pass; zero error at reported precision |
| Centered-box COM | `(0,0,0) mm` | `(0,0,0) mm` | `(0,0,0) mm` | pass |
| Placed-box COM | `(23.5,-17.25,41) mm` | `(23.5,-17.25,41) mm` | `(23.5,-17.25,41) mm` | pass |
| Rotated central inertia | matrix above, `kg*m^2` | `[[1.233078e-4, -6.5263674e-5, 0], [-6.5263674e-5, 1.986678e-4, 0], [0,0,3.2028e-4]]` | same | pass; max absolute error `4.2919533e-13 kg*m^2` |

The centered-box diagonal tensor also matched: `[8.56278e-5, 2.363478e-4, 3.2028e-4] kg*m^2`; maximum absolute error was `5.5e-20 kg*m^2` at displayed precision.

### Density behavior

| Input | Expected | Both mesh heads measured | Result |
| --- | --- | --- | --- |
| Density omitted | Geometry remains measurable; `density_kg_m3: null`; no `mass_kg` or `inertia_kg_m2` | HTTP 200; `volume_mm3: 36000`, `surface_area_mm2: 13920`, `density_kg_m3: null`; mass/inertia omitted | pass |
| Density `0 kg/m^3` | Reject, never return mass/inertia | HTTP 422 validation: density must be greater than zero | pass |

### F15 open-sketch regression and passing control

For the explicitly open triangle, F15 expects HTTP 422 naming the open perimeter, with no volume, mass, or inertia. The same closed triangle is the positive control: expected volume `18,000 mm^3`, mass `0.1413 kg`, total area `7,659.714227 mm^2`, and centroid `(66.666667, 20, 3) mm`.

| Case | Expected | PR #48 `86967f4…` | PR #51 `0b4b565…` |
| --- | --- | --- | --- |
| `closed:false` open triangle | 422; no measurement | **Failure:** HTTP 200, `18,000 mm^3`, `0.1413 kg`, with an implicit closing edge and mass tensor | **Pass:** HTTP 422, `open sketch perimeter: close the profile before extrusion` |
| `closed:true` control | 200; `18,000 mm^3`, `0.1413 kg` | 200; `18,000.0 mm^3`, `0.1413 kg`, area `7,659.7142 mm^2`, COM `(66.6667,20,3) mm` | same; pass |

The #48 result is a meaningful failure on the measurement route: its mesh builder closes the three-point profile despite `closed:false`. PR #51 adds the closure guard and the dedicated open-sketch regression test. This verifies the **mesh route** of that change only; it does not establish exact-kernel parity.

## Commands and exit codes

Commands were run from the repository root unless a worktree is named.

| Command | Exit / result |
| --- | --- |
| `git fetch origin main && python3 -B scripts/plan.py --prompt 1.018` | `0`; issued this single job from current main plan |
| `python3 scripts/forge_dev.py doctor` | `0`; control HEAD `3d753bb174c902f7de9cc3dc02c317d8dab2e944`, branch `arena/57c1b582-szm-forge`, Python `3.11.2`; `g++`, Node and npm available; CMake and CTest unavailable |
| `git ls-remote origin refs/pull/48/head refs/pull/51/head` | `0`; returned the two pinned SHAs |
| `git fetch --no-tags origin refs/pull/48/head:refs/remotes/origin/review-pr48-1.018` | `0` |
| `git fetch --no-tags origin refs/pull/51/head:refs/remotes/origin/review-pr51-1.018` | `0` |
| `git worktree add --detach /tmp/szm-forge-1.018-pr48 86967f4b900bfefca1635a841a4810d6dd13e23f` | `0` |
| `git worktree add --detach /tmp/szm-forge-1.018-pr51 0b4b565dff9994015572c969d137a73005969695` | `0` |
| `mkdir -p handoff/1.018 && cp /home/user/szm_forge/handoff/1.018/mass_oracle.py /tmp/szm-forge-1.018-pr48/handoff/1.018/mass_oracle.py && cp /home/user/szm_forge/handoff/1.018/mass_oracle.py /tmp/szm-forge-1.018-pr51/handoff/1.018/mass_oracle.py` | `0`; temporary oracle copies only |
| `python3 -m venv /tmp/szm-forge-1.018-venv && /tmp/szm-forge-1.018-venv/bin/python -m pip install --disable-pip-version-check --no-cache-dir -r cad_service/requirements-mesh.txt 'httpx==0.27.2' 'pytest==8.3.5'` | `0`; installed mesh runtime/test subset |
| `/tmp/szm-forge-1.018-venv/bin/python -m pip install --disable-pip-version-check --no-cache-dir 'httpx2==2.18.1'` | `0`; used for current Starlette TestClient |
| `/tmp/szm-forge-1.018-venv/bin/python -m pip check` | `0`; no broken requirements |
| `PIP_DISABLE_PIP_VERSION_CHECK=1 /tmp/szm-forge-1.018-venv/bin/python -m pip install --no-cache-dir -r cad_service/requirements-mesh-test.txt` | **`1`**; this full test file pins SciPy `1.18.1`, which requires Python `>=3.12`; this host has Python `3.11.2`. The scoped cases below do not use SciPy. |
| In #48: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /tmp/szm-forge-1.018-venv/bin/python -B -m pytest -p no:cacheprovider tests/test_cad_mass_properties.py -q --disable-warnings --tb=short` | `0`; 2 passed, 1 skipped (exact OCP test) |
| In #51: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /tmp/szm-forge-1.018-venv/bin/python -B -m pytest -p no:cacheprovider tests/test_cad_mass_properties.py tests/test_open_sketch_mass.py -q --disable-warnings --tb=short` | `0`; 8 passed, 1 skipped (exact OCP test) |
| From control checkout: `python3 -B handoff/1.018/mass_oracle.py` | `0`; independent expected values emitted using standard library only |
| In #48: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /tmp/szm-forge-1.018-venv/bin/python -B handoff/1.018/mass_oracle.py --check-api --backend mesh` | **`1`**, expected diagnostic failure: all mass, area, centroid, rotated-tensor, and density assertions passed; F15 open-profile assertion failed because the route returned the implicit solid |
| In #51: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /tmp/szm-forge-1.018-venv/bin/python -B handoff/1.018/mass_oracle.py --check-api --backend mesh` | `0`; all checks passed, including F15 rejection and closed control |
| In each worktree: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. /tmp/szm-forge-1.018-venv/bin/python -B handoff/1.018/mass_oracle.py --check-api --backend exact` | **`77`**; explicit unavailable result: `ModuleNotFoundError: No module named 'cadquery'` |

After the tests, GitHub still reported #48 at `86967f4b900bfefca1635a841a4810d6dd13e23f` and #51 at `0b4b565dff9994015572c969d137a73005969695`; no drift occurred.

## Sources, limits, and hand-back

- The assigned geometry and density are the plan inputs. The oracle derives the integrals directly; it copies no third-party implementation or dataset. The exercised mesh runtime follows the repository's declared `manifold3d` Apache-2.0 and `trimesh` MIT notices (`cad_service/requirements.txt`, `cad_service/RUNTIME.md`). Those documents identify CadQuery as Apache-2.0 and OCP bindings / OCCT licensing for the exact path; the exact packages were not installed here.
- **Exact OpenCascade/GProp measurements were unavailable**: CadQuery/OCP are absent, and `find /usr/lib /lib -name libGL.so.1` found no matching native library (the repository runtime notes this dependency). Python is 3.11.2 rather than the documented qualified Python 3.12 environment. The attempted exact command exits 77 on both SHAs; exact mass/inertia and exact-path F15 behavior remain unchecked.
- The mesh response explicitly says its triangulation is not an FEA volume mesh. No native C++ build, CMake/CTest, browser/desktop workflow, packaged build, or FEA mesh was run. `TestClient` exercises the in-process Python route only.
- Product regression tests were also run, but the passing mesh case does not convert a mesh measurement into an exact B-Rep result. The full mesh test requirements could not be installed as pinned because of the Python/SciPy version mismatch; only the dependencies needed for these scoped checks were installed in `/tmp`.
- This is diagnostic evidence for #48 and #51 separately. It does not certify the feature, approve either PR, combine the branches, or begin downstream implementation. The exact backend requires a qualified Python 3.12 + CadQuery/OCP + native-library environment and a rerun before a two-backend conclusion.
