"""Single point of contact with OpenCascade Technology (OCCT) for SZM Forge.

The authoritative CAD kernel of this repository is **OpenCascade Technology**,
consumed through the ``OCP`` Python bindings (the same bindings that CadQuery and
build123d wrap).  This module owns the import guard, the version/provenance
record, and the low-level shape helpers used by every other kernel module.

Nothing here fabricates geometry: when OCP is missing, :func:`require_occt`
raises :class:`~cad_kernel.errors.KernelUnavailable` and the caller must
propagate an explicit *unavailable* capability.

Units: all public geometry is millimetres (OCCT native for the operations we
use; STEP files written here declare millimetres).
"""

from __future__ import annotations

import functools
import importlib
import math
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .errors import KernelUnavailable

# ---------------------------------------------------------------------------
# Kenel identity / provenance
# ---------------------------------------------------------------------------

KERNEL_NAME = "OpenCASCADE Technology"
KERNEL_BINDINGS = "OCP (cadquery-ocp)"
KERNEL_LICENSE = "LGPL-2.1 with OpenCascade exception"
_BINDING_MODULES = (
    "OCP.BRepPrimAPI",
    "OCP.BRepAlgoAPI",
    "OCP.BRepBuilderAPI",
    "OCP.BRepGProp",
    "OCP.BRepMesh",
    "OCP.BRepCheck",
    "OCP.STEPControl",
    "OCP.TopoDS",
)

_AVAILABILITY: Optional[Dict[str, Any]] = None


def occt_info() -> Dict[str, Any]:
    """Return cached availability/provenance information about the kernel."""

    global _AVAILABILITY
    if _AVAILABILITY is not None:
        return _AVAILABILITY

    info: Dict[str, Any] = {
        "kernel": KERNEL_NAME,
        "bindings": KERNEL_BINDINGS,
        "license": KERNEL_LICENSE,
        "available": False,
        "version": None,
        "error": None,
    }
    try:
        ocp = importlib.import_module("OCP")
        for module in _BINDING_MODULES:
            importlib.import_module(module)
    except Exception as exc:  # noqa: BLE001 - import may fail for many reasons
        info["error"] = f"{type(exc).__name__}: {exc}"
        _AVAILABILITY = info
        return info

    info["available"] = True
    info["version"] = str(getattr(ocp, "__version__", "unknown"))
    info["bindings_version"] = info["version"]
    info["capabilities"] = {
        "exact_brep": True,
        "booleans": True,
        "fillet_chamfer_shell": True,
        "sweep_loft": True,
        "step_read": True,
        "step_write": True,
        "iges_read": True,
        "stl_write": True,
        "dxf_write": False,  # handled through ezdxf for 2D sketches, not OCCT
        "mass_properties": True,
        "mesh_tessellation": True,
    }
    _AVAILABILITY = info
    return info


def occt_available() -> bool:
    return bool(occt_info()["available"])


def require_occt() -> None:
    """Raise :class:`KernelUnavailable` with the recorded reason if missing."""

    info = occt_info()
    if not info["available"]:
        raise KernelUnavailable(
            "OpenCascade (OCP) is not importable in this environment; "
            "exact B-Rep modelling is unavailable.",
            diagnostics=[info["error"] or "OCP import failed"],
            context={"kernel": KERNEL_NAME, "bindings": KERNEL_BINDINGS},
        )


def _ocp(name: str) -> Any:
    """Import an ``OCP.*`` module on demand (after :func:`require_occt`)."""

    require_occt()
    return importlib.import_module(name)


# ---------------------------------------------------------------------------
# Shape construction helpers
# ---------------------------------------------------------------------------



def _positive(name: str, value: float, *, minimum: float = 0.0) -> float:
    """Reject non-physical modelling parameters instead of letting OCCT flip them."""

    from .errors import GeometryFailure

    number = float(value)
    if not math.isfinite(number):
        raise GeometryFailure(
            f"{name} must be a finite number",
            diagnostics=[f"received {value!r}"],
            context={"parameter": name},
        )
    if number <= minimum:
        raise GeometryFailure(
            f"{name} must be greater than {minimum:g} mm",
            diagnostics=[f"received {number:g} mm", "OCCT would otherwise build a mirrored or degenerate solid"],
            context={"parameter": name, "value": number},
        )
    return number


