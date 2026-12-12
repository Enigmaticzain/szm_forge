"""World-frame bounds for placed assembly occurrences.

Lengths are millimetres and angles are degrees. The single frame authority for
assembly geometry is the *assembly world frame*: the frame of the assembly root,
with +X/+Y/+Z right-handed, the root at the origin and no implicit scale.

Every expanded occurrence (items, patterned copies, and any nested
``translate``/``assembly``/boolean spec inside an item) is measured **after**
its placement transform is applied. A placement is

    world = T(x, y, z) @ Rz(rz) @ Ry(ry) @ Rx(rx) @ local

which is the same convention the CAD service already used for the assembly
centre-of-mass and the clash route, so mass properties, bounds and interference
keep one transform authority.

Two measurement paths are provided:

* :func:`aabb_of_transformed_box` — exact analytic AABB of a *local box*
  (8 transformed corners). Used for fixtures and for analytic references.
* :func:`aabb_of_transformed_points` — exact AABB of the transformed *mesh
  vertices*. This is the measurement used by the assembly report: for a
  tessellated solid it is the true world envelope of the geometry that was
  actually placed, not the envelope of its untransformed local box.

No dependency beyond NumPy. The upstream transform convention,
``trimesh.transformations.rotation_matrix`` / ``translation_matrix``
(trimesh 5.2.2, MIT), is reused by the caller; this module only composes the
canonical placement so the convention has exactly one implementation.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

import numpy as np

#: Frame label published with every measurement.
WORLD_FRAME = {
    "name": "assembly_world",
    "description": "assembly root frame; +X/+Y/+Z right-handed, origin at root, no implicit scale",
    "units": "mm",
    "angles": "deg",
    "placement": "world = T(x,y,z) @ Rz(rz) @ Ry(ry) @ Rx(rx) @ local",
}

#: Decimal places used when publishing millimetre values.
MM_DECIMALS = 4

Bounds = tuple[np.ndarray, np.ndarray]


def _rx(deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1.0, 0.0, 0.0, 0.0], [0.0, c, -s, 0.0],
                     [0.0, s, c, 0.0], [0.0, 0.0, 0.0, 1.0]])


def _ry(deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, 0.0, s, 0.0], [0.0, 1.0, 0.0, 0.0],
                     [-s, 0.0, c, 0.0], [0.0, 0.0, 0.0, 1.0]])


def _rz(deg: float) -> np.ndarray:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0.0, 0.0], [s, c, 0.0, 0.0],
                     [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]])


def placement_matrix(
    x: float = 0.0,
    y: float = 0.0,
    z: float = 0.0,
    rx: float = 0.0,
    ry: float = 0.0,
    rz: float = 0.0,
) -> np.ndarray:
    """Canonical 4x4 placement: ``T(x,y,z) @ Rz @ Ry @ Rx`` (mm, deg)."""
    trans = np.eye(4)
    trans[:3, 3] = (float(x), float(y), float(z))
    return trans @ _rz(rz) @ _ry(ry) @ _rx(rx)


def transform_points(points: Sequence[Sequence[float]], matrix: np.ndarray) -> np.ndarray:
    """Apply a 4x4 placement to an (N, 3) point array."""
    pts = np.asarray(points, dtype=float).reshape(-1, 3)
    return pts @ np.asarray(matrix, dtype=float)[:3, :3].T + np.asarray(matrix, dtype=float)[:3, 3]


def box_corners(lo: Sequence[float], hi: Sequence[float]) -> np.ndarray:
    """The 8 corners of an axis-aligned box."""
    lo = np.asarray(lo, dtype=float).reshape(3)
    hi = np.asarray(hi, dtype=float).reshape(3)
    return np.array([[lo[0] if i & 1 == 0 else hi[0],
                      lo[1] if i & 2 == 0 else hi[1],
                      lo[2] if i & 4 == 0 else hi[2]] for i in range(8)], dtype=float)


def aabb_of_points(points: Sequence[Sequence[float]]) -> Bounds:
    """Axis-aligned min/max of a point set (world space)."""
    pts = np.asarray(points, dtype=float).reshape(-1, 3)
    if pts.size == 0:
        raise ValueError("cannot measure bounds of an empty point set")
    return pts.min(axis=0), pts.max(axis=0)


def aabb_of_transformed_points(points: Sequence[Sequence[float]], matrix: np.ndarray) -> Bounds:
    """Exact world AABB of transformed vertices."""
    return aabb_of_points(transform_points(points, matrix))


def aabb_of_transformed_box(lo: Sequence[float], hi: Sequence[float], matrix: np.ndarray) -> Bounds:
    """Exact world AABB of a local box after placement (analytic reference)."""
    return aabb_of_transformed_points(box_corners(lo, hi), matrix)


def merge_boxes(bounds: Iterable[Bounds]) -> Bounds:
    """Envelope of several AABBs. Independent of the argument order."""
    lo = np.full(3, np.inf)
    hi = np.full(3, -np.inf)
    seen = False
    for item_lo, item_hi in bounds:
        lo = np.minimum(lo, np.asarray(item_lo, dtype=float).reshape(3))
        hi = np.maximum(hi, np.asarray(item_hi, dtype=float).reshape(3))
        seen = True
    if not seen:
        raise ValueError("cannot merge an empty list of bounds")
    return lo, hi


def round_mm(value: float, decimals: int = MM_DECIMALS) -> float:
    """Round a millimetre value without publishing ``-0.0``."""
    out = round(float(value), decimals)
    return 0.0 if out == 0.0 else out


def envelope(bounds: Bounds, decimals: int = MM_DECIMALS) -> dict:
    """Serialisable min/max/size/centre/diagonal for one AABB in the world frame."""
    lo, hi = bounds
    size = np.asarray(hi, dtype=float) - np.asarray(lo, dtype=float)
    centre = (np.asarray(hi, dtype=float) + np.asarray(lo, dtype=float)) * 0.5
    return {
        "min_mm": [round_mm(v, decimals) for v in lo],
        "max_mm": [round_mm(v, decimals) for v in hi],
        "size_mm": [round_mm(v, decimals) for v in size],
        "center_mm": [round_mm(v, decimals) for v in centre],
        "diagonal_mm": round_mm(float(np.linalg.norm(size)), decimals),
    }


def pattern_placements(
    x: float,
    y: float,
    z: float,
    rz: float,
    mode: str,
    count: int,
    radius: float = 0.0,
    start_deg: float = 0.0,
    dx: float = 0.0,
    dy: float = 0.0,
    dz: float = 0.0,
) -> list[dict]:
    """Placement of each patterned occurrence, in world coordinates.

    Polar copies sit on a bolt circle of ``radius`` about the item position and
    rotate radially; linear copies step by ``(dx, dy, dz)``. Mirrors the
    expansion used by the assembly report so a reviewer can recompute expected
    occurrences independently.
    """
    out: list[dict] = []
    for k in range(max(int(count), 0)):
        if mode == "polar":
            ang = math.radians(start_deg + 360.0 * k / max(int(count), 1))
            out.append({
                "index": k,
                "x": x + radius * math.cos(ang),
                "y": y + radius * math.sin(ang),
                "z": z,
                "rx": 0.0,
                "ry": 0.0,
                "rz": rz + math.degrees(ang),
            })
        else:
            out.append({
                "index": k, "x": x + k * dx, "y": y + k * dy, "z": z + k * dz,
                "rx": 0.0, "ry": 0.0, "rz": rz,
            })
    return out
