"""
SZM Forge CAD kernel service.

Solid ownership is explicit: when CadQuery/OCP imports, the OpenCascade
TopoDS_Shape is authoritative and mass properties/STEP export use that B-Rep.
If OCP cannot load (including missing native runtime libraries), the service
runs a separate mesh-only manifold3d/trimesh fallback. That fallback does not
create editable B-Reps and never enables STEP export. Render meshes are never
reported as volumetric finite-element meshes.

Assembly bounds are measured in the assembly world frame: every placed
occurrence is transformed before its extents are read (see cad_service/bounds.py
and docs/validation/plan03/ASSEMBLY_WORLD_BOUNDS.md).

Lengths are millimetres; density is kg/m^3. CadQuery is Apache-2.0 and the
OCCT distribution has additional upstream licensing notices; deployers must
ship the exact notices for their chosen OCP wheel and OCCT libraries.

Run:  .venv/bin/uvicorn cad_service.main:app --host 127.0.0.1 --port 8010
(Containers may pass --host 0.0.0.0 together with SZM_CAD_CORS_ORIGINS; see
docs/security/LOCAL_SERVICE_SECURITY.md.)
"""

from __future__ import annotations

import difflib
import hashlib
import io
import json
import math
import os
import re
import sqlite3
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Annotated, Any, Dict, List, Literal, Optional, Tuple, Union

from cad_service.input_guard import UntrustedInputError, validate_dxf_text

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, TypeAdapter, ValidationError, field_validator, model_validator

import numpy as np
import trimesh
from shapely.geometry import Polygon

from cad_service.documents import (
    DocumentError,
    DocumentNotFound,
    DocumentStorageError,
    DocumentStore,
    RevisionConflict,
    UnsupportedSchema,
)
from cad_service import bounds as _bounds, contact_classification, result_validity
from cad_service.assembly_report import build_assembly_report
from cad_service import measurement_validation
from cad_service.bom_validation import EngineeringValueError, require
from cad_service.plate import CenterDatum, FeatureId, PlateHistory, ThroughHole

try:
    from .capability import get_capabilities as _get_capabilities
except ImportError:  # flat context (uvicorn main:app inside cad_service/)
    from capability import get_capabilities as _get_capabilities  # type: ignore[no-redef]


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

# Local-service boundary (see docs/security/LOCAL_SERVICE_SECURITY.md): the CAD
# kernel is a privileged local process, so browser access is limited to the
# local SZM UI origins instead of every website the user has open. Port 8000
# is the packaged desktop app's own UI origin (scripts/smoke_desktop_linux.sh
# SZM_SMOKE_API_URL); without it the served Workshop UI cannot call this
# service from the browser in non-packaged/proxied modes.
_DEFAULT_UI_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]


def resolve_cors_origins(raw: str | None = None) -> List[str]:
    """Return the effective CORS allowlist (wildcard requires explicit opt-in)."""
    value = (raw if raw is not None else os.environ.get("SZM_CAD_CORS_ORIGINS", "")).strip()
    if value == "*":
        return ["*"]
    origins = [item.strip() for item in value.split(",") if item.strip()]
    return origins or list(_DEFAULT_UI_ORIGINS)


app.add_middleware(
    CORSMiddleware,
    allow_origins=resolve_cors_origins(),
    allow_credentials=False,
    # The origin allowlist above is the boundary; the method list must still
    # cover the real API (document create/update uses POST + PUT from the
    # browser workbench). Restricting methods broke PUT preflights.
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


# ---------------------------------------------------------------------------
# Specs
# ---------------------------------------------------------------------------

PositiveMM = Annotated[float, Field(gt=0, allow_inf_nan=False, description="positive millimetres")]
PositiveDensity = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False, description="positive kg/m^3")]


@app.exception_handler(_bounds.NonFinitePlacementError)
async def _reject_nonfinite_transform(request, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def _safe_validation_error(request, exc):
    # JSON numbers such as 1e999 can parse as Infinity. Do not serialize that
    # value in FastAPI's default request-validation response.
    if any(error.get("type") == "finite_number" for error in exc.errors()):
        return JSONResponse(status_code=422, content={"detail": "inputs must be finite numbers"})
    try:
        return await request_validation_exception_handler(request, exc)
    except ValueError:
        return JSONResponse(status_code=422, content={"detail": "invalid or non-finite input"})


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

    @field_validator("center")
    @classmethod
    def finite_center(cls, value):
        if not all(math.isfinite(coordinate) for coordinate in value):
            raise ValueError("hole center coordinates must be finite")
        return value


class SketchSpec(BaseModel):
    kind: Literal["sketch"] = "sketch"
    points: List[List[float]] = Field(..., min_length=3, description="closed polygon, mm")
    height: PositiveMM = 10.0
    closed: bool = True
    holes: List[HoleSpec] = Field(default_factory=list)

    @field_validator("points")
    @classmethod
    def points_are_finite_2d(cls, value: List[List[float]]):
        if len(value) < 3 or any(len(point) != 2 for point in value):
            raise ValueError("sketch needs at least three [x, y] points")
        if any(not math.isfinite(coordinate) for point in value for coordinate in point):
            raise ValueError("sketch coordinates must be finite")
        return value


class SketchReference(BaseModel):
    document_id: uuid.UUID
    revision: int = Field(ge=1)


class ExtrusionSpec(BaseModel):
    """Single XY sketch feature; snapshot preserves the referenced input revision."""

    kind: Literal["extrusion"] = "extrusion"
    feature_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    sketch_ref: SketchReference
    profile: SketchSpec
    thickness: PositiveMM
    direction: Literal["positive", "negative", "symmetric"] = "positive"
    suppressed: bool = False


class ExtrusionCommand(BaseModel):
    expected_revision: int = Field(ge=1)
    thickness: Optional[PositiveMM] = None
    direction: Optional[Literal["positive", "negative", "symmetric"]] = None
    suppressed: Optional[bool] = None


class PlateSpec(BaseModel):
    """Editable plate history over the receiver's extrusion feature.

    The extrusion is embedded as a full ExtrusionSpec snapshot (sketch snapshot,
    thickness, direction and the stable ``feature_id`` the history references) —
    the same feature stored in the document before drilling. ``history`` adds a
    design datum on the extrusion's midplanes and at most one through hole.
    No second document or shape store: this is one document in the store below.
    """

    kind: Literal["plate"] = "plate"
    extrusion: ExtrusionSpec
    history: PlateHistory

    @model_validator(mode="after")
    def check_plate(self):
        if self.extrusion.profile.holes:
            raise ValueError("start the plate history from an undrilled sketch")
        if self.extrusion.suppressed:
            raise ValueError("unsuppress the plate extrusion before drilling it")
        self.history.validate_profile(self.extrusion.profile.points)
        if self.history.extrusion_id != str(self.extrusion.feature_id):
            raise ValueError("plate history must start from this extrusion's feature id")
        return self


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
        catalog_option_sets, catalog_parameter_ranges, m8_trace_records, thread_diameter_pitch,
        ALLOWED_USES, part_source_manifest, build_pack, build_notice,
        validate_part_source, is_approved_for_use, synthetic_family,
        filter_pack_records, _catalogue_provenance,
        catalogue_variants, synthetic_catalogue_variants,
    )
except ImportError:  # flat context (uvicorn main:app inside cad_service/)
    from standard_parts import (  # type: ignore[no-redef]
        ThreadSpec, FastenerSpec, GearSpec, GearPairSpec, SprocketSpec,
        PulleySpec, ShaftSpec, SpringSpec, BearingSpec, ProfileSpec, TSlotSpec,
        STANDARD_SPEC_KINDS, build_standard, CATALOG, SOURCES, _presets,
        catalog_option_sets, catalog_parameter_ranges, m8_trace_records, thread_diameter_pitch,
        ALLOWED_USES, part_source_manifest, build_pack, build_notice,
        validate_part_source, is_approved_for_use, synthetic_family,
        filter_pack_records, _catalogue_provenance,
        catalogue_variants, synthetic_catalogue_variants,
    )


if __package__:
    from .thread_records import check_thread_compatibility, describe_threaded_part
else:
    from thread_records import check_thread_compatibility, describe_threaded_part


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


class AssemblyItem(BaseModel):
    """One placed component inside an assembly, including its BOM material."""

    id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    label: str = ""
    spec: "Spec"  # ForwardRef — the union below resolves it after all classes exist
    material_id: Optional[str] = Field(default=None, max_length=120)
    material_grade: Optional[str] = Field(default=None, max_length=120)
    density_kg_m3: Optional[float] = Field(default=None, strict=True, gt=0, le=25000, allow_inf_nan=False)
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    rx: float = 0.0  # deg
    ry: float = 0.0  # deg
    rz: float = 0.0
    pattern: Optional[ItemPattern] = None

    @model_validator(mode="after")
    def _finite_transform(self):
        try:
            _bounds.validate_placement(self.x, self.y, self.z, self.rx, self.ry, self.rz)
        except _bounds.NonFinitePlacementError as exc:
            raise HTTPException(422, f"{self.label or 'assembly item'}: {exc}") from exc
        return self


class MatePortReference(BaseModel, extra="forbid"):
    """An authored, occurrence-local selection of a feature port.

    The semantic ``feature_id``/``port_id`` pair is the authority: resolver
    code looks the feature up in the regenerated history first and only then
    checks B-rep face evidence. ``face_ref`` is accepted as legacy evidence
    shorthand (``"<feature_id>/<port_id>"``) and is normalised into the same
    semantic fields; a raw face index or a nearest-face guess is never stored
    or used. When the target feature is deleted or suppressed the reference
    is preserved verbatim in the saved spec and reported unresolved, so the
    user can restore the feature or explicitly repoint the mate.
    """

    occurrence_id: str = Field(..., min_length=1, max_length=120)
    feature_id: Optional[FeatureId] = None
    port_id: str = Field(default="wall", pattern=r"^[a-z][a-z0-9_-]{0,63}$")
    datum_id: Optional[FeatureId] = None
    face_ref: Optional[str] = Field(
        default=None, max_length=160,
        description="Legacy '<feature_id>/<port_id>' evidence; normalised into feature_id/port_id",
    )
    expected_axis_local: Optional[List[float]] = Field(
        default=None, description="Expected port axis direction in the occurrence-local frame"
    )
    expected_diameter_mm: Optional[PositiveMM] = Field(
        default=None, description="Expected port diameter in mm (evidence filter for legacy refs)"
    )

    @field_validator("expected_axis_local")
    @classmethod
    def _expected_axis_is_a_direction(cls, value):
        if value is None:
            return value
        if len(value) != 3 or any(not math.isfinite(float(v)) for v in value):
            raise ValueError("expected_axis_local must be three finite numbers")
        if math.sqrt(sum(float(v) * float(v) for v in value)) <= 1e-12:
            raise ValueError("expected_axis_local must be a non-zero direction")
        return [float(v) for v in value]

    @model_validator(mode="after")
    def _normalise_face_ref(self):
        if self.face_ref:
            if "/" in self.face_ref:
                feature_part, _, port_part = self.face_ref.partition("/")
                if not feature_part or not port_part or "/" in port_part:
                    raise ValueError("face_ref must be '<feature_id>/<port_id>'")
            else:
                feature_part, port_part = self.face_ref, None
            if not (1 <= len(feature_part) <= 64 and all(
                    ch.isalnum() or ch in "_:-" for ch in feature_part)):
                raise ValueError("face_ref feature must match the feature-id pattern")
            if port_part is not None and not (1 <= len(port_part) <= 64
                                             and "a" <= port_part[0] <= "z"
                                             and all(ch.isalnum() or ch in "_-" for ch in port_part)):
                raise ValueError("face_ref port must match the port-id pattern")
            if self.feature_id is not None and self.feature_id != feature_part:
                raise ValueError(
                    f"face_ref feature {feature_part!r} disagrees with feature_id {self.feature_id!r}"
                )
            self.feature_id = feature_part  # type: ignore[assignment]
            if port_part:
                self.port_id = port_part
        return self


class MateRule(BaseModel):
    """Explicitly mark a pair whose touching state is an intended mate.

    ``reference_a``/``reference_b`` optionally pin each side to an authored
    feature port (for example a drilled plate's hole axis). Rules without
    references keep the legacy occurrence-pair behaviour exactly.
    """

    id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    occurrence_a: str = Field(..., min_length=1, max_length=120)
    occurrence_b: str = Field(..., min_length=1, max_length=120)
    allow_touching: Literal[True] = True
    reference_a: Optional[MatePortReference] = None
    reference_b: Optional[MatePortReference] = None

    @model_validator(mode="after")
    def _references_match_their_sides(self):
        if self.reference_a is not None and self.reference_a.occurrence_id != self.occurrence_a:
            raise ValueError(
                "reference_a.occurrence_id must match occurrence_a "
                f"({self.reference_a.occurrence_id!r} != {self.occurrence_a!r})"
            )
        if self.reference_b is not None and self.reference_b.occurrence_id != self.occurrence_b:
            raise ValueError(
                "reference_b.occurrence_id must match occurrence_b "
                f"({self.reference_b.occurrence_id!r} != {self.occurrence_b!r})"
            )
        return self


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

    @model_validator(mode="after")
    def _mate_ids_are_unique_when_supplied(self):
        supplied = [rule.id for rule in self.mate_rules if rule.id]
        if len(supplied) != len(set(supplied)):
            raise ValueError("mate rule ids must be unique within an assembly")
        return self


# Single final Spec union — must come AFTER every class that forward-references
# "Spec" (booleans, patterns, translates, assembly items) so the deferred
# forward refs resolve against the complete member list, not a stale prefix.
# ---------------------------------------------------------------------------
Spec = Union[
    BoxSpec, CylinderSpec, SphereSpec, TubeSpec, SketchSpec, ExtrusionSpec, PlateSpec,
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
    """World transform for an assembly item: translate ∘ Rz ∘ Ry ∘ Rx (deg).

    Delegates to :mod:`cad_service.bounds` so assembly bounds, centre of mass
    and clash detection share one placement convention.
    """
    return _bounds.placement_matrix(it.x, it.y, it.z, it.rx, it.ry, it.rz)


_MAX_EXPANDED_ITEMS = 1024


def _expand_items(
    spec: "AssemblySpec", *, max_items: int = _MAX_EXPANDED_ITEMS,
) -> List["AssemblyItem"]:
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
            if len(out) > max_items:
                raise HTTPException(422, f"assembly expands to more than {max_items} placed items")
            continue
        base_label = it.label or "item"
        for k in range(pat.count):
            copy = it.model_copy(deep=True, update={"pattern": None})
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
            # record the pattern slot so reports can name the occurrence
            copy._pattern_index = {  # type: ignore[attr-defined]
                "index": k, "count": pat.count, "mode": pat.mode,
            }
            if it.id:
                copy.id = f"{it.id}#{k + 1}"
            out.append(copy)
            if len(out) > max_items:
                raise HTTPException(
                    422, f"assembly expands to more than {max_items} placed items"
                )
    for item in out:
        try:
            transform = _item_placement(item)
            if isinstance(item.spec, BoxSpec):
                half = np.asarray([item.spec.length, item.spec.width, item.spec.height]) / 2
                _bounds.aabb_of_transformed_box(-half, half, transform)
        except _bounds.NonFinitePlacementError as exc:
            raise HTTPException(422, f"{item.label or 'assembly item'}: {exc}") from exc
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


def _occurrence_placement(it: "AssemblyItem") -> dict:
    """Declared placement of one expanded occurrence, in the world frame.

    Distinct from the *measured* world bounds: this is the authored transform.
    """
    pat = getattr(it, "_pattern_index", None) or {}
    return {
        "x": float(it.x),
        "y": float(it.y),
        "z": float(it.z),
        "rx": float(it.rx),
        "ry": float(it.ry),
        "rz": float(it.rz),
        "pattern_index": pat.get("index"),
    }


#: Above this many transformed vertices the exact vertex scan falls back to
#: the transformed local box. The transformed box always contains the
#: transformed geometry, so the fallback is a conservative upper bound and
#: never under-reports an envelope.
_MAX_BOUNDS_VERTICES = int(os.environ.get("SZM_CAD_BOUNDS_MAX_VERTICES", 2_000_000))


def _measure_occurrences(
    spec: "AssemblySpec", include_vertices: bool = True
) -> List[dict]:
    """Measure every expanded occurrence in the assembly world frame.

    For each placed copy the local mesh is built once, its local bounds are
    recorded *untransformed*, and its world bounds are measured from the
    vertices after the placement transform. Nothing is measured from the
    untransformed local box, which is what ignored rotation and translation.
    """
    measured: List[dict] = []
    vertex_budget = _MAX_BOUNDS_VERTICES
    mesh_cache: dict[str, trimesh.Trimesh] = {}
    for it in _expand_items(spec):
        geometry = json.dumps(it.spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), allow_nan=False)
        geometry_revision = hashlib.sha256(geometry.encode("utf-8")).hexdigest()
        try:
            if geometry_revision not in mesh_cache:
                mesh_cache[geometry_revision] = _build_mesh(it.spec)
            mesh = mesh_cache[geometry_revision]
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(422, f"item ({it.label or 'unlabelled'}) failed: {exc}") from exc
        tf = _item_placement(it)
        local_lo, local_hi = (np.asarray(v, dtype=float) for v in mesh.bounds)
        vertex_count = int(len(mesh.vertices))
        use_vertices = include_vertices and vertex_count > 0 and vertex_count <= vertex_budget
        if use_vertices:
            world_lo, world_hi = _bounds.aabb_of_transformed_points(mesh.vertices, tf)
            vertex_budget -= vertex_count
            method = "transformed_vertices"
        else:
            world_lo, world_hi = _bounds.aabb_of_transformed_box(local_lo, local_hi, tf)
            method = "transformed_local_boxes"
        measured.append({
            "item": it,
            "geometry_revision": geometry_revision,
            "mesh": mesh,
            "transform": tf,
            "local_bounds": (local_lo, local_hi),
            "world_bounds": (world_lo, world_hi),
            "measurement": method,
        })
    return measured


