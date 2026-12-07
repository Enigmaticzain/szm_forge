# Roadmap 02 — CAD completion status

**Status: INCOMPLETE — useful generated-document persistence, cache, and UI integration are implemented; the full CAD plan is not complete.** The current running workbench uses the mesh-only fallback because CadQuery/OCP cannot load on this host. Generated parametric definitions can be saved/reopened and recomputed; the document-scoped mesh endpoint stamps only the source revision it actually tessellated. The exact OCCT path, imported B-Rep persistence, persistent topology selection, and real browser interaction verification remain unfinished or blocked. Do not treat this report as a full completion claim.

## Scope and branch baseline

The current checkout is `arena/bcaac371-szm-forge`, branched from `659683126e0a12a4bde361011c3b22a435fff926`. The referenced prior implementation commit `4fd5f86ee` does not exist in this checkout (`git cat-file` cannot resolve it); its linked report and the named primary roadmap document are absent too. Available technical notes include `agent_plans/Plan_11_FreeCAD_Headless.md` through `Plan_16_CSG_Boolean_Ops.md`.

No verified integration-agent baseline was available. Work extends the existing CAD service and CAD workbench/proxy; the C++ importer and native viewport integration were not changed.

## Kernel audit and ownership decision

| Candidate/path | Observed state | Decision |
|---|---|---|
| OpenCascade / OCCT | Existing C++ `ShapeLibrary.cpp` uses `TopoDS_Shape`, `BRepPrimAPI`, `BRepAlgoAPI`, and `BRepMesh_IncrementalMesh`; its application wiring is unverified. `src/Geometry/CMakeLists.txt` conditionally discovers OCCT while `ShapeLibrary.hpp` includes OCCT unconditionally. CadQuery OCP fails to load here because `libGL.so.1` is absent. | **Authoritative editable-solid strategy:** OCCT B-Rep exposed through CadQuery/OCP when its native runtime loads. This is an architecture choice, not completed application integration. |
| CadQuery / OCP | Installed into ignored local `.venv`: CadQuery 2.8.0 / cadquery-ocp 7.9.3.1.1. Import fails with `ImportError: libGL.so.1: cannot open shared object file`; consequently no exact B-Rep test ran. The service's B-Rep mass-properties path is implemented but unexercised. | Adapter to the one OCCT authority, not a second model owner. A supported runtime image must provide and verify the native dependency before exact geometry is enabled. |
| build123d | Existing requirement is the unpinned lower bound `build123d>=0.11.0`; not installed in this increment. Its inspected use does not establish the application's persistent feature/document model. | Not selected as a separate kernel. |
| FreeCAD headless | Repository references a bridge on port 8003, but the inspected C++ STEP path still calls `GenerateMockBody`; no FreeCAD runtime or live bridge was used. | Not selected as a second model authority. |
| manifold3d + trimesh | Service fallback exercised at manifold3d 3.5.5 / trimesh 5.2.2. It computes mesh-solid results but does not provide editable OCCT B-Reps or STEP export. | Non-authoritative fallback only; never represented as an editable B-Rep or volumetric finite-element mesh. |
| WASM | No active WASM geometry implementation found in the inspected `src/` and CAD service paths. | None selected. |
| Native `SolidBody` | Half-edge mesh representation; `BooleanCSG` source documents its partition/stitching as scaffolded rather than robust exact CSG. | Not authoritative for exact CAD solids. |

### Licensing, versions, provenance, resource requirements

- Direct CAD-service dependencies are pinned in `cad_service/requirements.txt`: CadQuery 2.8.0 (Apache-2.0 metadata), cadquery-ocp 7.9.3.1.1 (Apache-2.0 metadata), manifold3d 3.5.5 (Apache classifier), trimesh 5.2.2 (MIT), FastAPI 0.165.2, Shapely 2.2.0, NumPy 2.4.6, and Uvicorn 0.55.0. These packages come from PyPI; this is a direct-dependency pin set, not a complete transitive lock/SBOM.
- OCP wheels include native OCCT libraries and require system `libGL.so.1` on this host. The exact target OS package, bundled OCCT notices, and transitive SBOM still need review before distribution. No FreeCAD or build123d kernel was installed.
- `ai_service/requirements/group-02-cad.txt` remains lower-bound based and unpinned. No deployment image or RAM/CPU benchmark was available. Vite caps pixel ratio at 2; the CAD service's display-export LRU defaults to 64 MiB total / 8 MiB per entry and can be bounded lower by environment variables.

## Implemented in this increment

