# 2.002 independent review report — partial, not accepted

**Review date:** 2026-12-16 (UTC)
**Approved product baseline:** `86967f4b900bfefca1635a841a4810d6dd13e23f`
**Reviewed candidate:** `8a43f4591851ccfb8272c0096625f5563aef1d23`
**Candidate pin comparison:** exact match; no delta to the plan's pinned review head.
**Current task branch:** `arena/fae2177b-szm-forge`, based at `8df67e1105ad6a3b106d992fb52c2044e8bbcd29`; only this review report and oracle are being added on the branch.
**Review checkout:** detached worktree `../review-2.002-8a43f4591`.
**Decision:** mesh-side verification on the pinned candidate passes the required F15 profile, persistence, mass and route matrices. Do not accept or close F15 yet: the exact backend could not load because this runner lacks system `libGL.so.1`, so all exact-path checks remain unavailable. No duplicate product edit is proposed.

## Scope and history

Fetched `refs/pull/49/head`; verified the fetched SHA equals the specified candidate and that the approved baseline is its ancestor; checked out the candidate in a separate detached worktree. The candidate is not the approved product and remains distinct from the current main checkout. Its history contains the F15 repair commit `0b4b565dff9994015572c969d137a73005969695` (the plan calls out its ancestry through `f8951b855`). The reviewed product delta from the approved baseline for the assigned F15 behavior is limited to `cad_service/main.py` and the new `tests/test_open_sketch_mass.py`; `tests/test_cad_mass_properties.py` is present in the candidate but unchanged from that baseline. No changes were made to product code or acceptance records.

## Implementation review

- `_require_closed_profile(SketchSpec)` is a shared guard and raises HTTP 422 with `open sketch perimeter: close the profile before extrusion` when `closed` is false.
- The triangulated route calls the guard in `_build_mesh` before making a polygon; assembly and translated specs recurse through that builder. The exact route calls `_cq_build`, which also guards `SketchSpec` before `Workplane.close()` could silently close the chain. The editor's extrusion validation uses the same guard.
- `/cad/mass-properties` routes to `_measure_spec`, selecting `_mass_from_brep` only for a supported exact spec and available CadQuery; otherwise it uses `_mass_from_mesh`. `_mass_from_mesh` rejects `None`, empty or non-volume meshes with 422 and a structured `solid_mass_suitable: false` response. This is consistent with a solid-mass claim requiring a closed, positively oriented solid.
- Exact measurement calls the installed shape's `Volume`, `Area`, `Center`, `BoundingBox`, and `matrixOfInertia` APIs. The method labels itself `OpenCascade_GProp`, reports mm-based geometry and SI mass/inertia, and converts geometric inertia by density and `1e-15`. The runtime wasn't available here, so the binding's inertia reference convention and exact kernel implementation could not be independently observed.
- Mesh measurement reads trimesh's `mass_properties`, checks volume, removes its mesh density from the inertia tensor, then applies the request density once via `_si_inertia` (`mm^5 × kg/m^3 × 1e-15`). Its response explicitly identifies `triangulated_solid` / `mesh_integration` and publishes tolerances. The referenced trimesh implementation documents its independent polyhedral mass-property calculation based on the Geometric Tools paper; no third-party code was copied.
- `tests/test_open_sketch_mass.py` covers direct, translated, single- and multiple-item assembly rejection, a closed 18,000 mm³ triangle control, and byte-identical saved JSON after rejected extrusion and measurement. `tests/test_cad_mass_properties.py` contains a dependency-independent rectangular-prism formula plus exact and forced-mesh route cases for area, volume, COM, density, translation, rotation, exports, and open/reversed mesh rejection. These are useful regression tests, but static inspection is not a substitute for executing them.

## Independent analytic oracle

`docs/reports/2.002/analytic_oracle.py` is a dependency-free reference. It computes rectangular-prism volume, area, mass and centroidal inertia in SI; rotates the tensor as `Rz @ Ry @ Rx` and reports the COM as the translated world point. It is independent of the Forge service and CAD kernels. Command: `python3 docs/reports/2.002/analytic_oracle.py`.

Calculated expectations (not service measurements):

