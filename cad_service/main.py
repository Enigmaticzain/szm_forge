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
from typing import Annotated, Any, Dict, List, Literal, Optional, Union

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field, TypeAdapter, ValidationError, field_validator, model_validator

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


class RevolveSpec(BaseModel):
    """Lathe/revolve solid: 2D profile [r, z] revolved about the Z axis."""

    kind: Literal["revolve"] = "revolve"
    profile: List[List[float]] = Field(
        ..., description="open linestring of [radius, z] points in mm, r >= 0"
    )
    angle_deg: float = 360.0
    sections: int = 64


class ArrayPattern(BaseModel, allow_inf_nan=False):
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


class TranslateSpec(BaseModel, allow_inf_nan=False):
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


class ItemPattern(BaseModel, allow_inf_nan=False):
    """Replicate one assembly item into an array of placed copies (bolt circles,
    linear banks). Polar copies rotate radially about the item position."""

    mode: Literal["polar", "linear"] = "polar"
    count: int = Field(2, ge=1, le=64)
    radius: float = Field(0.0, ge=0)   # polar: bolt-circle radius (mm) about the item position
    start_deg: float = 0.0             # polar: angle of copy #1
    dx: float = 0.0                    # linear: step per copy (mm)
    dy: float = 0.0
    dz: float = 0.0


class AssemblyItem(BaseModel, allow_inf_nan=False):
    """One placed component inside an assembly."""

    id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    label: str = ""
    spec: "Spec"  # ForwardRef — the union below resolves it after all classes exist
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    rx: float = 0.0  # deg
    ry: float = 0.0
    rz: float = 0.0
    pattern: Optional[ItemPattern] = None


class MateRule(BaseModel):
    """Explicitly mark a pair whose touching state is an intended mate."""

    occurrence_a: str = Field(..., min_length=1, max_length=120)
    occurrence_b: str = Field(..., min_length=1, max_length=120)
    allow_touching: Literal[True] = True


class MountPattern(BaseModel, allow_inf_nan=False, extra="forbid"):
    definition_id: str = Field(min_length=1, max_length=100)
    mode: Literal["linear", "polar"] = "linear"
    count: int = Field(2, ge=1, le=64)
    pitch_mm: float = Field(40, gt=0)
    radius_mm: float = Field(20, gt=0)
    x: float = -20
    y: float = 0
    diameter_mm: Literal[3, 4, 5, 6, 8, 10, 12] = 6
    suppressed: list[int] = Field(default_factory=list, max_length=64)


class AssemblySpec(BaseModel):
    """Compound of placed parts — the kernel's assembly primitive."""

    kind: Literal["assembly"] = "assembly"
    items: List[AssemblyItem] = Field(..., min_length=1, max_length=64)
    mounting: Optional[MountPattern] = None
    mate_rules: List[MateRule] = Field(default_factory=list, max_length=256)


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
    if not all(math.isfinite(v) for v in (it.x, it.y, it.z, it.rx, it.ry, it.rz)):
        raise HTTPException(422, "non-finite assembly placement")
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
    if spec.mounting:
        return _mount_items(spec.items, spec.mounting)
    out: List[AssemblyItem] = []
    for it in spec.items:
        pat = it.pattern
        if pat is None:
            out.append(it)
            continue
        base_label = it.label or "item"
        for k in range(pat.count):
            copy = it.model_copy(update={"pattern": None})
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
            if it.id:
                copy.id = f"{it.id}#{k + 1}"
            out.append(copy)
            if len(out) > _MAX_EXPANDED_ITEMS:
                raise HTTPException(
                    422, f"assembly expands to more than {_MAX_EXPANDED_ITEMS} placed items"
                )
    if len(out) > _MAX_EXPANDED_ITEMS:
        raise HTTPException(422, "too many placed items")
    for item in out:
        _item_placement(item)
    return out


def _mount_items(items: list[AssemblyItem], mount: MountPattern) -> list[AssemblyItem]:
    """Expand once; both the tool and the bolt use the same indexed world axes."""
    plate = items[0]
    box = plate.spec
    if (len(items) != 1 or not isinstance(box, BoxSpec) or plate.pattern
            or not np.array_equal(_item_placement(plate), np.eye(4)) or box.height > 400):
        raise HTTPException(422, "mounting requires one centered, unrotated box up to 400 mm thick")
    if len(set(mount.suppressed)) != len(mount.suppressed):
        raise HTTPException(422, "suppressed indices must be unique")
    if any(i < 1 or i > mount.count for i in mount.suppressed):
        raise HTTPException(422, "suppressed indices must be within the pattern")
    bolt = FastenerSpec(part="hex_bolt", size=f"M{mount.diameter_mm}",
                        length=max(8, box.height), thread="none")
    seed = AssemblyItem(id=mount.definition_id, label=bolt.size, spec=bolt,
                        x=mount.x, y=mount.y, z=box.height / 2 - bolt.length,
                        pattern=ItemPattern(mode=mount.mode, count=mount.count,
                                            dx=mount.pitch_mm, radius=mount.radius_mm))
    bolts = _expand_items(AssemblySpec(items=[seed]))
    tool = CylinderSpec(radius=(mount.diameter_mm + 1) / 2, height=box.height + 2)
    cuts, active = [], []
    for index, item in enumerate(bolts, 1):
        if index in mount.suppressed:
            continue
        if (abs(item.x) + tool.radius >= box.length / 2
                or abs(item.y) + tool.radius >= box.width / 2
                or any(math.hypot(item.x - b.x, item.y - b.y) <= 2 * tool.radius for b in active)):
            raise HTTPException(422, "mounting holes must be separate and inside the plate")
        active.append(item)
        cuts.append(item.model_copy(update={"spec": tool, "z": 0}))
    if any(item.id == plate.id for item in active):
        raise HTTPException(422, "plate and bolt IDs must be distinct")
    if not cuts:
        return [plate]
    drilled = BooleanSpec(op="cut", a=box, b=AssemblySpec(items=cuts))
    return [plate.model_copy(update={"spec": drilled}), *active]