1. **Explicit B-Rep versus fallback semantics:** mass properties use the OCCT B-Rep before tessellation when CadQuery/OCP is importable. The fallback reports `triangulated_solid` / `mesh_integration`; all responses state that the render mesh is not an FEA volume mesh and report zero volume elements. STEP returns 501 when OCCT is unavailable rather than fabricating STEP from a mesh.
2. **Input and invalid-shape validation:** positive finite dimensions/density, finite 2D sketch coordinates, self-intersecting/degenerate sketch rejection, and empty/non-watertight/non-positive mesh result rejection.
3. **Generated parametric document persistence:** new `cad_service/documents.py` stores a versioned JSON source definition (the current UI's primitive/sketch/Boolean spec), material metadata, and optimistic revision. Atomic file replacement, v0→v1 migration, UUID validation, and revision-conflict handling are implemented. Reopen loads the saved parameters and asks the active geometry path to rebuild. Editing source parameters increments the revision and invalidates the derived mesh stamp. The document-scoped STL route records `current` only for the exact revision it tessellated and returns an explicit surface-only/FEA-false contract. This persists definitions, **not raw imported B-Reps**.
4. **Bounded derived-export cache:** content-addressed STL/mesh exports key on the normalized spec, active backend/version, format, and tessellation settings. LRU bounds are configurable; entries are disposable and never replace authoritative geometry. Changed parameters produce a different key.
5. **Workbench wiring:** the existing React CAD workbench now has save-new/save-revision/reopen-and-recompute controls. Its banner distinguishes OCCT B-Rep from mesh fallback and explicitly warns that fallback does not support editable B-Rep, STEP, or volume FEA. Vite proxies same-origin API/WebSocket paths and permits the preview host.
6. **Isolated contract:** `experimental/cad_contract/` tests feature identity, dependency invalidation, topology-reference ownership, and the rule against treating a surface render mesh as FEA volume mesh. It remains a contract/test and is not the application's feature evaluator.

## Verification

- `python -m unittest tests/test_cad_service_contract.py -v`: **8 passed**. Tests cover box analytical volume/area/mass (60×40×12 mm gives 28,800 mm³, 7,200 mm², 0.22608 kg at 7850 kg/m³), Boolean difference, invalid geometry, non-fabricated STEP behavior, mesh/FEA separation, parameter-keyed cache and memory cap, document save/reopen/update, document-scoped mesh revision stamps/invalidation, stale revision conflict, and schema migration. Kernel-specific tests ran only on the manifold fallback.
- Isolated C++ contract compiled with `g++ -std=c++20 -Wall -Wextra -Werror -pedantic`: **passed**.
- Node backend tests: **6 passed**. WebUI `npm run build`: **passed**.
- Live services are running: CAD service on 8010, SZM Forge API on 8000, and Vite workbench on 3000. Same-origin proxy smoke tests saved/reopened/updated documents, rejected a stale revision, generated a document-scoped STL at the matching source revision, and verified the mesh cache's miss/hit headers. Health reported `kernel=manifold`, `step_capable=false`; box mass-properties and STL export also returned through the preview proxy.
- **Not verified:** OCP B-Rep operations (missing `libGL.so.1`), STEP/IGES file/assembly round trip, raw B-Rep save/reopen, feature-based edit/recompute on B-Rep, persistent face/edge/vertex selection, volume meshing/FEA, gearbox recomputation, or actual browser mouse/keyboard visual interaction. HTTP smoke/build tests do not substitute for UI interaction verification.
- `npm ci` reported existing dependency-audit findings (webui: 8; backend: 37). They were not auto-fixed because broad upgrades may break unrelated integrations.

## Completion matrix

| Requested area | Status |
|---|---|
| Kernel-path audit and intended single authority | OCCT authority chosen for editable solids; runtime cannot load here. Mesh fallback is explicitly non-authoritative. |
| Editable B-Rep, feature identities, driving parameters | Generated source specs persist with stable document IDs/revisions; no integrated persistent feature-operation tree or verified B-Rep ownership. |
| Sketch constraints/datums/extrude/revolve/hole/fillet/chamfer/shell/sweep/loft | Not complete in the integrated application. Current spec API supports primitive/sketch extrusion and Boolean only. |
| Editable Boolean operands | Boolean mesh requests work in fallback; persistent editable B-Rep operands not verified. |
| STEP/IGES import/export and assembly/material fidelity | Not complete; C++ import still contains mock-body paths. |
| Face/edge/vertex selection tied to persistent B-Rep topology | Not complete. |
| Generated definition save/reopen, migration, stale mesh invalidation | Implemented and API-tested for the current JSON spec types; imported raw geometry and exact B-Rep persistence remain unsupported. |
| Viewport caching/LOD and low-resource bounds | Bounded parameter-keyed export cache and pixel-ratio cap implemented; adaptive LOD, GPU profiling, and full resource benchmarks remain. |
| Valid volumetric FEA mesh contract | Explicitly refuses to mislabel display mesh; no volume mesher exists yet. |
| Editable gearbox and dimensional recomputation | Not complete. |
| Analytical/kernel/file fixtures | Analytical fallback fixture, Boolean, and invalid-shape tests pass; exact-kernel and STEP/IGES fixture suite incomplete. |
| Real application visual/interaction verification | Workbench and services run in the preview; no actual browser interaction test was performed. |

## Remaining completion gate

1. Provide a supported runtime image containing the required `libGL.so.1`; run the exact CadQuery/OCP tests and lock the actual dependency set/notices.
2. Add an editable B-Rep feature/document tree with sketch constraints, datums, robust persistent naming, recompute failure reporting, and imported B-Rep storage; connect all requested operations and Boolean operands to it.
3. Implement real STEP/IGES import/export tests with hierarchy, transforms, identities, materials, and explicit metadata-loss reporting.
4. Resolve B-Rep face/edge/vertex picking in the viewport, preserve selection intent across recompute, and connect to editable kernel topology.
5. Add a validated volumetric mesher and FEA handoff separate from rendering tessellation.
6. Build editable gears, shafts, and housing in the gearbox demonstrator; change parameters and verify recompute, save/reopen, STEP export, volume/area/mass/inertia.
7. Use a real browser/native application interaction test to verify the integrated workflow. Do not mark the full roadmap complete until these pass.

**Full CAD roadmap remains incomplete.** This increment delivers generated-definition persistence, cache bounds, service validation, and an honest UI fallback state, but does not satisfy the full plan.