# ---------------------------------------------------------------------------
# Stable mate references (assignment 17.001)
#
# A mate rule may pin each side to an authored feature port instead of only
# naming two occurrences. Resolution is semantic first: the authored feature
# is looked up in the regenerated plate history (``bore-A`` still means the
# bore after a thickness or diameter edit, a reorder, or a reopen), and only
# then is regenerated B-rep face evidence checked against that feature. A
# deleted/suppressed feature, a missing supporting datum, an ambiguous face
# set, or an evidence mismatch is reported as an unresolved reference with
# the original selection preserved — a nearest face is never attached
# silently. Legacy pair-only rules keep their occurrence-pair behaviour.
# ---------------------------------------------------------------------------

_MATE_AXIS_COS_TOL = 1.0 - 1e-9
_MATE_GEOM_TOL_MM = 1e-6


def _mate_occurrence_id(item: "AssemblyItem", index: int) -> str:
    return str(item.id or f"occurrence-{index}")


def _mate_unit_vector(values) -> Optional[List[float]]:
    vector = np.asarray(values, dtype=float)
    norm = float(np.linalg.norm(vector))
    if vector.shape != (3,) or not math.isfinite(norm) or norm <= 1e-12:
        return None
    return [float(v / norm) for v in vector]


def _mate_world_point(transform, point) -> List[float]:
    matrix = np.asarray(transform, dtype=float)
    local = np.asarray(point, dtype=float)
    return [float(v) for v in (matrix[:3, :3] @ local + matrix[:3, 3])]


def _mate_world_axis(transform, axis) -> Optional[List[float]]:
    matrix = np.asarray(transform, dtype=float)
    return _mate_unit_vector(matrix[:3, :3] @ np.asarray(axis, dtype=float))