class MassPropertiesRequest(BaseModel):
    spec: Spec
    density_kg_m3: Optional[PositiveDensity] = None


class StandardPartRequest(BaseModel):
    part: str = Field(..., min_length=2)
    params: Dict[str, Any] = Field(default_factory=dict)


class AssemblySource(BaseModel):
    spec: Optional[AssemblySpec] = None
    document_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    expected_revision: Optional[int] = Field(default=None, ge=1)
    revision: Optional[Union[str, int]] = None


class AssemblyReportRequest(AssemblySource):
    """Compute per-item and total mass properties for an assembly spec."""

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
# Dimensioned drawing metadata (authored dimension references + tolerances)
# ---------------------------------------------------------------------------

class DrawingDimensionRef(BaseModel):
    """One authored dimension reference: which model feature to dimension.

    References follow TechDraw's model-reference discipline: a dimension is
    bound to a specific authored feature (outline extent, thickness, hole[i]).
    When that feature disappears the reference resolves to `stale` instead of
    silently dimensioning a different edge.
    """

    key: Literal[
        "width", "height", "thickness",
        "hole_diameter", "hole_location_x", "hole_location_y",
    ]
    feature: Literal["outline", "thickness", "hole"]
    index: int = Field(default=0, ge=0, le=63, description="hole index for feature='hole'")
    axis: Optional[Literal["x", "y"]] = None
    tolerance: Optional[float] = Field(
        default=None, ge=0, le=1000,
        description="user-provided ± tolerance in mm, retained across regeneration",
    )

    @model_validator(mode="after")
    def reference_matches_key(self):
        expected = {
            "width": ("outline", "x"),
            "height": ("outline", "y"),
            "thickness": ("thickness", None),
            "hole_diameter": ("hole", None),
            "hole_location_x": ("hole", "x"),
            "hole_location_y": ("hole", "y"),
        }[self.key]
        if self.feature != expected[0] or self.axis != expected[1]:
            raise ValueError(
                f"dimension '{self.key}' must reference feature={expected[0]!r} axis={expected[1]!r}"
            )
        return self


def default_dimension_refs() -> List[DrawingDimensionRef]:
    """Standard plate dimension set: width, height, thickness, hole ⌀ + location."""
    return [
        DrawingDimensionRef(key="width", feature="outline", axis="x"),
        DrawingDimensionRef(key="height", feature="outline", axis="y"),
        DrawingDimensionRef(key="thickness", feature="thickness"),
        DrawingDimensionRef(key="hole_diameter", feature="hole", index=0),
        DrawingDimensionRef(key="hole_location_x", feature="hole", index=0, axis="x"),
        DrawingDimensionRef(key="hole_location_y", feature="hole", index=0, axis="y"),
    ]


class DrawingMeta(BaseModel):
    """Persisted drawing sheet metadata: identity, units, scale, references."""

    part_id: str = Field(min_length=1, max_length=64)
    revision: str = Field(min_length=1, max_length=16)
    units: Literal["mm"] = "mm"  # authored units; the model units are always mm
    scale: float = Field(default=1.0, gt=0, le=10, description="view scale factor (1.0 = 1:1)")
    dimensions: List[DrawingDimensionRef] = Field(default_factory=default_dimension_refs)

    @field_validator("part_id", "revision")
    @classmethod
    def identity_is_not_blank(cls, value: str):
        if not value.strip():
            raise ValueError("part_id and revision must not be blank")
        return value.strip()

    @field_validator("dimensions")
    @classmethod
    def dimensions_are_unique_and_non_empty(cls, value: List[DrawingDimensionRef]):
        if not value:
            raise ValueError("at least one dimension reference is required")
        keys = [ref.key for ref in value]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate dimension keys are not allowed")
        return value


class CreateDocumentRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    spec: Spec
    material_id: Optional[str] = Field(default=None, max_length=120)
    density_kg_m3: Optional[PositiveDensity] = None
    drawing: Optional[DrawingMeta] = None

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, value: str):
        if not value.strip():
            raise ValueError("document name must not be blank")
        return value


class DerivedRecomputeRequest(BaseModel):
    kind: Literal["mass", "volume", "envelope"]
    result_id: str = Field(min_length=1, max_length=200)


class DerivedResultRequest(BaseModel):
    id: str = Field(min_length=1, max_length=200)
    kind: str = Field(min_length=1, max_length=80)
    value: Dict[str, Any]
    dependencies: List[Literal["geometry", "material", "placement", "membership"]]
    input_revisions: Dict[str, int]
    solver_version: str = Field(min_length=1, max_length=120)


class UpdateDocumentRequest(BaseModel):
    expected_revision: int = Field(ge=1)
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    spec: Optional[Spec] = None
    material_id: Optional[str] = Field(default=None, max_length=120)
    density_kg_m3: Optional[PositiveDensity] = None
    drawing: Optional[DrawingMeta] = None

    @field_validator("name")
    @classmethod
    def name_is_not_blank(cls, value: Optional[str]):
        if value is not None and not value.strip():
            raise ValueError("document name must not be blank")
        return value


