# `cad_kernel` — authoritative CAD kernel

OpenCascade Technology (OCCT) through the `OCP` Python bindings is the **single
authoritative geometry representation** of SZM Forge. This package owns exact
B-Rep modelling, the parametric feature graph, the 2D sketch/constraint model,
tessellation for display, mass properties and STEP/IGES/STL exchange.

Nothing else in the repository is allowed to become a second geometry truth:

* CadQuery/build123d remain optional convenience wrappers in
  `ai_service/cad_backends.py` for legacy text-to-CAD endpoints. They wrap the
  same OCCT kernel; new work belongs here.
* The removed `manifold3d`/`trimesh` fallback in `cad_service` produced meshes
  that looked like engineering results. It is gone: a missing kernel is now an
  explicit HTTP 503 capability gap.
* `src/CAD` (C++) no longer synthesises stand-in bodies. STEP/IGES import asks
  the kernel service for a tessellation; exports fail loudly when no exact
  B-Rep source is configured.

```
UI / C++ / bridge ──HTTP──► cad_service (port 8010) ──► cad_kernel ──► OCCT (OCP)
                                   │
                                   └── cad_kernel/service.py (feature graph API)
```

## Units and conventions

| Quantity | Unit |
|---|---|
| length | mm |
| angle | degrees (radians internal to OCCT) |
| volume | mm³ |
| area | mm² |
| inertia (density-free) | mm⁵ |
| inertia with density | kg·mm² |
| mass | kg |

Sketches live in the XY plane at Z = 0. STEP files are written in millimetres
with the AP214IS schema by default.

## Modules

| Module | Responsibility |
|---|---|
| `occt.py` | import guard, version/license provenance, shape helpers, validity (`BRepCheck`), deterministic face/edge signatures |
| `operations.py` | primitives, extrude, revolve, boolean, hole, fillet, chamfer, shell, sweep, loft; selection by stable id or signature predicate |
| `properties.py` | volume, area, centre of mass, centroidal inertia, bbox, distances, `assert_solid` |
| `tessellate.py` | display mesh with per-face attribution, edge polylines, mesh-vs-B-Rep volume error, picking |
| `exchange.py` | STEP read/write (XCAF product structure), IGES read, STL write, DXF sketch write, history declarations |
| `sketch.py` | points/entities/constraints, profile validation, OCCT wire and planar face construction |
| `constraints.py` | Gauss-Newton solver, DOF counting, over-constraint diagnosis |
| `document.py` | feature graph: dependencies, recompute, parameter edits, suppression, reorder, persistence, topology naming |
| `service.py` | FastAPI router mounted at `/cad/kernel/*` |

## Error model

All failures derive from `KernelError` and carry `code`, `message`,
`diagnostics` and `context`:

| Exception | code | HTTP |
|---|---|---|
| `KernelUnavailable` | `kernel_unavailable` | 503 |
| `GeometryFailure` | `geometry_failure` | 422 |
| `TopologyFailure` | `topology_failure` | 422 |
| `InvalidProfile` | `invalid_profile` | 422 |
| `ConstraintFailure` | `constraint_failure` | 422 |
| `ExchangeFailure` | `exchange_failure` | 422 |
| `CapabilityUnavailable` | `capability_unavailable` | 501 |

A success payload never contains placeholder geometry: imports report
`surface_only` when a file has no solid, exports declare what history they
retained or flattened, and unsupported formats answer 501. A feature whose
upstream input failed is marked `skipped` and its previously computed body is
discarded, so a 422 is returned rather than a stale shape.

## Feature graph

```python
from cad_kernel.document import KernelDocument
from cad_kernel.sketch import Sketch

document = KernelDocument("bracket")
plate = document.add_box(60, 40, 10, name="Plate")
# a constrained sketch is a feature input, not a separate body store
profile = Sketch("rib")
profile.add_rectangle(50, 30)
rib = document.add_extrude(profile, 12, operation="add", target=plate.id)
document.recompute()

document.edit_parameter(plate.id, {"dz": 20})       # recomputes plate + dependents
document.topology_report(plate.id)["selection_stable"]  # True when names survived
document.export("/tmp/bracket.step", "step")       # history: flattened, products: retained
```

`recompute()` returns a per-feature state (`ok`, `error`, `skipped`,
`suppressed`) with diagnostics. Failed features remove their geometry and block
dependents explicitly — there is no silent partial success.

## Design decisions worth knowing

* **Deterministic ordering.** Faces and edges are sorted by their geometric
  signature before returning ids, so the id the UI picks is the id the kernel
  consumes on the next call.
* **Topology naming.** Each recompute matches stored names to new faces using
  surface type + normal/axis + bbox-normalised centroid, so a driving-dimension
  edit keeps selections. Genuinely new/removed faces are reported.
* **Exact mass properties only.** Tessellation error is reported for display
  quality, never used to answer an engineering question.
* **STEP history honesty.** STEP stores geometry, not history: exports always
  declare `feature_history: flattened`, and multi-body exports use XCAF so the
  product structure and part names survive.

## Verification

```bash
# release gate (exit 1 on failure, 2 when the kernel is missing)
python scripts/cad/verify_kernel.py --require

# fixtures used by the gate and the test suite
python scripts/cad/generate_fixtures.py
python -m pytest ai_service/tests/test_cad_kernel_*.py ai_service/tests/test_cad_bridge.py -q

# kernel selection spike (writes evidence JSON)
python scripts/cad/kernel_spike.py
```

Evidence lives in `agent_plans/roadmap_2026-12-06/evidence/`:
`cad_kernel_spike.json`, `cad_benchmark_results.json`, `PLAN_02_STATUS.md`,
`CAD_VERIFICATION_2026-12-07.md`.

Headless containers whose OCP wheel cannot find `libGL.so.1` can use
`source scripts/cad/headless_gl_stub.sh` (documented workaround; installing
`libgl1` is preferred). The kernel paths never call OpenGL.

## License and provenance

* OCCT: LGPL-2.1 **with the OpenCascade exception** — inspect the upstream
  `OCCT_LGPL_EXCEPTION.txt` for any pinned release before distributing binaries,
  keep the notices and prefer dynamic linking (the OCP wheel does this).
* OCP bindings (`cadquery-ocp` wheel): same OCCT kernel, distributed by the
  CadQuery project (Apache-2.0 tooling around the LGPL kernel).
* CadQuery (Apache-2.0) and build123d (Apache-2.0) stay optional adapters.
* FreeCAD headless (LGPL-2.1+) is an optional document-generation path in
  `ai_service/text_to_cad.py`; no FreeCAD source is copied into this repository.

Pin the wheel version in `ai_service/requirements/group-02-cad.txt` when
changing the kernel; the spike and benchmark records name the exact version
they ran on.

## Known limitations

* Surface/freeform and sheet-metal modelling are not implemented (registered as
  separate capabilities in `FEATURE_REGISTRY.md`).
* Drawings (views, dimensions, GD&T) are not implemented.
* The constraint solver covers the constraint set in
  `constraints.SUPPORTED_CONSTRAINTS`; anything else raises instead of being
  ignored.
* Fillet/chamfer/shell accept edges and faces by id or geometric predicate; no
  variable-radius or setback control yet.
* Loft accepts planar sections placed at Z offsets; guided lofts are out of
  scope for now.
