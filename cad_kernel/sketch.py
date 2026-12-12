"""2D sketch model, profile validation and OCCT wire/face construction.

Work package 4 (sketch tools) and 5 (constraints) of Plan 02 live here: the
sketch owns its parameters, entities (line, arc, circle), construction geometry
and constraints; :mod:`cad_kernel.constraints` solves them, and this module turns
a closed profile into the exact planar face that feature operations extrude.

Profiles are in the XY plane, millimetres, Z = 0. A profile that cannot become a
face raises :class:`~cad_kernel.errors.InvalidProfile` with a list of concrete
diagnostics (open endpoints, degenerate segments, self intersections), which is
what the acceptance criteria require instead of a generic kernel exception.
"""

from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# OCCT is optional for the sketch model/solver (solve/serialize do not need it).
# The face/wire builders call into OCCT lazily so importing this module works
# even when OCP is not installed.
class _LazyOcct:
    _real = None
    _failed = None

    def _load(self):
        if self._real is not None:
            return self._real
        if self._failed is not None:
            raise self._failed
        try:
            import importlib
            _real = importlib.import_module('.occt', __package__)
            self._real = _real
            return _real
        except Exception as exc:
            from .errors import KernelUnavailable
            err = KernelUnavailable(
                f"OpenCascade (OCP) is not available: {exc}",
                diagnostics=[str(exc)],
            )
            self._failed = err
            raise err

    def __getattr__(self, name):
        return getattr(self._load(), name)


occt = _LazyOcct()
from .errors import ConstraintFailure, InvalidProfile

COINCIDENCE_TOLERANCE = 1e-6  # mm, also used when chaining wires


@dataclass
class Point:
    id: str
    x: float
    y: float


@dataclass
class Entity:
    id: str
    kind: str  # "line" | "arc" | "circle"
    points: List[str]
    construction: bool = False


@dataclass
class Constraint:
    id: str
    kind: str
    refs: List[str]
    value: Optional[float] = None


