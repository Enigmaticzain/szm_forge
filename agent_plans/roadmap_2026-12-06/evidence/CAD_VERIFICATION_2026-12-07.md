# CAD verification record — 2026-12-07

**Scope:** Plan 02 work packages 1–7 and 9 on the kernel/service/library layers
(see `PLAN_02_STATUS.md` for the work-package mapping).
**Kernel:** OpenCascade Technology 7.7.2.1 through `cadquery-ocp` 7.7.2.2b2
(`OCP` Python bindings), LGPL-2.1 with the OpenCascade exception.
**Host:** Linux x86_64, Python 3.11.2, CPU-only container without libGL
(kernel used through `scripts/cad/headless_gl_stub.sh`; GL is never invoked by
the modelled paths).
**Not covered here:** UI acceptance in a launched app (validation level 6),
surface/freeform, sheet metal, drawings/GD&T, and any Windows/macOS claim.

## What was false before this change

| Location | Previous behaviour |
|---|---|
| `ai_service/external_engine_bridge.py` `/cad/import`, `/cad/export` | returned `status: success` with hardcoded placeholder strings and a fixed `/tmp` path (TODO PythonOCC). |
| `ai_service/external_engine_bridge.py` `/step/assembly/parse` | defined twice; the second definition silently shadowed the first, and the surviving copy reported `pythonocc`/text results as if geometry had been imported. |
| `src/CAD/STEPLoader.cpp` / `IGESLoader` | `GenerateMockBody` produced a unit cube for any STEP/IGES file; `ParseHeader` returned invented author/entity counts. |
| `src/CAD/CADImporter.cpp` exporters | wrote a "STEP" file containing a `MANIFOLD_SOLID_BREP` with no geometry, and an STL of a fixed unit cube. |
| `cad_service/main.py` | fell back to `manifold3d` + `trimesh` when OCCT was unavailable, returning mesh-derived "mass properties" as if they were C-AA results, and a mesh-only kernel identity. |

## What is true now

* `cad_kernel` is the only geometry authority; `cad_service` exposes it on port
  8010 and has **no** fallback kernel. Missing OCCT → HTTP 503
  `kernel_unavailable`.
* STEP/IGES import returns the real B-Rep, its assembly tree (XCAF labels),
  topology validity and exact mass properties. Exports write real STEP/STL and
  declare `feature_history: flattened`, `product_structure: retained` for
  multi-product files.
* `src/CAD` imports through the kernel service (`KernelClient`) and its STEP
  export refuses to run without an exact B-Rep source.
* A parametric feature graph (primitives, sketch extrude/revolve, boolean, hole,
  fillet, chamfer, shell, sweep, loft) with dependency-ordered recompute,
  per-feature error/skip states, suppression, parameter edits and persistent
  topology names is available through `/cad/kernel/*` and `cad_kernel.document`.
* Sketch + constraint solver reports DOF, over-constraint conflicts and
  actionable profile diagnostics (open endpoints, degenerate edges, self
  intersections) instead of a generic kernel exception.

## Reproduced commands and results

Environment (container without libGL):

```bash
source scripts/cad/headless_gl_stub.sh    # SZM_SITE_PACKAGES=<venv site-packages>
python scripts/cad/generate_fixtures.py   # regenerates ai_service/tests/fixtures/cad/*
python scripts/cad/verify_kernel.py       # writes cad_benchmark_results.json
python -m pytest ai_service/tests/test_cad_kernel_*.py ai_service/tests/test_cad_bridge.py -q

# full stack: cad_service :8010 + dashboard proxy :8000, then
python scripts/cad/smoke_http_flow.py --json agent_plans/roadmap_2026-12-06/evidence/cad_http_flow.json
```

`scripts/cad/verify_kernel.py` — **9/9 checks passed (0.93 s)**:

| Check | Result |
|---|---|
| `CAD-01.box` | volume/area/centroid/inertia relative error ≤ 1e-8 (exact for a box) |
| `CAD-01.curved` | cylinder, sphere, torus, cone volume/area ≤ 1e-8 (observed ~1e-10) |
| `CAD-01.booleans` | cut/fuse/common volume identities ≤ 1e-9 |
| `CAD-01.step_fixture` | `plate_with_hole.step` imported: 1 valid solid, volume/area ≤ 1e-8 vs closed form |
| `CAD-01.step_round_trip` | export→import volume/area ≤ 1e-9, centroid shift ≤ 1e-6 mm |
| `CAD-01.tessellation` | mesh volume within 0.1 % of B-Rep; one group per B-Rep face |
| `CAD-01.feature_edit` | `dz: 10 → 20` recomputes dependents, volume ≤ 1e-9, no face created/removed |
| `CAD-01.invalid_profile` | open profile rejected with endpoint diagnostics |
| `CAD-01.constraints` | rectangle solves fully constrained (DOF 0, residual ≤ 1e-9) |

Python suite: `147 passed, 5 skipped` for `ai_service/tests` (the skips are
pre-existing optional-dependency guards, e.g. `build123d`). The 77 CAD tests in
this change are `test_cad_kernel_geometry.py`, `test_cad_kernel_features.py`,
`test_cad_kernel_sketch.py`, `test_cad_kernel_exchange.py`,
`test_cad_kernel_service.py` and `test_cad_bridge.py`.

C++ CAD module: compiled warning-free with

```bash
g++ -std=c++20 -fsyntax-only -Wall -Wextra -I src -I src/CAD \
    -I build2/_deps/cpp_httplib-src -I build2/_deps/nlohmann_json-src/single_include \
    src/CAD/CADImporter.cpp src/CAD/KernelClient.cpp src/CAD/STEPLoader.cpp src/CAD/IGESLoader.cpp
```

