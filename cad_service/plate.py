"""A centre datum and one through hole on the receiver's extrusion feature.

Adapted from SZM Forge #37 (a9474cdc, ``cad_service/plate.py``), which in turn
adapted b823e123b423079952a4eb6fae13742354306248:
``cad_kernel/document.py`` (feature inputs, recompute order and blocked
states) and ``cad_kernel/operations.py`` (through cutter). No second document
or shape store is introduced: a plate is one document in
``cad_service.documents`` (schema v3), and the plate's base feature is the
receiver's own ``ExtrusionSpec`` — serialized read-only inside ``PlateSpec`` —
whose stable ``feature_id`` the datum and hole reference.

The datum is resolved at build time as the intersection of the *current*
solid's bounding-box midplanes, never as a frozen sketch point, so a centred
hole follows the design when the plate dimensions change. Deleting the
supporting datum leaves the hole with an unresolved reference on purpose:
``report()`` flags it ``needs_repair``, the document is saved in that state,
and every derived product refuses to build until the datum is restored.
"""
from __future__ import annotations

import math
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, StrictBool, model_validator
from shapely.geometry import Polygon

FeatureId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_:-]{1,64}$")]


class CenterDatum(BaseModel, extra="forbid"):
    kind: Literal["center_datum"]
    id: FeatureId
    inputs: tuple[FeatureId]  # the extrusion feature this datum is attached to


class ThroughHole(BaseModel, extra="forbid"):
    kind: Literal["hole"]
    id: FeatureId
    inputs: tuple[FeatureId, FeatureId]  # target extrusion, supporting datum
    diameter_mm: float = Field(gt=0, allow_inf_nan=False, strict=True)
    extent: Literal["through_all"]
    suppressed: StrictBool = False


PlateFeature = Annotated[CenterDatum | ThroughHole, Field(discriminator="kind")]


class PlateHistory(BaseModel, extra="forbid"):
    extrusion_id: FeatureId
    features: list[PlateFeature] = Field(max_length=2)

    @model_validator(mode="after")
    def check_graph(self):
        kinds = {self.extrusion_id: "extrusion"}
        for feature in self.features:
            if feature.id in kinds:
                raise ValueError(f"duplicate feature ID: {feature.id}")
            if feature.kind in kinds.values():
                raise ValueError(f"only one {feature.kind} per plate is supported")
            kinds[feature.id] = feature.kind
        for feature in self.recompute_order():
            for ref, expected in zip(feature.inputs, ("extrusion", "center_datum")):
                if ref in kinds and kinds[ref] != expected:
                    raise ValueError(f"{feature.id}: expected {expected}, got {kinds[ref]} {ref}")
        return self

    def recompute_order(self) -> list[PlateFeature]:
        """Visit inputs first, independent of serialization order. Missing inputs stay repairable."""
        by_id = {f.id: f for f in self.features}
        order = []
        state = {}

        def visit(feature_id):
            if feature_id not in by_id or state.get(feature_id) == 2:
                return  # extrusion root or absent reference (reported below)
            if state.get(feature_id) == 1:
                raise ValueError(f"feature dependency cycle at {feature_id}")
            state[feature_id] = 1
            feature = by_id[feature_id]
            for input_id in feature.inputs:
                visit(input_id)
            state[feature_id] = 2
            order.append(feature)

        for feature in self.features:
            visit(feature.id)
        return order

    def report(self) -> dict:
        """Structural states, not a claim that the geometry has been measured."""
        rows = [{"id": self.extrusion_id, "kind": "extrusion", "inputs": [], "status": "ready"}]
        known = {self.extrusion_id, *(f.id for f in self.features)}
        failed = set()
        for feature in self.recompute_order():
            row = {"id": feature.id, "kind": feature.kind, "inputs": list(feature.inputs), "status": "ready"}
            missing = [ref for ref in feature.inputs if ref not in known]
            blocked = [ref for ref in feature.inputs if ref in failed]
            if missing or blocked:
                failed.add(feature.id)
                row.update(status="needs_repair" if missing else "skipped", blocked_by=missing + blocked)
            elif isinstance(feature, ThroughHole) and feature.suppressed:
                row["status"] = "suppressed"
            rows.append(row)
        return {"needs_repair": bool(failed), "features": rows}

    def active_hole(self) -> ThroughHole | None:
        return next((f for f in self.features if isinstance(f, ThroughHole) and not f.suppressed), None)

    def validate_profile(self, points: list[list[float]]) -> None:
        profile = Polygon(points)
        if (not profile.is_valid or profile.area <= 0 or len(profile.exterior.coords) != 5
                or not profile.equals(profile.envelope)):
            raise ValueError("plate needs an axis-aligned rectangular sketch")
        x0, y0, x1, y1 = profile.bounds
        hole = self.active_hole()
        if hole and hole.diameter_mm >= min(x1 - x0, y1 - y0):
            raise ValueError(f"{hole.id}: hole diameter must leave material on every side")

    def apply(self, solid, cq):
        report = self.report()
        if report["needs_repair"]:
            raise HTTPException(422, detail={"code": "missing_feature_reference", **report})

        bounds = solid.val().BoundingBox()
        centers = {}
        for feature in self.recompute_order():
            if isinstance(feature, CenterDatum):
                # Intersection of the current solid's midplanes, not a frozen sketch point.
                centers[feature.id] = bounds.center
            elif not feature.suppressed:
                center = centers[feature.inputs[1]]
                length = 2 * max(bounds.xlen, bounds.ylen, bounds.zlen) + 10.0
                start = (center.x, center.y, center.z - length / 2)
                cutter = cq.Solid.makeCylinder(feature.diameter_mm / 2, length, start)
                solid = solid.cut(cutter)
        shape = solid.val()
        if shape.isNull() or not shape.isValid() or len(shape.Solids()) != 1:
            raise ValueError("plate did not produce one valid solid")
        return solid

    def measure_bore(self, shape) -> dict | None:
        """Reselect the unique cylindrical wall by owner and role, never a face index."""
        hole = self.active_hole()
        if not hole:
            return None
        from OCP.BRepAdaptor import BRepAdaptor_Surface

        walls = [face for face in shape.Faces() if face.geomType() == "CYLINDER"]
        if len(walls) != 1:
            raise ValueError(f"{hole.id}: could not uniquely resolve the bore wall")
        cylinder = BRepAdaptor_Surface(walls[0].wrapped).Cylinder()
        origin = cylinder.Location()
        wall = walls[0].BoundingBox()
        bounds = shape.BoundingBox()
        actual = (origin.X(), origin.Y(), cylinder.Radius() * 2, wall.zmin, wall.zmax)
        expected = (bounds.center.x, bounds.center.y, hole.diameter_mm, bounds.zmin, bounds.zmax)
        if not all(math.isclose(a, b, rel_tol=0, abs_tol=1e-6) for a, b in zip(actual, expected)):
            raise ValueError(f"{hole.id}: bore wall does not match the centered through cut")
        return {
            "feature_id": hole.id,
            "face_ref": f"{hole.id}/wall",
            "diameter_mm": actual[2],
            "center_mm": [origin.X(), origin.Y(), wall.center.z],
            "z_range_mm": [wall.zmin, wall.zmax],
        }