def _non_negative(name: str, value: float) -> float:
    """Cone radii may be zero (apex) but never negative."""

    from .errors import GeometryFailure

    number = float(value)
    if not math.isfinite(number) or number < 0.0:
        raise GeometryFailure(f"{name} must be zero or positive",
                              diagnostics=[f"received {value!r}"],
                              context={"parameter": name, "value": value})
    return number


def make_box(dx: float, dy: float, dz: float, origin: Tuple[float, float, float] = (0, 0, 0)) -> Any:
    require_occt()
    api = _ocp("OCP.BRepPrimAPI")
    gp = _ocp("OCP.gp")
    box = api.BRepPrimAPI_MakeBox(
        gp.gp_Pnt(float(origin[0]), float(origin[1]), float(origin[2])),
        _positive("box dx", dx),
        _positive("box dy", dy),
        _positive("box dz", dz),
    )
    return _built(box, "box")


def make_cylinder(radius: float, height: float, origin: Tuple[float, float, float] = (0, 0, 0),
                  axis: Tuple[float, float, float] = (0, 0, 1)) -> Any:
    require_occt()
    api = _ocp("OCP.BRepPrimAPI")
    gp = _ocp("OCP.gp")
    ax = gp.gp_Ax2(
        gp.gp_Pnt(*[float(v) for v in origin]),
        gp.gp_Dir(*[float(v) for v in axis]),
    )
    return _built(api.BRepPrimAPI_MakeCylinder(ax, _positive("cylinder radius", radius),
                                               _positive("cylinder height", height)), "cylinder")


def make_sphere(radius: float, origin: Tuple[float, float, float] = (0, 0, 0)) -> Any:
    require_occt()
    api = _ocp("OCP.BRepPrimAPI")
    gp = _ocp("OCP.gp")
    return _built(api.BRepPrimAPI_MakeSphere(gp.gp_Pnt(*[float(v) for v in origin]),
                                             _positive("sphere radius", radius)), "sphere")


def make_torus(major: float, minor: float, origin: Tuple[float, float, float] = (0, 0, 0)) -> Any:
    require_occt()
    api = _ocp("OCP.BRepPrimAPI")
    gp = _ocp("OCP.gp")
    ax = gp.gp_Ax2(gp.gp_Pnt(*[float(v) for v in origin]), gp.gp_Dir(0, 0, 1))
    major = _positive("torus major radius", major)
    minor = _positive("torus minor radius", minor)
    if minor >= major:
        from .errors import GeometryFailure

        raise GeometryFailure(
            "torus minor radius must be smaller than the major radius",
            diagnostics=[f"major {major:g} mm, minor {minor:g} mm"],
        )
    return _built(api.BRepPrimAPI_MakeTorus(ax, major, minor), "torus")


def make_cone(radius1: float, radius2: float, height: float,
              origin: Tuple[float, float, float] = (0, 0, 0)) -> Any:
    require_occt()
    api = _ocp("OCP.BRepPrimAPI")
    gp = _ocp("OCP.gp")
    ax = gp.gp_Ax2(gp.gp_Pnt(*[float(v) for v in origin]), gp.gp_Dir(0, 0, 1))
    radius1 = _non_negative("cone radius1", radius1)
    radius2 = _non_negative("cone radius2", radius2)
    if radius1 == 0.0 and radius2 == 0.0:
        from .errors import GeometryFailure

        raise GeometryFailure("cone needs at least one non-zero radius",
                              diagnostics=[f"radius1 {radius1:g} mm, radius2 {radius2:g} mm"])
    return _built(api.BRepPrimAPI_MakeCone(ax, radius1, radius2, _positive("cone height", height)), "cone")


def _built(builder: Any, op: str) -> Any:
    """Return ``builder.Shape()`` and fail loudly if the builder did not build."""

    from .errors import GeometryFailure

    try:
        builder.Build()
    except AttributeError:
        pass
    # NB: primitive builders (e.g. BRepPrimAPI_MakeBox) leave IsDone() False even
    # when Shape() is a valid solid, so the null check is the reliable signal.
    try:
        shape = builder.Shape()
    except Exception as exc:  # noqa: BLE001
        raise GeometryFailure(f"OCCT builder failed for '{op}': {exc}", context={"operation": op}) from exc
    if shape is None or shape.IsNull():
        raise GeometryFailure(f"OCCT builder produced a null shape for '{op}'", context={"operation": op})
    return shape


# ---------------------------------------------------------------------------
# Traversal / identification
# ---------------------------------------------------------------------------

