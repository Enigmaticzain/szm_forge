# Roadmap 02 — CAD completion status

**Status: INCOMPLETE — service hardening and WebUI wiring progress; the CAD plan is not complete.** The mesh-fallback API and WebUI proxy are exercised. Exact OCCT runtime, persisted editable B-Rep history, STEP/IGES assembly fidelity, persistent topology selection, a volumetric FEA mesher, gearbox recomputation, and real browser interaction verification remain unfinished or blocked. Do not treat this report as a full completion claim.

## Scope and branch baseline

The current checkout is `arena/bcaac371-szm-forge`, branched from `659683126e0a12a4bde361011c3b22a435fff926`. The referenced prior implementation commit `4fd5f86ee` does not exist in this checkout (`git cat-file` cannot resolve it); its report and the named primary roadmap document are absent too. Available technical notes include `agent_plans/Plan_11_FreeCAD_Headless.md` through `Plan_16_CSG_Boolean_Ops.md`.

No verified integration-agent baseline was available. The work stayed out of the C++ CAD importer and native viewport integration, and extended the existing CAD service/WebUI path plus an isolated feature-history contract and tests.

## Kernel audit and ownership decision

| Candidate/path | Observed state | Decision |
|---|---|---|
| OpenCascade / OCCT | `src/Geometry/ShapeLibrary.cpp` uses `TopoDS_Shape`, `BRepPrimAPI`, `BRepAlgoAPI`, and `BRepMesh_IncrementalMesh`; application wiring is unverified. `src/Geometry/CMakeLists.txt` conditionally discovers OCCT while `ShapeLibrary.hpp` includes OCCT headers unconditionally. | **Authoritative editable-solid strategy:** OCCT B-Rep, exposed through CadQuery/OCP in the Python CAD service when its native runtime loads. This is an architecture choice, not completed application integration. |
| CadQuery / OCP | Installed into the ignored local `.venv` as CadQuery 2.8.0 / cadquery-ocp 7.9.3.1.1. Import currently fails with `ImportError: libGL.so.1: cannot open shared object file`; `cad_service` therefore uses its fallback in this environment. The service now has an OCCT B-Rep mass-properties branch, but this host could not execute it. | Same OCCT authority, not a second solid owner. A deployment image must provide and verify the native runtime before editable B-Rep claims are enabled. |
| build123d | Existing `ai_service/requirements/group-02-cad.txt` specifies `build123d>=0.11.0`; it was not installed here. Its inspected code does not establish the application's persistent feature/document store. | Not selected as a distinct kernel. |
| FreeCAD headless | The repository references a bridge on port 8003. The inspected C++ STEP path still calls `GenerateMockBody`; no FreeCAD runtime or live bridge was available. | Not selected as a second model authority. |
| manifold3d + trimesh | The existing service fallback runs manifold3d 3.5.5 + trimesh 5.2.2 and is exercised in this environment. It produces mesh-solid results, not editable OCCT B-Reps; STEP export correctly returns 501 when OCCT is unavailable. | Non-authoritative, mesh-only fallback. It must never be presented as an editable B-Rep or a volume finite-element mesh. |
| WASM | No active WASM geometry implementation was found in the inspected `src/` and CAD service paths. | None selected. |
| Native `SolidBody` | Half-edge mesh representation; `BooleanCSG` source documents partition/stitching as scaffolded and not robust exact CSG. | Not authoritative for exact CAD solids. |

### Licensing, versions, provenance, resource requirements

- Package versions observed in the temporary local environment: CadQuery 2.8.0 (Apache-2.0 metadata), cadquery-ocp 7.9.3.1.1 (Apache-2.0 metadata), manifold3d 3.5.5 (Apache classifier), trimesh 5.2.2 (MIT), FastAPI 0.165.2, Shapely 2.2.0, NumPy 2.4.6. These are environment observations, not locked project dependencies.
- OCP wheels bundle native OCCT libraries and require system `libGL.so.1` on this host. That library is absent, so CadQuery import fails. The exact runtime package, OS image, legal notices for the bundled OCCT libraries, and the transitive SBOM still need review before release.
- `ai_service/requirements/group-02-cad.txt` remains lower-bound based and unpinned. No new source dependency lockfile was added. No FreeCAD or build123d kernel was installed. The mesh fallback's dependencies were installed only to exercise the existing CAD-service path.
- Native CAD/VTK installation size and CPU/RAM limits were not benchmarked. The WebUI caps device pixel ratio at 2; no B-Rep tessellation cache/LOD budget or GPU profile has been measured.

## Implemented in this increment

