# CAD bridge (Plan 02)

The local external-engine bridge imports STEP (`.step`, `.stp`) and IGES
(`.iges`, `.igs`) using CadQuery/OpenCascade. It can also union or subtract
two files as B-reps. The response contains a triangle mesh, not a serialized
B-rep: boolean results cannot currently be used as inputs to another operation.

Install the system OpenGL libraries required by CadQuery/OCP (on
Debian/Ubuntu, `libgl1` and `libxrender1`) and use a dedicated environment:

```sh
python3 -m venv .venv-cad
. .venv-cad/bin/activate
python -m pip install -r ai_service/requirements/cad-bridge.txt
python -m ai_service.external_engine_bridge
```

The dedicated requirements pin the tested CadQuery version. Avoid installing
`cadquery-ocp-novtk` into the same environment: it and `cadquery-ocp` both
install the `OCP` namespace and may overwrite each other's binaries. The
project's broader CAD requirements include other tooling and can pull in both.
Other bridge endpoints may require additional dependencies.

The bridge listens on `127.0.0.1:8003`. It accepts **server-side paths**, not
browser uploads. Run it only as a trusted local service: callers can request
that the process read local files. Do not expose it to untrusted networks.

```sh
curl -X POST http://127.0.0.1:8003/cad/import -H 'Content-Type: application/json' \
  -d '{"file_path":"/absolute/path/to/part.step","tolerance":0.1}'
curl -X POST http://127.0.0.1:8003/cad/boolean -H 'Content-Type: application/json' \
  -d '{"a_path":"/absolute/path/to/a.step","b_path":"/absolute/path/to/b.step","operation":"difference"}'
```

Operations are `union` and `difference` (A minus B). Tolerance is a positive
relative linear meshing deflection (default 0.1); the angular tolerance
is 0.1 radians. `mesh.vertices` and `mesh.normals` are flat xyz arrays,
`mesh.indices` contains zero-based triangle indices, and `mesh.units` is
`mm`. Normals are per triangle to preserve sharp edges. Empty, invalid or
unreadable geometry is an error; there is no proxy mesh fallback.

The native `CADIntegration` client validates the response and converts
positions from millimetres to metres. `CADImporter` returns the mesh in its
import result; the native Workshop importer stores it in a `Part` instead of a
placeholder box. Adding the part to the active assembly creates an EnTT entity
with the mesh and synchronized instance transform. The Workshop viewport draws
those triangles; selected/hovered bounds remain visible for manipulation.

To try this in the native desktop, start the bridge, run the desktop app with
`SZM_NATIVE_WORKSHOP_UI=1`, enter an absolute STEP or IGES path in **Workshop
Library → Import Path**, and choose **Import External Part**. The import is
added to the active assembly and framed in the Workshop Viewport. Use **Frame
Selection** (or F over the canvas) to fit it again. Import errors are reported
in the panel and detailed errors are logged to the console.

The workshop canvas projects the ECS mesh into a CPU depth buffer, then draws
colored pixel spans with ImGui; intersections are depth-tested per pixel.
The buffer is capped at 2048 pixels per dimension, selection uses projected
bounds, and large meshes can be slow. Assembly hierarchy/material preservation and exact B-rep editing are not implemented;
booleans are exposed through the bridge API, not the native UI. Existing
workshop save/load does not serialize mesh geometry. The React desktop UI has a
separate offline OpenCascade WASM STEP importer and does not call this bridge;
IGES browser import and a boolean UI are not wired.

## Transient sketch extrusion DTO units

The native embedded HTTP service and Python CAD service both accept
`POST /api/sketch/extrude`; the Python service additionally keeps the legacy
`/cad/sketch/extrude` alias. SketchEditor-authored 2D coordinates are
millimetres. Native requests may state `sketch.units: "mm"`; older UI DTOs
that omit that field retain their historical millimetre coordinates. Native
callers with metre sketch coordinates must send `sketch.units: "m"`.

A bare `distance` is metres for compatibility with the desktop UI (for example,
`0.006` means 6 mm). Millimetre depths must be explicit with
`distance_unit: "mm"`. Both services convert exactly once at the request
boundary; zero, signed, non-finite and unsupported-unit depths are rejected.
This preview API is transient and does not alter durable CAD document fields,
which remain millimetres.

The portable desktop launcher normally binds its embedded UI/API at loopback
port 8000. To run another instance beside an existing Forge process, choose a
free port, for example `SZM_API_PORT=18000 ./run-desktop.sh`; identity and UI
resolution remain tied to that executable's adjacent bundle.

Tests (with `pytest` and the selected CAD requirements installed):

```sh
python -m pytest ai_service/tests/test_cad_bridge_contract.py ai_service/tests/test_cad_bridge.py
```

The second suite creates real STEP and IGES files and checks mesh winding and
boolean volumes. In a desktop CMake build, `ctest -R 'cad_integration|workshop_scene_sync|workshop_rasterizer|workshop_mesh_render'`
tests the C++ HTTP client, ECS synchronization, and intersecting-triangle depth.
For a live smoke test, start the bridge and generate a 10 mm drilled block:

```sh
python -c 'import cadquery as cq; cq.exporters.export(cq.Workplane("XY").box(10,10,10).faces(">Z").workplane().hole(4), "drilled_block.step")'
./build/src/Workshop3D/test_workshop_cad_live "$(pwd)/drilled_block.step"
```

This checks the live bridge, metre conversion, ECS mesh and depth-buffered
image, including the through hole. On Linux, the following additionally drives
the real ImGui import field and button, verifies the resulting ECS geometry,
and checks viewport draw data:

```sh
scripts/test_cad_ui_headless.sh "$(pwd)/drilled_block.step"
```
It needs Dear ImGui, EnTT, cpp-httplib and nlohmann/json headers and sources;
set `IMGUI_DIR`, `ENTT_INCLUDE_DIR`, `HTTPLIB_INCLUDE_DIR` and
`JSON_INCLUDE_DIR` when they are not in the script's default locations. This
headless test does not replace a visual check of a full desktop build.
