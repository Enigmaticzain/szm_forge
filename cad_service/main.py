"""SZM Forge — CAD kernel service (port 8010).

One authoritative geometry kernel: **OpenCascade Technology** through its
``OCP`` Python bindings. The service does not maintain a second mesh-based
geometry authority: if the kernel is unavailable the B-Rep routes answer HTTP
503 with ``code="kernel_unavailable"`` instead of returning approximated
geometry that looks like a real result.

Routes
------
* ``/health``, ``/cad/health``      — kernel identity, version, capabilities.
* ``/cad/info``                     — full capability/provenance report.
* ``/cad/kernel/*``                 — feature-graph document API (see
  ``cad_kernel/service.py``): documents, features, edits, mesh, properties,
  topology, STEP import/export, sketch solve/extrude.
* ``/cad/mass-properties``          — exact B-Rep mass properties for a spec.
* ``/cad/export``                   — STEP (exact B-Rep) / STL (from the exact
  B-Rep tessellation) for a spec.

Units: millimetres, degrees.

Run:
    .venv/bin/uvicorn cad_service.main:app --host 0.0.0.0 --port 8010
"""

from __future__ import annotations

import io
import tempfile
from pathlib import Path
from typing import List, Literal, Optional, Union

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from cad_kernel import errors as kernel_errors
from cad_kernel import exchange as kernel_exchange
from cad_kernel import occt as kernel_occt
from cad_kernel import operations as kernel_ops
from cad_kernel import properties as kernel_props
from cad_kernel import tessellate as kernel_mesh
from cad_kernel.errors import KernelError, KernelUnavailable
from cad_kernel.service import create_router as create_kernel_router
from cad_kernel.sketch import Sketch

_KERNEL_INFO = kernel_occt.occt_info()
KERNEL = "opencascade" if _KERNEL_INFO["available"] else "unavailable"
STEP_CAPABLE = bool(_KERNEL_INFO["available"])
_KERNEL_DETAIL = (
    f"OpenCascade Technology {_KERNEL_INFO['version']} via OCP "
    f"({_KERNEL_INFO['license']})"
    if _KERNEL_INFO["available"]
    else f"OpenCascade unavailable: {_KERNEL_INFO['error']}"
)

