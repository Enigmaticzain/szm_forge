"""Tessellation for display and selection.

The viewport must render what the kernel actually holds, so tessellation is
produced from the authoritative ``TopoDS_Shape`` with a declared deflection.
Every vertex/triangle carries the id of the face it came from, which is how the
UI maps a picked triangle back to a B-Rep face for selection and feature input.

``face_ids`` are deterministic: faces are sorted by their geometric signature so
the same shape always yields the same ids regardless of OCCT exploration order.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

from . import occt
from .errors import GeometryFailure


def _triangulation(face: Any):
    """Return ``(triangulation, location)`` for a face after meshing."""

    b_rep = occt._ocp("OCP.BRep")
    top_loc = occt._ocp("OCP.TopLoc")
    location = top_loc.TopLoc_Location()
    tri = b_rep.BRep_Tool.Triangulation_s(face, location)
    return tri, location


def mesh_shape(shape: Any, deflection: float = 0.1, angular_deflection: float = 0.5,
               relative: bool = False) -> None:
    """Run OCCT incremental meshing on ``shape`` in place."""

    occt.require_occt()
    if deflection <= 0:
        raise GeometryFailure("tessellation deflection must be > 0", context={"deflection": deflection})
    mesh = occt._ocp("OCP.BRepMesh")
    mesher = mesh.BRepMesh_IncrementalMesh(shape, float(deflection), bool(relative),
                                           float(angular_deflection), True)
    if not mesher.IsDone():
        raise GeometryFailure(
            "OCCT tessellation failed",
            context={"deflection": deflection, "angular_deflection": angular_deflection},
        )


def _sorted_faces(shape: Any) -> List[Tuple[Dict[str, Any], Any]]:
    faces = occt.iter_subshapes(shape, "face")
    keyed = [(occt.face_signature(face), face) for face in faces]
    keyed.sort(key=lambda item: occt.signature_key(item[0]))
    return keyed


def tessellate(shape: Any, deflection: float = 0.1, angular_deflection: float = 0.5,
               with_edges: bool = True, edge_samples: int = 16) -> Dict[str, Any]:
    """Tessellate ``shape`` into an indexed mesh with face attribution."""

    occt.require_occt()
    mesh_shape(shape, deflection, angular_deflection)

    top_abs = occt._ocp("OCP.TopAbs")
    vertices: List[float] = []
    normals: List[float] = []
    indices: List[int] = []
    face_groups: List[Dict[str, Any]] = []

    for face_id, (signature, face) in enumerate(_sorted_faces(shape), start=1):
        tri, location = _triangulation(face)
        group = {
            "face_id": face_id,
            "name": occt.signature_key(signature),
            "surface": signature["type"],
            "area_mm2": signature["area"],
            "centre_mm": signature["centre"],
            "start_index": len(indices),
            "triangle_count": 0,
        }
        if tri is None:
            # A face without triangulation is a hard tessellation failure: do not
            # silently render an incomplete body.
            raise GeometryFailure(
                "face has no triangulation after meshing",
                diagnostics=[f"face {face_id} ({group['name']})"],
            )
        transform = location.Transformation()
        base = len(vertices) // 3
        nb_nodes = tri.NbNodes()
        has_normals = bool(tri.HasNormals())
        for node_index in range(1, nb_nodes + 1):
            point = tri.Node(node_index)
            if not location.IsIdentity():
                point = point.Transformed(transform)
            vertices.extend((float(point.X()), float(point.Y()), float(point.Z())))
            if has_normals:
                normal = tri.Normal(node_index)
                normals.extend((float(normal.X()), float(normal.Y()), float(normal.Z())))
            else:
                normals.extend((0.0, 0.0, 0.0))
        reversed_face = face.Orientation() == top_abs.TopAbs_REVERSED
        for triangle_index in range(1, tri.NbTriangles() + 1):
            i, j, k = tri.Triangle(triangle_index).Get()
            a, b, c = base + i - 1, base + j - 1, base + k - 1
            if reversed_face:
                b, c = c, b
            indices.extend((a, b, c))
            group["triangle_count"] += 1
        face_groups.append(group)

    triangles = len(indices) // 3
    if triangles == 0:
        raise GeometryFailure("tessellation produced no triangles", context={"faces": len(face_groups)})

    result: Dict[str, Any] = {
        "kernel": occt.KERNEL_NAME,
        "deflection_mm": float(deflection),
        "angular_deflection_rad": float(angular_deflection),
        "vertices": vertices,
        "normals": normals,
        "indices": indices,
        "triangle_count": triangles,
        "vertex_count": len(vertices) // 3,
        "face_groups": face_groups,
        "mesh_volume_mm3": round(_mesh_volume(vertices, indices), 6),
        "brep_volume_mm3": round(_brep_volume(shape), 6),
    }
    if result["brep_volume_mm3"]:
        result["mesh_volume_relative_error"] = round(
            abs(result["mesh_volume_mm3"] - result["brep_volume_mm3"]) / abs(result["brep_volume_mm3"]), 9
        )
    if with_edges:
        result["edges"] = extract_edges(shape, edge_samples)
    return result


def _brep_volume(shape: Any) -> float:
    from .properties import volume

    try:
        return volume(shape)
    except Exception:  # noqa: BLE001 - open shells have no volume
        return 0.0


def _mesh_volume(vertices: List[float], indices: List[int]) -> float:
    """Signed volume of a closed triangle mesh (mm^3)."""

    total = 0.0
    for t in range(0, len(indices), 3):
        i, j, k = indices[t], indices[t + 1], indices[t + 2]
        ax, ay, az = vertices[3 * i], vertices[3 * i + 1], vertices[3 * i + 2]
        bx, by, bz = vertices[3 * j], vertices[3 * j + 1], vertices[3 * j + 2]
        cx, cy, cz = vertices[3 * k], vertices[3 * k + 1], vertices[3 * k + 2]
        total += (
            ax * (by * cz - bz * cy)
            - ay * (bx * cz - bz * cx)
            + az * (bx * cy - by * cx)
        ) / 6.0
    return total


def extract_edges(shape: Any, samples: int = 16) -> List[Dict[str, Any]]:
    """Sample B-Rep edges into polylines for display and picking."""

    occt.require_occt()
    adaptor_mod = occt._ocp("OCP.BRepAdaptor")
    edges = occt.iter_subshapes(shape, "edge")
    keyed = [(occt.edge_signature(edge), edge) for edge in edges]
    keyed.sort(key=lambda item: occt.signature_key(item[0]))
    polylines: List[Dict[str, Any]] = []
    for edge_id, (signature, edge) in enumerate(keyed, start=1):
        curve = adaptor_mod.BRepAdaptor_Curve(edge)
        first = float(curve.FirstParameter())
        last = float(curve.LastParameter())
        closed = bool(curve.IsClosed())
        count = max(2, int(samples))
        points: List[float] = []
        for step in range(count + 1):
            t = first + (last - first) * step / count
            point = curve.Value(t)
            points.extend((float(point.X()), float(point.Y()), float(point.Z())))
        polylines.append({
            "edge_id": edge_id,
            "name": occt.signature_key(signature),
            "curve": signature["type"],
            "length_mm": signature["length"],
            "closed": closed,
            "points": points,
        })
    return polylines


def pick_face_at(mesh: Dict[str, Any], triangle_index: int) -> Dict[str, Any]:
    """Map a triangle index (0-based) to its B-Rep face group."""

    if triangle_index < 0 or triangle_index >= mesh["triangle_count"]:
        raise GeometryFailure(
            "triangle index out of range",
            context={"triangle_index": triangle_index, "triangle_count": mesh["triangle_count"]},
        )
    for group in mesh["face_groups"]:
        start = group["start_index"] // 3
        if start <= triangle_index < start + group["triangle_count"]:
            return dict(group)
    raise GeometryFailure("triangle has no face attribution", context={"triangle_index": triangle_index})


def to_trimesh(mesh: Dict[str, Any]):
    """Optional conversion to ``trimesh.Trimesh`` for downstream viewers."""

    try:
        import numpy as np
        import trimesh
    except Exception as exc:  # noqa: BLE001
        raise GeometryFailure(f"trimesh conversion unavailable: {exc}") from exc
    vertices = np.asarray(mesh["vertices"], dtype=float).reshape(-1, 3)
    faces = np.asarray(mesh["indices"], dtype=int).reshape(-1, 3)
    return trimesh.Trimesh(vertices=vertices, faces=faces, process=False)


def tessellation_quality(mesh: Dict[str, Any]) -> Dict[str, Any]:
    """Quality summary used by tests and the UI mesh-inspection panel."""

    return {
        "deflection_mm": mesh["deflection_mm"],
        "triangle_count": mesh["triangle_count"],
        "vertex_count": mesh["vertex_count"],
        "face_count": len(mesh["face_groups"]),
        "mesh_volume_mm3": mesh["mesh_volume_mm3"],
        "brep_volume_mm3": mesh["brep_volume_mm3"],
        "mesh_volume_relative_error": mesh.get("mesh_volume_relative_error"),
    }
