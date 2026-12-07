"""Modelling operations on OCCT shapes.

Every operation validates its result with ``BRepCheck`` and raises
:class:`~cad_kernel.errors.GeometryFailure` /
:class:`~cad_kernel.errors.TopologyFailure` with actionable diagnostics instead
of returning a broken body.  Selection inputs (fillet edges, shell openings) use
the deterministic 1-based ordering of :mod:`cad_kernel.tessellate`, so the ids
the UI picks are the ids the kernel consumes.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import occt
from .errors import GeometryFailure, InvalidProfile, TopologyFailure, UnknownFeature
from .properties import assert_solid, volume as shape_volume


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


def _sorted_subshapes(shape: Any, kind: str) -> List[Any]:
    signature_fn = occt.face_signature if kind == "face" else occt.edge_signature
    keyed = [(signature_fn(sub), sub) for sub in occt.iter_subshapes(shape, kind)]
    keyed.sort(key=lambda item: occt.signature_key(item[0]))
    return [sub for _, sub in keyed]


def _matches(signature: Dict[str, Any], where: Dict[str, Any]) -> bool:
    for key, expected in where.items():
        if key in ("type", "surface"):
            if signature.get("type") != expected:
                return False
        elif key in signature:
            if not isinstance(expected, (list, tuple)):
                expected = [expected, expected]
            low, high = expected
            actual = float(signature[key]) if not isinstance(signature[key], list) else None
            if actual is None:
                # vector signature field: compare elementwise range
                if not all(low <= value <= high for value in signature[key]):
                    return False
            elif not (low - 1e-9 <= actual <= high + 1e-9):
                return False
        else:
            raise GeometryFailure(f"unknown selector field '{key}'", diagnostics=sorted(signature.keys()))
    return True


def select(shape: Any, kind: str, ids: Optional[Sequence[int]] = None,
           where: Optional[Dict[str, Any]] = None) -> List[Any]:
    """Select faces/edges by 1-based id and/or signature predicate."""

    subs = _sorted_subshapes(shape, kind)
    signature_fn = occt.face_signature if kind == "face" else occt.edge_signature
    chosen: List[Any] = []
    if ids is not None:
        for identifier in ids:
            if identifier < 1 or identifier > len(subs):
                raise GeometryFailure(
                    f"{kind} id {identifier} out of range",
                    diagnostics=[f"{kind}s available: 1..{len(subs)}"],
                    context={"kind": kind, "requested": list(ids)},
                )
            chosen.append(subs[identifier - 1])
    if where:
        chosen.extend(sub for sub in subs if _matches(signature_fn(sub), where))
    if not chosen:
        raise GeometryFailure(
            f"selection matched no {kind}",
            diagnostics=[f"{kind}s available: {len(subs)}"],
            context={"kind": kind, "ids": list(ids or []), "where": where or {}},
        )
    # de-duplicate by OCCT identity (IsSame)
    unique: List[Any] = []
    for candidate in chosen:
        if not any(candidate.IsSame(existing) for existing in unique):
            unique.append(candidate)
    return unique


# ---------------------------------------------------------------------------
# Booleans
# ---------------------------------------------------------------------------


def boolean(op: str, a: Any, b: Any, tolerance: float = 1e-7) -> Any:
    """Fuse / cut / common two shapes with explicit failure reporting."""

    occt.require_occt()
    algo = occt._ocp("OCP.BRepAlgoAPI")
    builders = {
        "fuse": algo.BRepAlgoAPI_Fuse,
        "union": algo.BRepAlgoAPI_Fuse,
        "cut": algo.BRepAlgoAPI_Cut,
        "difference": algo.BRepAlgoAPI_Cut,
        "common": algo.BRepAlgoAPI_Common,
        "intersect": algo.BRepAlgoAPI_Common,
        "intersection": algo.BRepAlgoAPI_Common,
    }
    if op not in builders:
        raise GeometryFailure(
            f"unsupported boolean '{op}'",
            diagnostics=["supported: fuse, cut, common"],
        )
    builder = builders[op](a, b)
    try:
        builder.SetFuzzyValue(float(tolerance))
    except Exception:  # noqa: BLE001 - optional
        pass
    builder.Build()
    if not builder.IsDone():
        reporter = _algo_report(builder)
        raise GeometryFailure(
            f"boolean '{op}' failed",
            diagnostics=reporter or ["OCCT reported the operation was not done"],
            context={"operation": op},
        )
    result = builder.Shape()
    if result.IsNull():
        raise GeometryFailure(f"boolean '{op}' produced a null shape", context={"operation": op})
    if op in ("cut", "difference", "common", "intersect", "intersection"):
        # A legitimately empty intersection yields no solid; report it rather than
        # returning an empty shape that looks like a result.
        if occt.count_subshapes(result, "solid") == 0:
            raise GeometryFailure(
                f"boolean '{op}' produced no solid",
                diagnostics=["the operands may not overlap for this operation"],
                context={"operation": op},
            )
    return result


def _algo_report(builder: Any, limit: int = 8) -> List[str]:
    messages: List[str] = []
    try:
        report = builder.GetReport()
        alerts = report.GetAlerts()
        for index in range(1, alerts.Length() + 1):
            alert = alerts.Value(index)
            messages.append(f"OCCT alert: {alert.GetMessageKey()}")
            if len(messages) >= limit:
                break
    except Exception:  # noqa: BLE001
        pass
    return messages


# ---------------------------------------------------------------------------
# Sketch-based features
# ---------------------------------------------------------------------------


def extrude(profile: Any, height: float, direction: Tuple[float, float, float] = (0, 0, 1)) -> Any:
    """Extrude a planar face (or closed wire) by ``height`` mm."""

    occt.require_occt()
    if abs(float(height)) < 1e-9:
        raise GeometryFailure("extrusion height is below the kernel tolerance", context={"height": height})
    gp = occt._ocp("OCP.gp")
    prism_api = occt._ocp("OCP.BRepPrimAPI")
    vector = gp.gp_Vec(*(float(v) * float(height) for v in direction))
    builder = prism_api.BRepPrimAPI_MakePrism(profile, vector)
    result = _finish(builder, "extrude")
    assert_solid(result, "extrude")
    return result


def revolve(profile: Any, angle_deg: float = 360.0,
            axis_origin: Tuple[float, float, float] = (0, 0, 0),
            axis_dir: Tuple[float, float, float] = (0, 1, 0)) -> Any:
    occt.require_occt()
    gp = occt._ocp("OCP.gp")
    rev_api = occt._ocp("OCP.BRepPrimAPI")
    axis = gp.gp_Ax1(gp.gp_Pnt(*[float(v) for v in axis_origin]), gp.gp_Dir(*[float(v) for v in axis_dir]))
    builder = rev_api.BRepPrimAPI_MakeRevol(profile, axis, math.radians(float(angle_deg)), True)
    result = _finish(builder, "revolve")
    assert_solid(result, "revolve")
    return result


def hole(body: Any, center: Tuple[float, float, float], radius: float, depth: Optional[float] = None,
         through: bool = True, axis: Tuple[float, float, float] = (0, 0, 1)) -> Any:
    """Cut a cylindrical hole; ``through`` uses the body's bounding height."""

    if radius <= 0:
        raise GeometryFailure("hole radius must be > 0", context={"radius": radius})
    box = occt.bbox(body)
    size = box["size"]
    if through:
        length = 2.0 * max(size) + 10.0
        start = [center[0] - axis[0] * length / 2.0,
                 center[1] - axis[1] * length / 2.0,
                 center[2] - axis[2] * length / 2.0]
    else:
        if depth is None:
            raise GeometryFailure("blind hole requires a depth")
        length = float(depth)
        start = list(center)
    cutter = occt.make_cylinder(radius, length, tuple(start), axis)
    return boolean("cut", body, cutter)


