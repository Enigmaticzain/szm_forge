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
import math
from typing import Any, Dict, List, Literal, Optional, Union

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

import numpy as np
import trimesh
from shapely.geometry import Polygon

try:
    import manifold3d as _m3d
    from manifold3d import Manifold as _Manifold, Mesh as _M3Mesh

    _HAS_MANIFOLD = True
except ImportError:  # pragma: no cover
    _m3d = None
    _HAS_MANIFOLD = False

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


class RevolveSpec(BaseModel):
    """Lathe/revolve solid: 2D profile [r, z] revolved about the Z axis."""

    kind: Literal["revolve"] = "revolve"
    profile: List[List[float]] = Field(
        ..., description="open linestring of [radius, z] points in mm, r >= 0"
    )
    angle_deg: float = 360.0
    sections: int = 64


class ArrayPattern(BaseModel):
    mode: Literal["polar", "linear"] = "polar"
    count: int = 6
    circle_radius: float = 30.0  # polar: bolt-circle radius
    phase_deg: float = 0.0       # polar: start angle
    dx: float = 15.0             # linear: spacing
    dy: float = 0.0


class PatternSpec(BaseModel):
    """Cut an array of a tool solid out of a base solid (bolt circles, lightening holes)."""

    kind: Literal["pattern"] = "pattern"
    base: "Spec"
    cutter: "Spec"
    pattern: ArrayPattern = ArrayPattern()


class TranslateSpec(BaseModel):
    """Place any solid at an offset (assembly positioning / clash tests)."""

    kind: Literal["translate"] = "translate"
    spec: "Spec"
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


# --- standard-parts library (fasteners, gears, shafts, bearings, springs,
#     profiles, T-slot) + assemblies -----------------------------------------
try:  # package context (uvicorn cad_service.main:app)
    from .standard_parts import (
        ThreadSpec, FastenerSpec, GearSpec, GearPairSpec, SprocketSpec,
        PulleySpec, ShaftSpec, SpringSpec, BearingSpec, ProfileSpec, TSlotSpec,
        STANDARD_SPEC_KINDS, build_standard, CATALOG, SOURCES, _presets,
    )
except ImportError:  # flat context (uvicorn main:app inside cad_service/)
    from standard_parts import (  # type: ignore[no-redef]
        ThreadSpec, FastenerSpec, GearSpec, GearPairSpec, SprocketSpec,
        PulleySpec, ShaftSpec, SpringSpec, BearingSpec, ProfileSpec, TSlotSpec,
        STANDARD_SPEC_KINDS, build_standard, CATALOG, SOURCES, _presets,
    )


class ItemPattern(BaseModel):
    """Replicate one assembly item into an array of placed copies (bolt circles,
    linear banks). Polar copies rotate radially about the item position."""

    mode: Literal["polar", "linear"] = "polar"
    count: int = Field(2, ge=2, le=64)
    radius: float = Field(0.0, ge=0)   # polar: bolt-circle radius (mm) about the item position
    start_deg: float = 0.0             # polar: angle of copy #1
    dx: float = 0.0                    # linear: step per copy (mm)
    dy: float = 0.0
    dz: float = 0.0


class AssemblyItem(BaseModel):
    """One placed component inside an assembly."""

    label: str = ""
    spec: "Spec"  # ForwardRef — the union below resolves it after all classes exist
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    rx: float = 0.0  # deg
    ry: float = 0.0
    rz: float = 0.0
    pattern: Optional[ItemPattern] = None


class AssemblySpec(BaseModel):
    """Compound of placed parts — the kernel's assembly primitive."""

    kind: Literal["assembly"] = "assembly"
    items: List[AssemblyItem] = Field(..., min_length=1, max_length=64)


# Single final Spec union — must come AFTER every class that forward-references
# "Spec" (booleans, patterns, translates, assembly items) so the deferred
# forward refs resolve against the complete member list, not a stale prefix.
# ---------------------------------------------------------------------------
Spec = Union[
    BoxSpec, CylinderSpec, SphereSpec, TubeSpec, SketchSpec,
    BooleanSpec, RevolveSpec, PatternSpec, TranslateSpec,
    ThreadSpec, FastenerSpec, GearSpec, GearPairSpec, SprocketSpec,
    PulleySpec, ShaftSpec, SpringSpec, BearingSpec, ProfileSpec, TSlotSpec,
    AssemblySpec,
]
BooleanSpec.model_rebuild()
PatternSpec.model_rebuild()
TranslateSpec.model_rebuild()
AssemblyItem.model_rebuild()
AssemblySpec.model_rebuild()