class DrawingExportRequest(BaseModel):
    """Generate (or regenerate) a dimensioned top+side drawing sheet.

    Provide either a raw `spec` for a one-off sheet, or `document_id` with its
    `expected_revision` to regenerate from the saved editable model — the
    revision guard mirrors /cad/documents/{id}/mesh so a stale client cannot
    silently regenerate against an older revision than it believes it edited.
    """

    spec: Optional[Spec] = None
    drawing: Optional[DrawingMeta] = None
    document_id: Optional[str] = Field(default=None, max_length=64)
    expected_revision: Optional[int] = Field(default=None, ge=1)

    @model_validator(mode="after")
    def source_is_unambiguous(self):
        if self.document_id is None and self.spec is None:
            raise ValueError("provide spec or document_id")
        if self.document_id is not None and self.expected_revision is None:
            raise ValueError("expected_revision is required with document_id")
        if self.document_id is None and self.expected_revision is not None:
            raise ValueError("expected_revision applies only to document_id")
        return self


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


def _assembly_source(req: AssemblySource):
    revision = req.revision
    assembly = req.spec
    if req.document_id:
        if req.spec is not None:
            raise HTTPException(422, "provide either spec or document_id, not both")
        if req.expected_revision is None:
            raise HTTPException(422, "expected_revision is required for a saved assembly")
        try:
            document = DOCUMENT_STORE.get(req.document_id)
        except DocumentNotFound as exc:
            raise HTTPException(404, detail=str(exc)) from exc
        except DocumentError as exc:
            raise HTTPException(500, detail=str(exc)) from exc
        if document["revision"] != req.expected_revision:
            raise HTTPException(409, detail=f"stale assembly revision {req.expected_revision}; current revision is {document['revision']}")
        try:
            assembly = TypeAdapter(AssemblySpec).validate_python(document["spec"])
        except ValidationError as exc:
            raise HTTPException(422, detail="saved document is not a valid assembly") from exc
        revision = document["revision"]
    elif assembly is None:
        raise HTTPException(422, "spec or document_id is required")
    return assembly, revision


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
    assembly, revision = _assembly_source(req)
    expanded = _expand_items(assembly)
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
        lo, hi = mesh.apply_transform(tf).bounds
        bbox_lo = np.minimum(bbox_lo, lo)
        bbox_hi = np.maximum(bbox_hi, hi)
        items_out.append({
            "index": idx,
            "occurrence_id": it.id,
            "world_matrix": tf.tolist(),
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
        "revision": revision,
        "document_id": req.document_id,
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


class AssemblyClashRequest(AssemblySource):
    """Placement-aware pairwise contact check for an assembly."""

    tolerance_mm: float = Field(0.01, gt=0, le=1.0, allow_inf_nan=False,
                                description="linear classification tolerance in mm")
    search_length: float = Field(25.0, gt=0, le=500,
                                 description="max gap (mm) reported as a near-contact")


@app.post("/cad/assembly-clash")
def assembly_clash_route(req: AssemblyClashRequest):
    """Classify placed mesh pairs; tolerance is linear and all lengths are mm."""
    assembly, revision = _assembly_source(req)
    try:
        items = _expand_items(assembly)
        occurrence_ids = {item.id for item in items if item.id}
        allowed_mates = set()
        for rule in assembly.mate_rules:
            if rule.occurrence_a not in occurrence_ids or rule.occurrence_b not in occurrence_ids:
                raise HTTPException(422, "mate rule references an unknown occurrence ID")
            if rule.occurrence_a == rule.occurrence_b:
                raise HTTPException(422, "mate rule must reference two different occurrences")
            allowed_mates.add(frozenset((rule.occurrence_a, rule.occurrence_b)))
        placed = []
        exact_available = STEP_CAPABLE
        for idx, it in enumerate(items):
            transform = _item_placement(it)
            mesh = _build_mesh(it.spec).apply_transform(transform)
            exact_shape = None
            if exact_available:
                try:
                    exact_shape = _placed_exact_shape(it)
                except Exception:  # unsupported exact builder: disclose/use mesh fallback
                    exact_available = False
            placed.append({
                "id": it.id or f"occurrence-{idx}",
                "label": it.label or f"item-{idx}",
                "transform": transform.tolist(),
                "mesh": mesh,
                "exact_shape": exact_shape,
            })
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"build failed: {type(exc).__name__}: {exc}") from exc

    clashes: List[dict] = []
    contacts: List[dict] = []
    mate_exclusions: List[dict] = []
    clearances: List[dict] = []
    errors: List[dict] = []
    pairs_tested = 0
    for i, left in enumerate(placed):
        lo_i, hi_i = left["mesh"].bounds
        for j in range(i + 1, len(placed)):
            right = placed[j]
            lo_j, hi_j = right["mesh"].bounds
            if (np.any(hi_i + req.search_length < lo_j)
                    or np.any(hi_j + req.search_length < lo_i)):
                continue
            pairs_tested += 1
            row = {
                "i": i, "j": j,
                "occurrence_id_i": left["id"], "occurrence_id_j": right["id"],
                "label_i": left["label"], "label_j": right["label"],
                "transform_i": left["transform"], "transform_j": right["transform"],
                "revision": revision,
            }
            try:
                if exact_available:
                    a_exact, b_exact = left["exact_shape"], right["exact_shape"]
                    gap = float(a_exact.distance(b_exact))
                    common = a_exact.intersect(b_exact)
                    volume = sum(max(0.0, float(solid.Volume())) for solid in common.Solids())
                else:
                    a = _to_manifold(left["mesh"])
                    b = _to_manifold(right["mesh"])
                    common = a ^ b
                    volume = 0.0 if common.is_empty() else max(0.0, float(common.volume()))
                    gap = None
                # A positive common volume is the defining penetration signal;
                # distance alone cannot distinguish tangency from penetration.
                if volume > max(1e-9, req.tolerance_mm ** 3 * 1e-6):
                    clashes.append({**row, "classification": "intersecting",
                                    "overlap_volume_mm3": volume})
                    continue
                if gap is None:
                    gap = float(a.min_gap(b, req.search_length))
                if gap <= req.tolerance_mm:
                    contact = {**row, "classification": "touching", "distance_mm": gap}
                    if frozenset((left["id"], right["id"])) in allowed_mates:
                        mate_exclusions.append({**contact, "excluded_by_mate_rule": True})
                    else:
                        contacts.append(contact)
                elif gap < req.search_length:
                    clearances.append({**row, "classification": "separated",
                                       "clearance_mm": gap})
            except Exception as exc:  # noqa: BLE001
                errors.append({**row, "error": f"{type(exc).__name__}: {exc}"})
    return {
        "status": "success", "items": len(placed), "pairs_tested": pairs_tested,
        "clash_count": len(clashes), "clashes": clashes,
        "contacts": contacts, "mate_exclusions": mate_exclusions,
        "near_contacts": clearances, "errors": errors,
        "revision": revision, "document_id": req.document_id,
        "tolerance_mm": req.tolerance_mm,
        "geometry_representation": "opencascade_brep" if exact_available else "triangulated_solid",
        "note": ("OCCT exact B-Rep distance and common-solid volume; all lengths in mm."
                 if exact_available else
                 "Mesh fallback classification; overlap volume in mm³, distance/tolerance in mm."),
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
        if isinstance(req.spec, AssemblySpec):
            _expand_items(req.spec)
        return DOCUMENT_STORE.create(
            req.name,
            req.spec.model_dump(mode="json"),
            req.material_id,
            req.density_kg_m3,
            drawing=req.drawing.model_dump(mode="json") if req.drawing is not None else None,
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


@app.post("/cad/documents/{document_id}/derived/recompute", status_code=201)
def recompute_document_result_route(document_id: str, req: DerivedRecomputeRequest):
    try:
        document = DOCUMENT_STORE.get(document_id)
        revisions = dict(document.get("input_revisions", {}))
        spec = TypeAdapter(Spec).validate_python(document["spec"])
        if req.kind == "volume":
            dependencies = ["geometry"]
            if cq is not None and not isinstance(spec, AssemblySpec):
                output = _mass_from_brep(_cq_build(spec).val(), None)
            else:
                output = _mass_from_mesh(_build(spec), None)
            value = {"volume_mm3": output["volume_mm3"], "units": "mm^3",
                     "method": output["measurement_method"], "kernel": output["kernel"]}
        elif req.kind == "mass":
            dependencies = ["geometry", "material", "placement", "membership"]
            if cq is not None and not isinstance(spec, AssemblySpec):
                value = _mass_from_brep(_cq_build(spec).val(), document.get("density_kg_m3"))
            else:
                value = _mass_from_mesh(_build(spec), document.get("density_kg_m3"))
        else:
            dependencies = ["geometry", "placement", "membership"]
            mesh = _build(spec)
            lo, hi = mesh.bounds
            value = {"min_mm": [float(v) for v in lo], "max_mm": [float(v) for v in hi],
                     "size_mm": [float(hi[i] - lo[i]) for i in range(3)], "units": "mm",
                     "method": "mesh_bounds", "kernel": KERNEL}
        result = DOCUMENT_STORE.put_derived_result(
            document_id, req.result_id, req.kind, value, dependencies, revisions, KERNEL
        )
        return {**result, "valid": True}
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=f"saved document is invalid: {exc}") from exc
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail=f"recompute failed: {exc}") from exc


@app.get("/cad/documents/{document_id}/derived")
def document_derived_results_route(document_id: str):
    try:
        document = DOCUMENT_STORE.get(document_id)
        return {
            "input_revisions": document.get("input_revisions", {}),
            "results": [
                {**result, "valid": DOCUMENT_STORE.derived_result_valid(document, result)}
                for result in document.get("derived_results", {}).values()
            ],
            "recompute_required": any(
                not DOCUMENT_STORE.derived_result_valid(document, result)
                for result in document.get("derived_results", {}).values()
            ),
        }
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/cad/documents/{document_id}/derived", status_code=201)
def publish_derived_result_route(document_id: str, req: DerivedResultRequest):
    try:
        return DOCUMENT_STORE.put_derived_result(
            document_id, req.id, req.kind, req.value, req.dependencies,
            req.input_revisions, req.solver_version,
        )
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (DocumentError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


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
        if isinstance(req.spec, AssemblySpec):
            _expand_items(req.spec)
        return DOCUMENT_STORE.update(
            document_id,
            req.expected_revision,
            name=req.name,
            spec=req.spec.model_dump(mode="json") if req.spec is not None else None,
            material_id=req.material_id,
            density_kg_m3=req.density_kg_m3,
            drawing=req.drawing.model_dump(mode="json") if req.drawing is not None else None,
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
        if cq is not None and not isinstance(req.spec, AssemblySpec):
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
    "3mf": "model/3mf",
    "dae": "model/vnd.collada+xml",
    "off": "application/octet-stream",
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
            if STEP_CAPABLE and (req.format == "step" or (req.format == "stl" and not isinstance(req.spec, AssemblySpec))):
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


def _placed_exact_shape(item: AssemblyItem):
    """Build and place one exact OCCT shape using the mesh assembly convention."""
    shape = _cq_build(item.spec).val()
    # Trimesh cylinders/tubes are centered about z=0 while the CadQuery
    # extrusion constructors start at z=0; align their local origins first.
    if isinstance(item.spec, (CylinderSpec, TubeSpec)):
        shape = shape.translate((0, 0, -float(item.spec.height) / 2))
    shape = shape.rotate((0, 0, 0), (1, 0, 0), float(item.rx))
    shape = shape.rotate((0, 0, 0), (0, 1, 0), float(item.ry))
    shape = shape.rotate((0, 0, 0), (0, 0, 1), float(item.rz))
    return shape.translate((float(item.x), float(item.y), float(item.z)))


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


# ---------------------------------------------------------------------------
# Dimensioned drawing sheet: top + side views with authored references
#
# Design follows two pinned implementations (see docs/engineering/REUSE.md):
#   - FreeCAD TechDraw DrawViewDimension::execute (LGPL-2.1): every dimension
#     resolves its model references on recompute and reports instead of
#     guessing when a referenced feature is gone.
#   - ezdxf LinearDimension/dimension rendering (MIT): DIMENSION entities with
#     extension-line geometry, $INSUNITS and audit in the test path.
# ---------------------------------------------------------------------------

_DRAWING_DIMENSION_KEYS = ("width", "height", "thickness",
                           "hole_diameter", "hole_location_x", "hole_location_y")


def _outline_bbox_authored(spec: Spec) -> Optional[tuple]:
    """(min_x, min_y, max_x, max_y) mm of the authored outline, or None.

    Only spec kinds whose outline is directly authored resolve here; results
    whose outline is not authored (e.g. boolean with a cutter escaping the
    base) return None so dimensions report `stale` instead of guessing.
    """
    if isinstance(spec, SketchSpec):
        xs = [float(p[0]) for p in spec.points]
        ys = [float(p[1]) for p in spec.points]
        return (min(xs), min(ys), max(xs), max(ys))
    if isinstance(spec, BoxSpec):
        return (-spec.length / 2.0, -spec.width / 2.0, spec.length / 2.0, spec.width / 2.0)
    if isinstance(spec, CylinderSpec):
        return (-spec.radius, -spec.radius, spec.radius, spec.radius)
    if isinstance(spec, TranslateSpec):
        base = _outline_bbox_authored(spec.spec)
        if base is None:
            return None
        return (base[0] + spec.x, base[1] + spec.y, base[2] + spec.x, base[3] + spec.y)
    if isinstance(spec, BooleanSpec):
        a = _outline_bbox_authored(spec.a)
        if a is None:
            return None
        if spec.op == "fuse":
            b = _outline_bbox_authored(spec.b)
            if b is None:
                return a
            return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
        if spec.op == "intersect":
            b = _outline_bbox_authored(spec.b)
            if b is None:
                return None
            box = (max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3]))
            return box if box[0] < box[2] and box[1] < box[3] else None
        # cut: authored only while the cutter stays inside the base outline
        b = _outline_bbox_authored(spec.b)
        if b is None:
            return a
        inside = (a[0] - 1e-9 <= b[0] and a[1] - 1e-9 <= b[1]
                  and b[2] <= a[2] + 1e-9 and b[3] <= a[3] + 1e-9)
        return a if inside else None
    return None


def _thickness_authored(spec: Spec) -> Optional[float]:
    """Authored plate thickness (mm) for spec kinds that state it directly."""
    if isinstance(spec, (SketchSpec, BoxSpec, CylinderSpec, TubeSpec)):
        return float(spec.height)
    if isinstance(spec, TranslateSpec):
        return _thickness_authored(spec.spec)
    return None


def _authored_holes(spec: Spec) -> Optional[List[tuple]]:
    """Authored holes as (center_x, center_y, radius) mm.

    None means 'this spec kind has no authored hole references'; an empty list
    means 'this instance has no holes'. Both make hole dimensions stale, with
    different reasons.
    """
    if isinstance(spec, SketchSpec):
        return [(float(h.center[0]), float(h.center[1]), float(h.radius)) for h in spec.holes]
    if isinstance(spec, TranslateSpec):
        holes = _authored_holes(spec.spec)
        if holes is None:
            return None
        return [(cx + spec.x, cy + spec.y, r) for cx, cy, r in holes]
    return None


def _format_dim_text(value: float, tolerance: Optional[float], diameter: bool = False) -> str:
    body = f"%%c{value:g}" if diameter else f"{value:g}"
    if tolerance is not None:
        body = f"{body} ±{tolerance:g}"
    return body


def _resolve_drawing_dimensions(spec: Spec, refs: List[DrawingDimensionRef]) -> List[dict]:
    """Resolve each authored dimension reference against the current spec.

    Modeled on TechDraw's reference recompute: a reference that cannot be
    resolved is reported `stale` with the reason; it is never re-pointed at a
    different edge.
    """
    kind = type(spec).__name__
    outline = _outline_bbox_authored(spec)
    thickness = _thickness_authored(spec)
    holes = _authored_holes(spec)
    resolved: List[dict] = []
    for ref in refs:
        rec: dict = {
            "key": ref.key, "feature": ref.feature, "index": ref.index,
            "axis": ref.axis, "tolerance": ref.tolerance,
            "status": "stale", "value": None, "text": None,
            "reference": None, "reason": None,
            "dimtype": None,
        }
        value: Optional[float] = None
        if ref.key in ("width", "height"):
            if outline is None:
                rec["reason"] = f"no authored outline reference for spec kind '{kind}'"
            else:
                value = (outline[2] - outline[0]) if ref.key == "width" else (outline[3] - outline[1])
                rec["reference"] = "authored outline x extent" if ref.key == "width" else "authored outline y extent"
        elif ref.key == "thickness":
            if thickness is None:
                rec["reason"] = f"no authored thickness reference for spec kind '{kind}'"
            else:
                value = thickness
                rec["reference"] = "authored extrusion height"
        else:  # hole_* keys
            if holes is None:
                rec["reason"] = f"spec kind '{kind}' has no authored hole references"
            elif ref.index >= len(holes):
                rec["reason"] = (
                    f"referenced hole[{ref.index}] not found — spec has {len(holes)} hole(s)"
                )
            else:
                cx, cy, radius = holes[ref.index]
                if ref.key == "hole_diameter":
                    value = 2.0 * radius
                    rec["reference"] = f"spec.holes[{ref.index}].radius × 2"
                elif outline is None:
                    rec["reason"] = f"hole location needs an authored outline; spec kind '{kind}' has none"
                elif ref.key == "hole_location_x":
                    value = cx - outline[0]
                    rec["reference"] = f"spec.holes[{ref.index}].center.x − outline.min_x"
                else:
                    value = cy - outline[1]
                    rec["reference"] = f"spec.holes[{ref.index}].center.y − outline.min_y"
        if value is not None:
            rec["status"] = "ok"
            rec["value"] = round(float(value), 6)
            rec["text"] = _format_dim_text(value, ref.tolerance,
                                           diameter=(ref.key == "hole_diameter"))
        resolved.append(rec)
    return resolved


def _canonical_section_rings(mesh: trimesh.Trimesh, plane: str, offset: float) -> List[dict]:
    """Section rings in the plane's canonical model frame (mm).

    Reuses the mesh.section + planar-projection path of `_slice_rings`, but
    maps every vertex back through the to_3D transform so coordinates stay in
    the authored model frame ((x,y) for xy, (x,z) for xz, (y,z) for yz), and
    reads closed paths via planar.discrete (networkx) instead of
    polygons_full (rtree) — rtree is not in the service CI dependency set and
    is not needed for this path.
    """
    normals = {"xy": (0, 0, 1), "xz": (0, 1, 0), "yz": (1, 0, 0)}
    axes = {"xy": (0, 1), "xz": (0, 2), "yz": (1, 2)}
    normal = normals[plane]
    origin = [0.0, 0.0, 0.0]
    origin[int(np.argmax(np.abs(normal)))] = float(offset)
    section = mesh.section(plane_origin=origin, plane_normal=normal)
    if section is None:
        return []
    planar, to_3D = section.to_2D() if hasattr(section, "to_2D") else section.to_planar()
    try:
        matrix = np.asarray(to_3D, dtype=float)
    except Exception:  # noqa: BLE001 - ezdxf-style Matrix44 fallback
        matrix = np.array(to_3D.tolist(), dtype=float)
    if matrix.shape != (4, 4):
        raise HTTPException(status_code=500, detail="section projection transform is not 4×4")
    axis = axes[plane]
    rings: List[dict] = []
    for pts2 in planar.discrete:
        if len(pts2) < 3:
            continue
        flat = np.hstack([
            np.asarray(pts2, dtype=float),
            np.zeros((len(pts2), 1)),
            np.ones((len(pts2), 1)),
        ])
        pts3 = flat @ matrix.T
        canon = pts3[:, list(axis)]
        poly = Polygon(canon)
        area = abs(poly.area) if poly.is_valid else poly.buffer(0).area
        if area <= 1e-9:
            continue
        rings.append({"area": area, "points": canon})
    if not rings:
        return []
    rings.sort(key=lambda ring: -ring["area"])
    outline = rings[0]["points"]
    ox0, oy0 = outline.min(axis=0)
    ox1, oy1 = outline.max(axis=0)
    out: List[dict] = []
    for index, ring in enumerate(rings):
        pts = ring["points"]
        x0, y0 = pts.min(axis=0)
        x1, y1 = pts.max(axis=0)
        interior = index > 0 and (
            x0 >= ox0 - 1e-6 and x1 <= ox1 + 1e-6
            and y0 >= oy0 - 1e-6 and y1 <= oy1 + 1e-6
        )
        cleaned = [[round(float(x), 6), round(float(y), 6)] for x, y in pts]
        if len(cleaned) > 1 and cleaned[0] == cleaned[-1]:
            cleaned.pop()
        out.append({"hole": interior, "points": cleaned})
    return out


def _ring_center_radius(points: List[List[float]]) -> tuple:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0
    radius = ((max(xs) - min(xs)) + (max(ys) - min(ys))) / 4.0
    return cx, cy, radius


def _scale_label(scale: float) -> str:
    if abs(scale - 1.0) < 1e-9:
        return "1:1"
    if scale < 1.0:
        return f"1:{round(1.0 / scale, 6):g}"
    return f"{scale:g}:1"


def _generate_dimensioned_dxf(spec: Spec, meta: DrawingMeta, source: dict) -> dict:
    """Build the dimensioned top+side DXF sheet from the editable model."""
    try:
        import ezdxf
    except ImportError:
        raise HTTPException(status_code=501, detail="ezdxf not installed")

    mesh = _build(spec)
    lo, hi = mesh.bounds
    z_mid = (float(lo[2]) + float(hi[2])) / 2.0
    y_mid = (float(lo[1]) + float(hi[1])) / 2.0
    top_rings = _canonical_section_rings(mesh, "xy", z_mid)
    if not top_rings:
        raise HTTPException(status_code=422, detail="top view section produced no closed rings")
    side_rings = _canonical_section_rings(mesh, "xz", y_mid)
    if not side_rings:
        raise HTTPException(status_code=422, detail="side view section produced no closed rings")

    dimensions = _resolve_drawing_dimensions(spec, meta.dimensions)
    scale = float(meta.scale)

    # ---- sheet layout (all offsets scale with the declared view scale) -----
    top_outline = top_rings[0]["points"]
    tminx = min(p[0] for p in top_outline)
    tmaxx = max(p[0] for p in top_outline)
    tminy = min(p[1] for p in top_outline)
    tmaxy = max(p[1] for p in top_outline)
    sxs = [p[0] for ring in side_rings for p in ring["points"]]
    szs = [p[1] for ring in side_rings for p in ring["points"]]
    sminx, smaxx = min(sxs), max(sxs)
    szmin, szmax = min(szs), max(szs)

    gap = 30.0 * scale          # space between top and side view
    offset = 14.0 * scale       # dimension-line offset
    side_top_y = -gap

    def sheet_top(x: float, y: float) -> tuple:
        return ((x - tminx) * scale, (y - tminy) * scale)

    def sheet_side(x: float, z: float) -> tuple:
        return ((x - sminx) * scale, side_top_y - (szmax - z) * scale)

    top_w = (tmaxx - tminx) * scale
    top_h = (tmaxy - tminy) * scale
    side_w = (smaxx - sminx) * scale
    side_bottom_y = side_top_y - (szmax - szmin) * scale

    # ---- ezdxf document ----------------------------------------------------
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4       # millimetres
    doc.header["$MEASUREMENT"] = 1     # metric
    for layer_name, color in (("VIEWS", 7), ("DIMENSIONS", 3), ("NOTES", 1), ("HIDDEN", 8)):
        if layer_name not in doc.layers:
            doc.layers.add(layer_name, color=color)
    if "HIDDEN" not in doc.linetypes:
        doc.linetypes.add("HIDDEN", pattern=[0.6, 0.3])
    msp = doc.modelspace()

    # views: top = XY section rings; side = projected silhouette of the XZ
    # section (union bbox) with interior section edges drawn as hidden lines.
    for ring in top_rings:
        msp.add_lwpolyline([sheet_top(x, y) for x, y in ring["points"]],
                           close=True, dxfattribs={"layer": "VIEWS"})
    silhouette = [(sminx, szmin), (smaxx, szmin), (smaxx, szmax), (sminx, szmax)]
    msp.add_lwpolyline([sheet_side(x, z) for x, z in silhouette],
                       close=True, dxfattribs={"layer": "VIEWS"})
    hidden_segments = 0
    sil = (sminx, szmin, smaxx, szmax)

    def _segment_on_silhouette_boundary(a, b, box, tol=1e-6) -> bool:
        x0, y0, x1, y1 = box
        on_v = abs(a[0] - b[0]) <= tol and (abs(a[0] - x0) <= tol or abs(a[0] - x1) <= tol)
        on_h = abs(a[1] - b[1]) <= tol and (abs(a[1] - y0) <= tol or abs(a[1] - y1) <= tol)
        return bool(on_v or on_h)

    for ring in side_rings:
        pts = ring["points"]
        closed = pts + [pts[0]]
        for a, b in zip(closed, closed[1:]):
            if _segment_on_silhouette_boundary(a, b, sil):
                continue  # already drawn by the silhouette outline
            msp.add_lwpolyline([sheet_side(*a), sheet_side(*b)],
                               dxfattribs={"layer": "HIDDEN", "linetype": "HIDDEN"})
            hidden_segments += 1

    # authored holes become exact circles; unmatched interior section rings
    # (geometry holes with no authored reference) stay polylines so nothing
    # measured is silently dropped.
    holes = _authored_holes(spec) or []
    interior = [ring for ring in top_rings if ring["hole"]]
    match_tol = 0.05
    matched_rings = set()
    for hole_index, (cx, cy, radius) in enumerate(holes):
        for ring_index, ring in enumerate(interior):
            if ring_index in matched_rings:
                continue
            rcx, rcy, rr = _ring_center_radius(ring["points"])
            if (abs(rcx - cx) <= match_tol and abs(rcy - cy) <= match_tol
                    and abs(rr - radius) <= max(match_tol, 0.02 * radius)):
                matched_rings.add(ring_index)
        msp.add_circle(sheet_top(cx, cy), radius * scale, dxfattribs={"layer": "VIEWS"})
    for ring_index, ring in enumerate(interior):
        if ring_index not in matched_rings:
            msp.add_lwpolyline([sheet_top(x, y) for x, y in ring["points"]],
                               close=True, dxfattribs={"layer": "VIEWS"})

    # ---- dimensions from resolved authored references -----------------------
    def add_linear(rec: dict, p1: tuple, p2: tuple, base: tuple, angle: float) -> None:
        # angle is the dimension-line direction: ezdxf measures the projection
        # of p1→p2 onto it, so vertical dimensions must declare angle=90.
        override = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle="EZDXF",
                                      text=rec["text"], dxfattribs={"layer": "DIMENSIONS"})
        dim = override.dimension
        dim.dxf.actual_measurement = float(rec["value"])  # real model size, scale-independent
        dim.dxf.text = rec["text"]
        override.render()
        rec["dimtype"] = int(dim.dimtype)

    by_key = {rec["key"]: rec for rec in dimensions}
    for key in _DRAWING_DIMENSION_KEYS:
        rec = by_key.get(key)
        if rec is None or rec["status"] != "ok":
            continue
        if key == "width":
            add_linear(rec, (0.0, top_h), (top_w, top_h), (0.0, top_h + offset), 0.0)
        elif key == "height":
            add_linear(rec, (0.0, 0.0), (0.0, top_h), (-offset, 0.0), 90.0)
        elif key == "thickness":
            add_linear(rec, (side_w, side_top_y), (side_w, side_bottom_y),
                       (side_w + offset, side_bottom_y), 90.0)
        elif key == "hole_diameter":
            hole = holes[rec["index"]]
            hc = sheet_top(hole[0], hole[1])
            override = msp.add_diameter_dim(center=hc, radius=hole[2] * scale, angle=45,
                                            dimstyle="EZDXF", text=rec["text"],
                                            dxfattribs={"layer": "DIMENSIONS"})
            dim = override.dimension
            dim.dxf.actual_measurement = float(rec["value"])
            dim.dxf.text = rec["text"]
            override.render()
            rec["dimtype"] = int(dim.dimtype)
        else:  # hole_location_x / hole_location_y
            hole = holes[rec["index"]]
            hc = sheet_top(hole[0], hole[1])
            if key == "hole_location_x":
                add_linear(rec, (0.0, hc[1]), (hc[0], hc[1]), (0.0, hc[1] - offset), 0.0)
            else:
                add_linear(rec, (hc[0], 0.0), (hc[0], hc[1]), (hc[0] + offset, 0.0), 90.0)

    # ---- consistency cross-check: authored value vs section measurement -----
    measured: dict = {
        "width": tmaxx - tminx,
        "height": tmaxy - tminy,
        "thickness": szmax - szmin,
    }
    if interior:
        rcx, rcy, rr = _ring_center_radius(interior[0]["points"])
        measured["hole_diameter"] = 2.0 * rr
        measured["hole_location_x"] = rcx - tminx
        measured["hole_location_y"] = rcy - tminy
    warnings: List[str] = []
    for rec in dimensions:
        if rec["status"] != "ok" or rec["key"] not in measured:
            continue
        target = measured[rec["key"]]
        rec["measured"] = round(float(target), 6)
        rec["consistent"] = abs(target - rec["value"]) <= max(0.01, 1e-4 * abs(rec["value"]))
        if not rec["consistent"]:
            warnings.append(
                f"{rec['key']}: authored {rec['value']:g} mm vs section-measured {target:g} mm"
            )

    # ---- title block + stale notes ----------------------------------------
    scale_label = _scale_label(scale)
    title_y = side_bottom_y - 16.0 * scale
    title_lines = [
        f"PART {meta.part_id}   REV {meta.revision}",
        f"UNITS: mm (authored = model)   SCALE {scale_label}   DOC REV {source.get('revision', '-')}",
        f"VIEWS: top (XY section @ z={z_mid:g}) + side (XZ section @ y={y_mid:g}) — regenerated from editable spec",
    ]
    for line_index, line in enumerate(title_lines):
        msp.add_text(line, dxfattribs={
            "height": 4.0 * scale, "layer": "NOTES",
            "insert": (0.0, title_y - line_index * 6.0 * scale),
        })
    stale = [rec["key"] for rec in dimensions if rec["status"] != "ok"]
    for stale_index, rec in enumerate(d for d in dimensions if d["status"] != "ok"):
        msp.add_text(f"STALE {rec['key']}: {rec['reason']}", dxfattribs={
            "height": 3.5 * scale, "layer": "NOTES", "color": 1,
            "insert": (0.0, title_y - (len(title_lines) + stale_index) * 5.5 * scale),
        })

    auditor = doc.audit()
    stream = io.StringIO()
    doc.write(stream)

    return {
        "status": "success_with_stale" if stale else "success",
        "part_id": meta.part_id,
        "revision": meta.revision,
        "units": meta.units,               # authored units
        "model_units": "mm",               # service model units
        "scale": scale,
        "scale_label": scale_label,
        "source": source,
        "dimensions": dimensions,
        "stale": stale,
        "warnings": warnings,
        "views": {
            "top": {
                "section": {"plane": "xy", "offset_mm": round(z_mid, 6)},
                "rings": len(top_rings),
                "bbox_model_mm": [round(tminx, 6), round(tminy, 6), round(tmaxx, 6), round(tmaxy, 6)],
                "bbox_sheet_mm": [0.0, 0.0, round(top_w, 6), round(top_h, 6)],
            },
            "side": {
                "section": {"plane": "xz", "offset_mm": round(y_mid, 6)},
                "rings": len(side_rings),
                "hidden_segments": hidden_segments,
                "drawn_as": "projected silhouette; interior section edges as HIDDEN lines",
                "bbox_model_mm": [round(sminx, 6), round(szmin, 6), round(smaxx, 6), round(szmax, 6)],
                "bbox_sheet_mm": [0.0, round(side_bottom_y, 6), round(side_w, 6), round(side_top_y, 6)],
            },
        },
        "audit": {"errors": len(auditor.errors), "fixes": len(auditor.fixes)},
        "dxf": stream.getvalue(),
    }