| Fixture | Expected |
|---|---:|
| 100 × 60 × 6 mm plate, density 7,850 kg/m³ | Volume 36,000 mm³; area 13,920 mm²; mass 0.2826 kg |
| Same plate translated to (17, −23, 11) mm | World COM (17, −23, 11) mm; centroidal inertia is unchanged by translation |
| Same plate rotated Rx 20°, Ry −35°, Rz 30° | Inertia (kg·m²), rows: `[1.67838958202e-4, −2.97497497970e-5, −8.04362614016e-5]`; `[−2.97497497970e-5, 2.37922964886e-4, −7.19551570262e-5]`; `[−8.04362614016e-5, −7.19551570262e-5, 2.36493676912e-4]` |
| 10 mm cube at 7,800 kg/m³ | Volume 1,000 mm³; mass 0.0078 kg; each centroidal diagonal 1.3e-7 kg·m² |
| Closed 100 × 60 mm triangular profile × 6 mm | Volume 18,000 mm³ |

These are expected values only. No Forge/API raw measurement was available for comparison; no tolerance pass is claimed.

## Commands and observed results

- `git fetch origin refs/pull/49/head` — exit 0; fetched `8a43f4591851ccfb8272c0096625f5563aef1d23`.
- `git merge-base --is-ancestor 86967f4b900bfefca1635a841a4810d6dd13e23f FETCH_HEAD` — exit 0.
- `git worktree add --detach ../review-2.002-8a43f4591 FETCH_HEAD` — exit 0; worktree HEAD exactly matches pin.
- `python3 scripts/forge_dev.py doctor` from control checkout — exit 0; reported Python 3.11.2, no CMake/CTest, clean control branch and both worktrees.
- Repository pin set requires Python 3.12.x; the runner has Python 3.11.2. Isolated environments were created under `/tmp` only. Mesh runtime: FastAPI 0.165.2, manifold3d 3.5.5, NumPy 2.4.6, Shapely 2.2.0, trimesh 5.2.2, mapbox-earcut 2.1.0; pytest 8.4.2 and httpx2 2.18.1. SciPy 1.18.1 from `requirements-mesh-test.txt` is not installable on Python 3.11 (requires Python >=3.12); the executed mass/F15 harnesses did not require SciPy.
- Isolated mesh venv footprint was 418 MiB; exact venv was 1.9 GiB; test-only npm reader package was 12 MiB. These were kept outside the repository (the reader package was linked only inside ignored candidate `new ui/node_modules`). Current free space after setup was 6.1 GiB. Mesh verification invocations completed in about 0.4–4.3 seconds each; the two targeted pytest files completed in 0.85 seconds. No model/data downloads or toolchain builds were performed.
- Exact package set installed in a separate environment: CadQuery 2.8.0 and cadquery-ocp 7.9.3.1.1 plus pinned service runtime versions. Local import reports `STEP_CAPABLE=False`, `ImportError: libGL.so.1: cannot open shared object file`. Exact local checks were **blocked, not passed or silently replaced with mesh**. No system library was fabricated or sourced from an unapproved host.
- `/tmp/szm-cad-mesh-2.002/bin/python -m pytest -q tests/test_open_sketch_mass.py tests/test_cad_mass_properties.py` — exit 0, **8 passed, 1 skipped**. The skip is the exact-kernel `test_occt_box`; the mesh property tests and open/reversed mesh rejection ran. On the exact GitHub workflow, see below: the exact-required tests in these same files passed on the reviewed SHA.
- Set 1 `1.016` `independent_f15.py --backend mesh --expected-sha 8a43f4591851ccfb8272c0096625f5563aef1d23` — exit 0, **18/18 checks pass**. Cases include direct, translated, nested and multi-item open/closed controls, saved/open documents and validated save rejection.
- Set 1 `1.017` `persistence.py --repo <candidate>` in mesh runtime — exit 0, **28/28 acceptance checks pass**. Schema-v3 saved JSON was byte-identical after rejected measurement/extrusion/mesh attempts; open document had no derived measurement or mesh stamp; unaffected closed sibling remained measurable at 18,000 mm³ and 0.018 kg. Separate diagnostic: a synthetic schema-v2 file is migrated to v3 during read, changing its bytes even though the open-profile measurement returns 422 (`bytes_identical=false`). This is existing document-store migration behavior, outside 2.002's listed product paths; preserve as a caveat, not a passing byte-preservation case.
- Set 1 `1.018` `mass_oracle.py --check-api --backend mesh` — exit 0, **32/32 checks pass**. The 100 × 60 × 6 mm box measured 36,000 mm³, 13,920 mm² and 0.2826 kg at 7,850 kg/m³. The translated/Z-rotated case returned COM (23.5, −17.25, 41) mm and central world-axis inertia matrix `[[1.233078e-4, -6.5263674e-5, 0], [-6.5263674e-5, 1.986678e-4, 0], [0, 0, 3.2028e-4]] kg·m²`; the independent tensor comparison was within 4.30e-13 kg·m² against a 1e-12 tolerance. Open triangle returned 422 without measures; closed triangle returned 18,000 mm³.
- Set 1 `1.019` `route_matrix.py --backend mesh` — exit 0, **29/29 checks pass** across direct/translated/assembly measurements, STL exports, invalid geometry, validated create/update, stored-document rejection and saved bytes. STEP 501 responses were labeled unavailable-format only and were not counted as profile-rejection evidence.
- Set 1 `1.020` `precision.py mesh` — exit 0. Control 36,000 mm³ exactly; drilled plate measured **35,618.9094 mm³**, absolute error **0.6129074 mm³**, within the separate 3 mm³ mesh tolerance; bounding-box error 0 mm. Closed/open triangle controls were 18,000 mm³ / 422 without volume. `precision.py readers` — exit 0: clean reference passed and corrupted USD (`metersPerUnit=1`) and DXF (`$INSUNITS=1`) declarations were detected/rejected. Reader versions: usd-core 26.11, ezdxf 1.4.5, occt-import-js 0.0.23, Node 22.22.3.
- Exact attempts (`independent_f15.py --backend exact`, `route_matrix.py --backend exact`, `precision.py exact`) refused to run exact assertions because `STEP_CAPABLE=False`; the observed cause is missing system `libGL.so.1`. The exact box test therefore remains skipped. Required exact values, including 35,618.296493 mm³ within 0.00001 mm³, are not measured here.
- Independent oracle command — exit 0; expected values and the rotated 3D oracle matrix are listed above. `python3 -m py_compile ...` and `git diff --check` — exit 0.
- `gh pr checks 49` and `gh run view 49772392545 --json ...` — `exact-plate` passed on candidate SHA `8a43f4591851ccfb8272c0096625f5563aef1d23`. The job explicitly installed `libgl1`, asserted `STEP_CAPABLE`, and ran `test_plate_extrusion.py`, `test_cad_service_contract.py`, `test_cad_mass_properties.py`, and `test_open_sketch_mass.py` with exact required. This independently qualifies those focused exact tests on the candidate, but does **not** supply raw results for the full 1.016–1.020 exact harness matrices.
- `gh run view 49772377447 --json ...` — the full Linux build's isolated CAD-backend setup and verification, C++ tests, package build, extracted tarball smoke, and AppImage smoke all succeeded. The later step **“Retrieve uploaded package for an isolated installation” failed**, so downloaded-byte comparison/reinstall/rollback was skipped. Detailed log retrieval failed with Actions log endpoint EOF; the exact retrieval failure cause remains unknown. This is the F19 packaging check assigned to the integrator, not a mass-property pass/fail.

## Remaining acceptance / handoff

Mesh-side independent profiles 1.016–1.020 and focused service tests pass on the pinned candidate SHA. The exact GitHub CI focused test workflow also passes on that SHA, but the exact-side 1.016–1.020 harness replay (including all 18 profile, 28 persistence, and 30 exact-route checks) was not performed. Local exact custom harnesses refused to start because this runner lacks system `libGL.so.1`; their exact assertions were not substituted with mesh results. The full-build workflow's package retrieval/install/rollback remains the integrator's responsibility and is still unresolved. The schema-v2 migration diagnostic rewrites its file on read before rejected measurement; schema-v3 no-write behavior passes. Do not close F15 or claim Set 2 acceptance until exact 1.016–1.020 replay results and final combined-SHA package retrieval/reinstall/rollback evidence are recorded.