def _extrusion_center_and_zrange(extrusion: "ExtrusionSpec"):
    points = extrusion.profile.points
    xs = [float(p[0]) for p in points]
    ys = [float(p[1]) for p in points]
    thickness = float(extrusion.thickness)
    if extrusion.direction == "negative":
        z_lo, z_hi = -thickness, 0.0
    elif extrusion.direction == "symmetric":
        z_lo, z_hi = -thickness / 2.0, thickness / 2.0
    else:
        z_lo, z_hi = 0.0, thickness
    center = [(min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0, (z_lo + z_hi) / 2.0]
    return center, [z_lo, z_hi]


def _plate_reference_candidates(spec: "PlateSpec", reference: "MatePortReference"):
    """Authored-history candidates for one plate side, or an unresolved reason."""
    history = spec.history
    rows = {row["id"]: row for row in history.report()["features"]}
    by_id = {feature.id: feature for feature in history.features}
    center, z_range = _extrusion_center_and_zrange(spec.extrusion)
    feature_id = reference.feature_id

    def datum_candidate(datum: CenterDatum):
        return {
            "feature_id": datum.id, "port_id": reference.port_id, "datum_id": datum.id,
            "kind": "datum", "origin_mm": center, "axis_local": [0.0, 0.0, 1.0],
            "diameter_mm": None, "z_range_mm": z_range,
            "face_ref": f"{datum.id}/center", "source": "authored_history",
        }

    def hole_candidate(hole: ThroughHole):
        return {
            "feature_id": hole.id, "port_id": reference.port_id, "datum_id": hole.inputs[1],
            "kind": "hole", "origin_mm": center, "axis_local": [0.0, 0.0, 1.0],
            "diameter_mm": float(hole.diameter_mm), "z_range_mm": z_range,
            "face_ref": f"{hole.id}/wall", "source": "authored_history",
        }

    def hole_block_reason(hole: ThroughHole):
        if reference.datum_id is not None and reference.datum_id != hole.inputs[1]:
            return (f"reference datum {reference.datum_id!r} does not match the datum "
                    f"{hole.inputs[1]!r} supporting feature {hole.id!r}")
        datum_row = rows.get(hole.inputs[1])
        if datum_row is None or datum_row.get("status") != "ready":
            blocked = (datum_row or {}).get("blocked_by") or [hole.inputs[1]]
            return (f"supporting datum {hole.inputs[1]!r} is missing or blocked by "
                    f"{blocked}; restore the datum or repoint the reference")
        return None

    if feature_id is not None:
        if feature_id == history.extrusion_id:
            if reference.port_id not in ("axis", "center"):
                return [], "port_missing", (
                    f"extrusion {feature_id!r} exposes an axis/center port, not {reference.port_id!r}"
                )
            return [{
                "feature_id": feature_id, "port_id": reference.port_id, "datum_id": None,
                "kind": "extrusion", "origin_mm": center, "axis_local": [0.0, 0.0, 1.0],
                "diameter_mm": None, "z_range_mm": z_range,
                "face_ref": f"{feature_id}/axis", "source": "authored_history",
            }], None, ""
        feature = by_id.get(feature_id)
        if feature is None:
            return [], "feature_deleted", (
                f"feature {feature_id!r} is not present in the regenerated history; "
                "restore it or explicitly repoint the mate reference — the original "
                "selection is preserved"
            )
        if isinstance(feature, CenterDatum):
            if reference.datum_id is not None and reference.datum_id != feature.id:
                return [], "datum_mismatch", (
                    f"reference datum {reference.datum_id!r} does not match datum {feature.id!r}"
                )
            if reference.port_id not in ("center", "axis", "datum"):
                return [], "port_missing", (
                    f"datum {feature.id!r} exposes a center/axis port, not {reference.port_id!r}"
                )
            return [datum_candidate(feature)], None, ""
        # The only remaining plate feature kind is the through hole.
        if feature.suppressed:
            return [], "feature_suppressed", (
                f"feature {feature.id!r} is suppressed; unsuppress it or repoint the "
                "mate reference — the original selection is preserved"
            )
        blocked = hole_block_reason(feature)
        if blocked:
            reason = "datum_mismatch" if reference.datum_id is not None and reference.datum_id != feature.inputs[1] else "missing_datum"
            return [], reason, blocked
        if reference.port_id not in ("wall", "axis"):
            return [], "port_missing", (
                f"hole {feature.id!r} exposes a wall/axis port, not {reference.port_id!r}"
            )
        return [hole_candidate(feature)], None, ""

    # Legacy reference without a feature id: the plate history supports at
    # most one hole, so an active hole is the unique authored candidate.
    holes = [f for f in history.features if isinstance(f, ThroughHole)]
    if reference.datum_id is not None and reference.port_id in ("center", "axis", "datum"):
        datum = by_id.get(reference.datum_id)
        if isinstance(datum, CenterDatum) and rows.get(datum.id, {}).get("status") == "ready":
            return [datum_candidate(datum)], None, ""
    if not holes:
        return [], "feature_deleted", (
            "no hole feature remains in the regenerated history; restore it or "
            "explicitly repoint the mate reference — the original selection is preserved"
        )
    hole = holes[0]
    if hole.suppressed:
        return [], "feature_suppressed", (
            f"feature {hole.id!r} is suppressed; unsuppress it or repoint the mate reference"
        )
    blocked = hole_block_reason(hole)
    if blocked:
        reason = "datum_mismatch" if reference.datum_id is not None and reference.datum_id != hole.inputs[1] else "missing_datum"
        return [], reason, blocked
    if reference.port_id not in ("wall", "axis"):
        return [], "port_missing", (
            f"hole {hole.id!r} exposes a wall/axis port, not {reference.port_id!r}"
        )
    return [hole_candidate(hole)], None, ""


def _generic_reference_candidates(item_spec: Any, reference: "MatePortReference"):
    """Authored candidates for specs without a feature history."""
    if isinstance(item_spec, ExtrusionSpec):
        if reference.feature_id is not None and reference.feature_id != str(item_spec.feature_id):
            return [], "feature_deleted", (
                f"extrusion feature {reference.feature_id!r} is not this occurrence's "
                f"feature {str(item_spec.feature_id)!r}; restore it or repoint the reference"
            )
        if reference.port_id not in ("axis", "center"):
            return [], "port_missing", (
                f"extrusion exposes an axis/center port, not {reference.port_id!r}"
            )
        if reference.datum_id is not None:
            return [], "datum_mismatch", "an extrusion axis port carries no supporting datum"
        center, z_range = _extrusion_center_and_zrange(item_spec)
        return [{
            "feature_id": str(item_spec.feature_id), "port_id": reference.port_id,
            "datum_id": None, "kind": "extrusion", "origin_mm": center,
            "axis_local": [0.0, 0.0, 1.0], "diameter_mm": None, "z_range_mm": z_range,
            "face_ref": f"{item_spec.feature_id}/axis", "source": "authored_spec",
        }], None, ""
    if isinstance(item_spec, CylinderSpec):
        if reference.feature_id is not None:
            return [], "unsupported_reference", (
                "a cylinder occurrence has no authored feature history to resolve "
                f"feature {reference.feature_id!r} against; drop the feature id or repoint it"
            )
        if reference.datum_id is not None:
            return [], "datum_mismatch", "a cylinder axis port carries no supporting datum"
        half = float(item_spec.height) / 2.0
        return [{
            "feature_id": None, "port_id": reference.port_id, "datum_id": None,
            "kind": "cylinder", "origin_mm": [0.0, 0.0, 0.0], "axis_local": [0.0, 0.0, 1.0],
            "diameter_mm": 2.0 * float(item_spec.radius), "z_range_mm": [-half, half],
            "face_ref": None, "source": "authored_spec",
        }], None, ""
    if isinstance(item_spec, TubeSpec):
        if reference.feature_id is not None:
            return [], "unsupported_reference", (
                "a tube occurrence has no authored feature history to resolve "
                f"feature {reference.feature_id!r} against; drop the feature id or repoint it"
            )
        if reference.datum_id is not None:
            return [], "datum_mismatch", "a tube port carries no supporting datum"
        half = float(item_spec.height) / 2.0
        candidates = [{
            "feature_id": None, "port_id": "axis", "datum_id": None, "kind": "tube_axis",
            "origin_mm": [0.0, 0.0, 0.0], "axis_local": [0.0, 0.0, 1.0],
            "diameter_mm": 2.0 * float(item_spec.inner_radius), "z_range_mm": [-half, half],
            "face_ref": None, "source": "authored_spec", "wall_id": "inner",
        }]
        for wall_id, radius in (("inner", item_spec.inner_radius), ("outer", item_spec.outer_radius)):
            candidates.append({
                "feature_id": None, "port_id": "wall", "datum_id": None, "kind": "tube_wall",
                "origin_mm": [0.0, 0.0, 0.0], "axis_local": [0.0, 0.0, 1.0],
                "diameter_mm": 2.0 * float(radius), "z_range_mm": [-half, half],
                "face_ref": None, "source": "authored_spec", "wall_id": wall_id,
            })
        return candidates, None, ""
    return [], "unsupported_reference", (
        f"occurrence spec kind {getattr(item_spec, 'kind', '?')!r} exposes no authored "
        "feature ports; remove the reference or repoint it at a plate/extrusion/cylinder/tube port"
    )


def _reference_candidates(item_spec: Any, reference: "MatePortReference"):
    if isinstance(item_spec, PlateSpec):
        return _plate_reference_candidates(item_spec, reference)
    return _generic_reference_candidates(item_spec, reference)


def _filter_mate_candidates(candidates, reference: "MatePortReference"):
    """Apply port/evidence expectations. Semantic references keep their
    feature across diameter edits; legacy references filter by evidence."""
    semantic = reference.feature_id is not None
    expected_axis = (
        _mate_unit_vector(reference.expected_axis_local)
        if reference.expected_axis_local is not None else None
    )
    kept = []
    for candidate in candidates:
        if candidate.get("port_id") != reference.port_id:
            continue
        if reference.datum_id is not None and candidate.get("datum_id") != reference.datum_id:
            continue
        if expected_axis is not None:
            axis = _mate_unit_vector(candidate.get("axis_local") or [])
            if axis is None or float(np.dot(axis, expected_axis)) < _MATE_AXIS_COS_TOL:
                continue
        if reference.expected_diameter_mm is not None:
            diameter = candidate.get("diameter_mm")
            matches = (
                diameter is not None
                and math.isclose(float(diameter), float(reference.expected_diameter_mm),
                                 rel_tol=0.0, abs_tol=_MATE_GEOM_TOL_MM)
            )
            if not semantic and not matches:
                continue
            if semantic and diameter is not None and not matches:
                candidate = {**candidate, "diameter_changed": True}
        kept.append(candidate)
    return kept


def _mate_candidate_report(candidate: dict, transform) -> dict:
    local = {
        "feature_id": candidate.get("feature_id"),
        "port_id": candidate.get("port_id"),
        "datum_id": candidate.get("datum_id"),
        "face_ref": candidate.get("face_ref"),
        "kind": candidate.get("kind"),
        "wall_id": candidate.get("wall_id"),
        "diameter_mm": candidate.get("diameter_mm"),
        "diameter_changed": bool(candidate.get("diameter_changed", False)),
        "origin_mm": [float(v) for v in candidate["origin_mm"]],
        "axis": [float(v) for v in candidate["axis_local"]],
        "z_range_mm": (
            [float(v) for v in candidate["z_range_mm"]]
            if candidate.get("z_range_mm") is not None else None
        ),
        "source": candidate.get("source"),
    }
    world = None
    if transform is not None:
        world_axis = _mate_world_axis(transform, candidate["axis_local"])
        if world_axis is not None:
            world = {
                "origin_mm": _mate_world_point(transform, candidate["origin_mm"]),
                "axis": world_axis,
                "diameter_mm": candidate.get("diameter_mm"),
            }
    return {"local": local, "world": world}


def _plate_brep_candidates(spec: "PlateSpec", shape) -> List[dict]:
    """Every cylindrical face of the regenerated plate, as port evidence."""
    hole = spec.history.active_hole()
    if hole is None:
        return []
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    candidates = []
    for index, face in enumerate(shape.Faces()):
        if face.geomType() != "CYLINDER":
            continue
        surface = BRepAdaptor_Surface(face.wrapped).Cylinder()
        location = surface.Location()
        direction = surface.Axis().Direction()
        wall = face.BoundingBox()
        candidates.append({
            "feature_id": hole.id, "port_id": "wall", "datum_id": hole.inputs[1],
            "kind": "hole", "candidate_index": index,
            "origin_mm": [float(location.X()), float(location.Y()),
                          float((wall.zmin + wall.zmax) / 2.0)],
            "axis_local": [float(direction.X()), float(direction.Y()), float(direction.Z())],
            "diameter_mm": 2.0 * float(surface.Radius()),
            "z_range_mm": [float(wall.zmin), float(wall.zmax)],
            "face_ref": f"{hole.id}/wall", "source": "brep_face",
        })
    return candidates


def _brep_matches_authored(candidate: dict, authored: dict) -> bool:
    def close(a, b):
        return math.isclose(float(a), float(b), rel_tol=0.0, abs_tol=_MATE_GEOM_TOL_MM)

    if not close(candidate["diameter_mm"], authored["diameter_mm"]):
        return False
    if not (close(candidate["origin_mm"][0], authored["origin_mm"][0])
            and close(candidate["origin_mm"][1], authored["origin_mm"][1])):
        return False
    if not (close(candidate["z_range_mm"][0], authored["z_range_mm"][0])
            and close(candidate["z_range_mm"][1], authored["z_range_mm"][1])):
        return False
    axis = _mate_unit_vector(candidate["axis_local"])
    return axis is not None and abs(float(axis[2])) >= 1.0 - 1e-6


def _unresolved_mate_side(occurrence_id, reference, reason, message, *, candidates=None):
    return {
        "occurrence_id": occurrence_id,
        "status": "unresolved",
        "valid": False,
        "feature_resolved": False,
        "reason": reason,
        "message": message,
        "reference": reference.model_dump(mode="json") if reference is not None else None,
        "feature_id": reference.feature_id if reference is not None else None,
        "port_id": reference.port_id if reference is not None else None,
        "datum_id": reference.datum_id if reference is not None else None,
        "evidence_source": None,
        "verified": False,
        "candidate_count": len(candidates or []),
        "candidates": candidates or [],
        "evidence": None,
    }


def _resolve_mate_side(item, occurrence_id, reference, side_name, *, verify_brep, brep_cache=None):
    """Resolve one side of one mate rule against its (unique) occurrence."""
    if reference is None:
        return {
            "occurrence_id": occurrence_id, "status": "occurrence_only", "valid": True,
            "feature_resolved": False, "reason": None,
            "message": "occurrence-pair mate without an authored feature reference",
            "reference": None, "feature_id": None, "port_id": None, "datum_id": None,
            "evidence_source": None, "verified": False, "candidate_count": 0,
            "candidates": [], "evidence": None,
        }
    transform = _item_placement(item)
    candidates, reason, message = _reference_candidates(item.spec, reference)
    if reason is not None:
        return _unresolved_mate_side(occurrence_id, reference, reason, message)
    kept = _filter_mate_candidates(candidates, reference)
    if not kept:
        return _unresolved_mate_side(
            occurrence_id, reference, "evidence_mismatch",
            f"no regenerated {reference.port_id!r} port on occurrence {occurrence_id!r} matches "
            "the authored expectation (axis/diameter/datum); restore the feature or "
            "explicitly repoint the reference — no nearest face was selected",
        )
    if len(kept) > 1:
        reports = [_mate_candidate_report(c, transform) for c in kept]
        return _unresolved_mate_side(
            occurrence_id, reference, "ambiguous_evidence",
            f"{len(kept)} regenerated ports on occurrence {occurrence_id!r} match the "
            "authored expectation; add a stable feature_id or an expected "
            "diameter/axis to disambiguate — no nearest face was selected",
            candidates=reports,
        )
    candidate = kept[0]
    verified = False
    if verify_brep and isinstance(item.spec, PlateSpec) and candidate.get("kind") == "hole":
        if cq is None:
            return _unresolved_mate_side(
                occurrence_id, reference, "kernel_unavailable",
                "OpenCascade is required to verify regenerated bore evidence; "
                "the authored reference is preserved but not claimed resolved",
            )
        cache_key = None
        if brep_cache is not None:
            geometry = json.dumps(item.spec.model_dump(mode="json"), sort_keys=True,
                                  separators=(",", ":"), allow_nan=False)
            cache_key = hashlib.sha256(geometry.encode("utf-8")).hexdigest()
            if cache_key in brep_cache:
                matches = [c for c in brep_cache[cache_key]
                           if _brep_matches_authored(c, candidate)]
                # Fall through to the shared match handling below.
                shape = None
            else:
                matches = None
        else:
            matches = None
        if matches is None:
            try:
                shape = _plate_solid(item.spec).val()
            except HTTPException as exc:
                detail = exc.detail
                reason = ("missing_datum" if isinstance(detail, dict)
                          and detail.get("code") == "missing_feature_reference"
                          else "evidence_unavailable")
                return _unresolved_mate_side(
                    occurrence_id, reference, reason,
                    f"regenerated plate for occurrence {occurrence_id!r} could not be built "
                    f"for evidence verification: {detail}",
                )
            brep_candidates = _plate_brep_candidates(item.spec, shape)
            if brep_cache is not None and cache_key is not None:
                brep_cache[cache_key] = brep_candidates
            matches = [c for c in brep_candidates if _brep_matches_authored(c, candidate)]
        if not matches:
            return _unresolved_mate_side(
                occurrence_id, reference, "evidence_mismatch",
                f"regenerated B-rep has no cylindrical wall matching authored feature "
                f"{candidate.get('feature_id')!r} on occurrence {occurrence_id!r}; "
                "restore the feature or explicitly repoint the reference",
            )
        if len(matches) > 1:
            reports = [_mate_candidate_report(c, transform) for c in matches]
            return _unresolved_mate_side(
                occurrence_id, reference, "ambiguous_evidence",
                f"{len(matches)} regenerated B-rep faces match authored feature "
                f"{candidate.get('feature_id')!r} on occurrence {occurrence_id!r}; "
                "the mate needs explicit repair — no nearest face was selected",
                candidates=reports,
            )
        match = matches[0]
        candidate = {
            **candidate,
            "origin_mm": match["origin_mm"], "diameter_mm": match["diameter_mm"],
            "z_range_mm": match["z_range_mm"], "face_ref": match["face_ref"],
            "source": "authored_history+brep_face",
        }
        verified = True
    evidence = _mate_candidate_report(candidate, transform)
    return {
        "occurrence_id": occurrence_id,
        "status": "resolved",
        "valid": True,
        "feature_resolved": True,
        "reason": None,
        "message": (
            "authored feature resolved and verified against regenerated B-rep evidence"
            if verified else
            "authored feature resolved from the regenerated history/specification"
        ),
        "reference": reference.model_dump(mode="json"),
        "feature_id": candidate.get("feature_id"),
        "port_id": candidate.get("port_id"),
        "datum_id": candidate.get("datum_id"),
        "evidence_source": candidate.get("source"),
        "verified": verified,
        "candidate_count": 1,
        "candidates": [],
        "evidence": evidence,
    }


def _resolve_mate_references(spec: "AssemblySpec", *, verify_brep: bool = False,
                             items: Optional[List["AssemblyItem"]] = None) -> dict:
    """Resolve every mate rule in an assembly against the current specs.

    Structural mode (``verify_brep=False``) resolves authored history only —
    the mode used for saved-document responses. Verified mode additionally
    checks regenerated B-rep face evidence for plate holes. Unresolved sides
    keep their authored reference verbatim; nothing is repointed silently.
    """
    try:
        expanded = list(items) if items is not None else list(_expand_items(spec))
    except Exception:  # noqa: BLE001 - structural validation still reports per-rule state
        expanded = list(spec.items)
    by_occurrence: Dict[str, List[int]] = {}
    for index, item in enumerate(expanded):
        by_occurrence.setdefault(_mate_occurrence_id(item, index), []).append(index)

    mates = []
    brep_cache: Dict[str, List[dict]] = {}
    counts = {"total": 0, "resolved": 0, "unresolved": 0, "legacy": 0}
    for rule_index, rule in enumerate(spec.mate_rules):
        counts["total"] += 1
        sides = {}
        for side_name, occurrence_id, reference in (
            ("a", rule.occurrence_a, rule.reference_a),
            ("b", rule.occurrence_b, rule.reference_b),
        ):
            matches = by_occurrence.get(occurrence_id, [])
            if not matches:
                sides[side_name] = _unresolved_mate_side(
                    occurrence_id, reference, "missing_occurrence",
                    f"mate references unknown occurrence {occurrence_id!r}; "
                    "restore the occurrence or explicitly repoint the mate",
                )
            elif len(matches) > 1:
                sides[side_name] = _unresolved_mate_side(
                    occurrence_id, reference, "ambiguous_occurrence",
                    f"occurrence id {occurrence_id!r} matches {len(matches)} placed "
                    "occurrences; occurrence ids must be unique to resolve a mate",
                )
            else:
                sides[side_name] = _resolve_mate_side(
                    expanded[matches[0]], occurrence_id, reference, side_name,
                    verify_brep=verify_brep, brep_cache=brep_cache,
                )
        referenced = rule.reference_a is not None or rule.reference_b is not None
        unresolved_side = next(
            (sides[name] for name in ("a", "b") if sides[name]["status"] == "unresolved"), None,
        )
        if unresolved_side is not None:
            status = "unresolved"
            counts["unresolved"] += 1
        elif referenced:
            status = "resolved"
            counts["resolved"] += 1
        else:
            status = "legacy_valid"
            counts["legacy"] += 1
        mates.append({
            "id": rule.id or f"mate-{rule_index}",
            "authored_id": rule.id,
            "index": rule_index,
            "occurrence_a": rule.occurrence_a,
            "occurrence_b": rule.occurrence_b,
            "allow_touching": bool(rule.allow_touching),
            "status": status,
            "valid": status != "unresolved",
            "feature_resolved": bool(
                referenced and unresolved_side is None
                and all(sides[name]["feature_resolved"]
                        for name, ref in (("a", rule.reference_a), ("b", rule.reference_b))
                        if ref is not None)
            ),
            "reason": unresolved_side["reason"] if unresolved_side else None,
            "message": unresolved_side["message"] if unresolved_side else (
                "authored feature/port references resolved" if referenced
                else "legacy occurrence-pair mate (no feature reference)"
            ),
            "sides": sides,
        })
    needs_repair = counts["unresolved"] > 0
    return {
        "status": "needs_repair" if needs_repair else "valid",
        "needs_repair": needs_repair,
        "verified": bool(verify_brep),
        "mates": mates,
        "counts": counts,
    }


class MassPropertiesRequest(BaseModel):
    spec: Spec
    density_kg_m3: Optional[PositiveDensity] = None


class StandardPartRequest(BaseModel):
    part: str = Field(..., min_length=2)
    params: Dict[str, Any] = Field(default_factory=dict)


class ThreadCompatibilityRequest(BaseModel):
    a: FastenerSpec | ThreadSpec = Field(discriminator="kind")
    b: FastenerSpec | ThreadSpec = Field(discriminator="kind")


class AssemblySource(BaseModel):
    spec: Optional[AssemblySpec] = None
    document_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    expected_revision: Optional[int] = Field(default=None, ge=1)
    revision: Optional[Union[str, int]] = None


class AssemblyReportRequest(AssemblySource):
    """Compute per-item and total mass properties for an assembly spec."""

    density_kg_m3: Optional[float] = Field(default=None, strict=True, gt=0, le=25000, allow_inf_nan=False,
                                            description="default density for items without override")
    item_densities: List["_ItemDensity"] = Field(
        default_factory=list,
        description="per-item density overrides, matched by index or label",
    )


class AssemblyBoundsRequest(BaseModel):
    """Measure the world-frame envelope of an assembly and each occurrence."""

    spec: AssemblySpec
    include_vertices: bool = Field(
        default=True,
        description="transform mesh vertices for the exact envelope (skipped when false: "
                    "falls back to transformed local boxes)",
    )


class _ItemDensity(BaseModel):
    """Material and density override for one assembly item (label or index)."""

    label: Optional[str] = None
    index: Optional[int] = None
    density_kg_m3: Optional[Annotated[float, Field(strict=True, gt=0, le=25000, allow_inf_nan=False)]]  # null means unknown
    material_id: Optional[str] = None
    material_grade: Optional[str] = None


AssemblyReportRequest.model_rebuild()


class ExportRequest(BaseModel):
    spec: Spec
    format: Literal["stl", "step", "obj", "ply", "glb", "3mf", "dae", "off"] = "stl"
    source_revision: Optional[str] = Field(
        default=None, min_length=1, max_length=200,
        description="Optional source identity/revision used to invalidate derived exports",
    )


class ExportCapabilitiesRequest(BaseModel):
    spec: Spec
    source_revision: Optional[str] = Field(default=None, min_length=1, max_length=200)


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
    validate_geometry: bool = True
    drawing: Optional[DrawingMeta] = None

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
    # Optimistic concurrency by default. "reapply" is the explicit overwrite of
    # a stale editor; it is recorded in the document's write_audit.
    on_conflict: Literal["fail", "reapply"] = "fail"
    validate_geometry: bool = True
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

def _require_closed_profile(profile: SketchSpec) -> None:
    # Polygon and Workplane.close() both implicitly join the first and last point.
    if not profile.closed:
        raise HTTPException(422, "open sketch perimeter: close the profile before extrusion")


def _plate_solid(spec: "PlateSpec"):
    """Apply the authored plate history and return the solid (exact path only).

    The history itself resolves each datum from the current solid before any
    face is searched, so a deleted datum still fails here with
    ``missing_feature_reference``. Bore *re-selection* is deliberately not
    part of this helper: mesh evidence and mate resolution need the same
    resolved cut even when bore re-selection later proves ambiguous.
    """
    if cq is None:
        raise HTTPException(503, detail="Datum-referenced plates require the OpenCascade backend")
    try:
        return spec.history.apply(_cq_build(spec.extrusion), cq)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - kernel backends raise arbitrary types
        raise HTTPException(422, detail=f"plate recompute failed: {exc}") from exc


def _enrich_bore_evidence(spec: "PlateSpec", bore: Optional[dict]) -> Optional[dict]:
    """Attach the stable feature/port identity to a measured bore (17.001)."""
    if bore is None:
        return None
    hole = spec.history.active_hole()
    datum_id = hole.inputs[1] if hole is not None else None
    return {
        **bore,
        "port_id": "wall",
        "datum_id": datum_id,
        "extrusion_id": spec.history.extrusion_id,
        "axis_local": [0.0, 0.0, 1.0],
        "stable_ref": f"{bore['feature_id']}/wall",
    }


def _rebuild_plate(spec: "PlateSpec"):
    """Rebuild a plate from its feature history (exact path only).

    Returns the placed solid and the strictly re-selected bore description.
    A plate is never synthesized from a mesh: without OpenCascade the
    request fails with 503 and the document is left exactly as stored.
    """
    solid = _plate_solid(spec)
    try:
        bore = spec.history.measure_bore(solid.val())
    except Exception as exc:  # noqa: BLE001 - keep the historical 422 contract
        raise HTTPException(422, detail=f"plate recompute failed: {exc}") from exc
    return solid, _enrich_bore_evidence(spec, bore)


def _build_mesh(spec: Spec) -> trimesh.Trimesh:
    if isinstance(spec, PlateSpec):
        # Section, clash and non-STEP exports see the same resolved cut as the
        # exact path. Bore re-selection strictness lives in _measure_spec /
        # mate resolution, so ambiguous evidence is reported, not hidden by
        # failing every mesh product.
        solid = _plate_solid(spec)
        vertices, faces = solid.val().tessellate(0.01, 0.1)
        return trimesh.Trimesh(vertices=[v.toTuple() for v in vertices], faces=faces)
    if isinstance(spec, ExtrusionSpec):
        shape = _cq_build(spec).val()
        vertices, faces = shape.tessellate(0.01, 0.1)
        return trimesh.Trimesh(vertices=[v.toTuple() for v in vertices], faces=faces)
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
        _require_closed_profile(spec)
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


def _compact_kernel_identity() -> dict:
    caps = _get_capabilities()
    exact = caps.get("exact_kernel", {})
    return {
        "selected_backend": caps.get("selected_backend", KERNEL),
        "exact_brep_available": bool(caps.get("capabilities", {}).get("exact_brep", False)),
        "step_capable": bool(caps.get("capabilities", {}).get("step_export", STEP_CAPABLE)),
        "step_round_trip_qualified": bool(caps.get("capabilities", {}).get("step_round_trip", False)),
        "cadquery_version": exact.get("cadquery_version"),
        "ocp_package_version": exact.get("ocp_package_version"),
        "import_error": exact.get("import_error"),
    }


def _measurement_metadata(density: Optional[float], *, exact: bool) -> dict:
    # Acceptance thresholds for CAD-01, not error estimates for arbitrary shapes.
    return {
        "units": {"length": "mm", "volume": "mm^3", "area": "mm^2",
                  "density": "kg/m^3", "mass": "kg", "inertia_kg_m2": "kg*m^2"},
        "density_kg_m3": density,
        "frame": {"handedness": "right", "center_of_mass": "world",
                  "inertia_origin": "center_of_mass", "inertia_axes": "world_xyz"},
        "absolute_tolerance": {
            "scope": "CAD-01 planar box regression only",
            "volume_mm3": 1e-6 if exact else 1e-4,
            "surface_area_mm2": 1e-6 if exact else 1e-4,
            "center_of_mass_mm": 1e-6 if exact else 1e-4,
            "mass_kg": 1e-9 if exact else 1e-6,
            "inertia_kg_m2": 1e-12,
        },
    }


def _si_inertia(geometric_mm5, density_kg_m3: float) -> list:
    # Volume contributes three powers of length and the moment arm two.
    tensor = np.asarray(geometric_mm5) * density_kg_m3 * 1e-15
    if not np.isfinite(tensor).all():
        raise HTTPException(status_code=422, detail="non-finite inertia tensor")
    return tensor.round(12).tolist()

def _mass_from_mesh(mesh: trimesh.Trimesh, density: Optional[float]) -> dict:
    if mesh is None or mesh.is_empty or not mesh.is_volume:
        raise HTTPException(status_code=422, detail={
            "geometry_representation": "triangulated_surface",
            "measurement_method": "mesh_integration",
            "solid_mass_suitable": False,
            "reason": "mesh must be watertight, consistently wound and enclose positive volume",
        })
    mp = mesh.mass_properties  # density=1 → volume-weighted
    volume = float(mp["volume"])
    if not math.isfinite(volume) or volume <= 0:
        raise HTTPException(status_code=422, detail="mesh fallback did not produce a positive-volume solid")
    com = mp["center_mass"]
    lo, hi = mesh.bounds
    out = {
        "kernel": "manifold",
        "geometry_representation": "triangulated_solid",
        "measurement_method": "mesh_integration",
        "exact": False,
        "kernel_identity": _compact_kernel_identity(),
        **_measurement_metadata(density, exact=False),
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
    # Remove any mesh material multiplier before applying the request density.
    inertia = np.asarray(mp["inertia"]) / mesh.density
    out["inertia_tensor_mm5"] = inertia.round(2).tolist()
    if density is not None:
        out["mass_kg"] = round(volume * 1e-9 * density, 6)
        out["inertia_kg_m2"] = _si_inertia(inertia, density)
        i_kg = inertia * density * 1e-9
        out["inertia_kg_mm2"] = i_kg.round(3).tolist()
        out["principal_inertia_kg_mm2"] = np.linalg.eigvalsh(i_kg).round(3).tolist()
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
        "exact": True,
        "kernel_identity": _compact_kernel_identity(),
        **_measurement_metadata(density, exact=True),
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
            out["inertia_kg_m2"] = _si_inertia(geometric_inertia, density)
        except (AttributeError, NotImplementedError):
            out["inertia_status"] = "unavailable for this topology"
    return out


# The exact implementation is deliberately explicit: adding a new spec to the
# Spec union does not silently grant it an exact STEP path. Boolean operations
# are exact only when every operand has an exact builder.
_EXACT_BREP_SPEC_TYPES = (BoxSpec, CylinderSpec, SphereSpec, TubeSpec, SketchSpec, ExtrusionSpec, PlateSpec)


def _has_exact_brep_builder(spec: Spec) -> bool:
    if isinstance(spec, _EXACT_BREP_SPEC_TYPES):
        return True
    if isinstance(spec, TranslateSpec):
        return _has_exact_brep_builder(spec.spec)
    if isinstance(spec, AssemblySpec):
        return (spec.mounting is None and len(spec.items) == 1 and spec.items[0].pattern is None
                and _has_exact_brep_builder(spec.items[0].spec))
    if isinstance(spec, BooleanSpec):
        return _has_exact_brep_builder(spec.a) and _has_exact_brep_builder(spec.b)
    return False


def _exact_step_supported(spec: Spec) -> bool:
    return STEP_CAPABLE and _has_exact_brep_builder(spec)


def _geometry_representation(spec: Spec) -> str:
    """Representation that can authoritatively describe this spec at runtime."""
    return "exact_brep" if _exact_step_supported(spec) else "mesh_native"


def _step_capability(spec: Spec) -> dict:
    supported = _exact_step_supported(spec)
    if supported:
        return {
            "supported": True,
            "capability": "exact_step_export",
            "representation": "exact_brep",
            "reason_code": None,
            "message": "STEP is exported from a verified OpenCascade B-Rep builder.",
        }
    if not _has_exact_brep_builder(spec):
        reason_code = "mesh_native_definition"
        message = (
            f"Exact STEP export is not implemented for the mesh-native '{getattr(spec, 'kind', type(spec).__name__)}' definition. "
            "STL and PLY remain available from its native mesh builder."
        )
    else:
        reason_code = "exact_kernel_unavailable"
        message = "Exact STEP export requires the OpenCascade runtime; the active backend is mesh-only."
    return {
        "supported": False,
        "capability": "exact_step_export",
        "representation": None,
        "reason_code": reason_code,
        "message": message,
    }


def _unsupported_step_detail(spec: Spec) -> dict:
    step = _step_capability(spec)
    return {
        "status": "unsupported",
        "capability": step["capability"],
        "format": "step",
        "spec_kind": getattr(spec, "kind", type(spec).__name__),
        "part": getattr(spec, "part", None),
        "geometry_representation": _geometry_representation(spec),
        "required_representation": "exact_brep",
        "kernel": KERNEL,
        "reason_code": step["reason_code"],
        "message": step["message"],
    }


def _representation_for_export(spec: Spec, format: str) -> str:
    if format in ("stl", "step") and _exact_step_supported(spec):
        return "exact_brep"
    return "mesh_native"


def _export_representation_label(spec: Spec, format: str, representation: str) -> str:
    """Header label for the geometry actually written by /cad/export."""
    if format == "step":
        return "exact_brep"
    if representation == "exact_brep":
        return "tessellated_from_exact_brep"
    if _has_exact_brep_builder(spec):
        return "triangulated_solid_fallback"
    return "mesh_native"


def _mesh_format_supported(spec: Spec, format: str) -> bool:
    if format == "stl" and _exact_step_supported(spec):
        return True  # CadQuery/OCP supplies this writer for the exact path.
    return format in trimesh.available_formats()


def _mesh_format_capability(spec: Spec, format: str) -> dict:
    representation = _representation_for_export(spec, format)
    if _mesh_format_supported(spec, format):
        return {"supported": True, "representation": representation}
    return {
        "supported": False,
        "representation": representation,
        "capability": "mesh_export_format",
        "reason_code": "mesh_exporter_unavailable",
        "message": f"The active trimesh runtime has no {format.upper()} exporter.",
    }


def _unsupported_mesh_format_detail(spec: Spec, format: str) -> dict:
    capability = _mesh_format_capability(spec, format)
    return {
        "status": "unsupported",
        "capability": capability["capability"],
        "format": format,
        "spec_kind": getattr(spec, "kind", type(spec).__name__),
        "geometry_representation": _geometry_representation(spec),
        "kernel": KERNEL,
        "reason_code": capability["reason_code"],
        "message": capability["message"],
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

def _kernel_identity() -> dict:
    caps = _get_capabilities()
    exact = caps.get("exact_kernel", {})
    return {
        "name": exact.get("name", "manifold_mesh_fallback"),
        "selected_backend": caps.get("selected_backend", KERNEL),
        "representation": caps.get("representation", "triangulated_solid" if KERNEL != "opencascade" else "exact_brep"),
        "exact_brep_available": bool(caps.get("capabilities", {}).get("exact_brep", False)),
        "step_capable": bool(caps.get("capabilities", {}).get("step_export", STEP_CAPABLE)),
        "step_round_trip_qualified": bool(caps.get("capabilities", {}).get("step_round_trip", False)),
        "cadquery_version": exact.get("cadquery_version"),
        "ocp_package_version": exact.get("ocp_package_version"),
        "ocp_runtime_version": exact.get("ocp_runtime_version"),
        "import_error": exact.get("import_error"),
    }


@app.get("/health")
@app.get("/cad/health")  # alias so the node proxy's /api/cad/health works
def health():
    caps = _get_capabilities()
    return {
        "status": "healthy",
        "service": "SZM_CAD_Kernel",
        "kernel": KERNEL,
        "detail": _KERNEL_DETAIL,
        "step_capable": STEP_CAPABLE,
        "units": "mm",
        "standard_parts": sum(len(v) for v in CATALOG.values()),
        "kernel_identity": _kernel_identity(),
        "capabilities": caps.get("capabilities", {}),
        "representation": caps.get("representation"),
    }


@app.get("/cad/capabilities")
@app.get("/cad/info")
def capabilities():
    """Full capability/provenance/probe report for the CAD kernel runtime."""
    return _get_capabilities()


# ---------------------------------------------------------------------------
# Standard-parts library routes
# ---------------------------------------------------------------------------

def _parameter_hints(entry: Dict[str, Any], params: Dict[str, Any],
                     include_all: bool = False) -> List[Dict[str, Any]]:
    """Turn a rejected value into the closest advertised option and a next step.

    Returns one record per rejected parameter: what was asked for, whether it
    was advertised, and the nearest options the caller can retry with.
    """
    hints: List[Dict[str, Any]] = []
    for prm in entry["params"]:
        key = prm["key"]
        if key not in params and not include_all:
            continue
        value = params.get(key)
        if prm["type"] == "select":
            # A declared tolerance class is metadata, not a geometry selector;
            # unsupported declarations remain visible and compare as unknown.
            if key == "tolerance_class":
                continue
            offered = [o["value"] for o in prm["options"]]
            if value in offered:
                continue
            if key == "size" and entry.get("spec_kind") in {"thread", "fastener"} and value is not None:
                try:
                    requested_diameter, requested_pitch = thread_diameter_pitch(str(value))
                    equivalent = any(
                        math.isclose(requested_diameter, thread_diameter_pitch(str(candidate))[0], rel_tol=0, abs_tol=1e-9)
                        and math.isclose(requested_pitch, thread_diameter_pitch(str(candidate))[1], rel_tol=0, abs_tol=1e-9)
                        for candidate in offered
                    )
                    if equivalent:
                        continue
                except HTTPException:
                    pass
            # character-level similarity is enough for short designations;
            # below this ratio the "did you mean" line would be noise
            ranked = sorted(((o, _similarity(str(value), o)) for o in offered),
                            key=lambda pair: -pair[1])
            scored = [o for o, score in ranked if score >= 0.5][:5]
            hints.append({
                "parameter": key,
                "requested": value,
                "advertised": False,
                "kind": "not_offered",
                "message": (
                    f"'{value}' is not an offered {prm['label'].lower()} for "
                    f"{entry['part']}; offered values include {', '.join(offered[:6])}"
                    f"{' ...' if len(offered) > 6 else ''}."
                    + (f" Did you mean {', '.join(scored[:3])}?" if scored else "")
                ),
                "suggested": scored,
                "offered": offered,
            })
        elif prm["type"] == "number" and value is not None:
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                hints.append({
                    "parameter": key, "requested": value, "advertised": False,
                    "kind": "not_a_number",
                    "message": f"{prm['label']} must be a number (got '{value}')",
                })
                continue
            lo, hi = float(prm["min"]), float(prm["max"])
            if lo <= numeric <= hi:
                continue
            clamped = min(max(numeric, lo), hi)
            hints.append({
                "parameter": key,
                "requested": numeric,
                "advertised": False,
                "kind": "out_of_range",
                "message": (
                    f"{prm['label']} must be {lo:g}..{hi:g} {prm.get('unit') or ''}".rstrip()
                    + f"; {numeric:g} is outside the builder range — try {clamped:g}"
                ),
                "suggested": clamped,
                "min": lo,
                "max": hi,
            })
    return hints


def _similarity(a: str, b: str) -> float:
    """Normalised similarity for short designations (0..1), stdlib difflib."""
    a, b = a.strip().upper(), b.strip().upper()
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


_PART_INDEX: Dict[str, Dict[str, Any]] = {
    entry["part"]: entry for entries in CATALOG.values() for entry in entries
}
_SPEC_CLASS_BY_KIND = {
    "thread": ThreadSpec, "fastener": FastenerSpec, "gear": GearSpec,
    "gear_pair": GearPairSpec, "sprocket": SprocketSpec, "pulley": PulleySpec,
    "shaft": ShaftSpec, "spring": SpringSpec, "bearing": BearingSpec,
    "profile": ProfileSpec, "tslot": TSlotSpec,
}


def _catalog_part(category: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    """One catalog entry plus the builder contract behind its select options."""
    out = dict(entry)
    generated: Dict[str, Dict[str, Any]] = {}
    widths: Dict[str, Tuple[float, float]] = {}
    for prm in entry["params"]:
        key = f"{category}.{entry['part']}.{prm['key']}"
        if prm["type"] == "select":
            width = {o["value"]: len(str(o["value"])) for o in prm["options"]}
            longest = max(width.values()) if width else 0
            generated[prm["key"]] = {
                "count": len(prm["options"]),
                "source": "dimension table (builder-backed)",
                # the longest designation is the one a summary string truncates
                "longest_option": max(width, key=width.get) if width else None,
                "longest_option_chars": longest,
            }
        elif prm["type"] == "number" and prm["key"] == "length":
            widths[prm["key"]] = (float(prm["min"]), float(prm["max"]))
    if generated:
        out["option_sets"] = generated
    if widths:
        out["length_window_mm"] = {" ".join(k for k in widths):
                                   [widths[k][0], widths[k][1]] for k in widths}
    return out


@app.get("/cad/standard-parts")
def standard_parts_catalog():
    """Schema-driven catalog (categories → parts → params) + machine presets.

    Every select option is generated from the same dimension table the builder
    reads, so an advertised combination is buildable by construction.
    """
    catalog = {
        category: [_catalog_part(category, entry) for entry in entries]
        for category, entries in CATALOG.items()
    }
    return {
        "catalog": catalog,
        "presets": _presets(),
        "sources": SOURCES,
        # Assignment 012 (#28): traceable nominal M8 values with their source.
        "m8_trace_records": m8_trace_records(),
        "option_sets": catalog_option_sets(),
        "parameter_ranges": catalog_parameter_ranges(),
        # 12.002: machine-readable part-source manifest (provenance + rights).
        "part_sources": part_source_manifest(),
        "contract": {
            "generated_from": "cad_service/standard_parts.py dimension tables",
            "guarantee": "each advertised select option builds through POST /cad/standard-part",
            "verify": "GET /cad/catalog-contract",
        },
    }


@app.get("/cad/catalog-options")
def catalog_options():
    """Generated, builder-backed option sets and numeric windows only."""
    return {
        "option_sets": catalog_option_sets(),
        "parameter_ranges": catalog_parameter_ranges(),
        "sources": SOURCES,
    }


# ---------------------------------------------------------------------------
# Part-source provenance and redistribution rights (12.002)
# ---------------------------------------------------------------------------

class PartSourcePackRequest(BaseModel):
    """Build a distributable pack for one use from the catalogue + synthetic family.

    ``use`` is one of local/export/redistribute/train. ``include_synthetic``
    adds the original synthetic family (for contract tests). Only records
    approved for ``use`` are included; excluded records retain citations.
    """

    use: Literal["local", "export", "redistribute", "train"] = "redistribute"
    include_synthetic: bool = False


class PartSourceValidateRequest(BaseModel):
    """Validate one provenance record (import allowlist enforcement)."""

    record: Dict[str, Any]


@app.get("/cad/part-sources")
def part_sources_manifest(use: Optional[str] = Query(default=None)):
    """Machine-readable part-source manifest (provenance + rights).

    With ``?use=redistribute`` (or local/export/train), only records
    approved for that use are returned in ``records``; the rest appear
    as citations in ``excluded``. Without ``use``, all records are
    returned with per-use decisions.
    """
    if use is not None and use not in ALLOWED_USES:
        raise HTTPException(422, f"unknown use {use!r}; expected one of {ALLOWED_USES}")
    manifest = part_source_manifest()
    if use is None:
        return manifest
    approved, excluded = [], []
    for record in manifest["records"]:
        decision = record["decisions"][use]
        if decision["approved"]:
            approved.append(record)
        else:
            excluded.append({
                "part": record.get("part", ""),
                "standard": record.get("standard", ""),
                "attribution": record.get("attribution", ""),
                "review_state": record.get("review_state", ""),
                "reason": decision["reason"],
            })
    return {
        "schema": manifest["schema"],
        "use": use,
        "records": approved,
        "excluded": excluded,
        "fastenerswb_trace": manifest["fastenerswb_trace"],
        "synthetic_family": manifest["synthetic_family"],
    }


@app.post("/cad/part-sources/pack")
def part_sources_pack(req: PartSourcePackRequest):
    """Build a distributable pack: manifest + NOTICE + approved bytes.

    The pack exporter enforces the allowlist: only records approved for
    ``req.use`` are included. Unreviewed/restricted content stays outside
    the pack while its citation remains in ``excluded``. The NOTICE is
    generated from the included records and survives packaging.
    """
    full_records = _catalogue_provenance()
    if req.include_synthetic:
        full_records = full_records + synthetic_family()
    pack = build_pack(full_records, use=req.use)
    return pack


@app.get("/cad/part-sources/notice")
def part_sources_notice(use: Optional[str] = Query(default="redistribute")):
    """Generated NOTICE file text for records approved for ``use``."""
    if use is None or use not in ALLOWED_USES:
        raise HTTPException(422, f"unknown use {use!r}; expected one of {ALLOWED_USES}")
    included, _excluded = filter_pack_records(_catalogue_provenance(), use=use)
    return Response(
        content=build_notice(included),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="NOTICE.txt"'},
    )


@app.post("/cad/part-sources/validate")
def part_sources_validate(req: PartSourceValidateRequest):
    """Validate one provenance record (import allowlist enforcement).

    Returns diagnostics and per-use approval decisions. A record with
    diagnostics or no approved use is rejected by the importer; a
    citation alone never grants rights.
    """
    diagnostics = validate_part_source(req.record)
    decisions = {
        use: {"approved": is_approved_for_use(req.record, use)[0],
              "reason": is_approved_for_use(req.record, use)[1]}
        for use in ALLOWED_USES
    }
    return {
        "valid": not diagnostics,
        "diagnostics": diagnostics,
        "decisions": decisions,
        "importable": any(d["approved"] for d in decisions.values()),
    }


_CATALOG_CONTRACT_CACHE: Dict[str, Any] = {}


@app.get("/cad/catalog-contract")
def catalog_contract():
    """Build every advertised select combination and report the matrix.

    This is the catalogue-to-build contract as an endpoint: one row per
    (part, parameter, option) with the builder's verdict. Results are cached
    because a full sweep builds a few hundred meshes.
    """
    if _CATALOG_CONTRACT_CACHE:
        return _CATALOG_CONTRACT_CACHE
    rows: List[Dict[str, Any]] = []
    checked = 0
    failed: List[Dict[str, Any]] = []
    for category, entries in CATALOG.items():
        for entry in entries:
            base = {prm["key"]: prm["default"] for prm in entry["params"]}
            for prm in entry["params"]:
                if prm["type"] != "select":
                    continue
                for opt in prm["options"]:
                    params = dict(base)
                    params[prm["key"]] = opt["value"]
                    checked += 1
                    try:
                        cls = _SPEC_CLASS_BY_KIND[entry["spec_kind"]]
                        spec = (cls(kind=entry["spec_kind"], part=entry["part"], **params)
                                if entry["spec_kind"] == "fastener"
                                else cls(kind=entry["spec_kind"], **params))
                        mesh, _ = build_standard(spec)
                        ok = mesh is not None and len(mesh.faces) > 0
                        detail = ""
                    except Exception as exc:  # noqa: BLE001
                        ok = False
                        detail = f"{type(exc).__name__}: {exc}"
                    rows.append({"category": category, "part": entry["part"],
                                 "param": prm["key"], "value": opt["value"],
                                 "builds": ok, "detail": detail})
                    if not ok:
                        failed.append(rows[-1])
    result = {
        "status": "pass" if not failed else "fail",
        "combinations_checked": checked,
        "failures": len(failed),
        "failed": failed,
        "matrix": rows,
        "note": "each option is combined with the part's default values for all other "
                "parameters; thread-head families also fix the length to the default",
    }
    _CATALOG_CONTRACT_CACHE.update(result)
    return result


# ---------------------------------------------------------------------------
# Offline searchable part catalogue — assignment 21.001
#
# Builds a local SQLite FTS5 index over the catalogue variant records
# (:func:`catalogue_variants`, generated from the same dimension tables the
# builder reads) so the picker can search *offline* — no network, no per-query
# table sweep. A structured ``catalogue_variants`` table carries the exact
# recipe, revision, coverage and source for each variant; the FTS5 table
# carries the ranked search text. When FTS5 is unavailable (a SQLite build
# without the extension) the search falls back to a LIKE scan over the same
# structured table — same filters, same ranking contract, just slower.
#
# No silent substitution: a thread query's pitch becomes an *exact* structured
# filter (M8 × 1.25 excludes the M8x1 fine-pitch record). When an exact pitch
# has no match, same-diameter alternatives are returned as an explicit
# ``suggestions`` list (the FreeCAD_FastenersWB ``FindClosest`` idea, reused as
# a suggestion rather than a substitute).
# ---------------------------------------------------------------------------

_FTS5_AVAILABLE: Optional[bool] = None


def _fts5_available() -> bool:
    """Probe once whether this SQLite build exposes the FTS5 extension."""
    global _FTS5_AVAILABLE
    if _FTS5_AVAILABLE is None:
        try:
            probe = sqlite3.connect(":memory:")
            probe.execute("CREATE VIRTUAL TABLE _probe USING fts5(x)")
            probe.close()
            _FTS5_AVAILABLE = True
        except sqlite3.OperationalError:
            _FTS5_AVAILABLE = False
    return _FTS5_AVAILABLE


# Module-level in-memory index. Built on demand / on POST /cad/catalogue/index.
_CATALOGUE_INDEX: Optional[sqlite3.Connection] = None
_CATALOGUE_INDEX_STATS: Dict[str, Any] = {
    "indexed": False,
    "records": 0,
    "source": "catalogue",
    "fts5_available": _fts5_available(),
    "cold_index_ms": None,
    "built_at": None,
}
_CATALOGUE_INDEX_LOCK = threading.Lock()


def _catalogue_index_connect() -> sqlite3.Connection:
    """Return (creating if needed) the in-memory catalogue index connection."""
    global _CATALOGUE_INDEX
    if _CATALOGUE_INDEX is None:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute(
            "CREATE TABLE catalogue_variants ("
            " variant_id TEXT PRIMARY KEY, part TEXT, category TEXT, spec_kind TEXT,"
            " label TEXT, source TEXT, param TEXT, value TEXT, family TEXT, unit TEXT,"
            " designation TEXT, diameter_mm REAL, pitch_mm REAL, material TEXT,"
            " params_json TEXT, revision TEXT, coverage TEXT, source_url TEXT,"
            " standard TEXT, buildable INTEGER, search_text TEXT)"
        )
        if _fts5_available():
            conn.execute(
                "CREATE VIRTUAL TABLE catalogue_fts USING fts5("
                " search_text, family, designation, part, label,"
                " variant_id UNINDEXED)"
            )
        _CATALOGUE_INDEX = conn
    return _CATALOGUE_INDEX


def _catalogue_index_build(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """(Re)build the in-memory index from *records*. Returns index stats."""
    global _CATALOGUE_INDEX
    with _CATALOGUE_INDEX_LOCK:
        started = time.perf_counter()
        conn = _catalogue_index_connect()
        # Reset both tables (FTS5 has no DROP-friendly CASCADE; recreate the
        # virtual table by dropping it first when it exists).
        conn.execute("DELETE FROM catalogue_variants")
        if _fts5_available():
            conn.execute("DROP TABLE IF EXISTS catalogue_fts")
            conn.execute(
                "CREATE VIRTUAL TABLE catalogue_fts USING fts5("
                " search_text, family, designation, part, label,"
                " variant_id UNINDEXED)"
            )
        conn.executemany(
            "INSERT INTO catalogue_variants VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    r["variant_id"], r["part"], r["category"], r["spec_kind"],
                    r["label"], r["source"], r["param"], r["value"], r["family"],
                    r["unit"], r["designation"], r["diameter_mm"], r["pitch_mm"],
                    r["material"], json.dumps(r["params"], sort_keys=True),
                    r["revision"], r["coverage"], r["source_url"],
                    r["standard"], 1 if r.get("buildable") else 0, r["search_text"],
                )
                for r in records
            ],
        )
        if _fts5_available():
            conn.executemany(
                "INSERT INTO catalogue_fts(search_text, family, designation, part,"
                " label, variant_id) VALUES (?,?,?,?,?,?)",
                [
                    (r["search_text"], r["family"], r["designation"], r["part"],
                     r["label"], r["variant_id"])
                    for r in records
                ],
            )
        conn.commit()
        cold_ms = round((time.perf_counter() - started) * 1000.0, 3)
        _CATALOGUE_INDEX_STATS.update({
            "indexed": True,
            "records": len(records),
            "source": "catalogue",
            "fts5_available": _fts5_available(),
            "cold_index_ms": cold_ms,
            "built_at": time.time(),
        })
        return dict(_CATALOGUE_INDEX_STATS)


# Thread designations we can parse out of a free-text query for exact
# diameter/pitch filtering: M8, M8x1, M8 × 1.25, 1/4-20, 5/16-18, …
# Whitespace around the ×/x separator is allowed; thread_diameter_pitch strips
# it before matching.
_THREAD_QUERY_RE = re.compile(
    r"\b(M\d+(?:\s*[xX×]\s*\d+(?:\.\d+)?)?|\d+/\d+-\d+)\b", re.IGNORECASE)


def _catalogue_parse_query(q: str):
    """Extract ``(diameter_mm, pitch_mm, designation)`` from a free-text query.

    Uses the builder's own ``thread_diameter_pitch`` so the index and builder
    agree. Returns ``(None, None, None)`` when no thread designation is present
    or the designation is not resolvable.
    """
    if not q:
        return None, None, None
    for m in _THREAD_QUERY_RE.finditer(q):
        token = m.group(1)
        try:
            dia, pitch = thread_diameter_pitch(token)
            return dia, pitch, token
        except Exception:  # noqa: BLE001 — keep scanning other matches
            continue
    return None, None, None


def _catalogue_fts_query(q: str) -> str:
    """Build a safe FTS5 MATCH query from a free-text string.

    Tokens are lowercased alphanumeric runs; each is double-quoted and joined
    with OR so a query never raises an FTS5 syntax error on user input
    (``×``, ``/``, ``-`` etc. are simply not tokens).
    """
    tokens = re.findall(r"[A-Za-z0-9]+", q or "")
    seen: List[str] = []
    for tok in tokens:
        low = tok.lower()
        if low not in seen:
            seen.append(low)
    if not seen:
        return ""
    return " OR ".join(f'"{t}"' for t in seen)


def _catalogue_row_to_result(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "variant_id": row["variant_id"],
        "part": row["part"],
        "category": row["category"],
        "spec_kind": row["spec_kind"],
        "label": row["label"],
        "param": row["param"],
        "value": row["value"],
        "designation": row["designation"],
        "family": row["family"],
        "unit": row["unit"],
        "diameter_mm": row["diameter_mm"],
        "pitch_mm": row["pitch_mm"],
        "material": row["material"],
        "params": json.loads(row["params_json"]),
        "revision": row["revision"],
        "coverage": row["coverage"],
        "source": row["standard"],
        "source_url": row["source_url"],
        "buildable": bool(row["buildable"]),
    }


def _catalogue_search(
    q: str,
    family: Optional[str] = None,
    unit: Optional[str] = None,
    material: Optional[str] = None,
    diameter_mm: Optional[float] = None,
    pitch_mm: Optional[float] = None,
    page: int = 1,
    page_size: int = 25,
) -> Dict[str, Any]:
    """Search the offline index with FTS5 ranking (or LIKE fallback).

    Deterministic ranking: FTS5 ``bm25`` (lower = better) with ``variant_id``
    as the tiebreak; the LIKE fallback ranks by match-token count then
    ``variant_id``. Structured filters (family/unit/material + the parsed
    diameter/pitch) are applied as exact WHERE predicates so a pitch query
    never returns a different-pitch same-diameter record.
    """
    page = max(1, int(page))
    page_size = max(1, min(100, int(page_size)))
    conn = _catalogue_index_connect()
    fts = _fts5_available()

    # Parse a thread designation out of the query for exact dia/pitch filtering.
    parsed_dia, parsed_pitch, parsed_designation = _catalogue_parse_query(q)
    if diameter_mm is None and parsed_dia is not None:
        diameter_mm = parsed_dia
    if pitch_mm is None and parsed_pitch is not None:
        pitch_mm = parsed_pitch

    where: List[str] = []
    params: List[Any] = []
    if family:
        where.append("v.family = ?")
        params.append(family)
    if unit:
        where.append("v.unit = ?")
        params.append(unit)
    if material:
        where.append("v.material = ?")
        params.append(material)
    if diameter_mm is not None:
        where.append("v.diameter_mm = ?")
        params.append(diameter_mm)
    if pitch_mm is not None:
        where.append("v.pitch_mm = ?")
        params.append(pitch_mm)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""

    fts_query = _catalogue_fts_query(q)
    suggestions: List[Dict[str, Any]] = []

    if fts and fts_query:
        rank_sql = (
            "SELECT v.*, bm25(catalogue_fts) AS rank FROM catalogue_fts f "
            "JOIN catalogue_variants v ON v.variant_id = f.variant_id "
            f"{where_sql} AND catalogue_fts MATCH ?"
        )
        rank_params = params + [fts_query]
        rows = conn.execute(
            rank_sql, rank_params).fetchall()
        rows.sort(key=lambda r: (r["rank"], r["variant_id"]))
        engine = "fts5"
    else:
        # Fallback without FTS5 (or no tokenizable query): LIKE scan over the
        # structured table. Rank by the number of distinct query tokens found
        # in search_text, then by variant_id for determinism.
        tokens = [t for t in re.findall(r"[A-Za-z0-9]+", q or "") if t]
        sql = f"SELECT v.* FROM catalogue_variants v {where_sql}"
        rows = conn.execute(sql, params).fetchall()
        low_tokens = [t.lower() for t in tokens]

        def _like_rank(r):
            text = (r["search_text"] or "").lower()
            hits = sum(1 for t in set(low_tokens) if t and t in text)
            return (-hits, r["variant_id"])

        rows.sort(key=_like_rank)
        engine = "like"

    total = len(rows)
    offset = (page - 1) * page_size
    page_rows = rows[offset:offset + page_size]
    results = [_catalogue_row_to_result(r) for r in page_rows]

    # No silent substitution: if a pitch was specified and nothing matched on
    # the exact pitch, surface same-diameter alternatives as explicit suggestions.
    if pitch_mm is not None and total == 0 and diameter_mm is not None:
        sug_rows = conn.execute(
            "SELECT v.* FROM catalogue_variants v "
            "WHERE v.diameter_mm = ? ORDER BY v.variant_id LIMIT 5",
            (diameter_mm,)).fetchall()
        suggestions = [_catalogue_row_to_result(r) for r in sug_rows]

    return {
        "engine": engine,
        "fts5_available": fts,
        "query": q,
        "parsed_designation": parsed_designation,
        "diameter_mm": diameter_mm,
        "pitch_mm": pitch_mm,
        "total": total,
        "page": page,
        "page_size": page_size,
        "rows": results,
        "suggestions": suggestions,
        "note": ("exact pitch filter applied; alternatives are suggestions, "
                 "not substitutions") if suggestions else None,
    }


class CatalogueIndexRequest(BaseModel):
    """Build/refresh the offline catalogue index."""
    fixture: bool = False
    records: Optional[int] = Field(default=None, ge=1, le=50000)


class CatalogueSearchRequest(BaseModel):
    q: str = ""
    family: Optional[str] = None
    unit: Optional[str] = None
    material: Optional[str] = None
    diameter_mm: Optional[float] = None
    pitch_mm: Optional[float] = None
    page: int = 1
    page_size: int = 25


@app.post("/cad/catalogue/index")
def catalogue_index_route(req: CatalogueIndexRequest):
    """(Re)build the local offline catalogue index.

    Without ``fixture`` this indexes the real catalogue
    (:func:`catalogue_variants`). With ``fixture: true`` it indexes a
    deterministic synthetic fixture of ``records`` (default 10,000) variants
    for the cold-index / warm-query latency benchmark. Returns cold-index
    latency and the record count.
    """
    if req.fixture:
        n = req.records or 10000
        records = synthetic_catalogue_variants(n=n)
        source = f"synthetic-fixture:{n}"
    else:
        records = catalogue_variants()
        source = "catalogue"
    stats = _catalogue_index_build(records)
    stats["source"] = source
    return stats


@app.get("/cad/catalogue/status")
def catalogue_status_route():
    """Current offline catalogue index status (no build)."""
    conn = _catalogue_index_connect()
    indexed = _CATALOGUE_INDEX_STATS.get("indexed", False)
    records = 0
    if indexed:
        try:
            records = conn.execute(
                "SELECT COUNT(*) FROM catalogue_variants").fetchone()[0]
        except sqlite3.OperationalError:
            records = 0
    return {
        "indexed": indexed,
        "records": records,
        "source": _CATALOGUE_INDEX_STATS.get("source", "catalogue"),
        "fts5_available": _fts5_available(),
        "cold_index_ms": _CATALOGUE_INDEX_STATS.get("cold_index_ms"),
        "built_at": _CATALOGUE_INDEX_STATS.get("built_at"),
    }


@app.post("/cad/catalogue/search")
def catalogue_search_route(req: CatalogueSearchRequest):
    """Search the offline catalogue index (FTS5, LIKE fallback)."""
    if not _CATALOGUE_INDEX_STATS.get("indexed"):
        # Auto-build the real catalogue on first search so the picker works
        # without an explicit index call.
        _catalogue_index_build(catalogue_variants())
    return _catalogue_search(
        q=req.q, family=req.family, unit=req.unit, material=req.material,
        diameter_mm=req.diameter_mm, pitch_mm=req.pitch_mm,
        page=req.page, page_size=req.page_size,
    )


@app.post("/cad/thread-compatibility")
def thread_compatibility(req: ThreadCompatibilityRequest):
    """Compare authoritative, validated specs rather than accepting client-authored port limits."""
    return check_thread_compatibility(describe_threaded_part(req.a), describe_threaded_part(req.b))


@app.post("/cad/standard-part")
def standard_part_build(req: StandardPartRequest):
    """Validate params against the catalog, build the spec, verify it meshes,
    and return {spec, computed} so the workbench can drop it into the scene."""
    entry = _PART_INDEX.get(req.part)
    if not entry:
        raise HTTPException(404, f"unknown part '{req.part}'")
    # 12.002: enforce the import allowlist. A part whose provenance record
    # is rejected is refused; unreviewed parts still build locally (their
    # citation remains available) but stay outside distributable packs.
    _provenance_by_part = {r["part"]: r for r in _catalogue_provenance()}
    _prov = _provenance_by_part.get(req.part)
    if _prov is not None and str(_prov.get("review_state", "")) == "rejected":
        raise HTTPException(422, {
            "error": "source_rejected",
            "message": f"part '{req.part}' source is rejected: {_prov.get('attribution', '')}",
            "part": req.part,
            "review_state": "rejected",
        })
    kind = entry["spec_kind"]
    cls = _SPEC_CLASS_BY_KIND.get(kind)
    if cls is None:
        raise HTTPException(500, f"no spec class for kind '{kind}'")
    allowed = {p["key"] for p in entry["params"]}
    if kind in {"thread", "fastener"}:
        allowed.add("starts")  # Explicit multi-start requests must fail, not be silently ignored.
    # Preserve the documented compatibility contract: unknown keys are ignored,
    # while explicitly supplied single-start fields are admitted and validated.
    params = {k: v for k, v in req.params.items() if k in allowed}
    hints = _parameter_hints(entry, params)
    if hints:
        code = ("invalid_parameters" if any(h["kind"] == "not_a_number" for h in hints)
                else "unsupported_option")
        raise HTTPException(422, {
            "error": code,
            "message": hints[0]["message"],
            "part": req.part,
            "hints": hints,
        })
    try:
        spec = cls(kind=kind, part=req.part if kind == "fastener" else None, **params) \
            if kind == "fastener" else cls(kind=kind, **params)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, {
            "error": "invalid_parameters",
            "message": f"invalid parameters: {exc}",
            "part": req.part,
            "hints": _parameter_hints(entry, params, include_all=True),
        }) from exc
    try:
        mesh, computed = build_standard(spec)
    except HTTPException as exc:
        # Rewrite a bare string detail into the actionable envelope, keeping the
        # original status code so existing clients still see 422.
        if isinstance(exc.detail, str):
            raise HTTPException(exc.status_code, {
                "error": "unbuildable_combination",
                "message": exc.detail,
                "part": req.part,
                "params": {k: v for k, v in params.items()},
                "hints": _parameter_hints(entry, params, include_all=True),
            }) from exc
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, {
            "error": "build_failed",
            "message": f"build failed: {type(exc).__name__}: {exc}",
            "part": req.part,
        }) from exc
    record = describe_threaded_part(spec)
    if record and not mesh.is_volume:
        raise HTTPException(422, "Threaded part did not produce a closed positive-volume display mesh")
    if kind == "fastener" and spec.size == "M8":
        computed["trace"] = m8_trace_records().get(req.part)
        if computed["trace"] and req.part == "hex_bolt":
            computed["trace"]["property_class"] = spec.prop_class
    lo, hi = mesh.bounds
    return {
        "status": "success",
        "part": req.part,
        **({"part_record": record} if record else {}),
        "spec": spec.model_dump(mode="json"),
        "computed": computed,
        # 12.002: provenance for this part (author, upstream, SPDX, uses).
        "provenance": _prov,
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


def _with_mate_references_in_detail(exc: HTTPException, assembly: Optional["AssemblySpec"]) -> HTTPException:
    """Attach structural mate resolution to a missing-feature failure body."""
    detail = exc.detail
    if assembly is None or not isinstance(detail, dict) or detail.get("code") != "missing_feature_reference":
        return exc
    if not any(r.reference_a is not None or r.reference_b is not None for r in assembly.mate_rules):
        return exc
    try:
        mate_references = _resolve_mate_references(assembly, verify_brep=False)
    except Exception:  # noqa: BLE001 - the original kernel failure stays primary
        return exc
    return HTTPException(status_code=exc.status_code, detail={**detail, "mate_references": mate_references})


@app.post("/cad/assembly-report")
def assembly_report(req: AssemblyReportRequest):
    """One pass supplies per-item measurements, the world envelope and BOM."""
    assembly = None
    try:
        assembly, revision = _assembly_source(req)
        occurrences = _measure_occurrences(assembly)
        report = build_assembly_report(
            req,
            occurrences,
            _measure_spec,
            uses_exact=_exact_step_supported,
            world_frame=_bounds.WORLD_FRAME,
            envelope=_bounds.envelope,
            merge_boxes=_bounds.merge_boxes,
        )
        mate_references = _resolve_mate_references(
            assembly, verify_brep=True, items=[occ["item"] for occ in occurrences],
        )
        measurement_validation.assembly(report, occurrences=occurrences)
        if req.document_id and DOCUMENT_STORE.get(req.document_id)["revision"] != revision:
            raise HTTPException(409, "assembly changed while measuring")
        return {
            **report, "mate_references": mate_references,
            "revision": revision, "document_id": req.document_id,
        }
    except EngineeringValueError as exc:
        raise HTTPException(422, {"code": "INVALID_ENGINEERING_RESULT", "kind": "assembly_report",
                                  "reason": str(exc)}) from exc
    except HTTPException as exc:
        raise _with_mate_references_in_detail(exc, assembly) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"assembly report failed: {type(exc).__name__}: {exc}") from exc


@app.post("/cad/assembly-bounds")
def assembly_bounds(req: AssemblyBoundsRequest):
    """World-frame envelope of an assembly and of each placed occurrence.

    The same measurement the assembly report uses, exposed on its own so a
    reviewer or the workbench can ask for bounds without mass properties.
    """
    try:
        measured = _measure_occurrences(req.spec, include_vertices=req.include_vertices)
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(422, f"bounds measurement failed: {type(exc).__name__}: {exc}") from exc
    items = []
    boxes = []
    for idx, occ in enumerate(measured):
        it = occ["item"]
        world_lo, world_hi = occ["world_bounds"]
        local_lo, local_hi = occ["local_bounds"]
        boxes.append((world_lo, world_hi))
        pat = _occurrence_placement(it)
        items.append({
            "index": idx,
            "label": it.label or f"item-{idx}",
            "placement": pat,
            "pattern_index": pat.get("pattern_index"),
            "world_bounds": _bounds.envelope((world_lo, world_hi)),
            "local_size_mm": [round(float(local_hi[i] - local_lo[i]), 4) for i in range(3)],
            "measurement": occ["measurement"],
            "triangles": int(len(occ["mesh"].faces)),
        })
    return {
        "status": "success",
        "frame": dict(_bounds.WORLD_FRAME),
        "measurement": (
            "transformed_vertices"
            if items and all(i["measurement"] == "transformed_vertices" for i in items)
            else ("transformed_local_boxes" if not req.include_vertices
                  else "mixed_or_transformed_local_boxes")
        ),
        "items": items,
        "system": {"bounds": _bounds.envelope(_bounds.merge_boxes(boxes)) if boxes else None},
    }


class AssemblyClashRequest(AssemblySource):
    """Placement-aware pairwise contact check for an assembly."""

    tolerance_mm: float = Field(0.01, gt=0, le=1.0, allow_inf_nan=False,
                                description="linear classification tolerance in mm")
    search_length: float = Field(25.0, gt=0, le=500,
                                 description="max gap (mm) reported as a near-contact")


@app.post("/cad/assembly-clash")
def assembly_clash_route(req: AssemblyClashRequest):
    """Classify pairs in the same revision and world frame as the BOM."""
    assembly, revision = _assembly_source(req)
    try:
        # Keep the existing pairwise-work limit, even for patterned input.
        _expand_items(assembly, max_items=256)
        mate_references = _resolve_mate_references(assembly, verify_brep=False)
        # An unknown/ambiguous occurrence id remains a hard input error (the
        # historical clash contract); a deleted feature is reported in
        # mate_references and simply earns no touching exclusion.
        for mate in mate_references["mates"]:
            for side in mate["sides"].values():
                if side["reason"] in ("missing_occurrence", "ambiguous_occurrence"):
                    raise HTTPException(
                        422, detail=f"mate rule references an unknown occurrence ID: {side['occurrence_id']!r}"
                    )
        allowed_mates = [
            (rule.occurrence_a, rule.occurrence_b)
            for rule, mate in zip(assembly.mate_rules, mate_references["mates"])
            if mate["status"] in ("resolved", "legacy_valid")
        ]
        report = contact_classification.classify_assembly(
            assembly,
            tolerance_mm=req.tolerance_mm,
            search_length_mm=req.search_length,
            revision=revision,
            document_id=req.document_id,
            mate_rules=allowed_mates,
        )
        require(isinstance(report, dict) and "revision" in report
                and type(report["revision"]) is type(revision) and report["revision"] == revision
                and "document_id" in report and report["document_id"] == req.document_id,
                "contact report does not match requested document and revision")
        require(isinstance(report.get("errors"), list), "invalid contact diagnostics")
        complete = not report["errors"]
        if complete:
            measurement_validation.contact(report, {"spec": assembly.model_dump(mode="json"),
                                                    "id": req.document_id, "revision": revision},
                                           allowed_mates=allowed_mates)
        # Check again after all pair, mate and evidence checks, also for
        # partial diagnostics. A stale matrix must not describe the new edit.
        if req.document_id and DOCUMENT_STORE.get(req.document_id)["revision"] != revision:
            raise HTTPException(409, "assembly changed during classification")
        return {**report, "mate_references": mate_references, "complete": complete}
    except EngineeringValueError as exc:
        raise HTTPException(422, {"code": "INVALID_ENGINEERING_RESULT", "kind": "contact",
                                  "reason": str(exc)}) from exc
    except HTTPException as exc:
        raise _with_mate_references_in_detail(exc, assembly) from exc
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(422, f"classification error: {exc}") from exc


def _document_error_detail(exc: DocumentError) -> Any:
    """Return the machine-readable body for a document-store failure."""
    if isinstance(exc, RevisionConflict):
        return exc.payload()
    return str(exc)


def _document_write_failure_detail(exc: DocumentError, document_id: str) -> dict[str, Any]:
    """Describe a failed write and expose the revision that is still on disk."""
    current_revision: Optional[int] = None
    current_updated_at: Optional[str] = None
    try:
        stored = DOCUMENT_STORE.get(document_id)
        current_revision = stored["revision"]
        current_updated_at = stored.get("updated_at")
    except DocumentError:
        current_revision = None
    return {
        "error": "write_failed",
        "message": str(exc),
        "document_id": document_id,
        "current_revision": current_revision,
        "current_updated_at": current_updated_at,
        "note": "The write did not complete; the last valid definition is still on disk at current_revision.",
    }


def _measure_spec(spec: Spec, density: Optional[float]) -> dict[str, Any]:
    """Measure one spec through the representation that actually describes it.

    Specs with a verified B-Rep builder are measured on OpenCascade when it is
    available (#38, assignment 004). Mesh-native standard parts and other specs
    without an exact builder stay on their authoritative mesh path even when OCP
    is installed (#34, assignment 009), and report a non-exact representation.
    """
    if cq is not None and _exact_step_supported(spec):
        if isinstance(spec, PlateSpec):
            # Build through the tolerant solid helper so an ambiguous/mismatched
            # bore re-selection is reported as bore_resolution instead of
            # aborting the whole measurement; STEP export still uses the
            # strict _rebuild_plate path via _cq_build.
            solid = _plate_solid(spec)
            measurement = _mass_from_brep(solid.val(), density)
            measurement["feature_report"] = spec.history.report()
            try:
                bore = spec.history.measure_bore(solid.val())
            except ValueError as exc:
                measurement["bore"] = None
                measurement["bore_resolution"] = {
                    "status": "unresolved",
                    "reason": "ambiguous_evidence" if "uniquely" in str(exc) else "evidence_mismatch",
                    "message": str(exc),
                }
                measurement["ports"] = []
            else:
                bore = _enrich_bore_evidence(spec, bore)
                measurement["bore"] = bore
                if bore is not None:
                    measurement["bore_resolution"] = {
                        "status": "resolved", "feature_id": bore["feature_id"],
                        "port_id": "wall", "datum_id": bore["datum_id"],
                    }
                    measurement["ports"] = [{
                        "feature_id": bore["feature_id"], "port_id": "wall",
                        "datum_id": bore["datum_id"], "face_ref": bore["face_ref"],
                        "origin_mm": bore["center_mm"], "axis_local": bore["axis_local"],
                        "diameter_mm": bore["diameter_mm"],
                    }]
                else:
                    measurement["bore_resolution"] = {
                        "status": "not_present", "reason": "no_active_hole",
                    }
                    measurement["ports"] = []
            return measurement
        workplane = _cq_build(spec)
        measurement = _mass_from_brep(workplane.val(), density)
        return measurement
    mesh = _build_mesh(spec)
    return _mass_from_mesh(mesh, density)


def _geometry_failure(spec: Spec, density: Optional[float]) -> Optional[str]:
    """Return the kernel's complaint when a definition cannot build a solid."""
    try:
        measurement = _measure_spec(spec, density)
    except HTTPException as exc:
        detail = exc.detail
        if isinstance(detail, dict) and detail.get("code") == "missing_feature_reference":
            # A deliberately broken reference (for example a deleted datum) is an
            # authored document state: save it, flag it for repair, and refuse
            # to build products until the reference is restored.
            return None
        return f"kernel rejected the definition: {detail}"
    except Exception as exc:  # noqa: BLE001 - kernel backends raise arbitrary types
        return f"kernel error: {type(exc).__name__}: {exc}"
    volume = measurement.get("volume_mm3")
    if not isinstance(volume, (int, float)) or not math.isfinite(volume) or volume <= 0:
        return "kernel produced no positive-volume solid"
    return None


def _geometry_failure_detail(
    document_id: Optional[str],
    expected_revision: Optional[int],
    message: str,
    *,
    current_revision: Optional[int] = None,
) -> dict[str, Any]:
    return {
        "error": "geometry_build_failed",
        "message": message,
        "document_id": document_id,
        "expected_revision": expected_revision,
        "current_revision": current_revision,
        "note": "The definition was rejected before writing; the last valid revision is unchanged on disk.",
    }


def _document_response(document: dict) -> dict:
    """Attach computed validation views without persisting them.

    Only authored input is stored. The plate feature report and the assembly
    mate-resolution report are structural readings of the spec at read time —
    never written back to the document. An assembly whose mate target was
    deleted therefore reopens with its original references intact and a
    ``mate_references`` section naming exactly which mates need repair.
    """
    spec = document.get("spec") or {}
    if spec.get("kind") == "plate":
        try:
            history = PlateHistory.model_validate(spec.get("history"))
        except ValidationError as exc:
            raise HTTPException(422, detail=f"invalid saved plate history: {exc}") from exc
        return {**document, "feature_report": history.report()}
    if spec.get("kind") == "assembly":
        try:
            assembly = TypeAdapter(AssemblySpec).validate_python(spec)
        except ValidationError as exc:
            raise HTTPException(422, detail=f"invalid saved assembly: {exc}") from exc
        return {**document, "mate_references": _resolve_mate_references(assembly, verify_brep=False)}
    return document


class DerivedRecomputeRequest(BaseModel, extra="forbid"):
    kind: Literal["mass", "volume", "envelope", "bounds", "bom"]
    result_id: str = Field(min_length=1, max_length=200)
    expected_revision: Optional[int] = Field(default=None, ge=1)


def _derived_value(spec: Spec, kind: str, density: Optional[float]) -> dict:
    if kind in ("bounds", "envelope"):
        lo, hi = _build_mesh(spec).bounds
        return {**_bounds.envelope((lo, hi)), "units": "mm", "method": "mesh_bounds"}
    if isinstance(spec, AssemblySpec):
        report = assembly_report(AssemblyReportRequest(spec=spec, density_kg_m3=density))
        if kind == "bom":
            return {"bom": report["bom"], "total": report["total"]}
        values = report["total"]
    elif kind == "bom":
        raise HTTPException(422, "a BOM requires an assembly")
    else:
        values = _measure_spec(spec, density)
        measurement_validation.measurement(values, density, spec.model_dump(mode="json"))
    # Only store outputs covered by the selected dependency set. In particular,
    # the mass record must not carry position-dependent centers or bounds.
    if kind == "mass":
        if values.get("mass_kg") is None:
            raise HTTPException(422, "mass requires a known density for every item")
        return {"mass_kg": values["mass_kg"], "units": "kg"}
    return {"volume_mm3": values["volume_mm3"], "units": "mm^3"}


@app.post("/cad/documents/{document_id}/derived/recompute", status_code=201)
def recompute_document_result_route(document_id: str, req: DerivedRecomputeRequest):
    try:
        document = DOCUMENT_STORE.get(document_id)
        spec = TypeAdapter(Spec).validate_python(document["spec"])
        if req.expected_revision is not None and document["revision"] != req.expected_revision:
            raise HTTPException(409, "stale document revision")
        token = DOCUMENT_STORE.begin_result_request(
            document_id, req.kind, expected_revision=document["revision"]
        )
        try:
            value = _derived_value(spec, req.kind, document.get("density_kg_m3"))
            if not isinstance(value, dict):
                raise result_validity.ResultValidityError("expected a result object")
            result = DOCUMENT_STORE.publish_result_request(
                document_id, token, {**value, "result_id": req.result_id}
            )
            return {**result, "valid": True}
        finally:
            DOCUMENT_STORE.cancel_result_request(token)
    except DocumentNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except result_validity.StaleResultError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (result_validity.ResultValidityError, EngineeringValueError) as exc:
        raise HTTPException(422, {"code": "INVALID_ENGINEERING_RESULT", "kind": req.kind,
                                  "reason": str(exc)}) from exc
    except DocumentStorageError as exc:
        raise HTTPException(500, str(exc)) from exc
    except (ValueError, DocumentError) as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/cad/documents/{document_id}/derived")
def document_derived_results_route(document_id: str):
    try:
        results = DOCUMENT_STORE.get_derived_results(document_id)
    except DocumentNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except DocumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    # A stale historical record remains visible after a newer solve succeeds.
    def key(r):
        value = r.get("value")
        kind = r.get("kind")
        label = r.get("result_id", value.get("result_id") if isinstance(value, dict) else None)
        # Malformed historical records can contain unhashable values.
        if not isinstance(kind, str) or (label is not None and not isinstance(label, str)):
            return None
        return kind, label

    current = {key(r) for r in results if r["valid"]} - {None}
    return {"results": results, "recompute_required": any(key(r) not in current for r in results)}


@app.get("/cad/documents")
def list_documents_route():
    try:
        return {"documents": [_document_response(doc) for doc in DOCUMENT_STORE.list()], "schema_version": DocumentStore.SCHEMA_VERSION}
    except HTTPException:
        raise
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=_document_error_detail(exc)) from exc


