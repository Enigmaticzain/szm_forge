"""
SZM Forge CAD kernel service.

Solid ownership is explicit: when CadQuery/OCP imports, the OpenCascade
TopoDS_Shape is authoritative and mass properties/STEP export use that B-Rep.
If OCP cannot load (including missing native runtime libraries), the service
runs a separate mesh-only manifold3d/trimesh fallback. That fallback does not
create editable B-Reps and never enables STEP export. Render meshes are never
reported as volumetric finite-element meshes.

Lengths are millimetres; density is kg/m^3. CadQuery is Apache-2.0 and the
OCCT distribution has additional upstream licensing notices; deployers must
ship the exact notices for their chosen OCP wheel and OCCT libraries.

Run:  .venv/bin/uvicorn cad_service.main:app --host 0.0.0.0 --port 8010
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import os
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Annotated, List, Literal, Optional, Union

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field, TypeAdapter, ValidationError, field_validator

import numpy as np
import trimesh
from shapely.geometry import Polygon

from cad_service.documents import (
    DocumentError,
    DocumentNotFound,
    DocumentStore,
    RevisionConflict,
    UnsupportedSchema,
)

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

PositiveMM = Annotated[float, Field(gt=0, allow_inf_nan=False, description="positive millimetres")]
PositiveDensity = Annotated[float, Field(gt=0, allow_inf_nan=False, description="positive kg/m^3")]


class BoxSpec(BaseModel):
    kind: Literal["box"] = "box"
    length: PositiveMM = 10.0
    width: PositiveMM = 10.0
    height: PositiveMM = 10.0


class CylinderSpec(BaseModel):
    kind: Literal["cylinder"] = "cylinder"
    radius: PositiveMM = 5.0
    height: PositiveMM = 10.0


class SphereSpec(BaseModel):
    kind: Literal["sphere"] = "sphere"
    radius: PositiveMM = 5.0


class TubeSpec(BaseModel):
    kind: Literal["tube"] = "tube"
    outer_radius: PositiveMM = 8.0
    inner_radius: PositiveMM = 4.0
    height: PositiveMM = 10.0

    @field_validator("inner_radius")
    @classmethod
    def inner_radius_must_be_smaller(cls, value: float, info):
        outer = info.data.get("outer_radius")
        if outer is not None and value >= outer:
            raise ValueError("inner_radius must be smaller than outer_radius")
        return value


class HoleSpec(BaseModel):
    center: List[float] = Field(..., min_length=2, max_length=2, description="[x, y] in mm")
    radius: PositiveMM


class SketchSpec(BaseModel):
    kind: Literal["sketch"] = "sketch"
    points: List[List[float]] = Field(..., min_length=3, description="closed polygon, mm")
    height: PositiveMM = 10.0
    holes: List[HoleSpec] = Field(default_factory=list)

    @field_validator("points")
    @classmethod
    def points_are_finite_2d(cls, value: List[List[float]]):
        if len(value) < 3 or any(len(point) != 2 for point in value):
            raise ValueError("sketch needs at least three [x, y] points")
        if any(not math.isfinite(coordinate) for point in value for coordinate in point):
            raise ValueError("sketch coordinates must be finite")
        return value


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
    density_kg_m3: Optional[PositiveDensity] = None


class ExportRequest(BaseModel):
    spec: Spec
    format: Literal["stl", "step", "obj", "ply", "glb"] = "stl"


class CreateDocumentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    spec: Spec
    material_id: Optional[str] = Field(default=None, max_length=120)
    density_kg_m3: Optional[PositiveDensity] = None

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, value: str):
        if not value.strip():
            raise ValueError("document name must not be blank")
        return value


class UpdateDocumentRequest(BaseModel):
    expected_revision: int = Field(ge=1)
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    spec: Optional[Spec] = None
    material_id: Optional[str] = Field(default=None, max_length=120)
    density_kg_m3: Optional[PositiveDensity] = None

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, value: Optional[str]):
        if value is not None and not value.strip():
            raise ValueError("document name must not be blank")
        return value


DOCUMENT_STORE = DocumentStore(
    os.environ.get("SZM_CAD_DOCUMENT_DIR", str(Path.home() / ".local" / "share" / "szm-forge" / "cad-documents"))
)


class BoundedExportCache:
    """Small LRU for derived display exports; never stores model authority."""

    def __init__(self, max_bytes: int = 64 * 1024 * 1024, max_entry_bytes: int = 8 * 1024 * 1024):
        self.max_bytes = max(0, max_bytes)
        self.max_entry_bytes = max(0, min(max_entry_bytes, self.max_bytes))
        self._bytes = 0
        self._items: OrderedDict[str, bytes] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[bytes]:
        with self._lock:
            value = self._items.get(key)
            if value is not None:
                self._items.move_to_end(key)
            return value

    def put(self, key: str, value: bytes) -> None:
        if not self.max_bytes or len(value) > self.max_entry_bytes:
            return
        with self._lock:
            previous = self._items.pop(key, None)
            if previous is not None:
                self._bytes -= len(previous)
            while self._items and self._bytes + len(value) > self.max_bytes:
                _, evicted = self._items.popitem(last=False)
                self._bytes -= len(evicted)
            self._items[key] = value
            self._bytes += len(value)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._bytes = 0

    @property
    def current_bytes(self) -> int:
        with self._lock:
            return self._bytes


MESH_EXPORT_CACHE = BoundedExportCache(
    max_bytes=int(os.environ.get("SZM_CAD_MESH_CACHE_BYTES", 64 * 1024 * 1024)),
    max_entry_bytes=int(os.environ.get("SZM_CAD_MESH_CACHE_ENTRY_BYTES", 8 * 1024 * 1024)),
)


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
        if poly.is_empty or not poly.is_valid or poly.area <= 0:
            raise HTTPException(status_code=422, detail="sketch profile is self-intersecting, degenerate, or has invalid holes")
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
    if mesh is None or len(mesh.faces) == 0 or not mesh.is_watertight:
        raise HTTPException(status_code=422, detail="mesh fallback result is empty or not watertight; mass properties are undefined")
    mp = mesh.mass_properties  # density=1 → volume-weighted
    volume = float(mp["volume"])
    if not math.isfinite(volume) or volume <= 0:
        raise HTTPException(status_code=422, detail="mesh fallback did not produce a positive-volume solid")
    com = mp["center_mass"]
    lo, hi = mesh.bounds
    out = {
        "kernel": KERNEL,
        "geometry_representation": "triangulated_solid",
        "measurement_method": "mesh_integration",
        "units": {"length": "mm", "volume": "mm^3", "area": "mm^2"},
        "fea_mesh": {"status": "not_generated", "valid_for_fea": False, "volume_element_count": 0},
        "mesh_notice": "This triangulation is for surface display/mesh measurement only; it is not a volumetric finite-element mesh.",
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


def _mass_from_brep(shape, density: Optional[float]) -> dict:
    """Measure the authoritative OCCT B-Rep before any viewport tessellation."""
    if shape is None or shape.isNull() or not shape.isValid():
        raise HTTPException(status_code=422, detail="OpenCascade produced a null or invalid B-Rep")
    volume = float(shape.Volume())
    area = float(shape.Area())
    if not math.isfinite(volume) or volume <= 0 or not math.isfinite(area) or area <= 0:
        raise HTTPException(status_code=422, detail="B-Rep is not a positive-volume solid")
    center = shape.Center()
    box = shape.BoundingBox()
    out = {
        "kernel": "opencascade",
        "geometry_representation": "exact_brep",
        "measurement_method": "OpenCascade_GProp",
        "units": {"length": "mm", "volume": "mm^3", "area": "mm^2"},
        "volume_mm3": round(volume, 6),
        "surface_area_mm2": round(area, 6),
        "center_of_mass_mm": [round(float(v), 6) for v in center.toTuple()],
        "bounding_box_mm": {
            "min": [round(float(box.xmin), 6), round(float(box.ymin), 6), round(float(box.zmin), 6)],
            "max": [round(float(box.xmax), 6), round(float(box.ymax), 6), round(float(box.zmax), 6)],
            "size": [round(float(box.xlen), 6), round(float(box.ylen), 6), round(float(box.zlen), 6)],
        },
        "solid_count": len(shape.Solids()),
        "brep_valid": True,
        "fea_mesh": {"status": "not_generated", "valid_for_fea": False, "volume_element_count": 0},
        "mesh_notice": "The B-Rep is authoritative. Any viewport tessellation is a derived surface mesh, not an FEA volume mesh.",
    }
    if density is not None:
        if not math.isfinite(density) or density <= 0:
            raise HTTPException(status_code=422, detail="density_kg_m3 must be finite and positive")
        out["mass_kg"] = round(volume * 1e-9 * float(density), 9)
        try:
            geometric_inertia = shape.matrixOfInertia(shape)
            out["inertia_kg_m2"] = [
                [round(float(v) * float(density) * 1e-15, 12) for v in row]
                for row in geometric_inertia
            ]
        except (AttributeError, NotImplementedError):
            out["inertia_status"] = "unavailable for this topology"
    return out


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


@app.get("/cad/documents")
def list_documents_route():
    try:
        return {"documents": DOCUMENT_STORE.list(), "schema_version": DocumentStore.SCHEMA_VERSION}
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/cad/documents", status_code=201)
def create_document_route(req: CreateDocumentRequest):
    try:
        return DOCUMENT_STORE.create(
            req.name,
            req.spec.model_dump(mode="json"),
            req.material_id,
            req.density_kg_m3,
        )
    except (OSError, DocumentError) as exc:
        raise HTTPException(status_code=500, detail=f"could not save CAD document: {exc}") from exc


@app.get("/cad/documents/{document_id}")
def get_document_route(document_id: str):
    try:
        return DOCUMENT_STORE.get(document_id)
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/cad/documents/{document_id}/mesh")
def document_mesh_route(document_id: str, expected_revision: int = Query(ge=1)):
    try:
        document = DOCUMENT_STORE.get(document_id)
        if document["revision"] != expected_revision:
            raise RevisionConflict(
                f"mesh source revision {expected_revision} is stale; current revision is {document['revision']}"
            )
        spec = TypeAdapter(Spec).validate_python(document["spec"])
        exported = export_route(ExportRequest(spec=spec, format="stl"))
        DOCUMENT_STORE.mark_mesh_current(document_id, expected_revision)
        headers = {
            "X-SZM-Source-Revision": str(expected_revision),
            "X-SZM-Mesh-Role": "surface-rendering-only",
            "X-SZM-Volume-FEA-Mesh": "false",
        }
        for name in ("x-szm-mesh-cache", "x-szm-mesh-cache-limit", "content-disposition"):
            if exported.headers.get(name):
                headers[name] = exported.headers[name]
        return Response(content=exported.body, media_type="model/stl", headers=headers)
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=f"saved document is invalid: {exc}") from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.put("/cad/documents/{document_id}")
def update_document_route(document_id: str, req: UpdateDocumentRequest):
    try:
        return DOCUMENT_STORE.update(
            document_id,
            req.expected_revision,
            name=req.name,
            spec=req.spec.model_dump(mode="json") if req.spec is not None else None,
            material_id=req.material_id,
            density_kg_m3=req.density_kg_m3,
        )
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"could not update CAD document: {exc}") from exc


@app.post("/cad/mass-properties")
def mass_properties_route(req: MassPropertiesRequest):
    try:
        if cq is not None:
            workplane = _cq_build(req.spec)
            return _mass_from_brep(workplane.val(), req.density_kg_m3)
        mesh = _build(req.spec)
        return _mass_from_mesh(mesh, req.density_kg_m3)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"kernel error: {exc}") from exc


_MEDIA = {
    "stl": "model/stl",
    "step": "application/step",
    "obj": "model/obj",
    "ply": "model/ply",
    "glb": "model/gltf-binary",
}


def _mesh_cache_key(req: ExportRequest) -> str:
    canonical = json.dumps(req.spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    # Include backend/version and tessellation settings so changing kernels or
    # tolerances cannot reuse stale display geometry.
    tessellation = "linear=0.01;angular=0.1;mesh-fallback-sections=64"
    version = getattr(cq, "__version__", "none") if STEP_CAPABLE else trimesh.__version__
    return hashlib.sha256(f"{KERNEL}|{version}|{req.format}|{tessellation}|{canonical}".encode()).hexdigest()


@app.post("/cad/export")
def export_route(req: ExportRequest):
    if req.format == "step" and not STEP_CAPABLE:
        raise HTTPException(
            status_code=501,
            detail="STEP export needs the OpenCascade backend (system libGL). "
                   "Use stl/obj/ply/glb, or run on a desktop with libGL installed.",
        )
    cacheable = req.format != "step"
    cache_key = _mesh_cache_key(req) if cacheable else None
    cache_status = "BYPASS"
    data = MESH_EXPORT_CACHE.get(cache_key) if cache_key is not None else None
    if data is not None:
        cache_status = "HIT"
    else:
        try:
            if STEP_CAPABLE and req.format in ("stl", "step"):
                # Tessellate the authoritative B-Rep; the cache stores only
                # these disposable bytes and never replaces the source shape.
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
            if cache_key is not None:
                MESH_EXPORT_CACHE.put(cache_key, data)
                cache_status = "MISS"
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"export error: {exc}") from exc
    headers = {"Content-Disposition": f'attachment; filename="szm-part.{req.format}"'}
    if cacheable:
        headers["X-SZM-Mesh-Cache"] = cache_status
        headers["X-SZM-Mesh-Cache-Limit"] = str(MESH_EXPORT_CACHE.max_bytes)
    return Response(content=data, media_type=_MEDIA[req.format], headers=headers)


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
