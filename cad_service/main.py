"""
SZM Forge — CAD kernel service.

Assembly strategy: no geometry kernel written from scratch. Two free,
existing kernels are supported behind one API:

  1. OpenCascade via cadquery/OCP (LGPL/MIT bindings) — exact B-Rep,
     STEP export. Requires system libGL (present on normal desktops).
  2. manifold3d (Apache-2.0) + trimesh (MIT) — headless mesh-solid kernel
     with robust exact booleans. Used automatically as fallback.

Units everywhere: millimetres.

Run:  .venv/bin/uvicorn cad_service.main:app --host 0.0.0.0 --port 8010
"""

from __future__ import annotations

import io
import json
from typing import List, Literal, Optional, Union

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

import numpy as np
import trimesh
from shapely.geometry import Polygon

# --- optional exact B-Rep kernel (OpenCascade via cadquery) -----------------
try:  # pragma: no cover - depends on system libGL
    import cadquery as cq
    from cadquery import exporters

    KERNEL = "opencascade"
    STEP_CAPABLE = True
    _KERNEL_DETAIL = f"OpenCascade (OCP) via cadquery {getattr(cq, '__version__', '?')}"
except Exception as _exc:  # noqa: BLE001
    cq = None
    exporters = None
    KERNEL = "manifold"
    STEP_CAPABLE = False
    _KERNEL_DETAIL = f"manifold3d + trimesh {trimesh.__version__} (headless; cadquery unavailable: {type(_exc).__name__})"

app = FastAPI(title="SZM Forge CAD Kernel Service", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Specs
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
Spec = Union[BoxSpec, CylinderSpec, SphereSpec, TubeSpec, SketchSpec, BooleanSpec]


class MassPropertiesRequest(BaseModel):
    spec: Spec
    density_kg_m3: Optional[float] = None


class ExportRequest(BaseModel):
    spec: Spec
    format: Literal["stl", "step", "obj", "ply", "glb"] = "stl"


# ---------------------------------------------------------------------------
# Kernel backends — everything returns a trimesh.Trimesh at the boundary
# ---------------------------------------------------------------------------

def _build_mesh(spec: Spec) -> trimesh.Trimesh:
    if isinstance(spec, BoxSpec):
        return trimesh.creation.box(extents=(spec.length, spec.width, spec.height))
    if isinstance(spec, CylinderSpec):
        return trimesh.creation.cylinder(radius=spec.radius, height=spec.height, sections=64)
    if isinstance(spec, SphereSpec):
        return trimesh.creation.icosphere(subdivisions=4, radius=spec.radius)
    if isinstance(spec, TubeSpec):
        return trimesh.creation.annulus(
            r_min=spec.inner_radius, r_max=spec.outer_radius, height=spec.height, sections=64
        )
    if isinstance(spec, SketchSpec):
        if len(spec.points) < 3:
            raise HTTPException(status_code=422, detail="sketch needs >= 3 points")
        shell = [(p[0], p[1]) for p in spec.points]
        # shapely needs holes as rings; approximate circles as polygons
        from shapely.geometry import Point

        hole_rings = []
        for h in spec.holes:
            hole_rings.append(Point(h.center[0], h.center[1]).buffer(h.radius, resolution=16).exterior.coords)
        poly = Polygon(shell, holes=hole_rings)
        if not poly.is_valid:
            poly = poly.buffer(0)
        try:
            return trimesh.creation.extrude_polygon(poly, spec.height)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"sketch extrude error: {exc}") from exc
    if isinstance(spec, BooleanSpec):
        a = _build_mesh(spec.a)
        b = _build_mesh(spec.b)
        op = {"fuse": "union", "cut": "difference", "intersect": "intersection"}[spec.op]
        try:
            return getattr(trimesh.boolean, op)([a, b], engine="manifold")
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"boolean error: {exc}") from exc
    raise HTTPException(status_code=400, detail="unknown spec kind")


def _mass_from_mesh(mesh: trimesh.Trimesh, density: Optional[float]) -> dict:
    mp = mesh.mass_properties  # density=1 → volume-weighted
    volume = float(mp["volume"])
    com = mp["center_mass"]
    lo, hi = mesh.bounds
    out = {
        "kernel": KERNEL,
        "units": {"length": "mm", "volume": "mm^3", "area": "mm^2"},
        "volume_mm3": round(volume, 4),
        "surface_area_mm2": round(float(mesh.area), 4),
        "center_of_mass_mm": [round(float(c), 4) for c in com],
        "bounding_box_mm": {
            "min": [round(float(v), 4) for v in lo],
            "max": [round(float(v), 4) for v in hi],
            "size": [round(float(hi[i] - lo[i]), 4) for i in range(3)],
        },
        "watertight": bool(mesh.is_watertight),
        "triangles": int(len(mesh.faces)),
    }
    if density:
        out["mass_kg"] = round(volume * 1e-9 * float(density), 6)
    return out


