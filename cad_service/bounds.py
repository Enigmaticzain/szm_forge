"""World-frame bounds for placed assembly occurrences.

Lengths are millimetres and angles are degrees. The single frame authority for
assembly geometry is the *assembly world frame*: the frame of the assembly root,
with +X/+Y/+Z right-handed, the root at the origin and no implicit scale.

Every expanded occurrence (items, patterned copies, and any nested
``translate``/``assembly``/boolean spec inside an item) is measured **after**
its placement transform is applied. A placement is

    world = T(x, y, z) @ Rz(rz) @ Ry(ry) @ Rx(rx) @ local

which is the same convention the CAD service already uses for the assembly
centre-of-mass and the clash route, so mass properties, bounds and interference
keep one transform authority.

Two measurement paths are provided:

* :func:`aabb_of_transformed_box` - exact analytic AABB of a *local box*
  (8 transformed corners). Used for fixtures and for analytic references.
* :func:`aabb_of_transformed_points` - exact AABB of the transformed *mesh
  vertices*. This is the measurement used by the assembly report: for a
  tessellated solid it is the true world envelope of the geometry that was
  actually placed, not the envelope of its untransformed local box.

Placement validation (F22): a placement is refused *before* it is composed,
serialized or written. Inputs that are NaN or infinite raise
:class:`NonFinitePlacementError`. Finite inputs are still checked after
composition and after the point transform, because two finite millimetre
values can overflow to an infinite world coordinate (for example a 1e308 mm
box placed at x = 1.5e308 mm). Callers that expose HTTP map this error to 422.

The transform convention follows Three.js ``Object3D.updateWorldMatrix`` (world
= parent world @ local) and the precise ``Box3.expandByObject`` vertex path
(expand from transformed vertices, not from the local box). Both are MIT and
are used here as a behavioural reference only; the arithmetic below is this
repository's own implementation and depends only on NumPy.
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


class NonFinitePlacementError(ValueError):
    """A placement or a transformed coordinate is not a finite millimetre value.

    Raised before a transform is composed into a report, before ``model_dump``
    / JSON serialization and before any document write, so a rejected request
    can never persist a NaN/inf coordinate. HTTP callers return 422.
    """


def _require_finite(value: float, *, context: str) -> float:
    """Return ``value`` when it is a finite real number, else raise."""
    try:
        out = float(value)
    except (TypeError, ValueError) as exc:  # pragma: no cover - defensive
        raise NonFinitePlacementError(f"{context} is not a number: {value!r}") from exc
    if not math.isfinite(out):
        raise NonFinitePlacementError(
            f"{context} must be a finite millimetre value, got {value!r}"
        )
    return out


def validate_placement(
    x: float = 0.0,
    y: float = 0.0,
    z: float = 0.0,
    rx: float = 0.0,
    ry: float = 0.0,
    rz: float = 0.0,
) -> tuple[float, float, float, float, float, float]:
    """Validate one placement's six scalar inputs and return them as floats.

    Angles are degrees. Every value must be finite; a NaN/inf placement is
    rejected here, before :func:`placement_matrix` composes it.
    """
    return (
        _require_finite(x, context="placement x"),
        _require_finite(y, context="placement y"),
        _require_finite(z, context="placement z"),
        _require_finite(rx, context="placement rx"),
        _require_finite(ry, context="placement ry"),
        _require_finite(rz, context="placement rz"),
    )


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


def _assert_finite_matrix(matrix: np.ndarray, *, context: str) -> np.ndarray:
    arr = np.asarray(matrix, dtype=float)
    if arr.shape != (4, 4):
        raise NonFinitePlacementError(f"{context} must be a 4x4 matrix, got shape {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise NonFinitePlacementError(f"{context} composed a non-finite transform (overflow)")
    return arr


def placement_matrix(
    x: float = 0.0,
    y: float = 0.0,
    z: float = 0.0,
    rx: float = 0.0,
    ry: float = 0.0,
    rz: float = 0.0,
) -> np.ndarray:
    """Canonical 4x4 placement: ``T(x,y,z) @ Rz @ Ry @ Rx`` (mm, deg).

    Inputs are validated first; the composed matrix is validated afterwards so
    finite inputs that overflow during composition are also refused.
    """
    fx, fy, fz, frx, fry, frz = validate_placement(x, y, z, rx, ry, rz)
    trans = np.eye(4)
    trans[:3, 3] = (fx, fy, fz)
    matrix = trans @ _rz(frz) @ _ry(fry) @ _rx(frx)
    return _assert_finite_matrix(matrix, context="placement")


def transform_points(points: Sequence[Sequence[float]], matrix: np.ndarray) -> np.ndarray:
    """Apply a 4x4 placement to an (N, 3) point array.

    The transformed coordinates are validated: finite inputs that overflow to
    an infinite world coordinate raise :class:`NonFinitePlacementError`.
    """
    tf = _assert_finite_matrix(matrix, context="transform")
    pts = np.asarray(points, dtype=float).reshape(-1, 3)
    if pts.size == 0:
        raise ValueError("cannot transform an empty point set")
    if not np.all(np.isfinite(pts)):
        raise NonFinitePlacementError("point set contains a non-finite coordinate")
    with np.errstate(over="ignore", invalid="ignore"):
        out = pts @ tf[:3, :3].T + tf[:3, 3]
    if not np.all(np.isfinite(out)):
        raise NonFinitePlacementError(
            "transformed coordinate overflowed to a non-finite millimetre value"
        )
    return out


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
    if not np.all(np.isfinite(pts)):
        raise NonFinitePlacementError("point set contains a non-finite coordinate")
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
        item_lo = np.asarray(item_lo, dtype=float).reshape(3)
        item_hi = np.asarray(item_hi, dtype=float).reshape(3)
        if not (np.all(np.isfinite(item_lo)) and np.all(np.isfinite(item_hi))):
            raise NonFinitePlacementError("cannot merge a non-finite bounding box")
        lo = np.minimum(lo, item_lo)
        hi = np.maximum(hi, item_hi)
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
    lo = np.asarray(lo, dtype=float).reshape(3)
    hi = np.asarray(hi, dtype=float).reshape(3)
    if not (np.all(np.isfinite(lo)) and np.all(np.isfinite(hi))):
        raise NonFinitePlacementError("cannot publish a non-finite bounding box")
    with np.errstate(over="ignore"):
        size = hi - lo
    centre = hi * 0.5 + lo * 0.5
    diagonal = math.hypot(*size)
    if not math.isfinite(diagonal):
        raise NonFinitePlacementError("world envelope overflowed to a non-finite size")
    return {
        "min_mm": [round_mm(v, decimals) for v in lo],
        "max_mm": [round_mm(v, decimals) for v in hi],
        "size_mm": [round_mm(v, decimals) for v in size],
        "center_mm": [round_mm(v, decimals) for v in centre],
        "diagonal_mm": round_mm(diagonal, decimals),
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
    occurrences independently. Callers should re-validate each scalar through
    :func:`validate_placement` before composing a matrix.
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
