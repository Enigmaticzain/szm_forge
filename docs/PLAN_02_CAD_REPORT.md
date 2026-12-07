# Plan 02 — CAD integration report

## Implemented

- Added CadQuery/OpenCascade-backed STEP and IGES import, B-rep union and difference, and tessellated triangle mesh responses to the local external-engine bridge.
- Added a dedicated, pinned Python requirements file for the CAD bridge. The bridge validates request inputs and reports missing files, invalid geometry and unavailable kernel dependencies instead of returning placeholder geometry.
- Added a native C++ HTTP client that validates bridge mesh data and converts positions from millimetres to metres. Native STEP/IGES import now retains real vertices, normals and indices instead of generating a proxy box.
- Added mesh data to the EnTT scene, synchronization of active workshop assembly instances and transforms, and a native Workshop viewport path that depth-tests the imported triangles. The Workshop Library import action adds and frames the imported part.
- Preserved the React UI's existing separate, offline OpenCascade WASM STEP workflow.

## Verification performed

- Python bridge tests: **6 passed**, including real generated STEP and IGES files, union/difference volumes, a curved part, empty boolean result and error handling.
- C++ HTTP client, scene synchronization, depth rasterizer and mesh rendering tests: **passed** in standalone builds.
- Live bridge-to-C++ smoke test: imported a generated drilled STEP block, populated its ECS mesh and rasterized **520 triangles**; the pixel check verified the through-hole remained visible.
- Headless ImGui integration test: entered the STEP path and activated the actual Workshop Library import button against the running bridge, then checked the ECS mesh and viewport draw data.
- Existing React STEP import tests: **9 passed**.
- `git diff --check`: **passed**.

The sandbox lacked native OpenGL/Xrender system libraries. The OpenCascade tests used temporary loading stubs that abort if graphics functions are called; the geometry and boolean calculations were performed by the real OpenCascade kernel. The ImGui test used a headless context. A full desktop build and visual check in a real graphics environment were **not performed**.

## Limitations and follow-up

- The native Workshop viewport uses a CPU depth buffer, capped at 2048 pixels per dimension; selection uses projected bounds and large meshes may be slow.
- Boolean operations are available through the bridge API, not the UI; results are returned as meshes and cannot be reused as B-rep operands through this API.
- Assembly hierarchy/material preservation, exact B-rep editing, and persistence of imported mesh geometry in existing workshop save/load are not implemented. The browser's separate import path does not support IGES.
- The bridge accepts local filesystem paths and should only be exposed to trusted local callers.

See [CAD_BRIDGE.md](CAD_BRIDGE.md) for setup, API examples and reproducible test instructions.