@app.post("/cad/documents", status_code=201)
def create_document_route(req: CreateDocumentRequest, response: Response):
    if isinstance(req.spec, AssemblySpec):
        _expand_items(req.spec)
    if req.validate_geometry:
        failure = _geometry_failure(req.spec, req.density_kg_m3)
        if failure is not None:
            raise HTTPException(
                status_code=422,
                detail=_geometry_failure_detail(None, None, failure),
            )
    try:
        document = DOCUMENT_STORE.create(
            req.name,
            req.spec.model_dump(mode="json"),
            req.material_id,
            req.density_kg_m3,
            drawing=req.drawing.model_dump(mode="json") if req.drawing is not None else None,
        )
    except DocumentStorageError as exc:
        raise HTTPException(status_code=500, detail=_document_write_failure_detail(exc, "new")) from exc
    except (OSError, DocumentError) as exc:
        raise HTTPException(status_code=500, detail=f"could not save CAD document: {exc}") from exc
    response.headers["X-SZM-Document-Revision"] = str(document["revision"])
    return _document_response(document)


@app.get("/cad/documents/{document_id}")
def get_document_route(document_id: str, response: Response):
    try:
        document = DOCUMENT_STORE.get(document_id)
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=_document_error_detail(exc)) from exc
    response.headers["X-SZM-Document-Revision"] = str(document["revision"])
    return _document_response(document)


