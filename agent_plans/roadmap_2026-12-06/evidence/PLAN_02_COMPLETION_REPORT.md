# Plan 02 — CAD and Parametric Geometry: completion report

**Date:** 2026-12-07
**Branch:** `arena/7af0cbe0-szm-forge` (base `369402bb5`)
**Commits:** `716074199` (kernel, service, bridge, C++, tests, UI panel, CI, evidence) plus the
report commit that adds this file.
**Kernel:** OpenCascade Technology 7.7.2.1 through the `OCP` bindings (`cadquery-ocp`
7.7.2.2b2), LGPL-2.1 with the OpenCascade exception.
**Verdict:** the kernel, service, bridge, C++ CAD layer and dashboard panel are done and
verified by reproducible gates. UI interaction testing in a real browser, surface modelling,
sheet metal and drawings are **not** done and are listed as open, not implied by completion.

---

## 1. What the request asked for, and the state of each part

| Requirement (roadmap Plan 02 + task statement) | Delivered | Evidence |
|---|---|---|
| One authoritative B-Rep kernel, no parallel geometry truth | `cad_kernel/` is the only geometry authority; `cad_service` refuses to start geometry work without it | `cad_kernel/README.md`, `cad_service/main.py` |
| Sketch + constraint system | points, lines, arcs, circles, rectangles, polygons, construction flags, parameters; Gauss-Newton solver with DOF counting and over-constraint diagnosis | `cad_kernel/sketch.py`, `constraints.py`, `test_cad_kernel_sketch.py` |
| Feature graph with recompute and stable naming | dependency-ordered recompute, per-feature `ok/error/skipped/suppressed`, parameter edits, suppression, reorder, persistence, face names matched by type + direction + bbox-normalised centroid | `cad_kernel/document.py`, `test_cad_kernel_features.py` |
| Primitives + modelling features with topology validation | box/cylinder/sphere/torus/cone, extrude, revolve, hole, boolean, fillet, chamfer, shell, sweep, loft; every result checked with `BRepCheck` | `cad_kernel/operations.py`, `occt.py` |
| Tessellation, measurement, mass properties | per-face mesh groups, normals, edge polylines, mesh-vs-B-Rep error, volume/area/centroid/centroidal inertia, density-based mass | `cad_kernel/tessellate.py`, `properties.py` |
| STEP/IGES/STL exchange | STEP read/write with XCAF product structure and names, IGES read, STL write, DXF sketch write, explicit history declaration | `cad_kernel/exchange.py`, fixtures |
| CAD-01 analytic fixtures (volume, area, CoM, inertia) | 9/9 checks pass, analytic error ~1e-10, tolerance rationale recorded | `cad_benchmark_results.json` |
| STEP round trip | volume/area ≤ 1e-9 relative, centroid ≤ 1e-6 mm; multi-product names survive | `CAD-01.step_round_trip`, `test_cad_kernel_exchange.py` |
| Invalid/open-profile failure with actionable diagnostics | `invalid_profile` lists open endpoints, degenerate edges, self-intersections; 422 with `code` + `diagnostics` | `CAD-01.invalid_profile`, `test_cad_kernel_sketch.py` |
| Missing capability = explicit error, never mock geometry | 503 `kernel_unavailable`, 501 `capability_unavailable`, 422 for invalid input; all placeholder CAD paths deleted | section 4 below |
| Dashboard exposure of the parametric workflow | CadWorkbench panel: build document, add features, tessellated preview, dimension edit, feature states, sketch DOF, selection stability, STEP export, error recovery | `webui/src/components/CadWorkbench.tsx`, `cad_http_flow.json` |

## 2. Verification performed (all re-runnable)

| Gate | Command | Result |
|---|---|---|
| CAD-01 analytic benchmark | `python scripts/cad/verify_kernel.py --require` | **9/9 PASS**, 1.36 s |
| Python suites | `python -m pytest ai_service/tests -q` | **147 passed, 5 skipped** |
| CAD-only suites | the six `test_cad_*` modules | **77 passed** |
| HTTP contract over the real stack | `python scripts/cad/smoke_http_flow.py --json …` | **26/26 PASS** (proxy → service → OCCT) |
| C++ CAD module | `g++ -std=c++20 -fsyntax-only -Wall -Wextra …` | clean |
| Frontend | `npx tsc --noEmit` (CadWorkbench), `vite build` | no type errors, production bundle builds |

Key measured numbers: plate-with-hole volume **23497.345175 mm³** vs closed form
23497.345175; after `dz 10→20` downstream volume 46994.690351 mm³ with names stable;
tessellation 120 triangles / 7 face groups with normals; STEP export 19033 bytes with
`feature_history: flattened` declared; `iges` export → 501.

Evidence files:
`cad_kernel_spike.json`, `cad_benchmark_results.json`, `cad_http_flow.json`,
`CAD_VERIFICATION_2026-12-07.md`, `PLAN_02_STATUS.md`.