def _item_placement(it: "AssemblyItem"):
    """World transform for an assembly item: translate ∘ Rz ∘ Ry ∘ Rx (deg)."""
    return (
        trimesh.transformations.translation_matrix([float(it.x), float(it.y), float(it.z)])
        @ trimesh.transformations.rotation_matrix(math.radians(it.rz), [0, 0, 1])
        @ trimesh.transformations.rotation_matrix(math.radians(it.ry), [0, 1, 0])
        @ trimesh.transformations.rotation_matrix(math.radians(it.rx), [1, 0, 0])
    )


_MAX_EXPANDED_ITEMS = 256


def _expand_items(spec: "AssemblySpec") -> List["AssemblyItem"]:
    """Explode patterned items into individually placed copies with #k labels.

    Polar copies sit on a bolt circle of `radius` about the item position and
    rotate radially (start angle `start_deg`); linear copies step by (dx,dy,dz).
    """
    out: List[AssemblyItem] = []
    for it in spec.items:
        pat = it.pattern
        if pat is None:
            out.append(it)
            continue
        base_label = it.label or "item"
        for k in range(pat.count):
            copy = it.model_copy(deep=True)
            if pat.mode == "polar":
                ang = math.radians(pat.start_deg + 360.0 * k / pat.count)
                copy.x = it.x + pat.radius * math.cos(ang)
                copy.y = it.y + pat.radius * math.sin(ang)
                copy.rz = it.rz + math.degrees(ang)
            else:
                copy.x = it.x + k * pat.dx
                copy.y = it.y + k * pat.dy
                copy.z = it.z + k * pat.dz
            copy.label = f"{base_label} #{k + 1}"
            out.append(copy)
            if len(out) > _MAX_EXPANDED_ITEMS:
                raise HTTPException(
                    422, f"assembly expands to more than {_MAX_EXPANDED_ITEMS} placed items"
                )
    return out


class MassPropertiesRequest(BaseModel):
    spec: Spec
    density_kg_m3: Optional[float] = None


class StandardPartRequest(BaseModel):
    part: str = Field(..., min_length=2)
    params: Dict[str, Any] = Field(default_factory=dict)


class AssemblyReportRequest(BaseModel):
    """Compute per-item and total mass properties for an assembly spec."""

    spec: AssemblySpec
    density_kg_m3: Optional[float] = Field(default=None, gt=0, le=25000,
                                            description="default density for items without override")
    item_densities: List["_ItemDensity"] = Field(
        default_factory=list,
        description="per-item density overrides, matched by index or label",
    )


class _ItemDensity(BaseModel):
    """Density override for one assembly item (label or index)."""

    label: Optional[str] = None
    index: Optional[int] = None
    density_kg_m3: float = Field(gt=0, le=25000)


AssemblyReportRequest.model_rebuild()


class ExportRequest(BaseModel):
    spec: Spec
    format: Literal["stl", "step", "obj", "ply", "glb", "3mf", "dae", "off"] = "stl"


class SectionRequest(BaseModel):
    spec: Spec
    plane: Literal["xy", "xz", "yz"] = "xy"
    offset: float = 0.0


class ClashRequest(BaseModel):
    a: Spec
    b: Spec
    search_length: float = 100.0  # mm — min-gap search radius


class DxfExportRequest(BaseModel):
    spec: Spec
    plane: Literal["xy", "xz", "yz"] = "xy"
    offset: float = 0.0