@app.get("/cad/documents/{document_id}/revision")
def document_revision_route(document_id: str):
    """Cheap poll target for an open editor: has the stored revision moved?"""
    try:
        document = DOCUMENT_STORE.get(document_id)
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=_document_error_detail(exc)) from exc
    return {
        "document_id": document["id"],
        "revision": document["revision"],
        "updated_at": document.get("updated_at"),
        "derived_mesh": document.get("derived_mesh"),
        "derived_results": document.get("derived_results"),
    }


def _validate_extrusion(spec: ExtrusionSpec):
    _require_closed_profile(spec.profile)
    poly = Polygon(spec.profile.points)
    if not poly.is_valid or poly.is_empty or poly.area <= 0:
        raise HTTPException(422, "sketch profile is self-intersecting or degenerate")
    # Test circle radii analytically, not with polygonal circle approximations.
    from shapely.geometry import Point
    holes = spec.profile.holes
    for i, hole in enumerate(holes):
        center = Point(*hole.center)
        if not poly.contains(center) or poly.boundary.distance(center) <= hole.radius:
            raise HTTPException(422, "sketch hole must lie strictly inside the perimeter")
        if any(math.dist(hole.center, other.center) <= hole.radius + other.radius for other in holes[:i]):
            raise HTTPException(422, "sketch holes must not overlap or touch")
    if not STEP_CAPABLE:
        raise HTTPException(501, "parametric extrusion requires the exact OpenCascade kernel; mesh fallback is not permitted")


