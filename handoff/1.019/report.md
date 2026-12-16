# 1.019 — solid validation route matrix (F15)

**Result: partial evidence, not acceptance.** On PR #51 the tested mesh-only routes rejected the selected open and self-intersecting profiles, and the closed control passed. The exact B-Rep/STL/STEP route was **not tested**: the host lacks `libGL.so.1`. The mesh-only STEP 501 is an unavailable capability, not proof that STEP validates the profile. Do not conclude that all invalid solids are rejected or recommend feature acceptance until the exact matrix and independent review are complete.

## Identity and scope

- Job 1.019, CAD route tester. Outputs: `handoff/1.019/route_matrix.py` and this report. Independent reviewer and integration revision: **not yet assigned**.
- Current main after `git fetch origin main`: `3d753bb174c902f7de9cc3dc02c317d8dab2e944`. The session checkout had the earlier `handoff/1.005/` untracked; it was left untouched. A separate clean, detached sparse control worktree at that SHA ran `python3 -B scripts/plan.py --prompt 1.019` (exit 0). The review product was a separate detached worktree.
- Review [PR #51](https://github.com/Enigmaticzain/szm_forge/pull/51): specified and current head `0b4b565dff9994015572c969d137a73005969695`. Comparison [PR #48](https://github.com/Enigmaticzain/szm_forge/pull/48): specified and current head `86967f4b900bfefca1635a841a4810d6dd13e23f`. `gh pr view <n> --json headRefOid,state,url` before and after testing showed **no head drift**. Recheck before integrating.
- `git diff --name-status 86967f4b900bfefca1635a841a4810d6dd13e23f 0b4b565dff9994015572c969d137a73005969695` reports only `M cad_service/main.py` and `A tests/test_open_sketch_mass.py` (67 insertions, 2 deletions). These are differences **between the specified product heads**, not head drift.
- Runtime: Debian 12 x86-64, CPython 3.11.2, FastAPI 0.165.2, manifold3d 3.5.5, trimesh 5.2.2, Shapely 2.2.0, NumPy 2.4.6, pytest 9.2.0. Mesh and exact dependencies were in separate temporary virtual environments. The documented qualified exact Python is 3.12; 3.11 is an additional limitation. No files were changed in the product worktree.

## Fixture and independent expectation

The F15 sketch contains vertices `(0,0)`, `(100,0)`, `(100,60)` mm, height 6 mm. The only difference between paired controls is `closed: false` versus `closed: true`. An open declaration must never produce a solid, volume, or mass. The closed right triangle has analytic area `100 × 60 / 2 = 3,000 mm²` and volume `3,000 × 6 = 18,000 mm³`. The control accepts a volume error at most `0.0001 mm³` for the mass endpoint and `0.04 mm³` for a decoded STL. STL is unitless; the service convention is mm. An additional closed bowtie `(0,0), (100,60), (0,60), (100,0)` mm is self-intersecting and must be rejected.

The probe tests the direct sketch, a +3 mm Z translation and a single-item assembly. It uses in-process FastAPI `TestClient`, a fresh temporary document store, checks serialized STL with `trimesh.is_volume` and volume, and compares the bytes of *all JSON document files* before and after rejected writes. This is not a network proxy, UI, packaged runtime, or physical measurement test.

## Results

| Case / expected | PR #51 measured, mesh-only | Exit / evidence |
| --- | --- | --- |
| Open direct, translated and assembly mass | All HTTP 422, `open sketch perimeter`, no `volume_mm3` or `mass_kg` | Matrix pass |
| Closed direct, translated and assembly mass | All HTTP 200; each `18,000.0 mm³` | Matrix pass |
| Open direct, translated and assembly STL | All HTTP 422 with open-profile diagnostic; no STL returned | Matrix pass |
| Closed direct, translated and assembly STL | All HTTP 200, 8 triangles, positive watertight volume (`is_volume` true), each `18,000.0 mm³`, labeled `triangulated_solid_fallback` | Matrix pass |
| Open and closed STEP on mesh runtime | All HTTP 501, `reason_code: exact_kernel_unavailable`; capability check is before geometry validation | Matrix pass **only for 501 behavior**, not STEP profile validation |
| Bowtie mass, STL, validated create | Each HTTP 422, no volume or mass; no document bytes changed | Matrix pass |
| Closed validated create and update | HTTP 201 then 200, revision 1 → 2 for height 6 → 8 mm | Matrix pass |
| Open validated create and update | Both HTTP 422 `geometry_build_failed`, open-profile diagnostic; all JSON file bytes unchanged | Matrix pass |
| Deliberately stored open drawing | `validate_geometry: false` create 201; a new store instance and GET returned 200 with original points and `closed: false`. Subsequent measurement and extrusion each 422; bytes unchanged for each attempt. | Matrix pass |
| Complete matrix on #51, mesh-only | 29/29 checks passed; see `route_matrix.py` for individual conditions | Exit 0 |
| Existing #51 tests | `test_open_sketch_mass.py`, `test_plate_extrusion.py`, `test_sketch_plate_013.py`: 140 passed, 4 skipped (exact kernel), 4 Shapely deprecation warnings, 2.37 s | Exit 0; skips are not passes |
| Exact runtime and independent STEP readback | CadQuery 2.8.0 / OCP 7.9.3.1.1 installed but import failed: `libGL.so.1: cannot open shared object file`; capability probe reports exact creation and STEP round trip skipped | Capability exit 2; `--backend exact` exit 2 without running matrix |

The output contains no exported solid for the tested open and bowtie inputs on the **mesh** STL path. The closed-control STL was reopened with the same mesh library family used by the service, so this is not an independent CAD-kernel validation. The exact path's STL and STEP checks, including `OCP.STEPControl_Reader`, `BRepCheck_Analyzer`, solid count and independent volume check, exist in the script but are **unexecuted**.

### Comparison failure (passing control included)

On the #48 comparison product in the same mesh runtime, the open direct input returned HTTP 200 and **18,000.0 mm³** from `/cad/mass-properties` and HTTP 200 with a 484-byte STL. The same closed triangle returned the expected 18,000.0 mm³. Translated and assembly forms also returned 200 for open mass and STL. Validated open create and update succeeded, and measurement of a stored open drawing returned 200 and changed stored bytes. The retained extrusion route rejected the open drawing and did not change bytes for that separate attempt. The matrix reported **20 pass, 9 fail**, exit 1. This independently reproduces F15 and shows its impact on the exercised save/export paths; it does not certify the repair elsewhere.

The #48 comparison used an isolated copy of #51's `cad_service/`, with `main.py` replaced by the exact #48 blob; `data` referenced the #51 data tree. The full-tree diff above confirms that these inputs are identical between the two commits except for `main.py` and the added test file. No product or previous handoff file was modified.

## Commands and exit codes

From the session repository, with the two PR refs fetched and available:

```sh
git fetch origin main refs/pull/48/head refs/pull/51/head
git worktree add --detach --no-checkout /tmp/szm-1019-control origin/main
git -C /tmp/szm-1019-control sparse-checkout set --no-cone '/agent_plans/' '/scripts/plan.py'
git -C /tmp/szm-1019-control checkout --detach
git -C /tmp/szm-1019-control status --short --branch
(cd /tmp/szm-1019-control && python3 -B scripts/plan.py --prompt 1.019)
git worktree add --detach /tmp/szm-1019-review 0b4b565dff9994015572c969d137a73005969695
```

Setup and test, from `/tmp/szm-1019-review` (all installations and test artifacts are temporary):

```sh
python3 -m venv /tmp/szm-1019-mesh
/tmp/szm-1019-mesh/bin/pip install -r cad_service/requirements-mesh.txt httpx2==2.18.1 pytest==9.2.0
python3 -m venv /tmp/szm-1019-exact
/tmp/szm-1019-exact/bin/pip install -r cad_service/requirements.txt httpx2==2.18.1 pytest==9.2.0
PYTHONPATH=. /tmp/szm-1019-mesh/bin/python /home/user/szm_forge/handoff/1.019/route_matrix.py --backend mesh
/tmp/szm-1019-mesh/bin/python -m pytest -q tests/test_open_sketch_mass.py tests/test_plate_extrusion.py tests/test_sketch_plate_013.py
PYTHONPATH=. /tmp/szm-1019-exact/bin/python -m cad_service.capability
PYTHONPATH=. /tmp/szm-1019-exact/bin/python /home/user/szm_forge/handoff/1.019/route_matrix.py --backend exact
```

Worktree creation, installations, mesh matrix and pytest each exited 0. The capability probe and exact matrix each exited 2, as described above. The exact environment occupied approximately 1.9 GiB and mesh environment 150 MiB; no large dependencies are in the handoff. Dependency versions and notices are in `cad_service/requirements*.txt` and `cad_service/RUNTIME.md`.

Reproduce the #48 comparison without a second full product checkout (from `/tmp/szm-1019-review`):

```sh
mkdir -p /tmp/szm-1019-product
cp -a cad_service /tmp/szm-1019-product/
git show '86967f4b900bfefca1635a841a4810d6dd13e23f:cad_service/main.py' > /tmp/szm-1019-product/cad_service/main.py
ln -s /tmp/szm-1019-review/data /tmp/szm-1019-product/data
cd /tmp/szm-1019-product
PYTHONPATH=. /tmp/szm-1019-mesh/bin/python /home/user/szm_forge/handoff/1.019/route_matrix.py --backend mesh
```

The matrix exits 1 for the nine comparison failures. An initial comparison copy without `data` returned 500 on document creation due to missing `data/knowledge/materials.json`; the reported comparison results are the **rerun with the data tree present**.

To complete the unavailable exact check, use a host with the pinned CAD runtime and a loadable `libGL.so.1` (Debian package `libgl1`), confirm `python -m cad_service.capability` exits 0 and reports STEP round-trip qualified, then rerun `route_matrix.py --backend exact` on the pinned or updated review SHA. No claim of exact success should be made for the present run. If the head changes, list changed paths and rerun the matrix before review.

At inspection, PR #51's [exact plate CI job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49217641006/job/151411681153) was successful, but that upstream job does not replace this unrun independent route matrix. No product edits or acceptance/owner decisions are proposed here.