class DxfImportRequest(BaseModel):
    content: str = Field(..., min_length=10)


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
    if isinstance(spec, RevolveSpec):
        if len(spec.profile) < 2:
            raise HTTPException(status_code=422, detail="revolve profile needs >= 2 [r, z] points")
        # NOTE: keep the profile exactly as given — trimesh.revolve needs the
        # duplicated closing point for closed (tube) profiles, and open
        # profiles must touch the axis (r=0) to be watertight.
        pts = np.array([[max(float(p[0]), 0.0), float(p[1])] for p in spec.profile])
        angle = None if spec.angle_deg >= 359.999 else math.radians(spec.angle_deg)
        try:
            mesh = trimesh.creation.revolve(pts, angle=angle, cap=angle is not None,
                                            sections=max(int(spec.sections), 8))
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"revolve error: {exc}") from exc
        if not mesh.is_watertight:
            mesh.fill_holes()
        return mesh
    if isinstance(spec, TranslateSpec):
        mesh = _build_mesh(spec.spec)
        return mesh.apply_translation([float(spec.x), float(spec.y), float(spec.z)])
    if isinstance(spec, PatternSpec):
        base = _build_mesh(spec.base)
        cutter = _build_mesh(spec.cutter)
        pat = spec.pattern
        n = max(int(pat.count), 1)
        copies = []
        for i in range(n):
            if pat.mode == "polar":
                ang = math.radians(pat.phase_deg + i * 360.0 / n)
                tf = (
                    trimesh.transformations.rotation_matrix(ang, [0, 0, 1])
                    @ trimesh.transformations.translation_matrix([pat.circle_radius, 0.0, 0.0])
                )
            else:
                tf = trimesh.transformations.translation_matrix([i * pat.dx, i * pat.dy, 0.0])
            copies.append(cutter.copy().apply_transform(tf))
        tool = trimesh.util.concatenate(copies)
        try:
            return trimesh.boolean.difference([base, tool], engine="manifold")
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"pattern cut error: {exc}") from exc
    if isinstance(spec, AssemblySpec):
        meshes = []
        for it in _expand_items(spec):
            m = _build_mesh(it.spec)
            meshes.append(m.apply_transform(_item_placement(it)))
        return trimesh.util.concatenate(meshes)
    if isinstance(spec, STANDARD_SPEC_KINDS):
        return build_standard(spec)[0]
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
    # inertia tensor about the centre of mass (density=1 → mm^5; scaled → kg·mm²)
    try:
        inertia = np.asarray(mesh.moment_inertia)
        out["inertia_tensor_mm5"] = [[round(float(v), 2) for v in row] for row in inertia]
        if density:
            i_kg = inertia * float(density) * 1e-9
            out["inertia_kg_mm2"] = [[round(float(v), 3) for v in row] for row in i_kg]
            out["principal_inertia_kg_mm2"] = [round(float(v), 3) for v in np.linalg.eigvalsh(i_kg)]
    except Exception:  # noqa: BLE001
        pass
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
        "standard_parts": sum(len(v) for v in CATALOG.values()),
    }


# ---------------------------------------------------------------------------
# Standard-parts library routes
# ---------------------------------------------------------------------------

_PART_INDEX: Dict[str, Dict[str, Any]] = {
    entry["part"]: entry for entries in CATALOG.values() for entry in entries
}
_SPEC_CLASS_BY_KIND = {
    "thread": ThreadSpec, "fastener": FastenerSpec, "gear": GearSpec,
    "gear_pair": GearPairSpec, "sprocket": SprocketSpec, "pulley": PulleySpec,
    "shaft": ShaftSpec, "spring": SpringSpec, "bearing": BearingSpec,
    "profile": ProfileSpec, "tslot": TSlotSpec,
}


@app.get("/cad/standard-parts")
def standard_parts_catalog():
    """Schema-driven catalog (categories → parts → params) + machine presets."""
    return {"catalog": CATALOG, "presets": _presets(), "sources": SOURCES}


@app.post("/cad/standard-part")
def standard_part_build(req: StandardPartRequest):
    """Validate params against the catalog, build the spec, verify it meshes,
    and return {spec, computed} so the workbench can drop it into the scene."""
    entry = _PART_INDEX.get(req.part)
    if not entry:
        raise HTTPException(404, f"unknown part '{req.part}'")
    kind = entry["spec_kind"]
    cls = _SPEC_CLASS_BY_KIND.get(kind)
    if cls is None:
        raise HTTPException(500, f"no spec class for kind '{kind}'")
    allowed = {p["key"] for p in entry["params"]}
    params = {k: v for k, v in req.params.items() if k in allowed}
    try:
        spec = cls(kind=kind, part=req.part if kind == "fastener" else None, **params) \
            if kind == "fastener" else cls(kind=kind, **params)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"invalid parameters: {exc}") from exc
    try:
        mesh, computed = build_standard(spec)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"build failed: {type(exc).__name__}: {exc}") from exc
    lo, hi = mesh.bounds
    return {
        "status": "success",
        "part": req.part,
        "spec": spec.model_dump(mode="json"),
        "computed": computed,
        "mesh_stats": {
            "triangles": int(len(mesh.faces)),
            "watertight": bool(mesh.is_watertight),
            "bbox_mm": {"min": [round(float(v), 2) for v in lo],
                        "max": [round(float(v), 2) for v in hi]},
        },
    }