def fillet(shape: Any, radius: float, edge_ids: Optional[Sequence[int]] = None,
           where: Optional[Dict[str, Any]] = None) -> Any:
    occt.require_occt()
    if radius <= 0:
        raise GeometryFailure("fillet radius must be > 0", context={"radius": radius})
    fillet_api = occt._ocp("OCP.BRepFilletAPI")
    builder = fillet_api.BRepFilletAPI_MakeFillet(shape)
    edges = select(shape, "edge", edge_ids, where)
    for edge in edges:
        builder.Add(float(radius), edge)
    result = _finish(builder, f"fillet(r={radius})")
    assert_solid(result, "fillet")
    return result


def chamfer(shape: Any, distance: float, edge_ids: Optional[Sequence[int]] = None,
            where: Optional[Dict[str, Any]] = None) -> Any:
    occt.require_occt()
    if distance <= 0:
        raise GeometryFailure("chamfer distance must be > 0", context={"distance": distance})
    fillet_api = occt._ocp("OCP.BRepFilletAPI")
    builder = fillet_api.BRepFilletAPI_MakeChamfer(shape)
    for edge in select(shape, "edge", edge_ids, where):
        builder.Add(float(distance), edge)
    result = _finish(builder, f"chamfer(d={distance})")
    assert_solid(result, "chamfer")
    return result