The full desktop build is exercised by `.github/workflows/full-build-release.yml`
(added `libgl1` install + the kernel gate to that workflow).

## HTTP stack and UI panel

The dashboard's `CadWorkbench` component now owns a **Parametric kernel
document** panel: it creates a document, adds a box and a hole feature, renders
the kernel tessellation in three.js, shows per-feature state, sketch DOF status
and topology-name stability, applies dimension edits, exports STEP and surfaces
kernel diagnostics. It always ends at the kernel through
`/api/cad/kernel/*` (Vite/Express proxy → `cad_service` → OCCT); there is no
client-side geometry fallback.

`scripts/cad/smoke_http_flow.py` replays exactly the calls that panel makes
against the running stack. Result record:
`agent_plans/roadmap_2026-12-06/evidence/cad_http_flow.json` — **26/26 checks
passed** through the dashboard proxy at `http://127.0.0.1:8000/api/cad/kernel`,
including:

| Check | Observed |
|---|---|
| kernel identity | `OpenCASCADE Technology`, OCP bindings, 7.7.2.1, LGPL-2.1 + exception |
| plate-with-hole volume | 23497.345175 mm³ vs closed form 23497.345175 |
| tessellation | 120 triangles, 7 per-face groups, normals present |
| dimension edit `dz 10→20` | downstream volume 46994.690351 mm³, names stable |
| invalid edit `dz -5` | `geometry_failure` + diagnostics, dependent `skipped` |
| properties after failure | HTTP 422 `feature_unavailable` (no stale body) |
| export after failure | HTTP 422 before writing any file |
| recovery `dz 25` | recompute ok, geometry restored |
| STEP export | 19033 bytes, history `flattened` declared |
| `iges` export request | HTTP 501 `capability_unavailable` |

The frontend production build (`vite build`) and `tsc --noEmit` for
`CadWorkbench.tsx` pass. **Not yet done:** clicking the panel in a real browser
(this container has no browser automation host), so validation level 6 for the
CAD feature is still open.

## Defects found and fixed while verifying the UI flow

* Negative/zero dimensions used to be accepted by OCCT as mirrored solids
  (`dz: -5` produced a valid part). Primitive constructors now validate
  positivity/finiteness and raise `geometry_failure` with the received value.
* A feature skipped because an upstream feature failed kept serving the body
  computed from the previous, now-invalid input, so `/properties` and `/mesh`
  returned stale geometry. Skipped features now drop their shape, and the
  topology report carries `geometry_available: false` / `stale: true`.
* `iges`/`obj` export and `.obj` import returned 422 ("invalid request") for
  what is really an unimplemented capability. They now raise
  `CapabilityUnavailable` → 501 `capability_unavailable` with a supported-list
  diagnostic.

## Fixtures

| Fixture | Purpose | Expected values |
|---|---|---|
| `ai_service/tests/fixtures/cad/plate_with_hole.step` | STEP import + round trip | 60×40×10 mm plate, Ø8 through hole at (10,10): V = 24000 − 160π·10 ≈ 18973.45 mm³ |
| `ai_service/tests/fixtures/cad/multi_part_assembly.step` | XCAF product structure and names | Block 30×20×10 = 6000 mm³, Pin Ø6×25 = 225π ≈ 706.86 mm³, names `Block`/`Pin` must survive |
| `ai_service/tests/fixtures/cad/expected_properties.json` | analytic reference + tolerance rationale | generated by `scripts/cad/generate_fixtures.py` |

Tolerance rationale: OCCT integrates analytic surfaces exactly; the observed
relative error is ~1e-10 (floating point plus 6-decimal reporting), so 1e-8
leaves ~100× margin and remains far tighter than any tessellated approximation.
Tessellation checks use 0.1 % because they are a display-quality statement, not
an engineering measurement.

## Capability matrix for this change

| Capability | Status | Evidence |
|---|---|---|
| Exact B-Rep primitives + booleans | **Verified (1–2, 5)** | `verify_kernel.py`, `test_cad_kernel_geometry.py` |
| Feature graph, edit/recompute, suppression | **Verified (1, 5)** | `test_cad_kernel_features.py`, `CAD-01.feature_edit` |
| Topology naming across dimension edits | **Verified (1)** for the plate/hole case | `topology_report`, `test_topology_names_survive_dimension_edits` |
| Sketch tools + constraint solver | **Verified (1)** | `test_cad_kernel_sketch.py` |
| STEP/IGES import, STEP/STL export, history declaration | **Verified (1, 5)** | `test_cad_kernel_exchange.py`, `test_cad_bridge.py` |
| Service/bridge error contract (503 vs 422) | **Verified (1)** | `test_cad_kernel_service.py`, `test_cad_bridge.py` |
| C++ import/export through the kernel | **Implemented (source), compile-checked** | `src/CAD/*`, syntax-only compile above; full-app run is the pending gate |
| UI parametric workflow (sketch → feature → edit → selection) | **Implemented, HTTP-verified, browser click-through pending** | `webui/src/components/CadWorkbench.tsx`, `cad_http_flow.json` |
| Surface/freeform, sheet metal, drawings, GD&T | **Not implemented** | registered separately, see `FEATURE_REGISTRY.md` |

## Pending gates (do not claim CAD complete)

1. UI acceptance: perform sketch → constraint → extrude → dimension edit →
   selection → error recovery in the launched application.
2. Full desktop build + CTest with the new `src/CAD` sources on a runner with
   the OpenCascade/httplib dependencies.
3. Surface/freeform, sheet metal, drawings/GD&T as separate registered
   capabilities with their own fixtures.
4. License/provenance review of the pinned OCCT release (`OCCT_LGPL_EXCEPTION.txt`
   + third-party notices) before distributing binaries.