@app.post("/cad/assembly-report")
def assembly_report(req: AssemblyReportRequest):
    """Per-item mass properties, system COM, overall bbox and a grouped BOM."""
    density = req.density_kg_m3 or 7850.0  # default: structural steel
    # per-item overrides: label match wins over index match; fall back to the
    # assembly default density.
    by_index = {d.index: d.density_kg_m3 for d in req.item_densities if d.index is not None}
    by_label = {d.label: d.density_kg_m3 for d in req.item_densities if d.label}
    items_out = []
    total_volume = 0.0
    total_mass = 0.0
    com_acc = np.zeros(3)
    bbox_lo = np.full(3, np.inf)
    bbox_hi = np.full(3, -np.inf)
    bom: Dict[str, dict] = {}
    try:
        expanded = _expand_items(req.spec)
    except HTTPException:
        raise
    for idx, it in enumerate(expanded):
        try:
            mesh = _build_mesh(it.spec)
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, f"item {idx} ({it.label or 'unlabelled'}) failed: {exc}") from exc
        mp = mesh.mass_properties
        vol = float(mp["volume"])
        com_local = np.asarray(mp["center_mass"], dtype=float)
        tf = _item_placement(it)
        com = (tf[:3, :3] @ com_local) + tf[:3, 3]
        item_density = by_label.get(it.label, by_index.get(idx, density))
        mass = vol * 1e-9 * item_density if item_density else None
        total_volume += vol
        if mass:
            total_mass += mass
            com_acc += mass * com
        lo, hi = mesh.bounds
        bbox_lo = np.minimum(bbox_lo, lo)
        bbox_hi = np.maximum(bbox_hi, hi)
        items_out.append({
            "index": idx,
            "label": it.label or f"item-{idx}",
            "volume_mm3": round(vol, 2),
            "density_kg_m3": item_density,
            "mass_kg": round(mass, 4) if mass else None,
            "center_of_mass_mm": [round(float(c), 2) for c in com],
            "bbox_size_mm": [round(float(hi[i] - lo[i]), 2) for i in range(3)],
            "triangles": int(len(mesh.faces)),
        })
        # grouped BOM: identical specs collapse to one row with a quantity
        try:
            key = it.spec.model_dump_json()
        except Exception:  # noqa: BLE001
            key = it.label or f"item-{idx}"
        row = bom.get(key)
        if row is None:
            bom[key] = {
                "label": (it.label or f"item-{idx}").split(" #")[0],
                "spec_kind": getattr(it.spec, "kind", "?"),
                "quantity": 1,
                "unit_volume_mm3": round(vol, 2),
                "unit_mass_kg": round(mass, 4) if mass else None,
                "total_mass_kg": round(mass, 4) if mass else None,
            }
        else:
            row["quantity"] += 1
            if mass is not None and row["unit_mass_kg"] is not None:
                row["total_mass_kg"] = round(row["unit_mass_kg"] * row["quantity"], 4)
    return {
        "status": "success",
        "density_kg_m3": req.density_kg_m3,  # None = default (steel) applied
        "items": items_out,
        "bom": sorted(bom.values(), key=lambda r: -(r["total_mass_kg"] or 0)),
        "system": {
            "center_of_mass_mm": [round(float(c), 2) for c in (com_acc / total_mass)] if total_mass else None,
            "bbox_min_mm": [round(float(v), 2) for v in bbox_lo] if total_volume else None,
            "bbox_max_mm": [round(float(v), 2) for v in bbox_hi] if total_volume else None,
            "bbox_size_mm": [round(float(bbox_hi[i] - bbox_lo[i]), 2) for i in range(3)] if total_volume else None,
        },
        "total": {
            "count": len(items_out),
            "volume_mm3": round(total_volume, 2),
            "mass_kg": round(total_mass, 4) if total_mass else None,
            "note": "volumes summed without overlap correction — run /cad/assembly-clash for the full pairwise matrix",
        },
    }


class AssemblyClashRequest(BaseModel):
    """Full pairwise interference check for an assembly."""

    spec: AssemblySpec
    search_length: float = Field(25.0, gt=0, le=500,
                                 description="max gap (mm) reported as a near-contact")