def _extrusion_result(spec: ExtrusionSpec, density=None):
    _validate_extrusion(spec)
    if spec.suppressed:
        return {"state": "suppressed", "solid_count": 0}
    result = _mass_from_brep(_cq_build(spec).val(), density)
    if result["solid_count"] != 1:
        raise HTTPException(422, "extrusion must produce exactly one closed solid")
    return result


@app.post("/cad/documents/{document_id}/extrusion")
def extrusion_command_route(document_id: str, req: ExtrusionCommand):
    """Create/edit/suppress/recompute, committing only a validated candidate.

    A saved legacy sketch is retained in the feature as an immutable snapshot,
    with document identity and its pre-feature revision. No second store.
    """
    try:
        document = DOCUMENT_STORE.get(document_id)
        if document["revision"] != req.expected_revision:
            raise RevisionConflict(f"stale document revision {req.expected_revision}; current revision is {document['revision']}")
        current = TypeAdapter(Spec).validate_python(document["spec"])
        if isinstance(current, SketchSpec):
            if req.thickness is None:
                raise HTTPException(422, "thickness in mm is required to create an extrusion")
            candidate = ExtrusionSpec(
                sketch_ref=SketchReference(document_id=document_id, revision=document["revision"]),
                profile=current, thickness=req.thickness,
            )
        elif isinstance(current, ExtrusionSpec):
            candidate = current.model_copy(deep=True)
        else:
            raise HTTPException(422, "extrusion requires a saved sketch or extrusion document")
        for key in ("thickness", "direction", "suppressed"):
            if getattr(req, key) is not None:
                setattr(candidate, key, getattr(req, key))
        properties = _extrusion_result(candidate, document.get("density_kg_m3"))
        saved = DOCUMENT_STORE.update(document_id, req.expected_revision, spec=candidate.model_dump(mode="json"))
        return {"document": _document_response(saved), "properties": properties, "source_revision": saved["revision"]}
    except DocumentNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except (RevisionConflict, UnsupportedSchema) as exc:
        raise HTTPException(409, str(exc)) from exc
    except (DocumentError, OSError) as exc:
        raise HTTPException(500, str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/cad/documents/{document_id}/mesh")
def document_mesh_route(document_id: str, expected_revision: int = Query(ge=1)):
    try:
        document = DOCUMENT_STORE.get(document_id)
        if document["revision"] != expected_revision:
            raise RevisionConflict(
                f"mesh source revision {expected_revision} is stale; current revision is {document['revision']}",
                document_id=document["id"],
                expected_revision=expected_revision,
                current_revision=document["revision"],
                current_updated_at=document.get("updated_at"),
            )
        spec = TypeAdapter(Spec).validate_python(document["spec"])
        exported = export_route(ExportRequest(
            spec=spec,
            format="stl",
            source_revision=f"{document_id}@{expected_revision}",
        ))
        DOCUMENT_STORE.mark_mesh_current(document_id, expected_revision)
        headers = {
            "X-SZM-Source-Revision": str(expected_revision),
            "X-SZM-Mesh-Role": "surface-rendering-only",
            "X-SZM-Volume-FEA-Mesh": "false",
        }
        for name in (
            "x-szm-mesh-cache",
            "x-szm-mesh-cache-limit",
            "x-szm-geometry-representation",
            "x-szm-source-revision-key",
            "content-disposition",
        ):
            if exported.headers.get(name):
                headers[name] = exported.headers[name]
        return Response(content=exported.body, media_type="model/stl", headers=headers)
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(status_code=409, detail=exc.payload()) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=f"saved document is invalid: {exc}") from exc
    except DocumentStorageError as exc:
        raise HTTPException(status_code=500, detail=_document_write_failure_detail(exc, document_id)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=_document_error_detail(exc)) from exc