_TOPABS = {
    "solid": "TopAbs_SOLID",
    "shell": "TopAbs_SHELL",
    "face": "TopAbs_FACE",
    "wire": "TopAbs_WIRE",
    "edge": "TopAbs_EDGE",
    "vertex": "TopAbs_VERTEX",
}


def iter_subshapes(shape: Any, kind: str = "face") -> List[Any]:
    """Return all sub-shapes of ``kind`` in OCCT exploration order."""

    require_occt()
    top_exp = _ocp("OCP.TopExp")
    top_abs = _ocp("OCP.TopAbs")
    explorer = top_exp.TopExp_Explorer(shape, getattr(top_abs, _TOPABS[kind]))
    cast = getattr(_ocp("OCP.TopoDS").TopoDS, kind.capitalize() + "_s", None)
    out: List[Any] = []
    while explorer.More():
        current = explorer.Current()
        out.append(cast(current) if cast is not None else current)
        explorer.Next()
    return out


def count_subshapes(shape: Any, kind: str) -> int:
    return len(iter_subshapes(shape, kind))


def _centroid_of(shape: Any, dimensional: bool) -> Tuple[float, float, float]:
    gprop = _ocp("OCP.GProp")
    bgprop = _ocp("OCP.BRepGProp")
    props = gprop.GProp_GProps()
    if dimensional:
        bgprop.BRepGProp.VolumeProperties_s(shape, props)
    else:
        bgprop.BRepGProp.SurfaceProperties_s(shape, props)
    pnt = props.CentreOfMass()
    return (float(pnt.X()), float(pnt.Y()), float(pnt.Z()))


def _surface_kind(face: Any) -> str:
    adaptor = _ocp("OCP.BRepAdaptor")
    geom_abs = _ocp("OCP.GeomAbs")
    surf = adaptor.BRepAdaptor_Surface(face, True)
    names = {
        geom_abs.GeomAbs_Plane: "plane",
        geom_abs.GeomAbs_Cylinder: "cylinder",
        geom_abs.GeomAbs_Cone: "cone",
        geom_abs.GeomAbs_Sphere: "sphere",
        geom_abs.GeomAbs_Torus: "torus",
        geom_abs.GeomAbs_BezierSurface: "bezier",
        geom_abs.GeomAbs_BSplineSurface: "bspline",
        geom_abs.GeomAbs_SurfaceOfRevolution: "revolution",
        geom_abs.GeomAbs_SurfaceOfExtrusion: "extrusion",
        geom_abs.GeomAbs_OffsetSurface: "offset",
    }
    try:
        return names.get(surf.GetType(), "other")
    except Exception:  # noqa: BLE001
        return "other"


def _curve_kind(edge: Any) -> str:
    adaptor = _ocp("OCP.BRepAdaptor")
    geom_abs = _ocp("OCP.GeomAbs")
    curve = adaptor.BRepAdaptor_Curve(edge)
    names = {
        geom_abs.GeomAbs_Line: "line",
        geom_abs.GeomAbs_Circle: "circle",
        geom_abs.GeomAbs_Ellipse: "ellipse",
        geom_abs.GeomAbs_Hyperbola: "hyperbola",
        geom_abs.GeomAbs_Parabola: "parabola",
        geom_abs.GeomAbs_BezierCurve: "bezier",
        geom_abs.GeomAbs_BSplineCurve: "bspline",
    }
    try:
        return names.get(curve.GetType(), "other")
    except Exception:  # noqa: BLE001
        return "other"


def _orientation_key(face: Any) -> Dict[str, Any]:
    """Axis/normal descriptor that survives driving-dimension edits."""

    adaptor = _ocp("OCP.BRepAdaptor")
    geom_abs = _ocp("OCP.GeomAbs")
    surface = adaptor.BRepAdaptor_Surface(face, True)

    def direction_tuple(direction: Any) -> List[float]:
        values = [float(direction.X()), float(direction.Y()), float(direction.Z())]
        norm = math.sqrt(sum(v * v for v in values)) or 1.0
        return [round(v / norm, 4) for v in values]

    if surface.GetType() == geom_abs.GeomAbs_Plane:
        axis = surface.Plane().Axis()
        return {"normal": direction_tuple(axis.Direction())}
    if surface.GetType() == geom_abs.GeomAbs_Cylinder:
        cylinder = surface.Cylinder()
        return {
            "axis": direction_tuple(cylinder.Axis().Direction()),
            "radius": round(float(cylinder.Radius()), 4),
        }
    if surface.GetType() == geom_abs.GeomAbs_Cone:
        cone = surface.Cone()
        return {"axis": direction_tuple(cone.Axis().Direction()),
                "half_angle_deg": round(math.degrees(float(cone.SemiAngle())), 3)}
    return {}