def shell(shape: Any, thickness: float, opening_face_ids: Optional[Sequence[int]] = None,
          where: Optional[Dict[str, Any]] = None) -> Any:
    """Hollow a solid, removing the selected faces."""

    occt.require_occt()
    if thickness <= 0:
        raise GeometryFailure("shell thickness must be > 0", context={"thickness": thickness})
    offset_api = occt._ocp("OCP.BRepOffsetAPI")
    tools = occt._ocp("OCP.TopTools")
    openings = tools.TopTools_ListOfShape()
    for face in select(shape, "face", opening_face_ids, where):
        openings.Append(face)
    builder = offset_api.BRepOffsetAPI_MakeThickSolid()
    builder.MakeThickSolidByJoin(shape, openings, -abs(float(thickness)), 1e-4)
    result = _finish(builder, f"shell(t={thickness})")
    assert_solid(result, "shell")
    return result


def sweep(profile: Any, spine: Any, solid: bool = True) -> Any:
    occt.require_occt()
    offset_api = occt._ocp("OCP.BRepOffsetAPI")
    builder = offset_api.BRepOffsetAPI_MakePipe(spine, profile)
    result = _finish(builder, "sweep")
    assert_solid(result, "sweep")
    return result


def loft(sections: Sequence[Any], solid: bool = True, ruled: bool = False) -> Any:
    occt.require_occt()
    if len(sections) < 2:
        raise GeometryFailure("loft needs at least two sections", context={"sections": len(sections)})
    offset_api = occt._ocp("OCP.BRepOffsetAPI")
    builder = offset_api.BRepOffsetAPI_ThruSections(bool(solid), bool(ruled), 1e-6)
    for index, section in enumerate(sections):
        wire = as_wire(section)
        if wire is None:
            raise GeometryFailure(f"loft section {index + 1} is not a wire or planar face")
        builder.AddWire(wire)
    result = _finish(builder, "loft")
    assert_solid(result, "loft")
    return result


def as_wire(shape: Any) -> Any:
    """Return an outer wire for a face, or the shape itself when it is a wire."""

    occt.require_occt()
    top_abs = occt._ocp("OCP.TopAbs")
    bapi = occt._ocp("OCP.BRepBuilderAPI")
    topo_ds = occt._ocp("OCP.TopoDS").TopoDS
    if shape.ShapeType() == top_abs.TopAbs_WIRE:
        return topo_ds.Wire_s(shape)
    if shape.ShapeType() == top_abs.TopAbs_FACE:
        tools = occt._ocp("OCP.BRepTools")
        return tools.BRepTools.OuterWire_s(topo_ds.Face_s(shape))
    if shape.ShapeType() == top_abs.TopAbs_EDGE:
        builder = bapi.BRepBuilderAPI_MakeWire(topo_ds.Edge_s(shape))
        return builder.Wire() if builder.IsDone() else None
    return None


def fuse_all(shapes: Iterable[Any]) -> Any:
    shapes = list(shapes)
    if not shapes:
        raise GeometryFailure("fuse_all requires at least one shape")
    result = shapes[0]
    for other in shapes[1:]:
        result = boolean("fuse", result, other)
    return result


def _finish(builder: Any, operation: str) -> Any:
    """Build a builder and surface its failure explicitly."""

    try:
        builder.Build()
    except AttributeError:
        pass  # builder already built in its constructor
    except Exception as exc:  # noqa: BLE001
        raise GeometryFailure(f"{operation} failed: {exc}", context={"operation": operation}) from exc
    if hasattr(builder, "IsDone") and not builder.IsDone():
        raise GeometryFailure(
            f"{operation} failed",
            diagnostics=_algo_report(builder) or ["OCCT reported the operation was not done"],
            context={"operation": operation},
        )
    try:
        return builder.Shape()
    except Exception as exc:  # noqa: BLE001
        raise GeometryFailure(f"{operation} produced no shape: {exc}", context={"operation": operation}) from exc


def verify_operation(before: Any, after: Any, *, expect: Dict[str, Any], operation: str) -> Dict[str, Any]:
    """Sanity contract used by tests and the UI: compare measured properties."""

    report = {
        "operation": operation,
        "volume_before_mm3": round(shape_volume(before), 6),
        "volume_after_mm3": round(shape_volume(after), 6),
        "topology": occt.check_shape(after),
    }
    for key, predicate in expect.items():
        value = report.get(key)
        if not predicate(value):
            raise TopologyFailure(f"{operation}: post-condition '{key}' failed", diagnostics=[f"value={value!r}"])
    return report