@dataclass
class Sketch:
    name: str = "Sketch"
    units: str = "mm"
    points: Dict[str, Point] = field(default_factory=dict)
    entities: List[Entity] = field(default_factory=list)
    constraints: List[Constraint] = field(default_factory=list)
    parameters: Dict[str, float] = field(default_factory=dict)
    anchors: Dict[str, Tuple[float, float]] = field(default_factory=dict)
    _counter: int = 0

    # -- construction -----------------------------------------------------

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}{self._counter}"

    def add_point(self, x: float, y: float, fixed: bool = False, name: Optional[str] = None) -> str:
        point_id = name or self._next_id("p")
        if point_id in self.points:
            raise ConstraintFailure(f"point id '{point_id}' already exists")
        self.points[point_id] = Point(point_id, float(x), float(y))
        self.parameters[f"{point_id}.x"] = float(x)
        self.parameters[f"{point_id}.y"] = float(y)
        if fixed:
            self.anchors[point_id] = (float(x), float(y))
        return point_id

    def add_line(self, start: str, end: str, construction: bool = False) -> str:
        entity_id = self._next_id("l")
        self.entities.append(Entity(entity_id, "line", [start, end], construction))
        return entity_id

    def add_circle(self, centre: str, radius: float, construction: bool = False) -> str:
        entity_id = self._next_id("c")
        self.entities.append(Entity(entity_id, "circle", [centre], construction))
        self.parameters[f"{entity_id}.r"] = float(radius)
        return entity_id

    def add_arc(self, centre: str, start: str, end: str, radius: Optional[float] = None,
                construction: bool = False) -> str:
        entity_id = self._next_id("a")
        self.entities.append(Entity(entity_id, "arc", [centre, start, end], construction))
        centre_point = self.points[centre]
        start_point = self.points[start]
        if radius is None:
            radius = math.hypot(start_point.x - centre_point.x, start_point.y - centre_point.y)
        if radius <= 0:
            raise InvalidProfile(f"arc {entity_id} radius must be > 0")
        self.parameters[f"{entity_id}.r"] = float(radius)
        return entity_id

    def add_rectangle(self, width: float, height: float, origin: Tuple[float, float] = (0.0, 0.0),
                      constraint_mode: str = "solve") -> Dict[str, Any]:
        """Add a rectangle; returns its point/line/constraint ids.

        ``constraint_mode``: ``"solve"`` adds horizontal/vertical constraints plus
        width/height dimensions and a fixed corner (fully constrained);
        ``"fixed"`` fixes all four corners and adds no constraints.
        """

        if width <= 0 or height <= 0:
            raise InvalidProfile("rectangle width and height must be > 0")
        ox, oy = origin
        if constraint_mode == "fixed":
            p0 = self.add_point(ox, oy, fixed=True)
            p1 = self.add_point(ox + width, oy, fixed=True)
            p2 = self.add_point(ox + width, oy + height, fixed=True)
            p3 = self.add_point(ox, oy + height, fixed=True)
        else:
            p0 = self.add_point(ox, oy, fixed=True)
            p1 = self.add_point(ox + width, oy)
            p2 = self.add_point(ox + width, oy + height)
            p3 = self.add_point(ox, oy + height)
        bottom = self.add_line(p0, p1)
        right = self.add_line(p1, p2)
        top = self.add_line(p2, p3)
        left = self.add_line(p3, p0)
        result = {"points": [p0, p1, p2, p3], "lines": [bottom, right, top, left], "constraints": []}
        if constraint_mode == "solve":
            self.add_constraint("horizontal", [bottom])
            self.add_constraint("vertical", [right])
            self.add_constraint("horizontal", [top])
            self.add_constraint("vertical", [left])
            width_constraint = self.add_constraint("distance", [p0, p1], value=width)
            height_constraint = self.add_constraint("distance", [p1, p2], value=height)
            result["constraints"] = [width_constraint, height_constraint]
        return result

    def add_polygon(self, sides: int, centre: Tuple[float, float], radius: float,
                    rotation_deg: float = 0.0) -> Dict[str, Any]:
        if sides < 3:
            raise InvalidProfile("polygon needs at least 3 sides")
        if radius <= 0:
            raise InvalidProfile("polygon radius must be > 0")
        point_ids: List[str] = []
        for index in range(sides):
            angle = math.radians(rotation_deg) + 2.0 * math.pi * index / sides
            point_ids.append(self.add_point(centre[0] + radius * math.cos(angle),
                                            centre[1] + radius * math.sin(angle)))
        lines = [self.add_line(point_ids[index], point_ids[(index + 1) % sides]) for index in range(sides)]
        return {"points": point_ids, "lines": lines}

    def add_constraint(self, kind: str, refs: Sequence[str], value: Optional[float] = None) -> str:
        constraint_id = self._next_id("k")
        self.constraints.append(Constraint(constraint_id, kind, list(refs), value))
        return constraint_id

    def remove_constraint(self, constraint_id: str) -> None:
        before = len(self.constraints)
        self.constraints = [c for c in self.constraints if c.id != constraint_id]
        if len(self.constraints) == before:
            raise ConstraintFailure(f"unknown constraint '{constraint_id}'")

    # -- parameter access -------------------------------------------------

    def point_keys(self, point_id: str) -> Tuple[str, str]:
        return f"{point_id}.x", f"{point_id}.y"

    def radius_key(self, entity_id: str) -> str:
        return f"{entity_id}.r"

    def entity(self, entity_id: str) -> Entity:
        for entity in self.entities:
            if entity.id == entity_id:
                return entity
        raise ConstraintFailure(f"unknown sketch entity '{entity_id}'")

    def free_parameter_names(self) -> List[str]:
        names: List[str] = []
        for point_id in self.points:
            if point_id in self.anchors:
                continue
            names.extend(self.point_keys(point_id))
        for entity in self.entities:
            if entity.kind in ("circle", "arc"):
                names.append(self.radius_key(entity.id))
        return names

    def point(self, point_id: str) -> Tuple[float, float]:
        return self.parameters[f"{point_id}.x"], self.parameters[f"{point_id}.y"]

    def radius_of(self, entity: Entity) -> float:
        return float(self.parameters[self.radius_key(entity.id)])

    # -- solving ----------------------------------------------------------

    def solve(self) -> Dict[str, Any]:
        from . import constraints as solver

        equations = solver.build_equations(self)
        internal = self._arc_consistency_equations()
        saved = self.constraints
        try:
            if internal:
                # internal arc equations are evaluated through throw-away constraints
                self.constraints = saved + internal
            result = solver.solve(self)
        finally:
            self.constraints = saved
        payload = result.to_dict()
        payload["internal_equations"] = len(self._arc_consistency_equations())
        payload["user_equations"] = len(equations)
        return payload

    def _arc_consistency_equations(self) -> List[Constraint]:
        equations: List[Constraint] = []
        for entity in self.entities:
            if entity.kind != "arc":
                continue
            centre, start, end = entity.points
            radius = self.radius_of(entity)
            equations.append(Constraint(f"{entity.id}_start", "distance", [centre, start], value=radius))
            equations.append(Constraint(f"{entity.id}_end", "distance", [centre, end], value=radius))
        return equations

    # -- validation / geometry -------------------------------------------

    def validate_profile(self) -> Dict[str, Any]:
        """Return actionable profile diagnostics without touching OCCT."""

        issues: List[str] = []
        if not self.entities:
            issues.append("sketch has no entities")
        for entity in self.entities:
            if entity.construction:
                continue
            if entity.kind == "line":
                a, b = (self.point(pid) for pid in entity.points)
                if math.hypot(b[0] - a[0], b[1] - a[1]) < COINCIDENCE_TOLERANCE:
                    issues.append(f"{entity.id}: line is degenerate (length < {COINCIDENCE_TOLERANCE} mm)")
            elif entity.kind in ("circle", "arc"):
                if self.radius_of(entity) <= COINCIDENCE_TOLERANCE:
                    issues.append(f"{entity.id}: radius must be > {COINCIDENCE_TOLERANCE} mm")
            if entity.kind == "arc":
                centre, start, end = entity.points
                radius = self.radius_of(entity)
                for endpoint in (start, end):
                    distance = math.hypot(self.point(endpoint)[0] - self.point(centre)[0],
                                          self.point(endpoint)[1] - self.point(centre)[1])
                    if abs(distance - radius) > 1e-4:
                        issues.append(
                            f"{entity.id}: endpoint {endpoint} is {distance:.6f} mm from the centre, "
                            f"expected radius {radius:.6f} mm"
                        )
        chains = self._chains()
        for point_id in chains["open_endpoints"]:
            x, y = self.point(point_id)
            issues.append(
                f"open profile: endpoint {point_id} at ({x:.4f}, {y:.4f}) mm is not connected to another edge"
            )
        for first, second in self._self_intersections():
            issues.append(f"self intersection between {first} and {second}")
        if not issues and not chains["closed"]:
            issues.append("profile is not a closed loop")
        return {
            "valid": not issues,
            "issues": issues,
            "open_endpoints": chains["open_endpoints"],
            "closed": chains["closed"],
            "entity_count": len([e for e in self.entities if not e.construction]),
        }

    def _segments(self) -> List[Tuple[str, Tuple[float, float], Tuple[float, float]]]:
        segments = []
        for entity in self.entities:
            if entity.construction or entity.kind != "line":
                continue
            segments.append((entity.id, self.point(entity.points[0]), self.point(entity.points[1])))
        return segments

    def _self_intersections(self) -> List[Tuple[str, str]]:
        segments = self._segments()
        hits: List[Tuple[str, str]] = []
        for i in range(len(segments)):
            for j in range(i + 1, len(segments)):
                first_id, a1, a2 = segments[i]
                second_id, b1, b2 = segments[j]
                if {first_id, second_id} and _shares_endpoint(a1, a2, b1, b2):
                    continue
                if _segments_intersect(a1, a2, b1, b2):
                    hits.append((first_id, second_id))
        return hits

    def _chains(self) -> Dict[str, Any]:
        """Report open endpoints and loop closure for the profile entities."""

        chains = [entity for entity in self.entities if not entity.construction]
        if not chains:
            return {"open_endpoints": [], "closed": False}
        if all(entity.kind == "circle" for entity in chains):
            return {"open_endpoints": [], "closed": len(chains) >= 1}

        endpoints: List[Tuple[str, Optional[str], Optional[str]]] = []
        for entity in chains:
            if entity.kind == "line":
                endpoints.append((entity.id, entity.points[0], entity.points[1]))
            elif entity.kind == "arc":
                endpoints.append((entity.id, entity.points[1], entity.points[2]))
            else:  # a circle inside a chain profile cannot be chained
                endpoints.append((entity.id, None, None))

        ids = [point_id for _, start, end in endpoints for point_id in (start, end) if point_id is not None]
        groups = _merge_coincident({point_id: self.point(point_id) for point_id in ids})
        usage: Dict[int, int] = {}
        for point_id in ids:
            usage[groups[point_id]] = usage.get(groups[point_id], 0) + 1

        open_groups = {group for group, count in usage.items() if count % 2 == 1}
        open_endpoints: List[str] = []
        for point_id in ids:
            if groups[point_id] in open_groups and point_id not in open_endpoints:
                open_endpoints.append(point_id)
        return {"open_endpoints": open_endpoints, "closed": not open_groups}

    # -- OCCT conversion --------------------------------------------------

    def to_wire(self) -> Any:
        """Build an OCCT wire; raises :class:`InvalidProfile` when impossible."""

        occt.require_occt()
        report = self.validate_profile()
        if not report["valid"]:
            raise InvalidProfile("sketch profile is not a valid closed profile",
                                 diagnostics=report["issues"])
        bapi = occt._ocp("OCP.BRepBuilderAPI")
        gp = occt._ocp("OCP.gp")
        edges = self._ordered_edges(gp, bapi)
        wire_builder = bapi.BRepBuilderAPI_MakeWire()
        for edge in edges:
            wire_builder.Add(edge)
        if not wire_builder.IsDone():
            raise InvalidProfile("OCCT could not connect the sketch edges into a wire",
                                 diagnostics=report["issues"] or ["edges are not contiguous"])
        wire = wire_builder.Wire()
        if not wire.Closed():
            raise InvalidProfile("wire is not closed", diagnostics=report["issues"])
        return wire

    def _ordered_edges(self, gp: Any, bapi: Any) -> List[Any]:
        # circles are only valid as the sole loop of the profile
        circles = [e for e in self.entities if e.kind == "circle" and not e.construction]
        others = [e for e in self.entities if e.kind != "circle" and not e.construction]
        if circles and others:
            raise InvalidProfile(
                "mixed circle and chain entities in one profile",
                diagnostics=["extract inner islands as separate profiles (holes) instead"],
            )
        if circles:
            return [self._circle_edge(circles[0], gp, bapi)]
        ordered = self._chain_entities(others)
        return [self._entity_edge(entity, gp, bapi) for entity in ordered]

    def _chain_entities(self, entities: Sequence[Entity]) -> List[Entity]:
        remaining = list(entities)
        if not remaining:
            raise InvalidProfile("profile has no non-construction entities")
        ordered = [remaining.pop(0)]
        while remaining:
            last = ordered[-1]
            end_point = last.points[1] if last.kind == "line" else last.points[2]
            end_xy = self.point(end_point)
            match_index = None
            for index, candidate in enumerate(remaining):
                start_point = candidate.points[0] if candidate.kind == "line" else candidate.points[1]
                start_xy = self.point(start_point)
                if start_point == end_point or math.hypot(start_xy[0] - end_xy[0],
                                                          start_xy[1] - end_xy[1]) <= COINCIDENCE_TOLERANCE:
                    match_index = index
                    break
            if match_index is None:
                x, y = end_xy
                raise InvalidProfile(
                    "profile chain is broken",
                    diagnostics=[f"no edge continues from endpoint {end_point} at ({x:.4f}, {y:.4f}) mm"],
                )
            ordered.append(remaining.pop(match_index))
        return ordered

    def _entity_edge(self, entity: Entity, gp: Any, bapi: Any) -> Any:
        if entity.kind == "line":
            a = self.point(entity.points[0])
            b = self.point(entity.points[1])
            builder = bapi.BRepBuilderAPI_MakeEdge(gp.gp_Pnt(a[0], a[1], 0.0), gp.gp_Pnt(b[0], b[1], 0.0))
            if not builder.IsDone():
                raise InvalidProfile(f"edge {entity.id} could not be created")
            return builder.Edge()
        if entity.kind == "arc":
            centre = self.point(entity.points[0])
            start = self.point(entity.points[1])
            end = self.point(entity.points[2])
            radius = self.radius_of(entity)
            start_angle = math.atan2(start[1] - centre[1], start[0] - centre[0])
            end_angle = math.atan2(end[1] - centre[1], end[0] - centre[0])
            circle = gp.gp_Circ(gp.gp_Ax2(gp.gp_Pnt(centre[0], centre[1], 0.0), gp.gp_Dir(0, 0, 1)), radius)
            # CCW sweep from start to end, never a zero-length arc
            sweep = (end_angle - start_angle) % (2 * math.pi)
            if sweep < 1e-9:
                sweep = 2 * math.pi
            builder = bapi.BRepBuilderAPI_MakeEdge(circle, start_angle, start_angle + sweep)
            if not builder.IsDone():
                raise InvalidProfile(f"arc {entity.id} could not be created")
            return builder.Edge()
        raise InvalidProfile(f"unsupported entity kind '{entity.kind}'")

    def _circle_edge(self, entity: Entity, gp: Any, bapi: Any) -> Any:
        centre = self.point(entity.points[0])
        circle = gp.gp_Circ(gp.gp_Ax2(gp.gp_Pnt(centre[0], centre[1], 0.0), gp.gp_Dir(0, 0, 1)),
                            self.radius_of(entity))
        builder = bapi.BRepBuilderAPI_MakeEdge(circle)
        if not builder.IsDone():
            raise InvalidProfile(f"circle {entity.id} could not be created")
        return builder.Edge()

    def to_face(self) -> Any:
        """Build the planar face used as a feature input."""

        occt.require_occt()
        bapi = occt._ocp("OCP.BRepBuilderAPI")
        wire = self.to_wire()
        face_builder = bapi.BRepBuilderAPI_MakeFace(wire, True)
        if not face_builder.IsDone():
            raise InvalidProfile("OCCT could not build a face from the profile",
                                 diagnostics=self.validate_profile()["issues"])
        face = face_builder.Face()
        from . import properties

        area = properties.surface_area(face)
        if area <= 1e-9:
            raise InvalidProfile("profile encloses zero area", diagnostics=["check for collinear edges"])
        check = occt.check_shape(face)
        if not check["valid"]:
            raise InvalidProfile("profile face failed BRepCheck", diagnostics=check.get("defects", []))
        return face

    # -- persistence ------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "units": self.units,
            "points": {pid: dataclasses.asdict(point) for pid, point in self.points.items()},
            "entities": [dataclasses.asdict(entity) for entity in self.entities],
            "constraints": [dataclasses.asdict(constraint) for constraint in self.constraints],
            "parameters": dict(self.parameters),
            "anchors": {pid: list(xy) for pid, xy in self.anchors.items()},
            "counter": self._counter,
        }

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "Sketch":
        sketch = cls(name=payload.get("name", "Sketch"), units=payload.get("units", "mm"))
        for point_id, point in payload.get("points", {}).items():
            sketch.points[point_id] = Point(point_id, float(point["x"]), float(point["y"]))
        sketch.entities = [Entity(item["id"], item["kind"], list(item["points"]), bool(item.get("construction", False)))
                           for item in payload.get("entities", [])]
        sketch.constraints = [Constraint(item["id"], item["kind"], list(item["refs"]), item.get("value"))
                              for item in payload.get("constraints", [])]
        sketch.parameters = {key: float(value) for key, value in payload.get("parameters", {}).items()}
        sketch.anchors = {pid: (float(xy[0]), float(xy[1])) for pid, xy in payload.get("anchors", {}).items()}
        sketch._counter = int(payload.get("counter", 0))
        return sketch