## 3. Removed fake / fabricated CAD paths

| Location | Before | After |
|---|---|---|
| `ai_service/external_engine_bridge.py` `/cad/import`, `/cad/export` | hardcoded placeholder strings, fake `/tmp` path | real XCAF mesh payload and real STEP/STL writes through the kernel |
| `ai_service/external_engine_bridge.py` `/step/assembly/parse` | defined twice (second shadowed the first), text results dressed as geometry | once, with a `kernel_exchange` module attribute; text fallback explicitly labelled `ap214-text (no geometry)` |
| `src/CAD/STEPLoader.cpp`, `IGESLoader.*` | `GenerateMockBody` unit cube for any file, invented header fields | kernel-service import, real topology and product structure |
| `src/CAD/CADImporter.cpp` exporters | "STEP" file with an empty `MANIFOLD_SOLID_BREP`, cube STL | exact B-Rep export, explicit failure without a kernel |
| `cad_service/main.py` | `manifold3d` + `trimesh` fallback returning mesh-derived "mass properties" | OCP only, 503 `kernel_unavailable` when absent |

## 4. Defects found by verification and fixed

1. **Negative dimensions built mirrored solids.** `dz: -5` produced a valid part. Primitive
   constructors now validate positivity/finiteness and report `geometry_failure` with the
   received value.
2. **Skipped features served stale geometry.** When an upstream feature failed, dependents
   were marked `skipped` but kept the body computed from the now-invalid input, so
   `/properties` and `/mesh` returned old geometry. Their shapes are now dropped and the
   topology report carries `geometry_available: false` / `stale: true`.
3. **Unimplemented formats answered 422.** `iges`/`obj` export and `.obj` import now raise
   `CapabilityUnavailable` → 501 with a supported-format diagnostic.
4. **Loft/boolean edge cases** (`OuterWire` cast, quarter-cylinder overlap expectations,
   revolve-of-origin-circle zero volume) were kernel/test defects corrected during the
   build; see `CAD_VERIFICATION_2026-12-07.md`.

## 5. CI and operational wiring

* `verify-stack.yml`: new `verify-cad-kernel` job — installs `libgl1`/`libxrender1` plus the
  pinned wheel, runs the CAD-01 gate `--require`, the six CAD suites, and the 26-check HTTP
  smoke test against a real uvicorn instance; uploads evidence as an artifact.
* `full-build-release.yml`: release builds now install the OpenGL runtime and the kernel,
  assert `cad_service.main.KERNEL == 'opencascade'`, and run the CAD gate before packaging.
* `ai_service/requirements/group-02-cad.txt`: `cadquery-ocp==7.7.2.2b2` pinned, with the
  headless libGL note; CadQuery/build123d documented as optional wrappers.
* Container workaround: `scripts/cad/headless_gl_stub.sh` builds the missing `libGL`/
  `libXrender` shims (the kernel never calls OpenGL).

## 6. Explicitly NOT done (do not read as complete)

1. **Browser click-through** of the new CadWorkbench panel. The panel compiles, type-checks
   and its entire request flow is verified over HTTP, but no browser automation host was
   available, so validation level 6 (interaction) is open.
2. **Interactive sketch drawing, snapping, picking/selection highlight.** The solver and
   topology-name stability are verified numerically and shown read-only in the panel.
3. **Surface/freeform modelling (CAD-02), sheet metal (CAD-03), drawings/GD&T (CAD-04).**
   Registered as Open rows with no code.
4. **Full desktop CMake/CTest build with OCCT.** The `src/CAD` sources compile cleanly but
   the whole app was not linked and run here.
5. **Binary distribution licence review.** OCCT is LGPL-2.1 + exception; notices and the
   upstream exception text must be reviewed before shipping binaries.

## 7. How to reproduce

```bash
source scripts/cad/headless_gl_stub.sh        # only on hosts without libGL
python scripts/cad/generate_fixtures.py       # regenerate STEP fixtures
python scripts/cad/verify_kernel.py --require # CAD-01 gate (exit 1 fail, 2 missing kernel)

.venv/bin/uvicorn cad_service.main:app --host 0.0.0.0 --port 8010 &
cd webui/backend && PORT=8000 node server.js &
python scripts/cad/smoke_http_flow.py --json agent_plans/roadmap_2026-12-06/evidence/cad_http_flow.json

LD_LIBRARY_PATH=/tmp/glstub PYTHONPATH=.:ai_service .venv/bin/python -m pytest ai_service/tests -q
```

## 8. Suggested next increments

1. Browser acceptance pass over the existing panel; then interactive sketch plane and 3D
   picking using `face_groups`.
2. Desktop wiring: document open/save and selection ids from `/cad/kernel/*` into `src/CAD`.
3. A DXF/drawing fixture before claiming any drawing or GD&T capability.
4. Surface and sheet-metal spikes as their own registered capabilities.
