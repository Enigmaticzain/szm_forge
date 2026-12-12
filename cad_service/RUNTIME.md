# CAD Kernel Runtime (exact B-Rep path)

This service owns solid geometry. When the exact OpenCascade kernel is available,
OpenCascade (via CadQuery/OCP) is authoritative for shape creation, mass
properties, and STEP export. When it is not available, the service falls back to
an explicit mesh-only path (`manifold3d`/`trimesh`) that is **not** a B-Rep
authority and cannot export STEP.

## Pinned version set (qualified)

| Component | Version | Role |
|---|---:|---|
| Python | 3.11.x | runtime |
| cadquery | 2.8.0 | Python B-Rep API |
| cadquery-ocp | 7.9.3.1.1 | OCP/OCCT 7.9.3 bindings (ABI-coupled wheel) |
| manifold3d | 3.5.5 | mesh boolean fallback |
| trimesh | 5.2.2 | mesh fallback / mesh export |
| shapely | 2.2.0 | sketch profile validation |
| fastapi | 0.165.2 | service API |
| uvicorn | 0.55.0 | ASGI server |

Source of truth: `cad_service/requirements.txt`.

ABI note: `cadquery-ocp==7.9.3.1.1` bundles OCCT 7.9.3. Do not mix OCP wheels
from a different OCCT minor without re-running the STEP round-trip probe.

## Native Linux dependencies (exact path)

The OCP wheel links OpenCascade's visualization module (`TKOpenGl`) and the OCP
extension against `libGL.so.1`. Headless B-Rep/STEP operations do not call GL,
but the dynamic linker must resolve `libGL.so.1` for the exact kernel to import.

Debian/Ubuntu:

```bash
sudo apt-get install -y libgl1
```

If `libGL.so.1` is missing, `import cadquery` fails with
`ImportError: libGL.so.1: cannot open shared object file` and the service
reports `exact_brep` unavailable while keeping mesh fallback usable.

## Reproducible setup

```bash
python3 -m venv .venv-cad
.venv-cad/bin/pip install -r cad_service/requirements.txt

# Qualify the runtime (prints JSON report; exit 0 = exact kernel qualified)
.venv-cad/bin/python -m cad_service.capability
```

Run the service:

```bash
.venv-cad/bin/uvicorn cad_service.main:app --host 0.0.0.0 --port 8010
```

## Capability/qualification probe

The probe is built into the service and also runnable standalone:

```bash
.venv-cad/bin/python cad_service/capability.py
```

It checks:
- native library resolution (`libGL.so.1`)
- exact B-Rep shape creation (10 mm cube, volume 1000 mm^3)
- STEP round trip (export STEP, reopen with independent `OCP.STEPControl` reader,
  measure volume via `BRepGProp.VolumeProperties`)
- mesh fallback availability

HTTP endpoints:
- `GET /health` / `GET /cad/health` — summary + capability flags
- `GET /cad/capabilities` / `GET /cad/info` — full probe/provenance report

## Representation contract

Every mass-properties result declares `geometry_representation` and
`measurement_method`:

- exact path: `exact_brep` / `OpenCascade_GProp` (`exact: true`)
- fallback path: `triangulated_solid` / `mesh_integration` (`exact: false`)

STEP export is exact-only. When the exact kernel is unavailable the service
returns HTTP 501 with a structured `exact_kernel_unavailable` detail; it does
not fabricate a STEP file from a mesh.

Mesh exports remain available in fallback mode but are labeled as
`triangulated_solid_fallback`.

## Dependency notices

- cadquery: Apache-2.0 (https://github.com/CadQuery/cadquery)
- cadquery-ocp: Apache-2.0 bindings + OpenCascade Technology Public License
  (https://github.com/CadQuery/OCP, https://dev.opencascade.org/)
- manifold3d: Apache-2.0 (https://github.com/elalish/manifold)
- trimesh: MIT (https://github.com/mikedh/trimesh)

Deployers must ship the applicable OCCT/OCP license notices with the selected
wheel and OCCT libraries.
