# Roadmap 02 — CAD completion status

**Status: INCOMPLETE — audit and isolated contract test only.** This report does not claim the requested CAD plan is complete. No application/UI verification, authoritative kernel integration, or end-to-end persistence/export workflow was possible in this increment.

## Scope and branch baseline

The current checkout is branch `arena/bcaac371-szm-forge` at baseline `659683126e0a12a4bde361011c3b22a435fff926`. The referenced prior implementation commit `4fd5f86ee` is not present in this checkout (`git cat-file` cannot resolve it); its linked report and primary roadmap file are also absent from the working tree. The available independent technical notes are `agent_plans/Plan_11_FreeCAD_Headless.md` through `Plan_16_CSG_Boolean_Ops.md`.

No verified integration-agent baseline was available in this workspace during this increment. To respect the request not to modify shared integration files, changes are limited to `experimental/cad_contract/` and this report.

## Kernel and path audit

| Candidate/path | Observed repository state | Decision for this increment |
|---|---|---|
| OpenCascade (OCCT) | `src/Geometry/ShapeLibrary.cpp` uses `TopoDS_Shape`, `BRepPrimAPI`, `BRepAlgoAPI` Boolean APIs, and `BRepMesh_IncrementalMesh`. `src/Geometry/CMakeLists.txt` conditionally discovers OpenCASCADE, but `ShapeLibrary.hpp` itself includes OCCT headers unconditionally. No OCCT headers/config package were found on this host. This code is not proven to be wired to the active model/UI. | Strongest existing candidate for authoritative editable solids, but not usable or verifiable in this environment. Do not introduce a second solid owner. |
| CadQuery / OCP | `cad_service/main.py` optionally imports CadQuery and selects an OpenCascade STEP-capable path when available. `ai_service/cad_backends.py` also provides a build123d/CadQuery abstraction. Neither package is installed in the current Python environment. | Potential Python bridge to the same OCCT kernel, not a separate authority. Versions and actual deployment availability remain unknown. |
| build123d | Used in `ai_service/geometry_engine.py` and required unpinned (`build123d>=0.11.0`) in `ai_service/requirements/group-02-cad.txt`. The project has geometry/STEP tests, but dependencies are unavailable here. The functions inspected do not establish an application-owned persistent feature tree. | Candidate API layer over OCCT, not selected independently. |
| FreeCAD headless | C++ references a bridge on port 8003 and the plan proposes headless integration. The inspected STEP loader generates a mock body after parsing metadata/hierarchy; FreeCAD output is optionally consumed if present. No FreeCAD executable/module or live bridge was available. | Do not install or run as a second model authority. Future decision should compare licensing, packaging, and actual feature/document APIs with an OCCT-backed bridge. |
| manifold3d + trimesh | `cad_service/main.py` selects this fallback when CadQuery is unavailable. It models mesh solids, not editable OCCT B-Reps; the STEP route explicitly returns unsupported without the OCCT backend. | Keep as optional mesh Boolean/fallback path only. Never treat its mesh result as an editable B-Rep or as a valid volumetric FEA mesh. |
| WASM geometry | No active WASM/OpenCascade/manifold geometry implementation was found under the inspected `src/` and CAD service paths. | No WASM kernel path selected. |
| Native `SolidBody` | Existing half-edge mesh representation and `BooleanCSG` implementation are not exact B-Rep; its source documents face partitioning as scaffolded/no-op fallback. | Not authoritative for exact CAD solids. Retain only as a separate mesh/topology feature if product needs it. |

### Licensing, versions, provenance, and resource requirements

- `ai_service/requirements/group-02-cad.txt` uses lower bounds, not pinned versions; the exact versions/provenance in the current deployment cannot be asserted from this checkout. `cad_service` imports are optional, and none of the candidate Python modules is installed in the current environment.
- The repo describes CadQuery/OCP, manifold3d, and trimesh license expectations in source comments, but no dependency lockfile/SBOM or license audit establishes the full transitive license notices for a shipped bundle. Verify official project license files and bundled OCCT notices before distribution; do not treat this table as a legal review.
- Existing implementation notes cite system `libGL` for CadQuery/OCP; headless deployment therefore needs an explicit package/image test rather than assuming a desktop stack. OCCT and FreeCAD are native geometry stacks with materially higher installation/package cost than a pure mesh fallback; exact RAM, CPU, and storage budgets have not been measured here.
- No new dependency was installed, and no candidate versions are invented in this report.