1. **Truthful kernel ownership/response data:** `cad_service/main.py` now distinguishes `exact_brep` measurements from fallback `triangulated_solid` mesh measurements. If OCP is available, mass/area/center/bounds are taken from the B-Rep before tessellation. The fallback explicitly reports that its display mesh is not an FEA volume mesh and reports zero volume elements. STEP remains unavailable instead of fabricating STEP from a mesh.
2. **Invalid geometry handling:** positive dimensions/density are validated; sketch coordinates must be finite 2D values; invalid/self-intersecting profiles are rejected instead of silently healed; mesh-derived mass properties reject empty, non-watertight, or non-positive-volume fallback results.
3. **WebUI connection:** `CadWorkbench.tsx` labels exact OCCT versus mesh-only mode, shows a warning when only the mesh fallback is active, and reports whether an FEA volume mesh exists. Vite is configured to bind on all interfaces and proxy same-origin `/api` and WebSocket traffic to the backend, suitable for the live preview host.
4. **Independent feature-history contract:** `experimental/cad_contract/` tests stable feature IDs, explicit dependencies and topology-reference owners, downstream invalidation, and rejection of surface render meshes as volume-FEA meshes. This contract is not integrated into the CAD service/application and performs no geometric operations itself.

## Verification

- Python CAD service tests (`tests/test_cad_service_contract.py`): **5 passed**. They test an analytical 60×40×12 mm box fixture (28,800 mm³; 7,200 mm²; 0.22608 kg steel), mesh/FEA separation, boolean difference, invalid dimensions/profile, health capability, and non-fabricated STEP behavior. This host exercised manifold3d/trimesh only.
- Isolated C++ feature contract: compiled with `g++ -std=c++20 -Wall -Wextra -Werror -pedantic`; **passed**.
- Node backend tests: **6 passed**.
- WebUI `npm run build`: **passed**.
- Live services started: CAD kernel service on port 8010, SZM Forge API on port 8000, and Vite workbench on port 3000. Same-origin health, mass-properties, and STL requests through the Vite→Node→CAD proxy returned successfully. Health identified the active kernel as `manifold`, with `step_capable: false`.
- **Not verified:** the exact OCCT path (native `libGL.so.1` missing), any STEP/IGES geometry/assembly import, IGES export, B-Rep save/reopen, editable feature recomputation, face/edge/vertex UI picking, volume meshing, gear generation, FEA execution, and actual browser mouse/keyboard visual interaction. The live preview is provided, but HTTP and build checks are not a substitute for interaction verification.
- `npm ci` reported existing dependency-audit findings (webui: 8; backend: 37). They were not auto-fixed because blanket upgrades could break existing integrations.

## Completion matrix

| Requested area | Status |
|---|---|
| Kernel-path audit and single intended authority | Decision documented; OCCT exact runtime fails to load on this host. |
| Editable B-Rep + feature identities/driving parameters | Not complete; only an isolated metadata contract exists. |
| Sketch constraints, datums, extrusion/revolve/hole/fillet/chamfer/shell/sweep/loft | Not complete in the integrated application. |
| Editable Boolean operands | Existing service Boolean requests work on mesh fallback; persistent editable B-Rep operands not verified. |
| STEP/IGES import/export and assembly identity/transforms/material metadata | Not complete; C++ import still has mock-body paths. |
| Face/edge/vertex selection tied to persistent B-Rep topology | Not complete. |
| Save/reopen, migrations, and mesh invalidation | Not complete. |
| Viewport mesh caching, adaptive LOD, and low-resource bounds | Only device-pixel-ratio cap; full caching/LOD not complete. |
| Valid volumetric FEA mesh contract | Explicitly refuses to mislabel rendering mesh; no volume mesher implemented. |
| Editable gearbox and dimensional recomputation | Not complete. |
| Analytical real-kernel, STEP/IGES, Boolean, and invalid-shape fixtures | Mesh fallback fixtures pass; exact-kernel and file fixture suite incomplete. |
| Actual application visual/interaction verification | Web app built and live proxy smoke-tested; browser interaction not verified. |

## Next blocking steps

1. Provide a verified runtime image with `libGL.so.1` and validate the exact CadQuery/OCP build. Pin the complete dependency set and package license notices/SBOM.
2. Integrate the authoritative B-Rep and feature document model into the real application path. Persist editable parameters/history and imported source geometry, and verify save/reopen and revision-based mesh invalidation.
3. Implement kernel-backed feature operations, Boolean result operands, and a persistent naming/selection strategy that resolves actual OCCT faces, edges, and vertices after recompute.
4. Add STEP and IGES fixtures with hierarchy/transforms/material metadata and report fields the kernel cannot preserve.
5. Implement a true volume FEA mesh path distinct from the render mesh and validate it with an FEA solver.
6. Create recomputable gearbox gears/shafts/housing and analytic volume/area/mass/inertia fixtures.
7. Perform real browser and native-app interaction tests, including parameter edits, selection, recompute, save/reopen, and STEP export. Do not mark the plan complete before these pass.

**Completion gate remains unmet.** This increment improves service correctness and exposes the current mesh-only limitation in the interface; it does not satisfy the full CAD roadmap.
