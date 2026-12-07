"""Mass properties and measurements for OCCT shapes.

The CAD-01 benchmark (roadmap ``VALIDATION_FRAMEWORK.md``) requires volume,
surface area, centre of mass and inertia against closed-form values.  OCCT
computes these on the exact B-Rep through ``BRepGProp``; this module only
adapts units and shapes the report.

Conventions
-----------
* Length mm, area mm^2, volume mm^3.
* Inertia is reported about the centre of mass (OCCT ``GProp_GProps`` reference
  frame), in mm^5 when density is 1 kg/m^3-equivalent; with a density in
  kg/m^3 the reported values are kg*mm^2 and the mass in kg.
* Nothing is estimated from tessellation on this path: a mesh never feeds a
  reported engineering value.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from .errors import GeometryFailure
from . import occt


def _props(shape: Any, dimensional: bool):
    occt.require_occt()
    if dimensional:
        gprop = occt._ocp("OCP.GProp")
        bgprop = occt._ocp("OCP.BRepGProp")
        props = gprop.GProp_GProps()
        bgprop.BRepGProp.VolumeProperties_s(shape, props)
    else:
        gprop = occt._ocp("OCP.GProp")
        bgprop = occt._ocp("OCP.BRepGProp")
        props = gprop.GProp_GProps()
        bgprop.BRepGProp.SurfaceProperties_s(shape, props)
    return props


def mass_properties(shape: Any, density_kg_m3: Optional[float] = None,
                    digits: int = 6) -> Dict[str, Any]:
    """Return volume, area, centroid, inertia and derived quantities."""

    occt.require_occt()
    volume_props = _props(shape, True)
    surface_props = _props(shape, False)

    volume = float(volume_props.Mass())
    area = float(surface_props.Mass())
    centre = volume_props.CentreOfMass()
    centroid = [round(float(centre.X()), digits), round(float(centre.Y()), digits),
                round(float(centre.Z()), digits)]

    matrix = volume_props.MatrixOfInertia()
    inertia = [[round(float(matrix.Value(i, j)), digits) for j in (1, 2, 3)] for i in (1, 2, 3)]

    report: Dict[str, Any] = {
        "kernel": occt.KERNEL_NAME,
        "kernel_version": occt.occt_info()["version"],
        "units": {"length": "mm", "area": "mm^2", "volume": "mm^3", "inertia": "mm^5"},
        "volume_mm3": round(volume, digits),
        "surface_area_mm2": round(area, digits),
        "center_of_mass_mm": centroid,
        "inertia_mm5": inertia,
        "bounding_box_mm": occt.bbox(shape),
        "topology": {
            "solids": occt.count_subshapes(shape, "solid"),
            "faces": occt.count_subshapes(shape, "face"),
            "edges": occt.count_subshapes(shape, "edge"),
            "vertices": occt.count_subshapes(shape, "vertex"),
        },
        "method": "OCCT BRepGProp exact B-Rep integration",
    }

    if volume > 0:
        # Equivalent sphere / box comparison values are informational only.
        report["equivalent_sphere_radius_mm"] = round((3.0 * volume / (4.0 * math.pi)) ** (1.0 / 3.0), digits)
    if density_kg_m3:
        density = float(density_kg_m3)
        mass_kg = volume * 1e-9 * density
        report["density_kg_m3"] = density
        report["mass_kg"] = round(mass_kg, 9)
        report["units"]["inertia"] = "kg*mm^2"
        report["inertia_mm5"] = [[round(v * 1e-9 * density, digits) for v in row] for row in inertia]
    return report


def volume(shape: Any) -> float:
    return float(_props(shape, True).Mass())


def surface_area(shape: Any) -> float:
    return float(_props(shape, False).Mass())


def centroid(shape: Any) -> List[float]:
    pnt = _props(shape, True).CentreOfMass()
    return [float(pnt.X()), float(pnt.Y()), float(pnt.Z())]


def inertia_matrix(shape: Any) -> List[List[float]]:
    matrix = _props(shape, True).MatrixOfInertia()
    return [[float(matrix.Value(i, j)) for j in (1, 2, 3)] for i in (1, 2, 3)]


def measure_distance(a: Any, b: Any) -> Dict[str, Any]:
    return occt.distance_between(a, b)


def measure_shape(shape: Any) -> Dict[str, Any]:
    """Measurement payload used by the UI measurement tool."""

    report = mass_properties(shape)
    edges = occt.iter_subshapes(shape, "edge")
    lengths: List[Dict[str, Any]] = []
    for index, edge in enumerate(edges):
        signature = occt.edge_signature(edge)
        lengths.append({"edge": index + 1, "length_mm": signature["length"], "type": signature["type"]})
    report["edge_lengths"] = lengths
    return report


def assert_solid(shape: Any, operation: str) -> None:
    """Raise unless ``shape`` is a valid closed solid."""

    check = occt.check_shape(shape)
    problems: List[str] = []
    if check["solids"] < 1:
        problems.append("result contains no solid")
    if check["free_edges"]:
        problems.append(f"result has {check['free_edges']} free (open) edges")
    if not check["valid"]:
        problems.extend(check.get("defects") or ["BRepCheck reports an invalid shape"])
    if problems:
        raise GeometryFailure(
            f"{operation} produced an invalid solid",
            diagnostics=problems,
            context={"operation": operation, "topology": check},
        )