# ---------------------------------------------------------------------------
# 2D helpers
# ---------------------------------------------------------------------------


def _merge_coincident(points: Dict[str, Tuple[float, float]]) -> Dict[str, int]:
    """Group point ids that share a location within tolerance."""

    groups: Dict[str, int] = {}
    representatives: List[Tuple[float, float]] = []
    for point_id, xy in points.items():
        for index, representative in enumerate(representatives):
            if math.hypot(xy[0] - representative[0], xy[1] - representative[1]) <= COINCIDENCE_TOLERANCE:
                groups[point_id] = index
                break
        else:
            groups[point_id] = len(representatives)
            representatives.append(xy)
    return groups


def _shares_endpoint(a1: Tuple[float, float], a2: Tuple[float, float],
                     b1: Tuple[float, float], b2: Tuple[float, float]) -> bool:
    for first in (a1, a2):
        for second in (b1, b2):
            if math.hypot(first[0] - second[0], first[1] - second[1]) <= COINCIDENCE_TOLERANCE:
                return True
    return False


def _segments_intersect(a1: Tuple[float, float], a2: Tuple[float, float],
                        b1: Tuple[float, float], b2: Tuple[float, float]) -> bool:
    def orientation(p: Tuple[float, float], q: Tuple[float, float], r: Tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def on_segment(p: Tuple[float, float], q: Tuple[float, float], r: Tuple[float, float]) -> bool:
        return (min(p[0], r[0]) - 1e-9 <= q[0] <= max(p[0], r[0]) + 1e-9
                and min(p[1], r[1]) - 1e-9 <= q[1] <= max(p[1], r[1]) + 1e-9)

    d1 = orientation(b1, b2, a1)
    d2 = orientation(b1, b2, a2)
    d3 = orientation(a1, a2, b1)
    d4 = orientation(a1, a2, b2)
    if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
        return True
    return ((abs(d1) < 1e-12 and on_segment(b1, a1, b2)) or (abs(d2) < 1e-12 and on_segment(b1, a2, b2))
            or (abs(d3) < 1e-12 and on_segment(a1, b1, a2)) or (abs(d4) < 1e-12 and on_segment(a1, b2, a2)))