def face_signature(face: Any, digits: int = 4) -> Dict[str, Any]:
    """Geometric signature used for deterministic ids and topology matching."""

    require_occt()
    bgprop = _ocp("OCP.BRepGProp")
    gprop = _ocp("OCP.GProp")
    props = gprop.GProp_GProps()
    bgprop.BRepGProp.SurfaceProperties_s(face, props)
    centre = props.CentreOfMass()
    signature = {
        "type": _surface_kind(face),
        "area": round(float(props.Mass()), digits),
        "centre": [round(float(centre.X()), digits), round(float(centre.Y()), digits),
                   round(float(centre.Z()), digits)],
    }
    try:
        signature.update(_orientation_key(face))
    except Exception:  # noqa: BLE001 - descriptor is optional
        pass
    return signature


def edge_signature(edge: Any, digits: int = 4) -> Dict[str, Any]:
    require_occt()
    bgprop = _ocp("OCP.BRepGProp")
    gprop = _ocp("OCP.GProp")
    props = gprop.GProp_GProps()
    bgprop.BRepGProp.LinearProperties_s(edge, props)
    centre = props.CentreOfMass()
    return {
        "type": _curve_kind(edge),
        "length": round(float(props.Mass()), digits),
        "centre": [round(float(centre.X()), digits), round(float(centre.Y()), digits),
                   round(float(centre.Z()), digits)],
    }


def signature_key(signature: Dict[str, Any]) -> str:
    """Stable human-readable name derived from a signature (e.g. ``plane-...``)."""

    centre = "-".join(f"{float(c):.3f}" for c in signature["centre"])
    measure = signature.get("area", signature.get("length", 0.0))
    return f"{signature['type']}:{float(measure):.3f}@{centre}"


# ---------------------------------------------------------------------------
# Validity / topology queries
# ---------------------------------------------------------------------------


def check_shape(shape: Any) -> Dict[str, Any]:
    """Run OCCT's B-Rep checker and report validity plus defect counts."""

    require_occt()
    check = _ocp("OCP.BRepCheck")
    analyser = check.BRepCheck_Analyzer(shape, True)
    valid = bool(analyser.IsValid())
    report: Dict[str, Any] = {
        "valid": valid,
        "solids": count_subshapes(shape, "solid"),
        "shells": count_subshapes(shape, "shell"),
        "faces": count_subshapes(shape, "face"),
        "edges": count_subshapes(shape, "edge"),
        "vertices": count_subshapes(shape, "vertex"),
        "free_edges": count_free_edges(shape),
    }
    if not valid:
        report["defects"] = list_checker_errors(analyser, shape)
    return report


def list_checker_errors(analyser: Any, shape: Any, limit: int = 12) -> List[str]:
    """Collect human-readable defects from a ``BRepCheck_Analyzer``."""

    defects: List[str] = []
    try:
        for kind in ("face", "edge", "vertex"):
            for index, sub in enumerate(iter_subshapes(shape, kind)):
                try:
                    result = analyser.Result(sub)
                except Exception:  # noqa: BLE001
                    continue
                if result is None:
                    continue
                try:
                    if result.IsBlind():
                        defects.append(f"{kind}[{index}] blind")
                except Exception:  # noqa: BLE001
                    pass
                for check in ("Invalid", "SelfIntersect", "Free", "NotConnected", "Fix"):
                    try:
                        if getattr(result, check)():
                            defects.append(f"{kind}[{index}] {check.lower()}")
                    except Exception:  # noqa: BLE001
                        continue
                if len(defects) >= limit:
                    return defects[:limit]
    except Exception:  # noqa: BLE001
        pass
    return defects[:limit]