## High-confidence gaps found

1. **Import/export truthfulness:** `src/CAD/CADImporter.cpp` calls `STEPLoader::GenerateMockBody` / `IGESLoader::GenerateMockBody`, so current C++ STEP/IGES import path is not a real shape import. `src/Workshop3D/CADImporter.cpp` explicitly labels STEP import a placeholder proxy. The text STEP exporter in `src/CAD/CADImporter.cpp` is not proof of OCCT B-Rep export.
2. **Feature history:** Existing sketches, feature APIs, and FreeCAD bridge references do not establish a complete, recomputable, persisted feature graph with stable topology naming and driving dimensions.
3. **Booleans:** The Python service offers real OCCT boolean paths conditionally, but its fallback is mesh geometry. The native `BooleanCSG` is documented as scaffolded and cannot serve as exact geometry ownership.
4. **Assemblies:** A bridge data structure has IDs and names, but tested STEP assembly import preserving transforms, occurrence identity, colors/materials, and metadata was not available. Unsupported metadata must be reported explicitly by a future importer.
5. **Topology selection:** A mesh index or transient face enumeration is not a persistent B-Rep subshape identity. No verified selection round trip from viewport face/edge/vertex to an editable B-Rep entity was found.
6. **Persistence and meshes:** There is no verified save/reopen test retaining source geometry/feature history and invalidating stale meshes. No contract currently proves a surface display mesh is a volume mesh for FEA.
7. **Workflow/UI:** The CAD panel is text-to-CAD and STEP oriented, not the requested full interactive parametric workflow. No real UI interaction or gearbox recomputation was run.

## Increment delivered

Added a deliberately isolated, header-only model contract and test at `experimental/cad_contract/` (not included in application targets). It tests stable feature IDs, feature dependencies/references, downstream revision invalidation, topological ordering, and an explicit rule that surface rendering meshes are never accepted as volumetric finite-element meshes. It defines feature kinds for the requested operations but does not implement their geometry.

Verification run:

```text
g++ -std=c++20 -Wall -Wextra -Werror -pedantic \
  experimental/cad_contract/test_feature_graph.cpp \
  -o /tmp/szm_cad_contract_test
/tmp/szm_cad_contract_test
CAD feature contract tests passed
```

This is a small independent C++ test only. `cmake` is absent, no OCCT/FreeCAD/build123d/CadQuery/manifold3d modules were detected, and the application was not built or launched. No real geometry file, analytical volume/area/inertia fixture, STEP/IGES import, Boolean, viewport interaction, or export round trip was tested.

## Recommended next increment

1. Obtain/verify the shared integration baseline and target application build environment before touching shared importer/UI files.
2. Select one document/B-Rep authority after proving the installed OCCT-backed deployment path; make mesh a derived cache only. Record exact dependency versions and license notices.
3. Add real STEP/IGES reader/writer tests using small permissibly licensed fixtures; preserve assembly product hierarchy, occurrence transforms, persistent IDs, and whatever metadata the reader reports, with explicit loss notices.
4. Connect an editable feature/document graph to the kernel, including stable feature IDs, dimensions/constraints, datums, persistent naming, transaction/recompute errors, save/reopen, and stale-mesh invalidation. Implement kernel-backed extrusion, revolve, hole, fillet, chamfer, shell, sweep, loft, and union/difference/intersection as editable history nodes.
5. Connect B-Rep face/edge/vertex selection and Boolean result operands to the actual UI. Test real interaction, not just a headless ImGui harness.
6. Verify tessellation/cache/LOD and low-resource limits; GPU rendering is a presentation optimization only. Expose a distinct validated volume-mesh contract to FEA.
7. Build editable gearbox gears, shafts, and housing from parameterized definitions; change dimensions, recompute, save/reopen, export STEP, and compare volume, area, mass, and inertia against analytical or trusted-kernel fixtures.

**Completion gate remains unmet:** authoritative editable geometry, persistence, import/export, UI interaction, gearbox recomputation, and full regression tests must all work together before marking Roadmap 02 complete.