app = FastAPI(title="SZM Forge CAD Kernel Service", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(create_kernel_router())


@app.exception_handler(KernelError)
async def kernel_error_handler(request: Request, exc: KernelError) -> JSONResponse:
    """Every kernel failure keeps its code, diagnostics and HTTP status."""

    return JSONResponse(status_code=exc.http_status, content=exc.to_dict())


# ---------------------------------------------------------------------------
# Spec models (kept for the existing UI/workbench contract)
# ---------------------------------------------------------------------------


class BoxSpec(BaseModel):
    kind: Literal["box"] = "box"
    length: float = 10.0
    width: float = 10.0
    height: float = 10.0


class CylinderSpec(BaseModel):
    kind: Literal["cylinder"] = "cylinder"
    radius: float = 5.0
    height: float = 10.0


class SphereSpec(BaseModel):
    kind: Literal["sphere"] = "sphere"
    radius: float = 5.0


class TubeSpec(BaseModel):
    kind: Literal["tube"] = "tube"
    outer_radius: float = 8.0
    inner_radius: float = 4.0
    height: float = 10.0


class HoleSpec(BaseModel):
    center: List[float] = Field(..., description="[x, y] in mm")
    radius: float


class SketchSpec(BaseModel):
    kind: Literal["sketch"] = "sketch"
    points: List[List[float]] = Field(..., description="closed polygon, mm")
    height: float = 10.0
    holes: List[HoleSpec] = []


class BooleanSpec(BaseModel):
    kind: Literal["boolean"] = "boolean"
    op: Literal["fuse", "cut", "intersect"]
    a: "Spec"
    b: "Spec"


Spec = Union[BoxSpec, CylinderSpec, SphereSpec, TubeSpec, SketchSpec, BooleanSpec]
BooleanSpec.model_rebuild()


class MassPropertiesRequest(BaseModel):
    spec: Spec
    density_kg_m3: Optional[float] = None


class ExportRequest(BaseModel):
    spec: Spec
    format: Literal["stl", "step", "obj", "ply", "glb"] = "stl"
    deflection: float = 0.1


# ---------------------------------------------------------------------------
# Spec -> exact B-Rep
# ---------------------------------------------------------------------------


def _require_kernel() -> None:
    if not STEP_CAPABLE:
        raise KernelUnavailable(
            "OpenCascade (OCP) is not importable; this service has no fallback "
            "geometry kernel because a mesh is not an engineering result.",
            diagnostics=[_KERNEL_DETAIL],
        )


def _sketch_face(spec: SketchSpec):
    sketch = Sketch(name="spec-profile")
    if len(spec.points) < 3:
        raise kernel_errors.InvalidProfile(
            "sketch needs at least 3 points",
            diagnostics=[f"received {len(spec.points)} point(s)"],
        )
    point_ids = [sketch.add_point(float(p[0]), float(p[1])) for p in spec.points]
    for index in range(len(point_ids)):
        sketch.add_line(point_ids[index], point_ids[(index + 1) % len(point_ids)])
    report = sketch.validate_profile()
    if not report["valid"]:
        raise kernel_errors.InvalidProfile(
            "sketch profile is not a valid closed polygon",
            diagnostics=report["issues"],
        )
    return sketch.to_face()


def _build_shape(spec: Spec):
    _require_kernel()
    if isinstance(spec, BoxSpec):
        return kernel_occt.make_box(spec.length, spec.width, spec.height)
    if isinstance(spec, CylinderSpec):
        return kernel_occt.make_cylinder(spec.radius, spec.height)
    if isinstance(spec, SphereSpec):
        return kernel_occt.make_sphere(spec.radius)
    if isinstance(spec, TubeSpec):
        if spec.inner_radius >= spec.outer_radius:
            raise kernel_errors.GeometryFailure(
                "tube inner radius must be smaller than the outer radius",
                context={"inner": spec.inner_radius, "outer": spec.outer_radius},
            )
        outer = kernel_occt.make_cylinder(spec.outer_radius, spec.height)
        inner = kernel_occt.make_cylinder(spec.inner_radius, spec.height)
        return kernel_ops.boolean("cut", outer, inner)
    if isinstance(spec, SketchSpec):
        face = _sketch_face(spec)
        solid = kernel_ops.extrude(face, spec.height)
        for hole in spec.holes:
            solid = kernel_ops.hole(solid, (float(hole.center[0]), float(hole.center[1]), 0.0),
                                    float(hole.radius))
        return solid
    if isinstance(spec, BooleanSpec):
        op = {"fuse": "fuse", "cut": "cut", "intersect": "common"}[spec.op]
        return kernel_ops.boolean(op, _build_shape(spec.a), _build_shape(spec.b))
    raise kernel_errors.GeometryFailure("unknown spec kind")


def _kernel_error_response(exc: KernelError) -> HTTPException:
    return HTTPException(status_code=exc.http_status, detail=exc.to_dict())


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/health")
@app.get("/cad/health")
def health():
    capabilities = kernel_occt.kernel_capability_report()
    return {
        "status": "healthy" if STEP_CAPABLE else "degraded",
        "service": "SZM_CAD_Kernel",
        "kernel": KERNEL,
        "detail": _KERNEL_DETAIL,
        "kernel_version": capabilities["version"],
        "license": capabilities["license"],
        "step_capable": STEP_CAPABLE,
        "brep": capabilities["available"],
        "units": "mm",
        "flow": "UI -> project -> OpenCascade kernel -> result",
    }


@app.get("/cad/info")
def info():
    return kernel_occt.kernel_capability_report()


@app.post("/cad/mass-properties")
def mass_properties_route(req: MassPropertiesRequest):
    _require_kernel()
    try:
        shape = _build_shape(req.spec)
        report = kernel_props.mass_properties(shape, req.density_kg_m3)
    except KernelError as exc:
        raise _kernel_error_response(exc) from exc
    report["kernel"] = KERNEL
    report["spec"] = req.spec.model_dump()
    return report


_MEDIA = {
    "stl": "model/stl",
    "step": "application/step",
}


@app.post("/cad/export")
def export_route(req: ExportRequest):
    _require_kernel()
    if req.format not in ("stl", "step"):
        raise HTTPException(
            status_code=501,
            detail=(
                f"'{req.format}' export is not implemented by the authoritative B-Rep kernel. "
                "Supported: step (exact B-Rep), stl (exact B-Rep tessellation)."
            ),
        )
    try:
        shape = _build_shape(req.spec)
        suffix = ".step" if req.format == "step" else ".stl"
        target = Path(tempfile.mkdtemp(prefix="szm_cad_export_")) / f"szm-part{suffix}"
        if req.format == "step":
            kernel_exchange.export_step(shape, str(target))
        else:
            kernel_exchange.export_stl(shape, str(target), deflection=req.deflection)
        data = target.read_bytes()
    except KernelError as exc:
        raise _kernel_error_response(exc) from exc
    return Response(
        content=data,
        media_type=_MEDIA[req.format],
        headers={
            "Content-Disposition": f'attachment; filename="szm-part.{req.format}"',
            "X-SZM-Kernel": f"opencascade-{_KERNEL_INFO['version']}",
        },
    )


@app.post("/cad/tessellate")
def tessellate_route(req: MassPropertiesRequest):
    """Exact B-Rep tessellation with face attribution (viewport payload)."""

    _require_kernel()
    try:
        shape = _build_shape(req.spec)
        mesh = kernel_mesh.tessellate(shape, deflection=0.1)
    except KernelError as exc:
        raise _kernel_error_response(exc) from exc
    mesh["quality"] = kernel_mesh.tessellation_quality(mesh)
    return mesh


@app.post("/cad/validate")
def validate_route(req: MassPropertiesRequest):
    """Topology validation report for a spec (used by the UI before export)."""

    _require_kernel()
    try:
        shape = _build_shape(req.spec)
        check = kernel_occt.check_shape(shape)
    except KernelError as exc:
        raise _kernel_error_response(exc) from exc
    return {"valid": check["valid"], "topology": check, "kernel": KERNEL}