def count_free_edges(shape: Any) -> int:
    """Number of edges that bound the shape (0 for a closed solid).

    Uses ``ShapeAnalysis_FreeBounds`` rather than edge/face incidence counts:
    seam edges of closed cylindrical faces are used twice by the same face and
    would otherwise be misreported as open.
    """

    require_occt()
    analysis = _ocp("OCP.ShapeAnalysis")
    top_exp = _ocp("OCP.TopExp")
    top_abs = _ocp("OCP.TopAbs")
    freebounds = analysis.ShapeAnalysis_FreeBounds(shape)
    total = 0
    for wires in (freebounds.GetClosedWires(), freebounds.GetOpenWires()):
        explorer = top_exp.TopExp_Explorer(wires, top_abs.TopAbs_EDGE)
        while explorer.More():
            total += 1
            explorer.Next()
    return total


def bbox(shape: Any) -> Dict[str, List[float]]:
    require_occt()
    bnd = _ocp("OCP.Bnd")
    lib = _ocp("OCP.BRepBndLib")
    box = bnd.Bnd_Box()
    lib.BRepBndLib.Add_s(shape, box)
    if box.IsVoid():
        return {"min": [0.0, 0.0, 0.0], "max": [0.0, 0.0, 0.0], "size": [0.0, 0.0, 0.0]}
    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
    return {
        "min": [round(xmin, 6), round(ymin, 6), round(zmin, 6)],
        "max": [round(xmax, 6), round(ymax, 6), round(zmax, 6)],
        "size": [round(xmax - xmin, 6), round(ymax - ymin, 6), round(zmax - zmin, 6)],
    }


# ---------------------------------------------------------------------------
# Placement
# ---------------------------------------------------------------------------


def transformed(shape: Any, translate: Optional[Iterable[float]] = None,
                rotate_deg: Optional[Iterable[float]] = None,
                scale: float = 1.0) -> Any:
    """Apply translate (mm) then rotate (deg, XYZ) then uniform scale."""

    require_occt()
    gp = _ocp("OCP.gp")
    bapi = _ocp("OCP.BRepBuilderAPI")
    trsf = gp.gp_Trsf()
    if rotate_deg is not None:
        rx, ry, rz = (float(v) for v in rotate_deg)
        if rx:
            trsf.SetRotation(gp.gp_Ax1(gp.gp_Pnt(0, 0, 0), gp.gp_Dir(1, 0, 0)), math.radians(rx))
        if ry:
            rot = gp.gp_Trsf()
            rot.SetRotation(gp.gp_Ax1(gp.gp_Pnt(0, 0, 0), gp.gp_Dir(0, 1, 0)), math.radians(ry))
            trsf = rot.Multiplied(trsf)
        if rz:
            rot = gp.gp_Trsf()
            rot.SetRotation(gp.gp_Ax1(gp.gp_Pnt(0, 0, 0), gp.gp_Dir(0, 0, 1)), math.radians(rz))
            trsf = rot.Multiplied(trsf)
    if scale != 1.0:
        scale_trsf = gp.gp_Trsf()
        scale_trsf.SetScaleFactor(float(scale))
        trsf = scale_trsf.Multiplied(trsf)
    if translate is not None:
        tx, ty, tz = (float(v) for v in translate)
        move = gp.gp_Trsf()
        move.SetTranslation(gp.gp_Vec(tx, ty, tz))
        trsf = move.Multiplied(trsf)
    return bapi.BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def copy_shape(shape: Any) -> Any:
    require_occt()
    bapi = _ocp("OCP.BRepBuilderAPI")
    return bapi.BRepBuilderAPI_Copy(shape, True, False).Shape()


def distance_between(a: Any, b: Any) -> Dict[str, Any]:
    require_occt()
    extrema = _ocp("OCP.BRepExtrema")
    solver = extrema.BRepExtrema_DistShapeShape(a, b)
    solver.Perform()
    if not solver.IsDone():
        return {"distance": None, "minimum_distance_mm": None, "status": "failed"}
    value = float(solver.Value())
    return {
        "distance_mm": round(value, 6),
        "status": "intersecting" if value <= 1e-9 else "separated",
    }


@functools.lru_cache(maxsize=1)
def kernel_capability_report() -> Dict[str, Any]:
    """Capability matrix for health endpoints and docs."""

    info = occt_info()
    return {
        "available": info["available"],
        "kernel": KERNEL_NAME,
        "bindings": KERNEL_BINDINGS,
        "version": info["version"],
        "license": KERNEL_LICENSE,
        "units": {"length": "mm", "angle": "deg", "volume": "mm^3", "area": "mm^2"},
        "capabilities": info.get("capabilities", {}),
        "error": info["error"],
    }