@app.post("/cad/assembly-clash")
def assembly_clash_route(req: AssemblyClashRequest):
    """N-body clash matrix: overlap volume for interfering pairs, min gap for
    near contacts. Bounding-box prefilter keeps it cheap for big assemblies."""
    try:
        items = _expand_items(req.spec)
        placed = []
        for idx, it in enumerate(items):
            mesh = _build_mesh(it.spec).apply_transform(_item_placement(it))
            placed.append((it.label or f"item-{idx}", mesh))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"build failed: {type(exc).__name__}: {exc}") from exc

    n = len(placed)
    clashes: List[dict] = []
    near_contacts: List[dict] = []
    errors: List[dict] = []
    pairs_tested = 0
    for i in range(n):
        lo_i, hi_i = placed[i][1].bounds
        for j in range(i + 1, n):
            lo_j, hi_j = placed[j][1].bounds
            if (np.any(hi_i + req.search_length < lo_j)
                    or np.any(hi_j + req.search_length < lo_i)):
                continue  # bboxes farther apart than the search radius
            pairs_tested += 1
            row = {"i": i, "j": j, "label_i": placed[i][0], "label_j": placed[j][0]}
            try:
                a = _to_manifold(placed[i][1])
                b = _to_manifold(placed[j][1])
                overlap = a ^ b
                vol = 0.0 if overlap.is_empty() else float(overlap.volume())
                if vol > 1e-6:
                    clashes.append({**row, "overlap_volume_mm3": round(vol, 3)})
                else:
                    gap = float(a.min_gap(b, req.search_length))
                    if gap < req.search_length:
                        near_contacts.append({**row, "min_gap_mm": round(gap, 4)})
            except Exception as exc:  # noqa: BLE001
                errors.append({**row, "error": f"{type(exc).__name__}: {exc}"})
    return {
        "status": "success",
        "items": n,
        "pairs_tested": pairs_tested,
        "clash_count": len(clashes),
        "clashes": clashes,
        "near_contacts": near_contacts,
        "errors": errors,
        "note": ("overlap > 1 mm³ = real interference; near contacts within "
                 f"{req.search_length:g} mm are assembly clearances"),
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
    "3mf": "model/3mf",
    "dae": "model/vnd.collada+xml",
    "off": "application/octet-stream",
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


# ---------------------------------------------------------------------------
# Depth features: sectioning, clash detection, DXF interchange (ezdxf, MIT)
# ---------------------------------------------------------------------------

def _to_manifold(mesh: trimesh.Trimesh):
    if not _HAS_MANIFOLD:
        raise HTTPException(status_code=501, detail="manifold3d not installed")
    return _Manifold(
        _M3Mesh(
            vert_properties=np.asarray(mesh.vertices, dtype=np.float32),
            tri_verts=np.asarray(mesh.faces, dtype=np.uint32),
        )
    )


def _slice_rings(mesh: trimesh.Trimesh, plane: str, offset: float) -> dict:
    """Slice a solid with a plane → polygon rings in the cut plane (mm)."""
    normals = {"xy": (0, 0, 1), "xz": (0, 1, 0), "yz": (1, 0, 0)}
    normal = normals[plane]
    origin = [0.0, 0.0, 0.0]
    origin[int(np.argmax(np.abs(normal)))] = offset  # offset along the plane normal
    section = mesh.section(plane_origin=origin, plane_normal=normal)
    if section is None:
        return {"rings": [], "area_mm2": 0.0, "note": "plane does not intersect the solid"}
    planar, _ = section.to_planar()
    rings: List[dict] = []
    area = 0.0
    for poly in planar.polygons_full:
        area += float(poly.area)
        rings.append({"hole": False, "points": [[round(float(x), 3), round(float(y), 3)] for x, y in poly.exterior.coords]})
        for interior in poly.interiors:
            rings.append({"hole": True, "points": [[round(float(x), 3), round(float(y), 3)] for x, y in interior.coords]})
    return {"rings": rings, "area_mm2": round(area, 3), "plane": plane, "offset_mm": offset}


@app.post("/cad/section")
def section_route(req: SectionRequest):
    try:
        mesh = _build(req.spec)
        return _slice_rings(mesh, req.plane, req.offset)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"section error: {exc}") from exc