@app.post("/cad/documents/{document_id}/mass-properties")
def document_measurement_route(
    document_id: str,
    response: Response,
    expected_revision: int = Query(ge=1),
):
    """Measure the saved definition at ``expected_revision`` and stamp it derived.

    The measurement is a derived cache, never the authority: any later edit
    invalidates it (``derived_results.state == invalidated_by_source_revision``).
    """
    try:
        document = DOCUMENT_STORE.get(document_id)
        if document["revision"] != expected_revision:
            raise RevisionConflict(
                f"measurement source revision {expected_revision} is stale; "
                f"current revision is {document['revision']}",
                document_id=document["id"],
                expected_revision=expected_revision,
                current_revision=document["revision"],
                current_updated_at=document.get("updated_at"),
            )
        spec = TypeAdapter(Spec).validate_python(document["spec"])
        measurement = _measure_spec(spec, document.get("density_kg_m3"))
        record = describe_threaded_part(spec)
        if record:
            measurement["part_record"] = record
        stored = DOCUMENT_STORE.mark_results_current(document_id, expected_revision, measurement)
    except result_validity.ResultValidityError as exc:
        raise HTTPException(422, {"code": "INVALID_ENGINEERING_RESULT", "kind": "measurement",
                                  "reason": str(exc)}) from exc
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(status_code=409, detail=exc.payload()) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=f"saved document is invalid: {exc}") from exc
    except HTTPException as exc:
        detail = exc.detail
        if isinstance(detail, dict) and detail.get("code"):
            # Feature-history failure bodies (missing_feature_reference) are part
            # of the contract; do not rewrap them as geometry_build_failed.
            raise HTTPException(status_code=exc.status_code, detail=detail) from exc
        raise HTTPException(
            status_code=422,
            detail=_geometry_failure_detail(
                document_id, expected_revision, f"kernel rejected the definition: {detail}"
            ),
        ) from exc
    except DocumentStorageError as exc:
        raise HTTPException(status_code=500, detail=_document_write_failure_detail(exc, document_id)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=_document_error_detail(exc)) from exc
    response.headers["X-SZM-Source-Revision"] = str(expected_revision)
    response.headers["X-SZM-Measurement-Authority"] = "derived"
    return {
        "document_id": stored["id"],
        "source_revision": expected_revision,
        "measurement": measurement,
        "derived_results": stored.get("derived_results"),
    }