def _build(spec: Spec) -> trimesh.Trimesh:
    """Public builder used by routes."""
    return _build_mesh(spec)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/health")
@app.get("/cad/health")  # alias so the node proxy's /api/cad/health works
def health():
    return {
        "status": "healthy",
        "service": "SZM_CAD_Kernel",
        "kernel": KERNEL,
        "detail": _KERNEL_DETAIL,
        "step_capable": STEP_CAPABLE,
        "units": "mm",
    }


@app.post("/cad/mass-properties")
def mass_properties_route(req: MassPropertiesRequest):
    try:
        mesh = _build(req.spec)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"kernel error: {exc}") from exc
    return _mass_from_mesh(mesh, req.density_kg_m3)


_MEDIA = {
    "stl": "model/stl",
    "step": "application/step",
    "obj": "model/obj",
    "ply": "model/ply",
    "glb": "model/gltf-binary",
}


@app.post("/cad/export")
def export_route(req: ExportRequest):
    if req.format == "step" and not STEP_CAPABLE:
        raise HTTPException(
            status_code=501,
            detail="STEP export needs the OpenCascade backend (system libGL). "
                   "Use stl/obj/ply/glb, or run on a desktop with libGL installed.",
        )
    try:
        if STEP_CAPABLE and req.format in ("stl", "step"):
            # exact B-Rep path (only meaningful formats for OCC)
            wp = _cq_build(req.spec) if cq is not None else None
            if wp is not None:
                buf = io.BytesIO()
                export_type = "STEP" if req.format == "step" else "STL"
                if export_type == "STL":
                    exporters.export(wp.val(), buf, exportType="STL", tolerance=0.01, angularTolerance=0.1)
                else:
                    exporters.export(wp.val(), buf, exportType="STEP")
                data = buf.getvalue()
            else:
                raise RuntimeError("cadquery build failed")
        else:
            mesh = _build(req.spec)
            data = mesh.export(file_type=req.format if req.format != "glb" else "glb")
            if isinstance(data, str):
                data = data.encode()
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"export error: {exc}") from exc
    return Response(
        content=data,
        media_type=_MEDIA[req.format],
        headers={"Content-Disposition": f'attachment; filename="szm-part.{req.format}"'},
    )


if STEP_CAPABLE:

    def _cq_build(spec: Spec):  # exact B-Rep build (cadquery)
        try:
            if isinstance(spec, BoxSpec):
                return cq.Workplane("XY").box(spec.length, spec.width, spec.height)
            if isinstance(spec, CylinderSpec):
                return cq.Workplane("XY").circle(spec.radius).extrude(spec.height)
            if isinstance(spec, SphereSpec):
                return cq.Workplane("XY").sphere(spec.radius)
            if isinstance(spec, TubeSpec):
                return (
                    cq.Workplane("XY")
                    .circle(spec.outer_radius)
                    .circle(spec.inner_radius)
                    .extrude(spec.height)
                )
            if isinstance(spec, SketchSpec):
                wp = cq.Workplane("XY").polyline([(p[0], p[1]) for p in spec.points]).close()
                solid = wp.extrude(spec.height)
                for hole in spec.holes:
                    cutter = (
                        cq.Workplane("XY")
                        .transformed(offset=(hole.center[0], hole.center[1], -1))
                        .circle(hole.radius)
                        .extrude(spec.height + 2)
                    )
                    solid = solid.cut(cutter)
                return solid
            if isinstance(spec, BooleanSpec):
                a = _cq_build(spec.a)
                b = _cq_build(spec.b)
                if spec.op == "fuse":
                    return a.union(b)
                if spec.op == "cut":
                    return a.cut(b)
                return a.intersect(b)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"kernel error: {exc}") from exc
        raise HTTPException(status_code=400, detail="unknown spec kind")

else:

    def _cq_build(spec: Spec):  # pragma: no cover
        raise HTTPException(status_code=501, detail="OpenCascade backend not active")