@app.post("/cad/drawing/export")
def drawing_export_route(req: DrawingExportRequest, response: Response):
    """Generate the dimensioned top+side drawing sheet (DXF text in JSON).

    With `document_id` + `expected_revision` this is the regeneration command:
    the sheet is rebuilt from the saved editable model at its current revision
    and the authored dimension references are re-resolved (stale references
    are reported, never re-pointed).
    """
    try:
        if req.document_id is not None:
            try:
                document = DOCUMENT_STORE.get(req.document_id)
            except DocumentNotFound as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            except UnsupportedSchema as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            if document["revision"] != req.expected_revision:
                raise HTTPException(
                    status_code=409,
                    detail=(f"drawing source revision {req.expected_revision} is stale; "
                            f"current revision is {document['revision']}"),
                )
            try:
                spec = TypeAdapter(Spec).validate_python(document["spec"])
            except ValidationError as exc:
                raise HTTPException(
                    status_code=422, detail=f"saved document is invalid: {exc}"
                ) from exc
            stored = document.get("drawing")
            try:
                meta = req.drawing or (DrawingMeta.model_validate(stored) if stored else None)
            except ValidationError as exc:
                raise HTTPException(
                    status_code=422, detail=f"stored drawing metadata is invalid: {exc}"
                ) from exc
            if meta is None:
                meta = DrawingMeta(part_id=document["name"][:64], revision=str(document["revision"]))
            source = {"document_id": document["id"], "revision": document["revision"]}
            response.headers["X-SZM-Source-Revision"] = str(document["revision"])
        else:
            spec = req.spec  # validated by the request model
            meta = req.drawing or DrawingMeta(part_id="SZM-PART", revision="A")
            source = {"spec_only": True}
        return _generate_dimensioned_dxf(spec, meta, source)
    except HTTPException:
        raise
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