@app.post("/cad/interference")
def interference_route(req: ClashRequest):
    try:
        a = _to_manifold(_build(req.a))
        b = _to_manifold(_build(req.b))
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"kernel error: {exc}") from exc
    try:
        overlap = a ^ b
        overlap_mm3 = float(overlap.volume())
        gap = float(a.min_gap(b, req.search_length)) if overlap.is_empty() else 0.0
        return {
            "interfering": overlap_mm3 > 1e-6,
            "overlap_volume_mm3": round(overlap_mm3, 4),
            "min_gap_mm": round(gap, 4) if gap < req.search_length else None,
            "kernel": "manifold3d",
        }
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"interference error: {exc}") from exc


@app.post("/cad/dxf/export")
def dxf_export_route(req: DxfExportRequest):
    try:
        import ezdxf
    except ImportError:
        raise HTTPException(status_code=501, detail="ezdxf not installed")
    try:
        mesh = _build(req.spec)
        cut = _slice_rings(mesh, req.plane, req.offset)
        if not cut["rings"]:
            raise HTTPException(status_code=422, detail=cut.get("note", "empty section"))
        doc = ezdxf.new("R2010", setup=True)
        msp = doc.modelspace()
        layer = "SECTION"
        if layer not in doc.layers:
            doc.layers.add(layer)
        for ring in cut["rings"]:
            msp.add_lwpolyline(ring["points"], close=True, dxfattribs={"layer": layer})
        stream = io.StringIO()
        doc.write(stream)
        data = stream.getvalue().encode("ascii", errors="replace")
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"DXF export error: {exc}") from exc
    return Response(
        content=data,
        media_type="application/dxf",
        headers={"Content-Disposition": 'attachment; filename="szm-section.dxf"'},
    )


@app.post("/cad/dxf/import")
def dxf_import_route(req: DxfImportRequest):
    """Parse DXF text → largest closed polyline = sketch outline, inner loops/circles = holes."""
    try:
        import ezdxf
    except ImportError:
        raise HTTPException(status_code=501, detail="ezdxf not installed")
    try:
        doc = ezdxf.read(io.StringIO(req.content))
        msp = doc.modelspace()
        polys: List[List[List[float]]] = []
        circles: List[tuple] = []  # (cx, cy, r)
        for ent in msp:
            t = ent.dxftype()
            if t == "LWPOLYLINE":
                pts = [[float(p[0]), float(p[1])] for p in ent.get_points("xy")]
                if len(pts) >= 3:
                    polys.append(pts)
            elif t == "POLYLINE":
                pts = [[float(v.dxf.location[0]), float(v.dxf.location[1])] for v in ent.vertices]
                if len(pts) >= 3:
                    polys.append(pts)
            elif t == "CIRCLE":
                circles.append((float(ent.dxf.center.x), float(ent.dxf.center.y), float(ent.dxf.radius)))
            elif t in ("ARC", "SPLINE", "ELLIPSE"):
                # flatten curves into polylines
                try:
                    flat = ent.flatten(distance=0.5)
                    if hasattr(flat, "vertices") and len(flat.vertices) >= 3:
                        pts = [[float(v[0]), float(v[1])] for v in flat.vertices]
                        if len(pts) >= 3:
                            polys.append(pts)
                except Exception:  # noqa: BLE001
                    pass
        if not polys:
            raise HTTPException(status_code=422, detail="no polylines found in DXF")
        # outline = largest-area ring; everything else = holes
        def _area(pts):
            p = Polygon(pts)
            return abs(p.area) if p.is_valid else p.buffer(0).area
        polys.sort(key=_area, reverse=True)
        outline = polys[0]
        holes = []
        for p in polys[1:]:
            poly = Polygon(p)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.is_empty:
                continue
            rep = poly.representative_point()
            holes.append({"center": [round(float(rep.x), 3), round(float(rep.y), 3)],
                          "radius": round(float(math.sqrt(max(poly.area, 0.0) / math.pi)), 3)})
        for cx, cy, r in circles:
            holes.append({"center": [round(cx, 3), round(cy, 3)], "radius": round(r, 3)})
        return {
            "status": "success",
            "points": [[round(float(x), 3), round(float(y), 3)] for x, y in outline],
            "holes": holes[:64],
            "entities": {"polylines": len(polys), "circles": len(circles)},
        }
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"DXF import error: {type(exc).__name__}: {exc}") from exc