@app.put("/cad/documents/{document_id}")
def update_document_route(document_id: str, req: UpdateDocumentRequest, response: Response):
    if isinstance(req.spec, AssemblySpec):
        _expand_items(req.spec)
    spec_payload = req.spec.model_dump(mode="json") if req.spec is not None else None
    try:
        current = DOCUMENT_STORE.get(document_id)
        if isinstance(req.spec, ExtrusionSpec):
            # A generic edit must not bypass the exact feature's validation or
            # replace the last valid persisted solid with invalid parameters.
            density = req.density_kg_m3 if req.density_kg_m3 is not None else current.get("density_kg_m3")
            _extrusion_result(req.spec, density)
        if spec_payload is not None and req.validate_geometry and spec_payload != current["spec"]:
            density = req.density_kg_m3 if req.density_kg_m3 is not None else current.get("density_kg_m3")
            failure = _geometry_failure(req.spec, density)
            if failure is not None:
                raise HTTPException(
                    status_code=422,
                    detail=_geometry_failure_detail(
                        document_id, req.expected_revision, failure, current_revision=current["revision"]
                    ),
                )
        document = DOCUMENT_STORE.update(
            document_id,
            req.expected_revision,
            name=req.name,
            spec=spec_payload,
            material_id=req.material_id,
            density_kg_m3=req.density_kg_m3,
            drawing=req.drawing.model_dump(mode="json") if req.drawing is not None else None,
            on_conflict=req.on_conflict,
        )
    except HTTPException:
        raise
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(status_code=409, detail=exc.payload()) from exc
    except UnsupportedSchema as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except DocumentStorageError as exc:
        raise HTTPException(status_code=500, detail=_document_write_failure_detail(exc, document_id)) from exc
    except DocumentError as exc:
        raise HTTPException(status_code=500, detail=_document_error_detail(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"could not update CAD document: {exc}") from exc
    response.headers["X-SZM-Document-Revision"] = str(document["revision"])
    response.headers["X-SZM-Conflict-Override"] = "true" if req.on_conflict == "reapply" else "false"
    return _document_response(document)


@app.post("/cad/mass-properties")
def mass_properties_route(req: MassPropertiesRequest):
    try:
        result = _measure_spec(req.spec, req.density_kg_m3)
        measurement_validation.measurement(result, req.density_kg_m3, req.spec.model_dump(mode="json"))
        record = describe_threaded_part(req.spec)
        if record:
            result["part_record"] = record
        return result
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


_MESH_EXPORT_FORMATS = ("stl", "obj", "ply", "glb", "3mf", "dae", "off")


def _effective_source_revision(source_revision: Optional[str]) -> str:
    return source_revision or "unsaved"


def _export_capabilities_report(spec: Spec, source_revision: Optional[str] = None) -> dict:
    step = _step_capability(spec)
    geometry_representation = _geometry_representation(spec)
    exports = {
        fmt: _mesh_format_capability(spec, fmt)
        for fmt in _MESH_EXPORT_FORMATS
    }
    exports["step"] = step
    return {
        "status": "success",
        "spec_kind": getattr(spec, "kind", type(spec).__name__),
        "part": getattr(spec, "part", None),
        "kernel": KERNEL,
        "geometry_representation": geometry_representation,
        "source_revision": _effective_source_revision(source_revision),
        "exports": exports,
    }


def _mesh_cache_key(req: ExportRequest, representation: Optional[str] = None) -> str:
    parameters = req.spec.model_dump(mode="json")
    # Cache only disposable export bytes. Keep the builder representation,
    # parameter set, and document/source revision separate in the identity so
    # geometry edits, representation changes, or source revisions never alias.
    export_representation = representation or _representation_for_export(req.spec, req.format)
    if export_representation == "exact_brep":
        builder_version = getattr(cq, "__version__", "none")
    else:
        builder_version = (
            f"trimesh={trimesh.__version__};"
            f"manifold={getattr(_m3d, '__version__', 'unknown')}"
        )
    identity = {
        "kernel": KERNEL,
        "builder_version": builder_version,
        "format": req.format,
        "representation": export_representation,
        "parameters": parameters,
        "source_revision": _effective_source_revision(req.source_revision),
        "tessellation": "linear=0.01;angular=0.1;mesh-fallback-sections=64",
    }
    canonical = json.dumps(identity, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


@app.post("/cad/export/capabilities")
def export_capabilities_route(req: ExportCapabilitiesRequest):
    """Return per-spec, runtime-aware mesh and exact-exchange capabilities."""
    return _export_capabilities_report(req.spec, req.source_revision)


@app.post("/cad/export")
def export_route(req: ExportRequest):
    mesh_only = isinstance(req.spec, STANDARD_SPEC_KINDS)
    if req.format == "step" and mesh_only:
        # Standard catalogue parts may have a display mesh without a verified
        # exact B-Rep builder. Keep the response machine-readable and consistent
        # whether or not this runtime happens to have OCP installed.
        raise HTTPException(status_code=501, detail=_unsupported_step_detail(req.spec))
    if req.format == "step" and not STEP_CAPABLE:
        caps = _get_capabilities()
        # One machine-readable 501: the per-spec capability fields (#34,
        # assignment 009) plus the runtime identity and remedy (#38, 004).
        raise HTTPException(
            status_code=501,
            detail={
                **_unsupported_step_detail(req.spec),
                "code": "exact_kernel_unavailable",
                "message": (
                    "STEP export requires the exact OpenCascade B-Rep kernel (cadquery/OCP). "
                    "The current runtime is using the mesh-only fallback."
                ),
                "requested_format": "step",
                "kernel": KERNEL,
                "representation": "triangulated_solid",
                "step_capable": False,
                "capabilities": caps.get("capabilities", {}),
                "native_libraries": caps.get("native_libraries", {}),
                "hint": (
                    "Install the pinned runtime from cad_service/requirements.txt and ensure libGL.so.1 is present. "
                    "Use stl/obj/ply/glb for mesh preview exports in fallback mode."
                ),
            },
        )
    if req.format == "step" and not _exact_step_supported(req.spec):
        # Runtime has OCP, but this spec class has no verified B-Rep builder.
        raise HTTPException(status_code=501, detail=_unsupported_step_detail(req.spec))
    if req.format != "step" and not _mesh_format_supported(req.spec, req.format):
        raise HTTPException(
            status_code=501,
            detail=_unsupported_mesh_format_detail(req.spec, req.format),
        )

    representation = _representation_for_export(req.spec, req.format)
    cacheable = req.format != "step"
    cache_key = _mesh_cache_key(req, representation) if cacheable else None
    source_revision = _effective_source_revision(req.source_revision)
    cache_status = "BYPASS"
    data = MESH_EXPORT_CACHE.get(cache_key) if cache_key is not None else None
    if data is not None:
        cache_status = "HIT"
    else:
        try:
            if req.format == "step" or (req.format == "stl" and representation == "exact_brep"):
                # Only spec classes with a verified B-Rep builder can reach this
                # path. STL is tessellated from that authoritative shape; STEP
                # remains exact and is never synthesized from a mesh.
                wp = _cq_build(req.spec) if cq is not None else None
                if wp is None:
                    raise RuntimeError("OpenCascade B-Rep builder is unavailable")
                shape = wp.val()
                _mass_from_brep(shape, None)  # never export an invalid solid
                # CadQuery/OCP writers require a file path; check the writer
                # actually produced a non-empty file before returning bytes.
                with tempfile.TemporaryDirectory(prefix="szm-cad-export-") as temp_dir:
                    target = Path(temp_dir) / f"szm-part.{req.format}"
                    if req.format == "stl":
                        exporters.export(
                            shape,
                            str(target),
                            exportType="STL",
                            tolerance=0.01,
                            angularTolerance=0.1,
                        )
                    else:
                        exporters.export(shape, str(target), exportType="STEP")
                    if not target.is_file() or target.stat().st_size == 0:
                        raise RuntimeError(f"OpenCascade produced an empty {req.format.upper()} export")
                    data = target.read_bytes()
            else:
                # Standard parts and unsupported exact classes are native
                # trimesh/manifold geometry even in an OCP-enabled process.
                mesh = _build_mesh(req.spec)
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
    headers = {
        "Content-Disposition": f'attachment; filename="szm-part.{req.format}"',
        "X-SZM-Source-Revision-Key": source_revision,
    }
    if cacheable:
        headers["X-SZM-Mesh-Cache"] = cache_status
        headers["X-SZM-Mesh-Cache-Limit"] = str(MESH_EXPORT_CACHE.max_bytes)
    # Representation is explicit and follows the builder that actually ran:
    #   exact_brep                  STEP written from an OpenCascade shape
    #   tessellated_from_exact_brep STL tessellated from that exact shape
    #   triangulated_solid_fallback exact-capable definition, mesh fallback used
    #   mesh_native                 definition that only has a mesh builder
    # A mesh-native part on an OCP-enabled host must never claim exact origin.
    headers["X-SZM-Kernel"] = KERNEL
    headers["X-SZM-Geometry-Representation"] = _export_representation_label(req.spec, req.format, representation)
    return Response(content=data, media_type=_MEDIA[req.format], headers=headers)


if STEP_CAPABLE:

    def _cq_build(spec: Spec):  # exact B-Rep build (cadquery)
        try:
            if isinstance(spec, PlateSpec):
                return _rebuild_plate(spec)[0]
            if isinstance(spec, TranslateSpec):
                return _cq_build(spec.spec).translate((spec.x, spec.y, spec.z))
            # A single placed part, not a union or a multi-body mass claim.
            if isinstance(spec, AssemblySpec) and _has_exact_brep_builder(spec):
                item = spec.items[0]
                part = _cq_build(item.spec)
                # Match _item_placement: active Rx, then Ry, then Rz, then T.
                for axis, angle in (((1, 0, 0), item.rx), ((0, 1, 0), item.ry), ((0, 0, 1), item.rz)):
                    if angle:
                        part = part.rotate((0, 0, 0), axis, angle)
                return part.translate((item.x, item.y, item.z))
            if isinstance(spec, ExtrusionSpec):
                _validate_extrusion(spec)
                if spec.suppressed:
                    raise HTTPException(409, "extrusion is suppressed; unsuppress to generate a solid")
                profile = spec.profile
                height = spec.thickness
                if spec.direction == "negative":
                    height = -height
                elif spec.direction == "symmetric":
                    height /= 2
                solid = cq.Workplane("XY").polyline([tuple(p) for p in profile.points]).close()
                for hole in profile.holes:
                    solid = solid.moveTo(*hole.center).circle(hole.radius)
                solid = solid.extrude(height, both=spec.direction == "symmetric")
                _mass_from_brep(solid.val(), None)
                return solid
            if isinstance(spec, BoxSpec):
                return cq.Workplane("XY").box(spec.length, spec.width, spec.height)
            if isinstance(spec, CylinderSpec):
                return (
                    cq.Workplane("XY")
                    .circle(spec.radius)
                    .extrude(spec.height)
                    .translate((0, 0, -spec.height / 2.0))
                )
            if isinstance(spec, SphereSpec):
                return cq.Workplane("XY").sphere(spec.radius)
            if isinstance(spec, TubeSpec):
                return (
                    cq.Workplane("XY")
                    .circle(spec.outer_radius)
                    .circle(spec.inner_radius)
                    .extrude(spec.height)
                    .translate((0, 0, -spec.height / 2.0))
                )
            if isinstance(spec, SketchSpec):
                _require_closed_profile(spec)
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
        if isinstance(spec, (ExtrusionSpec, PlateSpec)):
            if isinstance(spec, ExtrusionSpec):
                _validate_extrusion(spec)
            else:
                PlateHistory.model_validate(spec.history.model_dump(mode="json"))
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


# ---------------------------------------------------------------------------
# Sketch solve (assignment 013: constrained plate sketch in real units)
# ---------------------------------------------------------------------------
# Reuses the tested CAD branch solver (cad_kernel.constraints + sketch model,
# source: b823e123b423079952a4eb6fae13742354306248) for real constraint solving.
# Works without OpenCascade: the solver is pure Python + numpy.

try:
    from cad_kernel.sketch import Sketch as _KernelSketch
    from cad_kernel.errors import ConstraintFailure as _ConstraintFailure, InvalidProfile as _InvalidProfile
    _HAS_KERNEL_SKETCH = True
except Exception:  # noqa: BLE001
    _KernelSketch = None
    _ConstraintFailure = Exception
    _InvalidProfile = Exception
    _HAS_KERNEL_SKETCH = False


class SketchSolveRequest(BaseModel):
    """Accepts either the cad_kernel sketch format or the UI's simple DTO."""
    # cad_kernel format
    name: Optional[str] = None
    units: Optional[str] = None
    points: Optional[Dict[str, Any]] = None
    entities: Optional[List[Dict[str, Any]]] = None
    constraints: Optional[List[Dict[str, Any]]] = None
    parameters: Optional[Dict[str, float]] = None
    anchors: Optional[Dict[str, Any]] = None
    counter: Optional[int] = None
    # UI DTO format
    plane: Optional[Dict[str, Any]] = None
    dimensions: Optional[List[Dict[str, Any]]] = None
    # The desktop sends the model alongside its flat rendering cache.
    model: Optional[Dict[str, Any]] = None
    sketch: Optional[Dict[str, Any]] = None


def _solve_kernel_sketch(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not _HAS_KERNEL_SKETCH:
        raise HTTPException(status_code=503, detail={"code": "kernel_unavailable", "message": "cad_kernel sketch solver not available"})
    sketch = _KernelSketch.from_dict(payload)
    solution = sketch.solve()
    report = sketch.validate_profile()
    # Build flat line entities for the UI extrusion path.
    flat_entities: List[Dict[str, Any]] = []
    eid = 1
    for entity in sketch.entities:
        if entity.construction:
            continue
        if entity.kind == "line":
            a = sketch.point(entity.points[0])
            b = sketch.point(entity.points[1])
            flat_entities.append({"id": eid, "type": "line", "p1": [a[0], a[1]], "p2": [b[0], b[1]]})
            eid += 1
        elif entity.kind == "circle":
            c = sketch.point(entity.points[0])
            r = float(sketch.parameters.get(f"{entity.id}.r", 0.0))
            flat_entities.append({"id": eid, "type": "circle", "p1": [c[0], c[1]], "p2": [c[0] + r, c[1]]})
            eid += 1
        elif entity.kind == "arc":
            c = sketch.point(entity.points[0])
            s = sketch.point(entity.points[1])
            e = sketch.point(entity.points[2])
            flat_entities.append({"id": eid, "type": "arc", "p1": [c[0], c[1]], "p2": [s[0], s[1]], "p3": [e[0], e[1]]})
            eid += 1
    # Dimension summaries (stable references).
    dims = []
    for constraint in sketch.constraints:
        if constraint.kind in ("distance", "radius"):
            dims.append({
                "id": constraint.id,
                "kind": constraint.kind,
                "refs": list(constraint.refs),
                "value": constraint.value,
                "label": getattr(constraint, "label", None),
            })
    return {
        "ok": True,
        "solved": bool(solution.get("converged")),
        "status": solution.get("status"),
        "dof": solution.get("dof"),
        "diagnostics": solution.get("diagnostics", []),
        "conflicting_constraints": solution.get("conflicting_constraints", []),
        "redundant_constraints": solution.get("redundant_constraints", []),
        "max_residual": solution.get("max_residual"),
        "iterations": solution.get("iterations"),
        "solution": solution,
        "profile": report,
        "entities": flat_entities,
        "dimensions": dims,
        "sketch": sketch.to_dict(),
    }


def _solve_ui_dto(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Legacy/simple DTO: no real constraints, return echo with honest DOF."""
    entities = payload.get("entities") or []
    dims = payload.get("dimensions") or []
    # No real constraint model in the simple DTO; report honestly.
    return {
        "ok": True,
        "solved": True,
        "status": "under_constrained" if not dims else "unknown",
        "dof": max(0, len(entities) * 2 - 4),
        "diagnostics": [],
        "conflicting_constraints": [],
        "redundant_constraints": [],
        "entities": entities,
        "dimensions": dims,
    }


@app.post("/api/sketch/solve")
@app.post("/cad/sketch/solve")
def sketch_solve_route(req: SketchSolveRequest):
    payload = req.model_dump(exclude_none=True)
    inner = payload.get("sketch", payload)
    if "model" in req.model_fields_set and req.sketch is not None:
        raise HTTPException(status_code=422, detail="Specify one authoritative sketch model")
    if "model" in inner or "model" in req.model_fields_set:
        # A malformed constrained model must never become a successful
        # unconstrained echo of the editor's cached line segments.
        model = inner.get("model")
        if (not isinstance(model, dict) or not isinstance(model.get("points"), dict)
                or not isinstance(model.get("parameters"), dict)):
            raise HTTPException(status_code=422, detail="Expected a constrained sketch model")
        if any(item.get("units", "mm") != "mm" for item in (payload, inner, model)):
            raise HTTPException(status_code=422, detail="Use millimetres for the constrained editor model")
        payload = model
    elif "sketch" in payload:
        if "points" in inner and ("parameters" in inner or "constraints" in inner):
            payload = inner
        else:
            payload = {**inner, **{k: v for k, v in payload.items() if k != "sketch"}}

    # cad_kernel format?
    if isinstance(payload.get("points"), dict) and ("parameters" in payload or "constraints" in payload):
        try:
            return _solve_kernel_sketch(payload)
        except HTTPException:
            raise
        except _ConstraintFailure as exc:
            return JSONResponse(status_code=422, content=getattr(exc, "to_dict", lambda: {"detail": str(exc)})())
        except _InvalidProfile as exc:
            return JSONResponse(status_code=422, content=getattr(exc, "to_dict", lambda: {"detail": str(exc)})())
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail=f"sketch solve error: {type(exc).__name__}: {exc}") from exc

    # Simple DTO fallback
    return _solve_ui_dto(payload)


# Physical join tolerance for simple line profiles, in millimetres. The
# allowance covers floating point roundoff at the inclusive 0.05 mm boundary.
_JOIN_MM = 0.05 + 1e-12


def _join_corner(a, a_far, b, b_far):
    """Extend adjacent lines to a nearby intersection without moving exact joins."""
    if a == b:
        return a
    ax, ay = a_far[0] - a[0], a_far[1] - a[1]
    bx, by = b_far[0] - b[0], b_far[1] - b[1]
    det = ax * by - ay * bx
    if abs(det) > 1e-12 * math.hypot(ax, ay) * math.hypot(bx, by):
        t = ((b[0] - a[0]) * by - (b[1] - a[1]) * bx) / det
        intersection = (a[0] + t * ax, a[1] + t * ay)
        if max(math.dist(intersection, a), math.dist(intersection, b)) <= _JOIN_MM:
            return intersection
    # Collinear or nearly parallel segments may meet arbitrarily far away.
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def _line_loop_mm(endpoints):
    """Pair adjacent endpoint indices, then walk exactly one simple polygon."""
    if len(endpoints) < 6:
        raise ValueError("Profile needs at least three lines")

    # Buckets limit the search only. Every pair must meet the radial tolerance
    # and have exactly one possible match, regardless of order or grid origin.
    buckets = {}
    partners = {}
    for i, point in enumerate(endpoints):
        x, y = (math.floor(v / (2 * _JOIN_MM)) for v in point)
        for u in (x-1, x, x+1):
            for v in (y-1, y, y+1):
                for j in buckets.get((u, v), ()):
                    if math.dist(point, endpoints[j]) > _JOIN_MM:
                        continue
                    if i // 2 == j // 2 or i in partners or j in partners:
                        raise ValueError("Ambiguous or degenerate profile vertex")
                    partners[i], partners[j] = j, i
        buckets.setdefault((x, y), []).append(i)
    if len(partners) != len(endpoints):
        raise ValueError("Profile has an open vertex")

    # Each consecutive pair is one input segment. Flipping bit 0 walks
    # along that segment. Following its partner crosses to the next one.
    corners = []
    i = 0
    while True:
        j = partners[i]
        a, b = sorted((i, j), key=endpoints.__getitem__)
        corners.append(_join_corner(endpoints[a], endpoints[a ^ 1],
                                    endpoints[b], endpoints[b ^ 1]))
        i = j ^ 1
        if i == 0:
            break
    if len(corners) * 2 != len(endpoints):
        raise ValueError("Expected a single connected profile")
    polygon = Polygon(corners)
    if not polygon.is_valid or not math.isfinite(polygon.area) or polygon.area <= 0:
        raise ValueError("Expected a simple polygon with positive area")
    return corners


def _simple_profile(entities, scale, height_mm):
    """Accept one line loop or one circle. Never discard real geometry."""
    def point_mm(point):
        if (not isinstance(point, list) or len(point) != 2 or
                any(type(value) not in (int, float) for value in point)):
            raise ValueError("Expected two numeric coordinates")
        xy = tuple(float(value) * scale for value in point)
        if not all(math.isfinite(value) for value in xy):
            raise ValueError("Expected finite coordinates")
        return xy

    if not isinstance(entities, list):
        raise ValueError("Expected a list of sketch entities")
    profile = []
    for e in entities:
        if not isinstance(e, dict) or not isinstance(e.get("construction", False), bool):
            raise ValueError("Invalid sketch entity or construction flag")
        if not e.get("construction"):
            profile.append(e)

    if len(profile) == 1 and profile[0].get("type") == "circle":
        circle = profile[0]
        radius = math.dist(point_mm(circle.get("p1")), point_mm(circle.get("p2")))
        if not math.isfinite(radius) or radius <= 0:
            raise ValueError("Circle radius must be finite and positive")
        return CylinderSpec(radius=radius, height=height_mm)
    if any(e.get("type") != "line" for e in profile):
        raise ValueError("Only one line loop or one circle is supported")
    endpoints = [point_mm(e.get(key)) for e in profile for key in ("p1", "p2")]
    return SketchSpec(points=_line_loop_mm(endpoints), height=height_mm)


def _constrained_profile_mm(sketch, scale):
    """Make a transient solver input. The kernel and its tolerances use mm."""
    def length(value):
        if type(value) not in (int, float) or not math.isfinite(value * scale):
            raise ValueError("Expected a finite sketch length")
        return value * scale

    # Sketch.from_dict coerces flags to bool and the flattening step only
    # handles these three entity types. Reject anything that would disappear.
    for entity in sketch.get("entities", []):
        if not isinstance(entity.get("construction", False), bool):
            raise ValueError("Invalid construction flag")
        if entity.get("kind") not in ("line", "circle", "arc"):
            raise ValueError("Unsupported constrained entity")

    return {
        **sketch, "units": "mm",
        "points": {key: {**p, "x": length(p["x"]), "y": length(p["y"])}
                   for key, p in sketch["points"].items()},
        "parameters": {key: length(v) if key.endswith((".x", ".y", ".r")) else v
                       for key, v in sketch.get("parameters", {}).items()},
        "anchors": {key: [length(x), length(y)]
                    for key, (x, y) in sketch.get("anchors", {}).items()},
        "constraints": [
            {**c, "value": length(c["value"])}
            if c.get("kind") in ("distance", "radius") and c.get("value") is not None else c
            for c in sketch.get("constraints", [])
        ],
    }


def _sketch_extrusion_distance_mm(payload: Dict[str, Any]) -> float:
    """Normalize the sketch endpoint's explicit depth contract to millimetres.

    For backwards compatibility, a bare ``distance`` (and the historical
    omitted-distance default) is metres. Millimetre callers must send
    ``distance_unit: "mm"``; magnitude is never used to guess a unit.
    """
    distance_unit = payload.get("distance_unit", "m")
    if distance_unit not in ("m", "mm"):
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_distance_unit", "message": "distance_unit must be 'm' or 'mm'"},
        )
    raw_distance = payload.get("distance", 0.01)
    if isinstance(raw_distance, bool) or isinstance(raw_distance, str):
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_extrusion_distance", "message": "distance must be a finite positive number"},
        )
    try:
        distance = float(raw_distance)
    except (TypeError, ValueError, OverflowError) as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_extrusion_distance", "message": "distance must be a finite positive number"},
        ) from exc
    if not math.isfinite(distance) or distance <= 0.0:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_extrusion_distance", "message": "distance must be a finite positive number"},
        )
    distance_mm = distance * 1000.0 if distance_unit == "m" else distance
    if not math.isfinite(distance_mm) or distance_mm <= 0.0:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_extrusion_distance", "message": "normalized depth must be finite and positive"},
        )
    return distance_mm


@app.post("/api/sketch/extrude")
@app.post("/cad/sketch/extrude")
def sketch_extrude_route(req: Dict[str, Any] = Body(...)):
    """Solve then extrude a sketch. Bare depth values are metres; use
    ``distance_unit: "mm"`` for explicit millimetre depths.

    For constrained sketches this uses the cad_kernel solver to get the
    solved profile, then extrudes via the existing manifold/trimesh path.
    """
    payload = req
    sketch = payload.get("sketch", payload)
    distance_mm = _sketch_extrusion_distance_mm(payload)

    if not isinstance(sketch, dict):
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_sketch_profile", "message": "Expected a sketch object"},
        )
    # A nested constrained model is authoritative. The editor's flat entities
    # are a rendering cache. Conflicting unit tags cannot describe one model.
    outer = sketch
    if "model" in outer:
        sketch = outer["model"]
        if not isinstance(sketch, dict) or not isinstance(sketch.get("points"), dict):
            raise HTTPException(status_code=422, detail={
                "code": "invalid_sketch_profile", "message": "Expected a constrained model",
            })
    units = sketch.get("units", outer.get("units", "mm"))
    if units not in ("mm", "m") or outer.get("units", units) != units:
        raise HTTPException(status_code=422, detail={
            "code": "invalid_sketch_units", "message": "Use matching 'm' or 'mm' sketch units",
        })
    scale = 1000.0 if units == "m" else 1.0
    entities = sketch.get("entities")
    metadata = {}
    try:
        if isinstance(sketch.get("points"), dict):
            solved = _solve_kernel_sketch(_constrained_profile_mm(sketch, scale))
            if not solved.get("solved"):
                raise ValueError("The sketch constraints did not converge")
            if not solved["profile"]["valid"]:
                raise ValueError("The solved sketch has an invalid or open profile")
            metadata = {"solved": True, "status": solved.get("status"), "dof": solved.get("dof")}
            entities = solved["entities"]
            scale = 1.0  # Already normalized before solving.
        spec = _simple_profile(entities, scale, distance_mm)
    except HTTPException:
        raise
    except (KeyError, IndexError, AttributeError, TypeError, ValueError, ArithmeticError,
            _ConstraintFailure, _InvalidProfile) as exc:
        raise HTTPException(status_code=422, detail={
            "code": "invalid_sketch_profile",
            "message": str(exc) if isinstance(exc, ValueError) else "Invalid sketch data",
        }) from exc
    mesh = _build(spec)
    props = _mass_from_mesh(mesh, None)
    return {
        "ok": True, **metadata, "volume_m3": props["volume_mm3"] / 1e9,
        "vertex_count": int(len(mesh.vertices)), "face_count": int(len(mesh.faces)),
    }


@app.post("/cad/dxf/import")
def dxf_import_route(req: DxfImportRequest):
    """Parse DXF text → largest closed polyline = sketch outline, inner loops/circles = holes."""
    try:
        import ezdxf
    except ImportError:
        raise HTTPException(status_code=501, detail="ezdxf not installed")
    # Untrusted input boundary (see docs/security/PROJECT_FILE_SECURITY.md):
    # bound the payload, reject embedded executables and external references
    # before the parser sees the document.
    try:
        validate_dxf_text(req.content)
    except UntrustedInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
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
