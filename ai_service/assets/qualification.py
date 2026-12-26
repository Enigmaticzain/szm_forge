"""Independent, offline qualification of normalized asset packages (job 12.005).

The public entry point is :func:`audit_package`.  It audits a normalized asset
record without changing it and returns separate verdicts for ``display``,
``collision``, ``dynamics`` and ``manufacture``.  A true verdict is a local
engineering eligibility decision, not a safety certification or a release
approval.

The audit deliberately does not import a CAD kernel, a mesh library, or a USD
runtime.  Those are optional provider implementations, not prerequisites for
this small deterministic audit.  The independent references implemented here
are the closed-form box/cube relations, a signed-tetrahedron mesh integration,
and rigid-body tensor transformations.  In particular, no OCCT code is copied:
OCCT's ``BRepGProp::VolumeProperties`` is LGPL-2.1 with its own exception, while
trimesh is MIT and OpenUSD has its own license.  Their pinned source pointers
are documented in ``docs/engineering/REUSE.md``; this module uses the published
mathematical behavior as an independent comparison instead.

Input records follow ``agent_plans/README.md#asset-contract``.  Geometry may be
an authored primitive, a bounds record, or an indexed triangle mesh.  lengths
with a ``_m`` suffix are already in metres.  Other lengths use the record's
``source.metres_per_unit`` unless the geometry declares its own unit.  Masses
are kg, densities kg/m^3, lengths in calculated results are m, and inertia is
kg*m^2.  No unit conversion is applied twice.

A visual mesh or a collider is never promoted to an engineering solid.  Mass is
read from one authoritative inertial record and is never summed over visual and
collision geometry.  Missing evidence produces ``review_required``; invalid
physical evidence produces ``rejected``; an explicitly denied right produces
``denied``.  Unknown rights never grant eligibility.

Replay::

    python3 -B -m pytest -q tests/test_asset_qualification.py
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

__all__ = [
    "ACTIONS",
    "audit_package",
    "qualify_package",
    "qualify_asset",
    "dependency_set_hash",
    "cube_properties",
    "uniform_box_properties",
    "transform_inertia",
]

ACTIONS = ("display", "collision", "dynamics", "manufacture")
_IDENTITY_QUATERNION = (0.0, 0.0, 0.0, 1.0)
_UNIT_SCALE = {
    "m": 1.0,
    "meter": 1.0,
    "metre": 1.0,
    "meters": 1.0,
    "metres": 1.0,
    "mm": 0.001,
    "millimeter": 0.001,
    "millimetre": 0.001,
    "cm": 0.01,
    "centimeter": 0.01,
    "centimetre": 0.01,
    "um": 1.0e-6,
    "micrometer": 1.0e-6,
    "micrometre": 1.0e-6,
    "inch": 0.0254,
    "in": 0.0254,
    "ft": 0.3048,
    "foot": 0.3048,
}
_SHA256_LENGTH = 64


# ---------------------------------------------------------------------------
# Small, dependency-free numeric helpers
# ---------------------------------------------------------------------------


def _plain(value: Any) -> Any:
    """Convert provider dataclasses/mappings to detached JSON-like values."""
    if hasattr(value, "to_dict") and callable(value.to_dict):
        value = value.to_dict()
    elif is_dataclass(value) and not isinstance(value, type):
        value = asdict(value)
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_plain(item) for item in value]
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    if isinstance(value, Path):
        return str(value)
    return value


def _json_safe(value: Any) -> Any:
    """Convert result-only non-finite floats to JSON null without hiding analysis errors."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_json_safe(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    return value


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if not isinstance(value, (int, float)):
        return None
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def _positive_number(value: Any) -> float | None:
    result = _number(value)
    return result if result is not None and result > 0.0 else None


def _vector(value: Any, length: int) -> list[float] | None:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        return None
    if len(value) != length:
        return None
    result = [_number(item) for item in value]
    if any(item is None for item in result):
        return None
    return [float(item) for item in result]  # type: ignore[list-item]


def _mat3(value: Any) -> list[list[float]] | None:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        return None
    if len(value) == 9 and all(_number(item) is not None for item in value):
        return [[float(value[row * 3 + col]) for col in range(3)] for row in range(3)]  # type: ignore[index]
    if len(value) != 3:
        return None
    rows = [_vector(row, 3) for row in value]
    if any(row is None for row in rows):
        return None
    return [[float(item) for item in row] for row in rows if row is not None]  # type: ignore[misc]


def _mat_mul(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _mat_transpose(a: list[list[float]]) -> list[list[float]]:
    return [[a[j][i] for j in range(3)] for i in range(3)]


def _mat_add(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[a[i][j] + b[i][j] for j in range(3)] for i in range(3)]


def _mat_scale(a: list[list[float]], factor: float) -> list[list[float]]:
    return [[factor * item for item in row] for row in a]


def _identity3() -> list[list[float]]:
    return [[1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]


def _cross(a: Sequence[float], b: Sequence[float]) -> list[float]:
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _sub(a: Sequence[float], b: Sequence[float]) -> list[float]:
    return [a[i] - b[i] for i in range(3)]


def _add(a: Sequence[float], b: Sequence[float]) -> list[float]:
    return [a[i] + b[i] for i in range(3)]


def _scale_vector(a: Sequence[float], factor: float) -> list[float]:
    return [factor * item for item in a]


def _norm(a: Sequence[float]) -> float:
    return math.sqrt(_dot(a, a))


def _quat_matrix(quaternion: Sequence[float]) -> list[list[float]]:
    """Return the column-vector rotation matrix for an xyzw quaternion."""
    x, y, z, w = quaternion
    return [
        [1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)],
        [2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)],
        [2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)],
    ]


def _rotate_point(point: Sequence[float], matrix: list[list[float]]) -> list[float]:
    return [sum(matrix[i][j] * point[j] for j in range(3)) for i in range(3)]


def _apply_transform(
    point: Sequence[float], translation: Sequence[float], quaternion: Sequence[float], scale: Sequence[float]
) -> list[float]:
    scaled = [point[i] * scale[i] for i in range(3)]
    return _add(translation, _rotate_point(scaled, _quat_matrix(quaternion)))


def _parallel_axis_tensor(mass: float, offset: Sequence[float]) -> list[list[float]]:
    x, y, z = offset
    return [
        [mass * (y * y + z * z), -mass * x * y, -mass * x * z],
        [-mass * x * y, mass * (x * x + z * z), -mass * y * z],
        [-mass * x * z, -mass * y * z, mass * (x * x + y * y)],
    ]


def transform_inertia(
    transform: Any,
    inertia_tensor: Any,
    parallel_axis: bool = False,
    mass: float | None = None,
) -> list[list[float]]:
    """Transform a 3 by 3 inertia tensor using only the Python standard library.

    ``transform`` is a row-major 3 by 3 rotation or 4 by 4 homogeneous matrix.
    With ``parallel_axis=False`` the translation is ignored and the result is
    ``R * I * R.T``.  With ``parallel_axis=True``, ``mass`` is required and the
    translation is interpreted as the vector from the old origin to the new
    origin.  This is an independent implementation of the rigid-body relation;
    it does not import or copy trimesh code.
    """
    matrix = _mat3(transform)
    if matrix is None and isinstance(transform, Sequence) and len(transform) == 4:
        matrix = _mat3([row[:3] for row in transform[:3]])  # type: ignore[index]
    tensor = _mat3(inertia_tensor)
    if matrix is None or tensor is None:
        raise ValueError("transform must be 3x3 or 4x4 and inertia_tensor must be 3x3")
    if parallel_axis:
        if mass is None or not math.isfinite(float(mass)) or float(mass) <= 0.0:
            raise ValueError("positive finite mass is required for the parallel-axis transform")
        if isinstance(transform, Sequence) and len(transform) == 4:
            offset = _vector([transform[i][3] for i in range(3)], 3)  # type: ignore[index]
        else:
            offset = [0.0, 0.0, 0.0]
        if offset is None:
            raise ValueError("invalid homogeneous transform translation")
        tensor = _mat_add(tensor, _parallel_axis_tensor(float(mass), offset))
    return _mat_mul(_mat_mul(matrix, tensor), _mat_transpose(matrix))


def _eigenvalues_symmetric(matrix: list[list[float]]) -> list[float]:
    """Jacobi eigenvalues for a symmetric 3 by 3 matrix (no NumPy required)."""
    a = [row[:] for row in matrix]
    for _ in range(64):
        p, q = max(((i, j) for i in range(3) for j in range(i + 1, 3)), key=lambda ij: abs(a[ij[0]][ij[1]]))
        if abs(a[p][q]) <= 1.0e-15 * max(1.0e-30, max(abs(a[i][i]) for i in range(3))):
            break
        app, aqq, apq = a[p][p], a[q][q], a[p][q]
        angle = 0.5 * math.atan2(2.0 * apq, aqq - app)
        c, s = math.cos(angle), math.sin(angle)
        rotation = _identity3()
        rotation[p][p] = c
        rotation[q][q] = c
        rotation[p][q] = s
        rotation[q][p] = -s
        a = _mat_mul(_mat_mul(_mat_transpose(rotation), a), rotation)
        a = [[0.5 * (a[i][j] + a[j][i]) for j in range(3)] for i in range(3)]
    return sorted(a[i][i] for i in range(3))


def _flat_difference(observed: Any, reference: Any) -> float | None:
    if isinstance(observed, Mapping) and isinstance(reference, Mapping):
        keys = set(observed) & set(reference)
        if not keys:
            return None
        differences = [_flat_difference(observed[key], reference[key]) for key in sorted(keys)]
        values = [value for value in differences if value is not None]
        return max(values) if values else None
    if isinstance(observed, Sequence) and isinstance(reference, Sequence) and not isinstance(observed, (str, bytes)) and not isinstance(reference, (str, bytes)):
        if len(observed) != len(reference):
            return None
        differences = [_flat_difference(a, b) for a, b in zip(observed, reference)]
        values = [value for value in differences if value is not None]
        return max(values) if values else None
    left, right = _number(observed), _number(reference)
    if left is None or right is None:
        return None
    return abs(left - right)


def _numeric_leaves(value: Any) -> list[float]:
    number = _number(value)
    if number is not None:
        return [number]
    if isinstance(value, Mapping):
        return [item for key in sorted(value) for item in _numeric_leaves(value[key])]
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [item for child in value for item in _numeric_leaves(child)]
    return []


def _relative_difference(observed: Any, reference: Any, absolute: float | None) -> float | None:
    values = _numeric_leaves(reference)
    denominator = max((abs(value) for value in values), default=0.0)
    if absolute is None:
        return None
    return absolute / denominator if denominator > 0.0 else (0.0 if absolute == 0.0 else None)


def _measurement(
    name: str,
    observed: Any,
    reference: Any,
    *,
    units: str,
    method: str,
    rel_tol: float,
    abs_tol: float,
) -> dict[str, Any]:
    error = _flat_difference(observed, reference)
    relative = _relative_difference(observed, reference, error)
    within = None
    if error is not None:
        within = error <= abs_tol or (relative is not None and relative <= rel_tol)
    return {
        "name": name,
        "observed": observed,
        "reference": reference,
        "error": error,
        "absolute_error": error,
        "relative_error": relative,
        "within_tolerance": within,
        "tolerance": {"relative": rel_tol, "absolute": abs_tol},
        "units": units,
        "method": method,
    }


def _finite_structure(value: Any) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, Mapping):
        return all(_finite_structure(item) for item in value.values())
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return all(_finite_structure(item) for item in value)
    return True


def _validate_reference(reference: Any, diagnostics: "_Diagnostics") -> bool:
    if reference is None:
        return True
    if not isinstance(reference, Mapping) or not _finite_structure(reference):
        diagnostics.add("invalid_reference", "independent reference must be a finite mapping")
        return False
    valid = True
    for key in ("mass_kg", "volume_m3"):
        if key in reference and reference[key] is not None:
            value = _number(reference[key])
            if value is None or value <= 0.0:
                diagnostics.add("invalid_reference", f"reference {key} must be finite and positive")
                valid = False
    if "dimensions_m" in reference and reference["dimensions_m"] is not None:
        dimensions = _vector(reference["dimensions_m"], 3)
        if dimensions is None or any(value <= 0.0 for value in dimensions):
            diagnostics.add("invalid_reference", "reference dimensions_m must contain three positive finite values")
            valid = False
    if "center_of_mass_m" in reference and reference["center_of_mass_m"] is not None:
        if _vector(reference["center_of_mass_m"], 3) is None:
            diagnostics.add("invalid_reference", "reference center_of_mass_m must contain three finite values")
            valid = False
    if "inertia_kgm2" in reference and reference["inertia_kgm2"] is not None:
        tensor = _mat3(reference["inertia_kgm2"])
        if tensor is None:
            diagnostics.add("invalid_reference", "reference inertia_kgm2 must be a finite 3x3 tensor")
            valid = False
        else:
            if not _valid_inertia(tensor, diagnostics, "reference/inertia_kgm2")[0]:
                valid = False
    return valid


# ---------------------------------------------------------------------------
# Independent analytic references
# ---------------------------------------------------------------------------


def uniform_box_properties(
    dimensions: Sequence[float], density_kg_m3: float, *, metres_per_unit: float = 1.0
) -> dict[str, Any]:
    """Return mass properties of a uniform rectangular solid about its centre.

    ``dimensions`` are full extents in the supplied native length unit.  The
    returned tensor is diagonal in the box axes and is about the centre of mass.
    """
    dims = _vector(dimensions, 3)
    scale = _positive_number(metres_per_unit)
    density = _positive_number(density_kg_m3)
    if dims is None or any(value <= 0.0 for value in dims) or scale is None or density is None:
        raise ValueError("dimensions, metres_per_unit and density must be finite and positive")
    lengths = [value * scale for value in dims]
    volume = math.prod(lengths)
    mass = density * volume
    lx, ly, lz = lengths
    diagonal = [
        mass * (ly * ly + lz * lz) / 12.0,
        mass * (lx * lx + lz * lz) / 12.0,
        mass * (lx * lx + ly * ly) / 12.0,
    ]
    return {
        "dimensions_m": lengths,
        "volume_m3": volume,
        "mass_kg": mass,
        "center_of_mass_m": [0.0, 0.0, 0.0],
        "inertia_kgm2": [[diagonal[i] if i == j else 0.0 for j in range(3)] for i in range(3)],
        "principal_moments_kg_m2": diagonal,
        "method": "uniform rectangular solid: V=Lx*Ly*Lz; Ixx=m*(Ly^2+Lz^2)/12 (cyclic)",
        "units": {"length": "m", "volume": "m^3", "mass": "kg", "density": "kg/m^3", "inertia": "kg*m^2"},
    }


def cube_properties(
    side: float, density_kg_m3: float, *, metres_per_unit: float = 1.0, scale: float = 1.0
) -> dict[str, Any]:
    """Independent uniform-cube reference, including the 10 mm proof case."""
    side_value = _positive_number(side)
    scale_value = _positive_number(scale)
    if side_value is None or scale_value is None:
        raise ValueError("side and scale must be finite and positive")
    result = uniform_box_properties([side_value * scale_value] * 3, density_kg_m3, metres_per_unit=metres_per_unit)
    result["method"] = "uniform solid cube: V=L^3; m=rho*V; I=m*L^2/6 about each centre axis"
    return result


# ---------------------------------------------------------------------------
# Dependency identity and diagnostics
# ---------------------------------------------------------------------------


def _valid_sha(value: Any) -> bool:
    return isinstance(value, str) and len(value) == _SHA256_LENGTH and all(c in "0123456789abcdef" for c in value)


def _local_file(value: Any, *, base: str | Path | None = None) -> Path | None:
    """Resolve a declared local file without network access or path traversal."""
    if not isinstance(value, (str, Path)) or not str(value):
        return None
    raw = str(value)
    if "://" in raw or raw.startswith("//") or "\x00" in raw:
        return None
    try:
        path = Path(value)
        # Relative dependency paths stay inside the package directory.  Absolute
        # paths are accepted only as already-resolved local provider artifacts;
        # traversal components and resolver URIs are always rejected.
        if ".." in path.parts:
            return None
        if base is not None and not path.is_absolute():
            path = Path(base) / path
        if base is not None:
            root = Path(base).resolve()
            path = path.resolve()
            if not path.is_relative_to(root):
                return None
        if not path.is_file():
            return None
        return path
    except (OSError, ValueError, TypeError):
        return None


def _file_sha256(value: Any, *, base: str | Path | None = None) -> str | None:
    path = _local_file(value, base=base)
    if path is None:
        return None
    try:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()
    except (OSError, ValueError, TypeError):
        return None


def _dependency_entries(dependencies: Any) -> list[dict[str, Any]]:
    if isinstance(dependencies, Mapping) and "dependencies" in dependencies:
        dependencies = dependencies.get("dependencies")
    if not isinstance(dependencies, Sequence) or isinstance(dependencies, (str, bytes, bytearray)):
        return []
    entries: list[dict[str, Any]] = []

    def walk(items: Sequence[Any], prefix: str = "") -> None:
        for item in items:
            if not isinstance(item, Mapping):
                entries.append({"path": prefix or "<invalid>", "sha256": None})
                continue
            path = str(item.get("path") or item.get("uri") or item.get("id") or "<missing>")
            label = f"{prefix}/{path}" if prefix else path
            entries.append({"path": label, "sha256": item.get("sha256") if _valid_sha(item.get("sha256")) else None})
            nested = item.get("dependencies")
            if isinstance(nested, Sequence) and not isinstance(nested, (str, bytes, bytearray)):
                walk(nested, label)

    walk(dependencies)
    entries.sort(key=lambda entry: (entry["path"], entry["sha256"] or ""))
    return entries


def dependency_set_hash(dependencies: Any) -> str:
    """Hash a deterministic, sorted dependency path/digest set.

    The canonical payload is compact JSON with sorted keys.  Nested dependency
    terms are flattened with their prefix.  Missing or malformed digests are
    retained as ``null`` so the hash never hides an incomplete dependency set.
    """
    entries = _dependency_entries(dependencies)
    payload = json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class _Diagnostics:
    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def add(self, code: str, message: str, *, path: str | None = None, severity: str = "error") -> None:
        entry: dict[str, Any] = {"code": code, "severity": severity, "message": message}
        if path is not None:
            entry["path"] = path
        self.entries.append(entry)

    @property
    def codes(self) -> list[str]:
        return sorted({entry["code"] for entry in self.entries})

    @property
    def strings(self) -> list[str]:
        return sorted(f"{entry['code']}: {entry['message']}" for entry in self.entries)


# ---------------------------------------------------------------------------
# Transform and geometry normalization
# ---------------------------------------------------------------------------


def _transform(record: Mapping[str, Any], *, path: str, diagnostics: _Diagnostics) -> dict[str, Any]:
    nested = record.get("transform") if isinstance(record.get("transform"), Mapping) else {}
    source = dict(nested)
    for key in ("translation_m", "rotation_xyzw", "scale"):
        if key in record:
            source[key] = record[key]
    translation = _vector(source.get("translation_m", source.get("translation", [0.0, 0.0, 0.0])), 3)
    quaternion = _vector(source.get("rotation_xyzw", source.get("rotation", _IDENTITY_QUATERNION)), 4)
    raw_scale = source.get("scale", [1.0, 1.0, 1.0])
    if isinstance(raw_scale, (int, float)) and not isinstance(raw_scale, bool):
        raw_scale = [raw_scale] * 3
    scale = _vector(raw_scale, 3)
    valid = True
    if translation is None:
        diagnostics.add("invalid_translation", "translation must contain three finite numbers", path=path)
        valid = False
        translation = [0.0, 0.0, 0.0]
    if quaternion is None:
        diagnostics.add("invalid_quaternion", "rotation must be an xyzw quaternion with four finite numbers", path=path)
        valid = False
        quaternion = list(_IDENTITY_QUATERNION)
    else:
        length = _norm(quaternion)
        if length <= 0.0:
            diagnostics.add("invalid_quaternion", "rotation quaternion has zero norm", path=path)
            valid = False
        elif abs(length - 1.0) > 1.0e-6:
            diagnostics.add("non_unit_quaternion", f"rotation quaternion norm is {length}, expected 1", path=path)
            valid = False
        else:
            quaternion = [value / length for value in quaternion]
    if scale is None:
        diagnostics.add("invalid_scale", "scale must contain three finite numbers", path=path)
        valid = False
        scale = [1.0, 1.0, 1.0]
    else:
        if any(value < 0.0 for value in scale):
            diagnostics.add("flipped_scale", f"reflected/negative scale {scale} is rejected", path=path)
            valid = False
        if any(value == 0.0 for value in scale):
            diagnostics.add("zero_scale", f"zero scale {scale} is singular", path=path)
            valid = False
        scale_magnitude = max(abs(value) for value in scale)
        if max(scale) - min(scale) > 1.0e-9 * max(scale_magnitude, 1.0e-30):
            diagnostics.add("non_rigid_scale", f"non-uniform scale {scale} is not a rigid transform", path=path)
            valid = False
    scale_magnitude = max(abs(value) for value in scale) if scale else 0.0
    uniform_scale = None
    if scale and scale_magnitude > 0.0:
        uniform_scale = scale[0] if max(scale) - min(scale) <= 1.0e-9 * scale_magnitude else None
    return {
        "translation": translation,
        "quaternion": quaternion,
        "scale": scale,
        "valid": valid,
        "uniform_scale": uniform_scale,
    }


def _unit_scale(raw: Mapping[str, Any], default_mpu: float) -> tuple[float, str]:
    for key in ("metres_per_unit", "metresPerUnit"):
        value = _positive_number(raw.get(key))
        if value is not None:
            return value, "declared metres_per_unit"
    for key in ("unit", "units", "length_unit", "source_unit"):
        value = raw.get(key)
        if isinstance(value, str) and value.lower() in _UNIT_SCALE:
            return _UNIT_SCALE[value.lower()], value
    return default_mpu, "package source metres_per_unit"


def _unwrap_geometry(raw: Any) -> tuple[Mapping[str, Any], str | None]:
    if isinstance(raw, str):
        return {"path": raw}, None
    if not isinstance(raw, Mapping):
        return {}, None
    status = raw.get("status") if isinstance(raw.get("status"), str) else None
    value = raw.get("value")
    if isinstance(value, Mapping):
        merged = dict(value)
        for key, item in raw.items():
            if key != "value":
                merged.setdefault(key, item)
        return merged, status
    return raw, status


def _first(mapping: Mapping[str, Any], keys: Sequence[str]) -> Any:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def _geometry_kind(raw: Mapping[str, Any]) -> str:
    value = _first(raw, ("kind", "type", "shape", "approximation", "geometry_type"))
    if isinstance(value, str):
        value = value.lower().replace("primitive_", "")
        return value
    if "vertices" in raw or "vertices_m" in raw or "triangles" in raw or "faces" in raw:
        return "mesh"
    if any(key in raw for key in ("size_m", "dimensions_m", "size", "dimensions")) or (
        any(key in raw for key in ("length", "length_m", "width", "width_m", "height", "height_m"))
        and not any(key in raw for key in ("radius", "radius_m"))
    ):
        return "box"
    if "radius_m" in raw or "radius" in raw:
        return "cylinder" if any(key in raw for key in ("length", "length_m", "height", "height_m")) else "sphere"
    return "unknown"


def _bounds_from_raw(raw: Mapping[str, Any], unit_scale: float) -> tuple[list[float], list[float]] | None:
    millimetre_bounds = _first(raw, ("bounds_mm", "bounding_box_mm"))
    if millimetre_bounds is not None:
        if isinstance(millimetre_bounds, Mapping):
            minimum = _first(millimetre_bounds, ("min", "minimum", "bounds_min"))
            maximum = _first(millimetre_bounds, ("max", "maximum", "bounds_max"))
        elif isinstance(millimetre_bounds, Sequence) and not isinstance(millimetre_bounds, (str, bytes)) and len(millimetre_bounds) == 2:
            minimum, maximum = millimetre_bounds
        else:
            minimum = maximum = None
        lo, hi = _vector(minimum, 3), _vector(maximum, 3)
        if lo is not None and hi is not None:
            return ([value * 0.001 for value in lo], [value * 0.001 for value in hi])
    minimum_mm = _first(raw, ("bounds_min_mm", "min_mm"))
    maximum_mm = _first(raw, ("bounds_max_mm", "max_mm"))
    if minimum_mm is not None and maximum_mm is not None:
        lo, hi = _vector(minimum_mm, 3), _vector(maximum_mm, 3)
        if lo is not None and hi is not None:
            return ([value * 0.001 for value in lo], [value * 0.001 for value in hi])
    minimum = _first(raw, ("bounds_min_m", "min_m", "minimum_m"))
    maximum = _first(raw, ("bounds_max_m", "max_m", "maximum_m"))
    if minimum is not None and maximum is not None:
        lo, hi = _vector(minimum, 3), _vector(maximum, 3)
        return (lo, hi) if lo is not None and hi is not None else None
    bounds = raw.get("bounds")
    if isinstance(bounds, Mapping):
        minimum = _first(bounds, ("min", "minimum", "bounds_min"))
        maximum = _first(bounds, ("max", "maximum", "bounds_max"))
    elif isinstance(bounds, Sequence) and not isinstance(bounds, (str, bytes)) and len(bounds) == 2:
        minimum, maximum = bounds
    else:
        minimum = maximum = None
    if minimum is not None and maximum is not None:
        lo, hi = _vector(minimum, 3), _vector(maximum, 3)
        if lo is not None and hi is not None:
            return ([value * unit_scale for value in lo], [value * unit_scale for value in hi])
    minimum = _first(raw, ("bounds_min", "min", "minimum"))
    maximum = _first(raw, ("bounds_max", "max", "maximum"))
    if minimum is not None and maximum is not None:
        lo, hi = _vector(minimum, 3), _vector(maximum, 3)
        if lo is not None and hi is not None:
            return ([value * unit_scale for value in lo], [value * unit_scale for value in hi])
    return None


def _dimensions_from_raw(raw: Mapping[str, Any], kind: str, unit_scale: float) -> list[float] | None:
    if kind in ("box", "cube") and any(key in raw for key in ("length", "length_m", "width", "width_m", "height", "height_m")):
        length = _first(raw, ("length_m", "length"))
        width = _first(raw, ("width_m", "width"))
        height = _first(raw, ("height_m", "height"))
        dimensions = _vector([length, width, height], 3) if all(value is not None for value in (length, width, height)) else None
        if dimensions is not None:
            factors = [1.0 if metre_key in raw else unit_scale for metre_key in ("length_m", "width_m", "height_m")]
            return [value * factor for value, factor in zip(dimensions, factors)]
    value = _first(raw, ("size_m", "dimensions_m", "extent_m"))
    already_m = True
    if value is None:
        value = _first(raw, ("size", "dimensions", "extent"))
        already_m = False
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if kind not in ("cube", "box", "sphere"):
            return None
        value = [value] * 3
    dims = _vector(value, 3)
    if dims is None:
        return None
    factor = 1.0 if already_m else unit_scale
    return [item * factor for item in dims]


def _mesh_data(raw: Mapping[str, Any], unit_scale: float) -> tuple[list[list[float]], list[tuple[int, int, int]]] | None:
    vertices_value = _first(raw, ("vertices_m", "points_m"))
    vertices_unit = "m"
    if vertices_value is None:
        vertices_value = _first(raw, ("vertices", "points"))
        vertices_unit = "native"
    if not isinstance(vertices_value, Sequence) or isinstance(vertices_value, (str, bytes)):
        return None
    vertices: list[list[float]] = []
    for point in vertices_value:
        vector = _vector(point, 3)
        if vector is None:
            return None
        factor = 1.0 if vertices_unit == "m" else unit_scale
        vertices.append([value * factor for value in vector])
    triangles_value = _first(raw, ("triangles", "faces", "indices"))
    if not isinstance(triangles_value, Sequence) or isinstance(triangles_value, (str, bytes)):
        return None
    triangles: list[tuple[int, int, int]] = []
    for face in triangles_value:
        if not isinstance(face, Sequence) or isinstance(face, (str, bytes)) or len(face) != 3:
            return None
        indices = []
        for index in face:
            if isinstance(index, bool) or not isinstance(index, int) or index < 0 or index >= len(vertices):
                return None
            indices.append(index)
        if len(set(indices)) != 3:
            return None
        triangles.append((indices[0], indices[1], indices[2]))
    if not vertices or not triangles:
        return None
    return vertices, triangles


def _mesh_closure_and_integrals(
    vertices: list[list[float]], triangles: list[tuple[int, int, int]]
) -> dict[str, Any]:
    """Check edge closure/orientation and integrate a closed triangle mesh.

    Each tetrahedron is ``(origin, a, b, c)``.  The second-moment simplex
    identity is independent of the implementation under audit and avoids a
    triangulated-mesh dependency.
    """
    edges: dict[tuple[int, int], list[tuple[int, int]]] = {}
    volume = 0.0
    first_moment = [0.0, 0.0, 0.0]
    second_moment = [[0.0, 0.0, 0.0] for _ in range(3)]
    degenerate = False
    for triangle in triangles:
        a, b, c = (vertices[index] for index in triangle)
        ab, bc, ca = (triangle[0], triangle[1]), (triangle[1], triangle[2]), (triangle[2], triangle[0])
        for start, end in (ab, bc, ca):
            key = (min(start, end), max(start, end))
            edges.setdefault(key, []).append((start, end))
        if _norm(_cross(_sub(b, a), _sub(c, a))) <= 1.0e-18:
            degenerate = True
        signed_volume = _dot(a, _cross(b, c)) / 6.0
        volume += signed_volume
        for axis in range(3):
            first_moment[axis] += signed_volume * (a[axis] + b[axis] + c[axis]) / 4.0
        points = ([0.0, 0.0, 0.0], a, b, c)
        sums = [sum(point[axis] for point in points) for axis in range(3)]
        for i in range(3):
            for j in range(3):
                products = sum(point[i] * point[j] for point in points)
                second_moment[i][j] += signed_volume * (products + sums[i] * sums[j]) / 20.0
    closed = bool(edges) and all(len(directions) == 2 for directions in edges.values())
    oriented = closed
    if closed:
        for directions in edges.values():
            if directions[0] == directions[1]:
                oriented = False
                break
    if volume < 0.0:
        # A consistently inward-oriented closed mesh has the same solid after
        # reversing orientation.  Mixed orientation was already rejected above.
        volume = -volume
        first_moment = [-value for value in first_moment]
        second_moment = _mat_scale(second_moment, -1.0)
    center = [value / volume for value in first_moment] if volume > 0.0 else None
    inertia_origin = None
    inertia_center = None
    if volume > 0.0 and center is not None:
        trace = sum(second_moment[i][i] for i in range(3))
        inertia_origin = [[(trace if i == j else 0.0) - second_moment[i][j] for j in range(3)] for i in range(3)]
        # Unit-density mass is the signed volume after orientation normalization.
        inertia_center = _mat_add(inertia_origin, _mat_scale(_parallel_axis_tensor(volume, center), -1.0))
    return {
        "closed": closed and oriented and not degenerate,
        "edge_closed": closed,
        "consistent_orientation": oriented,
        "degenerate": degenerate,
        "volume": volume,
        "center_of_mass": center,
        "unit_inertia_center": inertia_center,
    }


def _geometry_info(
    raw_value: Any,
    *,
    role: str,
    default_mpu: float,
    path: str,
    diagnostics: _Diagnostics,
    base: str | Path | None = None,
) -> dict[str, Any] | None:
    if raw_value is None:
        return None
    raw, status = _unwrap_geometry(raw_value)
    if not raw:
        diagnostics.add("invalid_geometry", f"{role} geometry is not a mapping", path=path)
        return {"valid": False, "role": role, "status": "invalid"}
    # Accept a nested mesh/geometry object while retaining outer metadata.
    for key in ("mesh", "geometry"):
        nested = raw.get(key)
        if isinstance(nested, Mapping) and not any(name in raw for name in ("vertices", "vertices_m", "size", "size_m", "bounds", "bounds_min_m")):
            merged = dict(nested)
            for outer_key, outer_value in raw.items():
                if outer_key != key:
                    merged.setdefault(outer_key, outer_value)
            raw = merged
            break
    kind = _geometry_kind(raw)
    if kind == "unknown" and any(key in raw for key in ("radius", "radius_m", "length", "length_m")):
        kind = "cylinder" if "length" in raw or "length_m" in raw else "sphere"
    unit_scale, unit_method = _unit_scale(raw, default_mpu)
    unavailable_statuses = {"rejected", "invalid", "missing", "unavailable", "unknown", "incomplete", "review_required", "blocked", "not_stageable", "unsupported"}
    usable_statuses = {"resolved", "valid", "complete", "ok", "authored", "declared", "stageable"}
    raw_status = raw.get("status")
    bad_status = (
        isinstance(status, str) and status in unavailable_statuses
    ) or (
        isinstance(raw_status, str) and raw_status in unavailable_statuses
    )
    if raw_status is not None and not isinstance(raw_status, str):
        diagnostics.add("invalid_geometry_status", f"{role} geometry status must be a string", path=path)
        bad_status = True
    elif isinstance(raw_status, str) and raw_status not in usable_statuses | unavailable_statuses:
        diagnostics.add("geometry_status_unknown", f"{role} geometry status is not recognized: {raw_status}", path=path)
        bad_status = True
    if bad_status:
        diagnostics.add("geometry_unavailable", f"{role} geometry status is {status or raw.get('status')}", path=path)
    declared_hash = raw.get("sha256")
    if declared_hash is not None and not _valid_sha(declared_hash):
        diagnostics.add("invalid_geometry_hash", f"{role} geometry has an invalid SHA-256", path=path)
        bad_status = True
    # Prefer an already-resolved local path over the original provider URI.
    # A model:// URI is provenance, not permission to access a network/resource.
    payload = _first(raw, ("resolved", "resolved_path", "path", "file", "uri"))
    if payload is not None:
        if not isinstance(payload, (str, Path)):
            diagnostics.add("invalid_geometry_reference", f"{role} geometry payload must be a local path", path=path)
            bad_status = True
        else:
            actual_payload_hash = _file_sha256(payload, base=base)
            if actual_payload_hash is None:
                diagnostics.add("geometry_unavailable", f"{role} geometry payload is not a readable local file", path=path)
                bad_status = True
            elif not _valid_sha(declared_hash):
                diagnostics.add("invalid_geometry_hash", f"{role} geometry payload requires a valid SHA-256", path=path)
                bad_status = True
            elif actual_payload_hash != declared_hash:
                diagnostics.add("geometry_hash_mismatch", f"{role} geometry payload bytes do not match its SHA-256", path=path)
                bad_status = True
    elif declared_hash is not None:
        diagnostics.add("geometry_unavailable", f"{role} geometry hash has no readable payload", path=path)
        bad_status = True
    primitive_keys = ("size_m", "dimensions_m", "extent_m", "size", "dimensions", "extent", "radius", "radius_m", "length", "length_m", "width", "width_m", "height", "height_m")
    for key in primitive_keys:
        if key in raw and raw[key] is not None and isinstance(raw[key], (int, float)) and not isinstance(raw[key], bool):
            if raw[key] <= 0.0:
                diagnostics.add("invalid_dimensions", f"{role} {key} must be positive", path=path)
                bad_status = True
    dimensions = _dimensions_from_raw(raw, kind, unit_scale)
    direct_dimension_keys = ("size_m", "dimensions_m", "extent_m", "size", "dimensions", "extent")
    if kind in ("box", "cube"):
        direct_dimension_keys += ("length", "length_m", "width", "width_m", "height", "height_m")
    if any(key in raw and raw[key] is not None for key in direct_dimension_keys) and dimensions is None:
        diagnostics.add("invalid_dimensions", f"{role} dimensions must contain finite positive values", path=path)
        bad_status = True
    bounds = _bounds_from_raw(raw, unit_scale)
    if bounds is None and any(key in raw and raw[key] is not None for key in ("bounds", "bounds_min_m", "bounds_max_m", "bounds_min", "bounds_max", "min_m", "max_m", "bounds_mm", "bounding_box_mm", "bounds_min_mm", "bounds_max_mm", "min_mm", "max_mm")):
        diagnostics.add("invalid_bounds", f"{role} bounds must contain two finite 3-vectors", path=path)
        bad_status = True
    if bounds is not None:
        lo, hi = bounds
        if any(hi[i] < lo[i] for i in range(3)):
            diagnostics.add("invalid_bounds", f"{role} bounds min exceeds max", path=path)
            bad_status = True
        if dimensions is None:
            dimensions = [hi[i] - lo[i] for i in range(3)]
    if dimensions is not None and any(value <= 0.0 for value in dimensions):
        diagnostics.add("invalid_dimensions", f"{role} dimensions must be positive", path=path)
        bad_status = True
        dimensions = None
    if dimensions is not None and bounds is not None:
        extents = [bounds[1][axis] - bounds[0][axis] for axis in range(3)]
        if any(abs(dimensions[axis] - extents[axis]) > 1.0e-9 * max(1.0e-30, abs(dimensions[axis]), abs(extents[axis])) for axis in range(3)):
            diagnostics.add("dimension_bounds_mismatch", f"{role} dimensions disagree with its bounds", path=path)
            bad_status = True
    center = _first(raw, ("center_m", "centre_m", "center", "centre"))
    center_vector = _vector(center, 3) if center is not None else None
    if center is not None and center_vector is None:
        diagnostics.add("invalid_center", f"{role} center must contain three finite numbers", path=path)
        bad_status = True
    if center_vector is not None and "center" in raw or center is not None and "centre" in raw:
        # Non-_m center fields use the declared native unit.
        if "center_m" not in raw and "centre_m" not in raw:
            center_vector = [value * unit_scale for value in center_vector]
    if center_vector is None and bounds is not None:
        center_vector = [(bounds[0][i] + bounds[1][i]) / 2.0 for i in range(3)]
    if center_vector is None and dimensions is not None and kind in ("box", "cube"):
        center_vector = [0.0, 0.0, 0.0]
    mesh = _mesh_data(raw, unit_scale)
    closure: dict[str, Any] | None = None
    if mesh is not None:
        vertices, _ = mesh
        if bounds is None:
            bounds = (
                [min(point[axis] for point in vertices) for axis in range(3)],
                [max(point[axis] for point in vertices) for axis in range(3)],
            )
        if dimensions is None:
            dimensions = [bounds[1][axis] - bounds[0][axis] for axis in range(3)]
        if center_vector is None:
            center_vector = [(bounds[0][axis] + bounds[1][axis]) / 2.0 for axis in range(3)]
        closure = _mesh_closure_and_integrals(*mesh)
        if not closure["edge_closed"]:
            diagnostics.add("open_solid", f"{role} mesh has unpaired edges", path=path)
        if not closure["consistent_orientation"]:
            diagnostics.add("inconsistent_mesh_orientation", f"{role} mesh has inconsistently oriented shared edges", path=path)
        if closure["degenerate"]:
            diagnostics.add("degenerate_mesh", f"{role} mesh contains a degenerate triangle", path=path)
    declared_closed = _first(raw, ("closed", "is_closed", "watertight"))
    if declared_closed is not None and not isinstance(declared_closed, bool):
        diagnostics.add("invalid_closure_declaration", f"{role} closed/watertight must be boolean", path=path)
        bad_status = True
        declared_closed = None
    if kind in ("box", "cube", "cylinder", "sphere") and dimensions is not None:
        closed = True
        closure_method = "analytic_closed_primitive"
    elif mesh is not None:
        closed = bool(closure and closure["closed"])
        closure_method = "independent_edge_manifold_check"
    else:
        # A boolean assertion alone is not independent proof of a closed solid.
        closed = None
        closure_method = "unverified"
        if declared_closed is True:
            diagnostics.add("closure_not_independently_verified", f"{role} closure is declared but no measurable closed primitive or indexed mesh was supplied", path=path, severity="warning")
    if kind == "sphere" and dimensions is None:
        radius = _positive_number(_first(raw, ("radius_m", "radius")))
        if radius is not None:
            if "radius_m" not in raw:
                radius *= unit_scale
            dimensions = [2.0 * radius] * 3
            midpoint = center_vector or [0.0, 0.0, 0.0]
            bounds = ([midpoint[i] - radius for i in range(3)], [midpoint[i] + radius for i in range(3)])
            closed = True
            closure_method = "analytic_closed_primitive"
    if kind == "cylinder" and dimensions is None:
        radius = _positive_number(_first(raw, ("radius_m", "radius")))
        length = _positive_number(_first(raw, ("length_m", "length", "height_m", "height")))
        if radius is not None and length is not None:
            if "radius_m" not in raw:
                radius *= unit_scale
            if not any(key in raw for key in ("length_m", "height_m")):
                length *= unit_scale
            dimensions = [2.0 * radius, 2.0 * radius, length]
            midpoint = center_vector or [0.0, 0.0, 0.0]
            bounds = (
                [midpoint[0] - radius, midpoint[1] - radius, midpoint[2] - length / 2.0],
                [midpoint[0] + radius, midpoint[1] + radius, midpoint[2] + length / 2.0],
            )
            closed = True
            closure_method = "analytic_closed_primitive"
    if kind in ("sphere", "cylinder") and dimensions is None and any(
        key in raw and raw[key] is not None for key in ("radius", "radius_m", "length", "length_m", "height", "height_m")
    ):
        diagnostics.add("invalid_dimensions", f"{role} primitive radius/length must be finite and positive", path=path)
        bad_status = True
    if declared_closed is False and closed is True:
        diagnostics.add("closure_conflict", f"{role} declares open but the geometry audit found a closed solid", path=path)
        closed = False
        bad_status = True
    if declared_closed is True and closed is False:
        diagnostics.add("closure_conflict", f"{role} declares closed but the geometry audit failed", path=path)
        bad_status = True
    if kind in ("box", "cube") and dimensions is not None and bounds is None:
        half = [value / 2.0 for value in dimensions]
        midpoint = center_vector or [0.0, 0.0, 0.0]
        bounds = ([midpoint[i] - half[i] for i in range(3)], [midpoint[i] + half[i] for i in range(3)])
    if kind == "sphere" and dimensions is not None and bounds is None:
        radius = dimensions[0] / 2.0
        midpoint = center_vector or [0.0, 0.0, 0.0]
        bounds = ([midpoint[i] - radius for i in range(3)], [midpoint[i] + radius for i in range(3)])
    if kind == "cylinder" and dimensions is not None and bounds is None:
        radius, length = dimensions[0] / 2.0, dimensions[2]
        midpoint = center_vector or [0.0, 0.0, 0.0]
        bounds = (
            [midpoint[0] - radius, midpoint[1] - radius, midpoint[2] - length / 2.0],
            [midpoint[0] + radius, midpoint[1] + radius, midpoint[2] + length / 2.0],
        )
    local_transform = _transform(raw, path=path + "/geometry", diagnostics=diagnostics) if any(key in raw for key in ("transform", "translation_m", "rotation_xyzw", "scale")) else None
    if local_transform is not None and not local_transform["valid"]:
        bad_status = True
    return {
        "role": role,
        "raw": raw,
        "kind": kind,
        "status": status or raw.get("status") or ("resolved" if payload or dimensions is not None or mesh is not None else "unknown"),
        "valid": not bad_status,
        "dimensions_m": dimensions,
        "bounds_m": bounds,
        "center_m": center_vector,
        "mesh": mesh,
        "closure": closure,
        "closed": closed,
        "closure_method": closure_method,
        "unit_scale": unit_scale,
        "unit_method": unit_method,
        "payload": payload,
        "sha256": declared_hash if _valid_sha(declared_hash) else None,
        "local_transform": local_transform,
        "geometry_available": dimensions is not None or bounds is not None or mesh is not None,
    }


def _world_bounds(info: Mapping[str, Any] | None, occurrence_transform: Mapping[str, Any]) -> tuple[list[float], list[float]] | None:
    if info is None:
        return None
    local_transform = info.get("local_transform")
    if local_transform is not None and not local_transform["valid"]:
        return None
    if not occurrence_transform.get("valid", False):
        return None
    bounds = info.get("bounds_m")
    mesh = info.get("mesh")
    points: list[list[float]] = []
    if mesh is not None:
        points = [list(point) for point in mesh[0]]
    elif bounds is not None:
        lo, hi = bounds
        points = [[lo[0] if i & 1 else hi[0], lo[1] if i & 2 else hi[1], lo[2] if i & 4 else hi[2]] for i in range(8)]
    elif info.get("dimensions_m") is not None:
        dims = info["dimensions_m"]
        center = info.get("center_m") or [0.0, 0.0, 0.0]
        points = [[center[0] + (-dims[0] / 2.0 if i & 1 else dims[0] / 2.0), center[1] + (-dims[1] / 2.0 if i & 2 else dims[1] / 2.0), center[2] + (-dims[2] / 2.0 if i & 4 else dims[2] / 2.0)] for i in range(8)]
    if not points:
        return None
    transformed: list[list[float]] = []
    for point in points:
        if local_transform is not None:
            point = _apply_transform(point, local_transform["translation"], local_transform["quaternion"], local_transform["scale"])
        transformed.append(_apply_transform(point, occurrence_transform["translation"], occurrence_transform["quaternion"], occurrence_transform["scale"]))
    return (
        [min(point[axis] for point in transformed) for axis in range(3)],
        [max(point[axis] for point in transformed) for axis in range(3)],
    )


def _bounds_volume(bounds: Sequence[Sequence[float]] | None) -> float | None:
    if bounds is None:
        return None
    lo, hi = bounds
    volume = math.prod(hi[i] - lo[i] for i in range(3))
    return volume if volume > 0.0 and math.isfinite(volume) else None


def _coverage(collider_bounds: Any, target_bounds: Any) -> float | None:
    target_volume = _bounds_volume(target_bounds)
    if target_volume is None or collider_bounds is None or target_bounds is None:
        return None
    lo = [max(collider_bounds[0][i], target_bounds[0][i]) for i in range(3)]
    hi = [min(collider_bounds[1][i], target_bounds[1][i]) for i in range(3)]
    intersection = math.prod(max(0.0, hi[i] - lo[i]) for i in range(3))
    return min(1.0, max(0.0, intersection / target_volume))


# ---------------------------------------------------------------------------
# Inertial record parsing and reference calculations
# ---------------------------------------------------------------------------


def _field_number(record: Mapping[str, Any], keys: Sequence[str]) -> tuple[float | None, str | None]:
    for key in keys:
        if key not in record or record[key] is None:
            continue
        value = record[key]
        if isinstance(value, Mapping):
            status = value.get("status") if isinstance(value.get("status"), str) else None
            value = value.get("value", value.get("kg", value.get("value_kg")))
        else:
            status = None
        if value is None:
            return None, status or "missing"
        number = _number(value)
        if number is None and status is None:
            status = "invalid"
        return number, status
    return None, None


def _density(record: Mapping[str, Any]) -> tuple[float | None, str | None]:
    value, status = _field_number(record, ("density_kg_m3", "density_kg_per_m3", "rho_kg_m3"))
    initial_status = status
    if value is not None:
        return value, status
    if status in {"invalid", "rejected", "unknown"}:
        return None, status
    for key in ("density_g_cm3", "density_g_per_cm3"):
        if key in record:
            number, status = _field_number(record, (key,))
            if status in {"invalid", "rejected", "unknown"}:
                return None, status
            return (number * 1000.0 if number is not None else None), status
    material = record.get("material")
    if isinstance(material, Mapping):
        material_density, material_status = _density(material)
        if material_status in {"invalid", "rejected", "unknown"}:
            return None, material_status
        if material_density is not None:
            return material_density, material_status
    value, status = _field_number(record, ("density", "rho"))
    if status in {"invalid", "rejected", "unknown"}:
        return None, status
    if value is not None:
        unit = str(record.get("density_unit", record.get("density_units", "kg/m^3"))).lower()
        if unit in ("g/cm^3", "g/cm3", "g_cm3"):
            value *= 1000.0
        elif unit not in ("kg/m^3", "kg/m3", "kg_m3", "kg m^-3"):
            return None, "unsupported_density_unit"
        return value, status
    return None, status if status is not None else initial_status


def _mass(record: Mapping[str, Any]) -> tuple[float | None, str | None]:
    value, status = _field_number(record, ("mass_kg", "mass", "weight_kg"))
    if value is not None or status is not None:
        return value, status
    inertia = record.get("inertia")
    if isinstance(inertia, Mapping):
        return _field_number(inertia, ("mass_kg", "mass"))
    return None, None


def _declared_com(record: Mapping[str, Any], unit_scale: float = 1.0) -> tuple[list[float] | None, str | None, str, str | None]:
    """Return COM vector, status, frame and origin without guessing a frame."""
    for key in ("center_of_mass_m", "com_m", "center_of_mass_local_m", "com"):
        if key not in record or record[key] is None:
            continue
        raw = record[key]
        status = None
        frame = "body"
        origin = None
        if isinstance(raw, Mapping):
            status = raw.get("status") if isinstance(raw.get("status"), str) else None
            frame = str(raw.get("frame") or frame)
            origin = raw.get("origin") if isinstance(raw.get("origin"), str) else None
            value = raw.get("value")
            if value is None:
                value = _first(raw, ("center_of_mass_local_m", "center_of_mass_m", "com"))
        else:
            value = raw
        vector = _vector(value, 3)
        if vector is None:
            return None, status or "invalid", frame, origin
        if key == "com":
            vector = [component * unit_scale for component in vector]
        return vector, status, frame, origin
    return None, None, "body", None


def _inertia_raw(record: Mapping[str, Any]) -> Any:
    for key in ("inertia_kgm2", "inertia_kg_m2", "inertia_tensor_kgm2", "inertia_tensor_kg_m2", "inertia"):
        value = record.get(key)
        if value is None:
            continue
        if isinstance(value, Mapping) and not any(name in value for name in ("ixx", "matrix", "tensor", "principal_moments_kg_m2", "value")):
            # MJCF/SDF inertial container: use its principal moments and frame.
            if "principal_moments_kg_m2" in value:
                return value
            continue
        return value
    return None


def _parse_inertia(raw: Any) -> tuple[list[list[float]] | None, list[float] | None, str | None]:
    if raw is None:
        return None, None, None
    if isinstance(raw, Mapping):
        status = raw.get("status") if isinstance(raw.get("status"), str) else None
        if "value" in raw and isinstance(raw["value"], (Mapping, Sequence)) and not isinstance(raw["value"], (str, bytes)):
            nested_status = status
            raw = raw["value"]
            if isinstance(raw, Mapping):
                status = raw.get("status", nested_status) if isinstance(raw.get("status"), str) else nested_status
        if isinstance(raw, Mapping):
            for key in ("matrix", "tensor", "inertia_tensor"):
                if key in raw:
                    return _mat3(raw[key]), None, status
            if all(key in raw for key in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")):
                values = {key: _number(raw[key]) for key in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")}
                if any(value is None for value in values.values()):
                    return None, None, status or "invalid"
                tensor = [
                    [values["ixx"], values["ixy"], values["ixz"]],  # type: ignore[list-item]
                    [values["ixy"], values["iyy"], values["iyz"]],  # type: ignore[list-item]
                    [values["ixz"], values["iyz"], values["izz"]],  # type: ignore[list-item]
                ]
                return tensor, None, status
            moments_value = _first(raw, ("principal_moments_kg_m2", "principal_moments", "moments"))
            moments = _vector(moments_value, 3) if moments_value is not None else None
            if moments is not None:
                quaternion = _vector(_first(raw, ("inertial_frame_rotation_xyzw", "rotation_xyzw", "frame_rotation_xyzw")) or _IDENTITY_QUATERNION, 4)
                if quaternion is None or abs(_norm(quaternion) - 1.0) > 1.0e-6:
                    return None, moments, status or "invalid"
                quaternion = [value / _norm(quaternion) for value in quaternion]
                rotation = _quat_matrix(quaternion)
                diagonal = [[moments[i] if i == j else 0.0 for j in range(3)] for i in range(3)]
                return _mat_mul(_mat_mul(rotation, diagonal), _mat_transpose(rotation)), moments, status
            return None, None, status or "invalid"
    if isinstance(raw, Sequence) and not isinstance(raw, (str, bytes, bytearray)):
        if len(raw) == 3 and all(_number(value) is not None for value in raw):
            moments = [float(value) for value in raw]  # type: ignore[list-item]
            return [[moments[i] if i == j else 0.0 for j in range(3)] for i in range(3)], moments, None
        tensor = _mat3(raw)
        if tensor is not None:
            return tensor, None, None
    return None, None, "invalid"


def _valid_inertia(tensor: list[list[float]] | None, diagnostics: _Diagnostics, path: str) -> tuple[bool, list[float] | None]:
    if tensor is None:
        return False, None
    if any(not math.isfinite(value) for row in tensor for value in row):
        diagnostics.add("invalid_inertia", "inertia tensor contains a non-finite value", path=path)
        return False, None
    asymmetry = max(abs(tensor[i][j] - tensor[j][i]) for i in range(3) for j in range(3))
    scale = max(1.0e-30, max(abs(value) for row in tensor for value in row))
    if asymmetry > 1.0e-9 * scale:
        diagnostics.add("non_symmetric_inertia", "inertia tensor must be symmetric", path=path)
        return False, None
    symmetric = [[0.5 * (tensor[i][j] + tensor[j][i]) for j in range(3)] for i in range(3)]
    moments = _eigenvalues_symmetric(symmetric)
    tolerance = 1.0e-9 * max(1.0e-30, max(abs(value) for value in moments))
    if any(value <= 0.0 for value in moments):
        diagnostics.add("non_positive_inertia", f"principal moments must be positive: {moments}", path=path)
        return False, moments
    if (
        moments[0] + moments[1] + tolerance < moments[2]
        or moments[0] + moments[2] + tolerance < moments[1]
        or moments[1] + moments[2] + tolerance < moments[0]
    ):
        diagnostics.add("impossible_inertia", f"principal moments violate rigid-body triangle inequalities: {moments}", path=path)
        return False, moments
    return True, moments


def _reference_from_geometry(
    info: Mapping[str, Any] | None,
    *,
    density: float | None,
    declared_mass: float | None,
    scale: float,
    local_transform: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Calculate a reference in the occurrence/body frame.

    ``scale`` is the uniform occurrence scale.  A geometry-local rigid transform
    is applied before that scale.  The returned tensor is therefore in the
    occurrence frame; the caller applies the occurrence rotation for world output.
    """
    empty: dict[str, Any] = {"method": "no independently measurable solid", "units": {}}
    if info is None or scale is None or scale <= 0.0:
        return empty
    local = local_transform if local_transform and local_transform.get("valid") else None
    if local_transform is not None and local_transform is not local:
        return empty
    local_scale = local.get("uniform_scale") if local is not None else 1.0
    if local_scale is None or local_scale <= 0.0:
        return empty
    total_scale = scale * local_scale
    kind = info.get("kind")
    raw_dimensions = info.get("dimensions_m")
    raw_center = info.get("center_m") or [0.0, 0.0, 0.0]

    def point_in_occurrence(point: Sequence[float]) -> list[float]:
        if local is not None:
            point = _apply_transform(point, local["translation"], local["quaternion"], local["scale"])
        return [value * scale for value in point]

    def rotate_to_occurrence(tensor: list[list[float]] | None) -> list[list[float]] | None:
        if tensor is None or local is None:
            return tensor
        rotation = _quat_matrix(local["quaternion"])
        return _mat_mul(_mat_mul(rotation, tensor), _mat_transpose(rotation))

    def finish(reference: dict[str, Any]) -> dict[str, Any]:
        reference["inertia_kgm2"] = rotate_to_occurrence(reference.get("inertia_kgm2"))
        tensor = reference.get("inertia_kgm2")
        reference["principal_moments_kg_m2"] = _eigenvalues_symmetric(tensor) if tensor is not None else None
        return reference

    if kind in ("box", "cube") and raw_dimensions is not None and all(value > 0.0 for value in raw_dimensions):
        dimensions = [float(value) * total_scale for value in raw_dimensions]
        center = point_in_occurrence(raw_center)
        if density is None and declared_mass is None:
            return {
                "dimensions_m": dimensions,
                "volume_m3": math.prod(dimensions),
                "mass_kg": None,
                "inertia_kgm2": None,
                "center_of_mass_m": center,
                "method": "independent closed-form rectangular solid; density or mass required",
            }
        reference = uniform_box_properties(dimensions, density if density is not None else 1.0)
        if density is None and declared_mass is not None:
            reference["mass_kg"] = declared_mass
            reference["inertia_kgm2"] = _mat_scale(reference["inertia_kgm2"], declared_mass)
        reference["center_of_mass_m"] = center
        reference["method"] = "independent closed-form rectangular solid"
        return finish(reference)
    if kind == "sphere" and raw_dimensions is not None:
        radius = raw_dimensions[0] * total_scale / 2.0
        dimensions = [2.0 * radius] * 3
        volume = 4.0 * math.pi * radius**3 / 3.0
        mass = density * volume if density is not None else declared_mass
        inertia_value = 2.0 * mass * radius**2 / 5.0 if mass is not None else None
        return finish({
            "dimensions_m": dimensions,
            "volume_m3": volume,
            "mass_kg": mass,
            "center_of_mass_m": point_in_occurrence(raw_center),
            "inertia_kgm2": [[inertia_value if i == j else 0.0 for j in range(3)] for i in range(3)] if inertia_value is not None else None,
            "method": "independent closed-form sphere",
        })
    if kind == "cylinder" and raw_dimensions is not None:
        radius = raw_dimensions[0] * total_scale / 2.0
        length = raw_dimensions[2] * total_scale
        dimensions = [2.0 * radius, 2.0 * radius, length]
        volume = math.pi * radius * radius * length
        mass = density * volume if density is not None else declared_mass
        if mass is None:
            ix = iy = iz = None
        else:
            ix = iy = mass * (3.0 * radius * radius + length * length) / 12.0
            iz = mass * radius * radius / 2.0
        return finish({
            "dimensions_m": dimensions,
            "volume_m3": volume,
            "mass_kg": mass,
            "center_of_mass_m": point_in_occurrence(raw_center),
            "inertia_kgm2": [[ix if i == j == 0 else iy if i == j == 1 else iz if i == j == 2 else 0.0 for j in range(3)] for i in range(3)] if mass is not None else None,
            "method": "independent closed-form cylinder about its centre",
        })
    mesh = info.get("mesh")
    if mesh is not None and info.get("closure") is not None:
        vertices = [point_in_occurrence(point) for point in mesh[0]]
        integrals = _mesh_closure_and_integrals(vertices, mesh[1])
        volume = integrals.get("volume")
        if volume is not None and volume > 0.0:
            mass = density * volume if density is not None else declared_mass
            unit_inertia = integrals.get("unit_inertia_center")
            if mass is None or unit_inertia is None:
                inertia = None
            elif density is not None:
                inertia = _mat_scale(unit_inertia, density)
            else:
                inertia = _mat_scale(unit_inertia, mass / volume)
            dimensions = [max(point[axis] for point in vertices) - min(point[axis] for point in vertices) for axis in range(3)]
            return {
                "dimensions_m": dimensions,
                "volume_m3": volume,
                "mass_kg": mass,
                "center_of_mass_m": integrals.get("center_of_mass"),
                "inertia_kgm2": inertia,
                "principal_moments_kg_m2": _eigenvalues_symmetric(inertia) if inertia is not None else None,
                "method": "independent signed-tetrahedron mesh integration",
            }
    volume = _number(info.get("raw", {}).get("volume_m3"))
    if volume is not None and volume > 0.0:
        volume *= total_scale**3
        mass = density * volume if density is not None else declared_mass
        return {"volume_m3": volume, "mass_kg": mass, "inertia_kgm2": None, "method": "declared volume; inertia requires a measurable solid"}
    return empty


# ---------------------------------------------------------------------------
# Package audit
# ---------------------------------------------------------------------------


def _rights_decision(record: Mapping[str, Any], action: str) -> tuple[str, str | None]:
    rights = record.get("rights")
    if not isinstance(rights, Mapping):
        return "unknown", None
    keys = {
        "display": ("display", "preview", "view"),
        "collision": ("collision", "view"),
        "dynamics": ("dynamics", "physics"),
        "manufacture": ("manufacture", "manufacturing"),
    }[action]
    for key in keys:
        if key in rights:
            value = rights[key]
            return (value if value in {"allowed", "denied", "unknown"} else "unknown"), key
    return "unknown", None


def _dependency_right_decisions(dependencies: Any, diagnostics: _Diagnostics) -> dict[str, str]:
    """Fold explicitly declared dependency rights without inventing missing ones."""
    decisions = {action: "allowed" for action in ACTIONS}
    if not isinstance(dependencies, Sequence) or isinstance(dependencies, (str, bytes, bytearray)):
        return decisions

    def walk(items: Sequence[Any]) -> None:
        for dependency in items:
            if not isinstance(dependency, Mapping):
                continue
            raw_rights = dependency.get("rights")
            if isinstance(raw_rights, Mapping):
                for action in ACTIONS:
                    decision, key = _rights_decision(dependency, action)
                    if key is None:
                        continue
                    raw_decision = raw_rights[key]
                    if raw_decision not in {"allowed", "denied", "unknown"}:
                        diagnostics.add("invalid_rights", f"invalid dependency rights decision for {action}: {raw_decision!r}")
                        decision = "unknown"
                    if decision == "denied":
                        decisions[action] = "denied"
                        diagnostics.add("dependency_rights_denied", f"dependency {dependency.get('path', '<missing>')!r} denies {action}")
                    elif decision == "unknown":
                        if decisions[action] != "denied":
                            decisions[action] = "unknown"
                        diagnostics.add("dependency_rights_unknown", f"dependency {dependency.get('path', '<missing>')!r} leaves {action} unknown")
            nested = dependency.get("dependencies")
            if isinstance(nested, Sequence) and not isinstance(nested, (str, bytes, bytearray)):
                walk(nested)

    walk(dependencies)
    return decisions


def _part_candidates(record: Mapping[str, Any]) -> dict[str, bool]:
    display = any(record.get(key) is not None for key in ("display_mesh", "display", "visual", "visual_geometry", "visible_geometry"))
    collider = any(record.get(key) is not None for key in ("collider", "collision", "collision_geometry"))
    solid = any(record.get(key) is not None for key in ("engineering_solid", "precision_solid", "manufacturing_solid", "solid"))
    inertial = any(record.get(key) is not None for key in ("mass_kg", "mass", "inertia_kgm2", "inertia_kg_m2", "inertia", "density_kg_m3", "density"))
    return {
        "display": display or collider or solid,
        "collision": display or collider or solid,
        "dynamics": solid or inertial,
        "manufacture": display or collider or solid,
    }


def _role(record: Mapping[str, Any], names: Sequence[str]) -> Any:
    for name in names:
        if record.get(name) is not None:
            value = record[name]
            if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)) and len(value) == 1 and isinstance(value[0], Mapping):
                return value[0]
            return value
    return None


def _parts(record: Mapping[str, Any]) -> list[dict[str, Any]]:
    occurrences = record.get("occurrences")
    if isinstance(occurrences, Sequence) and not isinstance(occurrences, (str, bytes, bytearray)):
        return [dict(item) for item in occurrences if isinstance(item, Mapping)]
    properties = record.get("properties") if isinstance(record.get("properties"), Mapping) else {}
    for container in (record, properties):
        for key in ("parts", "links", "bodies"):
            values = container.get(key)
            if isinstance(values, Sequence) and not isinstance(values, (str, bytes, bytearray)):
                result = [dict(item) for item in values if isinstance(item, Mapping)]
                if result:
                    # MJCF keeps geometry in separate arrays keyed by body id.
                    if record.get("visual_geometry") is not None or record.get("collision_geometry") is not None:
                        visuals = record.get("visual_geometry") or []
                        collisions = record.get("collision_geometry") or []
                        for part in result:
                            body_id = part.get("id") or part.get("path")
                            for geom in visuals:
                                if geom.get("body_id") == body_id:
                                    part.setdefault("display_mesh", geom)
                            for geom in collisions:
                                if geom.get("body_id") == body_id:
                                    part.setdefault("collider", geom)
                            inertia = part.get("inertia")
                            if isinstance(inertia, Mapping):
                                if inertia.get("mass_kg") is not None:
                                    part.setdefault("mass_kg", inertia.get("mass_kg"))
                                if inertia.get("center_of_mass_local_m") is not None:
                                    part.setdefault("center_of_mass_m", inertia.get("center_of_mass_local_m"))
                                if inertia.get("principal_moments_kg_m2") is not None:
                                    part["inertia_kgm2"] = {
                                        "principal_moments_kg_m2": inertia.get("principal_moments_kg_m2"),
                                        "inertial_frame_rotation_xyzw": inertia.get("inertial_frame_rotation_xyzw"),
                                    }
                    return result
    if any(key in properties for key in ("shape", "geometry", "solid", "engineering_solid", "display_mesh", "collider", "mass_kg", "density_kg_m3")):
        part = dict(properties)
        for key in ("display_mesh", "display", "collider", "collision", "engineering_solid", "solid", "mass_kg", "inertia_kgm2", "inertia_kg_m2", "density_kg_m3"):
            if key in record:
                part[key] = record[key]
        return [part]
    if any(key in record for key in ("shape", "geometry", "solid", "engineering_solid", "display_mesh", "collider", "mass_kg", "density_kg_m3", "inertia_kg_m2", "visual_geometry", "collision_geometry")):
        return [dict(record)]
    return []


def _status_for(action_allowed: bool | None, diagnostics: _Diagnostics, rights: str, action: str) -> str:
    if action_allowed is True:
        return "qualified"
    if rights == "denied":
        return "denied"
    if any(entry["code"] in {
        "flipped_scale", "non_rigid_scale", "zero_scale", "invalid_quaternion", "non_unit_quaternion",
        "invalid_mass", "invalid_density", "invalid_inertial_field", "non_positive_mass", "invalid_inertia", "non_symmetric_inertia", "non_positive_inertia",
        "impossible_inertia", "mass_mismatch", "inertia_mismatch", "duplicate_mass_source", "conflicting_mass_sources",
        "duplicated_visual_collider_mass", "open_solid", "closure_conflict", "invalid_bounds", "inconsistent_mesh_orientation", "degenerate_mesh",
        "invalid_dimensions", "dimension_bounds_mismatch", "invalid_volume", "volume_mismatch", "reference_conflict", "reference_mismatch", "center_of_mass_mismatch",
        "invalid_geometry_hash", "hash_mismatch", "invalid_source_units", "invalid_package_identity", "dependency_hash_mismatch", "invalid_rights", "invalid_reference",
    } for entry in diagnostics.entries):
        return "rejected"
    if action_allowed is False and any(entry["code"] in {"collider_coverage_insufficient", "collider_not_closed", "invalid_collider"} for entry in diagnostics.entries):
        return "rejected"
    return "review_required"


def _audit_single(
    input_record: Any,
    *,
    reference: Mapping[str, Any] | None,
    rel_tol: float,
    abs_tol: float,
    coverage_tolerance: float,
    base: str | Path | None = None,
) -> dict[str, Any]:
    diagnostics = _Diagnostics()
    record = _plain(input_record)
    if not isinstance(record, Mapping):
        diagnostics.add("invalid_package", "asset record must be a mapping")
        record = {}
    record = dict(record)
    reference_valid = _validate_reference(reference, diagnostics)
    package_id = record.get("package_id")
    revision = record.get("revision")
    if not isinstance(package_id, str) or not package_id or not isinstance(revision, str) or not revision:
        diagnostics.add("invalid_package_identity", "package_id and revision must be non-empty strings")
    dependencies_complete = True
    root_hash = record.get("sha256")
    if not _valid_sha(root_hash):
        diagnostics.add("invalid_package_hash", "asset sha256 must be 64 lowercase hexadecimal characters")
        dependencies_complete = False
    else:
        actual = _file_sha256(record.get("path"), base=base)
        if actual is None:
            diagnostics.add("package_unavailable", "asset path is not a readable local file", path=str(record.get("path", "")))
            dependencies_complete = False
        elif actual != root_hash:
            diagnostics.add("hash_mismatch", "asset bytes do not match the declared SHA-256", path=str(record.get("path", "")))
            dependencies_complete = False
    source = record.get("source") if isinstance(record.get("source"), Mapping) else {}
    mpu = _positive_number(source.get("metres_per_unit"))
    if mpu is None:
        diagnostics.add("invalid_source_units", "source.metres_per_unit must be finite and positive")
        mpu = 1.0
    if source.get("hand", "right") != "right":
        diagnostics.add("unsupported_source_handedness", "only a right-handed source frame is accepted without an explicit conversion")
    if source.get("up", "Z") not in ("Z", "z"):
        diagnostics.add("unsupported_source_up_axis", "the audit requires an already Z-up normalized occurrence frame")
    record_path = record.get("path")
    try:
        if isinstance(record_path, (str, Path)):
            root_path = Path(record_path)
            record_base = (Path(base) / root_path.parent) if base is not None and not root_path.is_absolute() else root_path.parent
            dependency_base = Path(base) if base is not None else record_base
        else:
            record_base = Path(base) if base is not None else None
            dependency_base = record_base
    except (TypeError, ValueError):
        record_base = None
        dependency_base = None
    dependencies = record.get("dependencies", [])
    dependency_entries = _dependency_entries(dependencies)
    if not isinstance(dependencies, Sequence) or isinstance(dependencies, (str, bytes, bytearray)):
        diagnostics.add("invalid_dependencies", "dependencies must be a list")
        dependencies_complete = False
    for entry in dependency_entries:
        if entry["sha256"] is None:
            dependencies_complete = False
            diagnostics.add("invalid_dependency_hash", f"dependency {entry['path']!r} has no valid SHA-256")
    def verify_dependencies(items: Any, base: Path | None) -> None:
        nonlocal dependencies_complete
        if not isinstance(items, Sequence) or isinstance(items, (str, bytes, bytearray)):
            return
        for dependency in items:
            if not isinstance(dependency, Mapping):
                dependencies_complete = False
                diagnostics.add("invalid_dependency", "each dependency must be a mapping")
                continue
            label = str(dependency.get("path") or dependency.get("uri") or dependency.get("id") or "<missing>")
            unavailable = dependency.get("status") in {"unavailable", "missing", "rejected"} or dependency.get("resolved") is False
            dependency_hash = dependency.get("sha256")
            if not _valid_sha(dependency_hash):
                dependencies_complete = False
            dependency_path = dependency.get("resolved") or dependency.get("resolved_path") or dependency.get("path") or dependency.get("uri")
            actual = _file_sha256(dependency_path, base=base)
            if unavailable or actual is None:
                dependencies_complete = False
                diagnostics.add("dependency_unavailable", f"dependency {label!r} is unavailable or is not a readable local file", path=label)
            elif _valid_sha(dependency_hash) and actual != dependency_hash:
                dependencies_complete = False
                diagnostics.add("dependency_hash_mismatch", f"dependency {label!r} bytes do not match its SHA-256", path=label)
            nested = dependency.get("dependencies")
            if isinstance(nested, Sequence) and not isinstance(nested, (str, bytes, bytearray)):
                nested_base = _local_file(dependency_path, base=base)
                verify_dependencies(nested, nested_base.parent if nested_base is not None else base)

    verify_dependencies(dependencies, dependency_base)
    dependency_rights = _dependency_right_decisions(dependencies, diagnostics)
    dependency_hash = dependency_set_hash(dependency_entries)
    global_fatal = not reference_valid or any(entry["code"] in {"invalid_package_identity", "invalid_package_hash", "hash_mismatch", "invalid_source_units", "unsupported_source_handedness", "unsupported_source_up_axis"} for entry in diagnostics.entries)

    parts = _parts(record)
    if not parts:
        diagnostics.add("missing_occurrences", "no auditable occurrence or part was supplied")
    all_measurements: list[dict[str, Any]] = []
    part_results: list[dict[str, Any]] = []
    physical_parts: list[dict[str, Any]] = []
    rights = {action: _rights_decision(record, action)[0] for action in ACTIONS}
    raw_rights = record.get("rights")
    if raw_rights is not None and not isinstance(raw_rights, Mapping):
        diagnostics.add("invalid_rights", "rights must be a mapping of action decisions")
    elif isinstance(raw_rights, Mapping):
        for action, decision in raw_rights.items():
            if decision not in {"allowed", "denied", "unknown"}:
                diagnostics.add("invalid_rights", f"invalid rights decision for {action}: {decision!r}")
    effective_rights: dict[str, str] = {}
    for action in ACTIONS:
        decisions = (rights[action], dependency_rights[action])
        effective_rights[action] = "denied" if "denied" in decisions else "unknown" if "unknown" in decisions else "allowed"

    for index, part in enumerate(parts):
        part = dict(part)
        part_path = str(part.get("path") or part.get("id") or f"occurrence[{index}]")
        transform = _transform(part, path=part_path, diagnostics=diagnostics)
        local_diag_start = len(diagnostics.entries)
        display_raw = _role(part, ("display_mesh", "display", "visual", "visual_geometry", "visible_geometry"))
        collider_raw = _role(part, ("collider", "collision", "collision_geometry"))
        solid_raw = _role(part, ("engineering_solid", "precision_solid", "manufacturing_solid", "solid"))
        # A nested geometry role is also accepted when explicitly labelled.
        geometry = part.get("geometry")
        if isinstance(geometry, Mapping):
            geometry_role = str(geometry.get("role", "")).lower()
            if geometry_role in {"solid", "engineering", "manufacturing"} and solid_raw is None:
                solid_raw = geometry
            elif geometry_role in {"collision", "collider"} and collider_raw is None:
                collider_raw = geometry
            elif geometry_role in {"display", "visual"} and display_raw is None:
                display_raw = geometry
        display_info = _geometry_info(display_raw, role="display", default_mpu=mpu, path=part_path + "/display", diagnostics=diagnostics, base=dependency_base)
        collider_info = _geometry_info(collider_raw, role="collider", default_mpu=mpu, path=part_path + "/collider", diagnostics=diagnostics, base=dependency_base)
        solid_info = _geometry_info(solid_raw, role="engineering_solid", default_mpu=mpu, path=part_path + "/solid", diagnostics=diagnostics, base=dependency_base)
        candidates = _part_candidates(part)
        if solid_raw is not None:
            candidates["dynamics"] = True
            candidates["manufacture"] = True
        if display_raw is not None or collider_raw is not None or solid_raw is not None:
            candidates["display"] = True
            candidates["collision"] = True
            candidates["manufacture"] = True

        inertial_invalid = False
        declared_mass, mass_status = _mass(part)
        density, density_status = _density(part)
        if density is None and density_status not in {"invalid", "rejected", "unknown"} and solid_info is not None:
            density, density_status = _density(solid_info["raw"])
        if declared_mass is None and mass_status not in {"invalid", "rejected", "unknown"} and solid_info is not None:
            declared_mass, mass_status = _mass(solid_info["raw"])
        if mass_status in {"unknown", "missing"}:
            declared_mass = None
            diagnostics.add("unknown_inertial_field", "declared mass is unknown; it was not used as evidence", path=part_path, severity="warning")
        if density_status in {"unknown", "missing"}:
            density = None
            diagnostics.add("unknown_inertial_field", "declared density is unknown; it was not used as evidence", path=part_path, severity="warning")
        if declared_mass is not None and (not math.isfinite(declared_mass) or declared_mass <= 0.0):
            diagnostics.add("invalid_mass", f"mass must be finite and positive, got {declared_mass}", path=part_path)
            declared_mass = None
            inertial_invalid = True
        if density is not None and (not math.isfinite(density) or density <= 0.0):
            diagnostics.add("invalid_density", f"density must be finite and positive, got {density}", path=part_path)
            density = None
            inertial_invalid = True
        if mass_status in {"invalid", "rejected"} or density_status in {"invalid", "rejected", "unsupported_density_unit"}:
            diagnostics.add("invalid_inertial_field", f"inertial field status is {mass_status or density_status}", path=part_path)
            inertial_invalid = True
            declared_mass = None if mass_status in {"invalid", "rejected"} else declared_mass
            density = None if density_status in {"invalid", "rejected", "unsupported_density_unit"} else density

        # Collect geometry mass records without ever adding visual and collision
        # masses together.  An explicit inertial record remains authoritative.
        geometry_masses: list[tuple[str, float]] = []
        for role_name, info in (("display", display_info), ("collider", collider_info), ("solid", solid_info)):
            if info is None:
                continue
            geometry_mass, geometry_status = _mass(info["raw"])
            if geometry_status in {"unknown", "missing"}:
                continue
            if geometry_status in {"invalid", "rejected"}:
                inertial_invalid = True
                diagnostics.add("invalid_inertial_field", f"{role_name} geometry has an invalid mass field", path=part_path)
                continue
            if geometry_mass is not None:
                geometry_masses.append((role_name, geometry_mass))
        if len(geometry_masses) >= 2 and declared_mass is None:
            diagnostics.add("duplicate_mass_source", "multiple geometry mass records require one authoritative inertial record", path=part_path)
            declared_mass = None
        elif geometry_masses and declared_mass is not None:
            visual_collider = [value for role_name, value in geometry_masses if role_name in {"display", "collider"}]
            if len(visual_collider) == 2 and visual_collider[0] > 0.0 and visual_collider[1] > 0.0:
                if abs(declared_mass - sum(visual_collider)) <= abs_tol + rel_tol * abs(declared_mass):
                    diagnostics.add("duplicated_visual_collider_mass", "declared mass equals visual plus collider mass; refusing to count both", path=part_path)
            for role_name, value in geometry_masses:
                if abs(declared_mass - value) > abs_tol + rel_tol * max(abs(declared_mass), abs(value)):
                    # A sum is handled by the specific duplicate control above;
                    # other disagreements are ambiguous and must not be guessed.
                    if not (len(visual_collider) == 2 and abs(declared_mass - sum(visual_collider)) <= abs_tol + rel_tol * abs(declared_mass)):
                        diagnostics.add("conflicting_mass_sources", f"{role_name} mass disagrees with the authoritative mass", path=part_path)

        scale = transform.get("uniform_scale")
        if scale is None and transform.get("valid"):
            scale = 1.0
        calculated = _reference_from_geometry(
            solid_info,
            density=density,
            declared_mass=declared_mass,
            scale=scale or 1.0,
            local_transform=(solid_info or {}).get("local_transform"),
        )
        if solid_info is not None:
            declared_volume, volume_status = _field_number(solid_info["raw"], ("volume_m3",))
            if volume_status in {"invalid", "rejected"}:
                diagnostics.add("invalid_volume", "declared solid volume is invalid", path=part_path + "/solid")
                inertial_invalid = True
            elif declared_volume is not None and calculated.get("volume_m3") is not None:
                volume_reference = calculated["volume_m3"]
                volume_error = abs(declared_volume - volume_reference)
                if volume_error > abs_tol + rel_tol * max(abs(volume_reference), 1.0e-30):
                    diagnostics.add("volume_mismatch", "declared volume disagrees with the independent solid measurement", path=part_path + "/solid")
        if reference is not None:
            # A caller-supplied reference is an additional independent oracle,
            # never a replacement for the geometry-derived reference.
            for key in ("mass_kg", "volume_m3", "inertia_kgm2", "dimensions_m", "center_of_mass_m"):
                if key in reference and calculated.get(key) is not None and reference.get(key) is not None:
                    difference = _flat_difference(calculated[key], reference[key])
                    reference_scale = max((abs(value) for value in _numeric_leaves(reference[key])), default=0.0)
                    if difference is not None and difference > abs_tol + rel_tol * reference_scale:
                        diagnostics.add("reference_conflict", f"geometry reference and supplied {key} reference disagree", path=part_path)
        observed_mass = declared_mass if declared_mass is not None else calculated.get("mass_kg")
        raw_inertia = _inertia_raw(part)
        if raw_inertia is None and solid_info is not None:
            raw_inertia = _inertia_raw(solid_info["raw"])
        declared_tensor, principal_moments, inertia_status = _parse_inertia(raw_inertia)
        if inertia_status in {"invalid", "rejected"}:
            diagnostics.add("invalid_inertia", "declared inertia field is invalid", path=part_path)
            inertial_invalid = True
            declared_tensor = None
        elif inertia_status in {"unknown", "missing"}:
            diagnostics.add("unknown_inertial_field", "declared inertia is unknown; it was not used as evidence", path=part_path, severity="warning")
            declared_tensor = None
        inertia_ok = False
        moments: list[float] | None = None
        if declared_tensor is not None:
            inertia_ok, moments = _valid_inertia(declared_tensor, diagnostics, part_path + "/inertia")
        observed_tensor = declared_tensor if declared_tensor is not None else calculated.get("inertia_kgm2")
        if observed_tensor is not None and declared_tensor is None:
            inertia_ok, moments = _valid_inertia(observed_tensor, diagnostics, part_path + "/inertia")
        if declared_mass is None and observed_mass is not None and (not math.isfinite(observed_mass) or observed_mass <= 0.0):
            diagnostics.add("non_positive_mass", "calculated mass must be positive", path=part_path)
            observed_mass = None
        if density is not None and calculated.get("mass_kg") is not None and observed_mass is not None:
            mass_measurement = _measurement(
                f"{part_path}/mass_kg", observed_mass, calculated["mass_kg"], units="kg",
                method=calculated.get("method", "independent mass reference"), rel_tol=rel_tol, abs_tol=abs_tol,
            )
            all_measurements.append(mass_measurement)
            if mass_measurement["within_tolerance"] is False:
                diagnostics.add("mass_mismatch", f"mass differs from independent reference by {mass_measurement['error']}", path=part_path)
        if calculated.get("inertia_kgm2") is not None and observed_tensor is not None:
            inertia_measurement = _measurement(
                f"{part_path}/inertia_kgm2", observed_tensor, calculated["inertia_kgm2"], units="kg*m^2",
                method=calculated.get("method", "independent inertia reference"), rel_tol=rel_tol, abs_tol=abs_tol,
            )
            all_measurements.append(inertia_measurement)
            if inertia_measurement["within_tolerance"] is False:
                diagnostics.add("inertia_mismatch", f"inertia differs from independent reference by {inertia_measurement['error']}", path=part_path)
        if reference is not None:
            for key, unit in (("mass_kg", "kg"), ("inertia_kgm2", "kg*m^2"), ("dimensions_m", "m"), ("volume_m3", "m^3"), ("center_of_mass_m", "m")):
                if key not in reference:
                    continue
                observed = {"mass_kg": observed_mass, "inertia_kgm2": observed_tensor, "dimensions_m": calculated.get("dimensions_m"), "volume_m3": calculated.get("volume_m3"), "center_of_mass_m": calculated.get("center_of_mass_m")}.get(key)
                if observed is None:
                    continue
                measurement = _measurement(f"{part_path}/{key}", observed, reference[key], units=unit, method="caller-supplied independent reference", rel_tol=rel_tol, abs_tol=abs_tol)
                all_measurements.append(measurement)
                if measurement["within_tolerance"] is False:
                    diagnostics.add("reference_mismatch", f"{key} differs from the supplied independent reference", path=part_path)

        declared_center, com_status, com_frame, com_origin = _declared_com(part, mpu)
        calculated_center = calculated.get("center_of_mass_m")
        if com_status in {"invalid", "rejected"}:
            diagnostics.add("invalid_inertial_field", "declared center of mass is invalid", path=part_path)
            inertial_invalid = True
        elif com_status in {"unknown", "missing"}:
            diagnostics.add("unknown_inertial_field", "declared center of mass is unknown", path=part_path, severity="warning")
        elif declared_center is not None:
            # SDF/MJCF origin fields can be source element paths; only explicit
            # non-path origin semantics affect the vector comparison.
            origin_kind = com_origin if com_origin and not com_origin.startswith("/") else None
            body_frames = {"body", "link", "local", "occurrence", "occurrence_body", "prototype"}
            world_frames = {"world", "occurrence_world", "scene"}
            reference_center = None
            if origin_kind not in {None, "body", "link", "body_origin", "link_origin", "occurrence_origin"}:
                diagnostics.add("unsupported_com_origin", f"center of mass origin {origin_kind!r} is not a body-origin position", path=part_path)
                inertial_invalid = True
            elif com_frame.lower() in body_frames:
                reference_center = calculated_center
            elif com_frame.lower() in world_frames and transform.get("valid"):
                occurrence_rotation = _quat_matrix(transform["quaternion"])
                if calculated_center is not None:
                    reference_center = _add(transform["translation"], _rotate_point(calculated_center, occurrence_rotation))
            else:
                diagnostics.add("unsupported_com_frame", f"center of mass frame {com_frame!r} requires an explicit conversion", path=part_path)
                inertial_invalid = True
            if reference_center is None and not inertial_invalid:
                diagnostics.add("com_reference_unavailable", "no independent center-of-mass reference is available", path=part_path)
                inertial_invalid = True
            if reference_center is not None:
                com_measurement = _measurement(
                    f"{part_path}/center_of_mass_m",
                    declared_center,
                    reference_center,
                    units="m",
                    method="declared COM compared with independent solid integration",
                    rel_tol=rel_tol,
                    abs_tol=abs_tol,
                )
                all_measurements.append(com_measurement)
                if com_measurement["within_tolerance"] is False:
                    diagnostics.add("center_of_mass_mismatch", "declared COM differs from the independent solid reference", path=part_path)
                    inertial_invalid = True

        display_bounds = _world_bounds(display_info, transform)
        collider_bounds = _world_bounds(collider_info, transform)
        solid_bounds = _world_bounds(solid_info, transform)
        target_bounds = solid_bounds or display_bounds
        coverage = _coverage(collider_bounds, target_bounds)
        if coverage is None and collider_info is not None and display_info is not None:
            collider_hash, display_hash = collider_info.get("sha256"), display_info.get("sha256")
            if collider_hash and collider_hash == display_hash and collider_bounds is not None and display_bounds is not None:
                coverage = 1.0
        if coverage is not None:
            coverage_measurement = _measurement(
                f"{part_path}/collider_coverage", coverage, 1.0, units="ratio",
                method="world AABB intersection / target bounds volume", rel_tol=rel_tol, abs_tol=coverage_tolerance,
            )
            all_measurements.append(coverage_measurement)
            if coverage < 1.0 - coverage_tolerance:
                diagnostics.add("collider_coverage_insufficient", f"collider covers {coverage:.6g} of the target bounds; full coverage is required", path=part_path + "/collider")
        display_payload_ok = display_info is not None and display_info.get("valid", False) and (
            display_info.get("geometry_available", False) or bool(display_info.get("payload")) or bool(display_info.get("sha256"))
        )
        collider_payload_ok = collider_info is not None and collider_info.get("valid", False) and (
            collider_info.get("geometry_available", False) or bool(collider_info.get("payload")) or bool(collider_info.get("sha256"))
        )
        collider_closed = collider_info is not None and collider_info.get("closed") is True
        if collider_info is not None and not collider_closed:
            diagnostics.add("collider_not_closed", "collision geometry does not establish a closed solid", path=part_path + "/collider")
        solid_payload_ok = solid_info is not None and solid_info.get("valid", False) and solid_info.get("geometry_available", False)
        solid_closed = solid_info is not None and solid_info.get("closed") is True
        solid_dimensions_ok = solid_info is not None and (
            solid_info.get("dimensions_m") is not None or solid_info.get("mesh") is not None or solid_info.get("bounds_m") is not None
        )
        for action, decision in rights.items():
            if decision not in {"allowed", "denied", "unknown"}:
                diagnostics.add("invalid_rights", f"invalid rights decision for {action}", path=part_path)
        transform_ok = transform.get("valid", False) and not global_fatal and dependencies_complete
        display_ok = bool(transform_ok and display_payload_ok and effective_rights["display"] == "allowed")
        collision_ok = bool(
            transform_ok and collider_payload_ok and collider_closed and coverage is not None and coverage >= 1.0 - coverage_tolerance and effective_rights["collision"] == "allowed"
        )
        dynamics_ok = bool(
            transform_ok and solid_payload_ok and solid_closed and solid_dimensions_ok and observed_mass is not None and observed_mass > 0.0
            and inertia_ok and observed_tensor is not None and effective_rights["dynamics"] == "allowed" and not inertial_invalid
            and not any(entry["code"] in {"invalid_mass", "invalid_density", "invalid_inertial_field", "invalid_inertia", "mass_mismatch", "inertia_mismatch", "reference_mismatch", "reference_conflict", "duplicate_mass_source", "duplicated_visual_collider_mass", "conflicting_mass_sources", "invalid_volume", "volume_mismatch", "dimension_bounds_mismatch", "center_of_mass_mismatch", "unsupported_com_frame", "unsupported_com_origin", "com_reference_unavailable"} for entry in diagnostics.entries[local_diag_start:])
        )
        manufacture_ok = bool(
            transform_ok and solid_payload_ok and solid_closed and solid_dimensions_ok and effective_rights["manufacture"] == "allowed"
            and not any(entry["code"] in {"open_solid", "closure_conflict", "invalid_bounds", "invalid_dimensions", "dimension_bounds_mismatch", "invalid_volume", "volume_mismatch"} for entry in diagnostics.entries[local_diag_start:])
        )
        if display_raw is None:
            display_ok = False
        if collider_raw is None:
            collision_ok = False
        if solid_raw is None:
            dynamics_ok = False
            manufacture_ok = False
        if not transform_ok:
            display_ok = collision_ok = dynamics_ok = manufacture_ok = False
        if effective_rights["display"] == "denied":
            display_ok = False
        if effective_rights["collision"] == "denied":
            collision_ok = False
        if effective_rights["dynamics"] == "denied":
            dynamics_ok = False
        if effective_rights["manufacture"] == "denied":
            manufacture_ok = False
        # Missing evidence is unknown, not a passed or a physical rejection.
        display_check: bool | None = display_ok if display_payload_ok or display_raw is not None else None
        collision_check: bool | None = collision_ok if collider_payload_ok or collider_raw is not None else None
        dynamics_check: bool | None = dynamics_ok if solid_payload_ok and observed_mass is not None and observed_tensor is not None else None
        manufacture_check: bool | None = manufacture_ok if solid_payload_ok else None
        if display_raw is None and candidates["display"]:
            display_check = False
        if collider_raw is None and candidates["collision"]:
            collision_check = False
        if solid_raw is None and candidates["dynamics"]:
            dynamics_check = False
        if solid_raw is None and candidates["manufacture"]:
            manufacture_check = False
        rotation = _quat_matrix(transform["quaternion"])
        world_tensor = None
        if observed_tensor is not None and transform.get("valid"):
            world_tensor = _mat_mul(_mat_mul(rotation, observed_tensor), _mat_transpose(rotation))
        body_center = calculated.get("center_of_mass_m")
        world_center = None
        if body_center is not None and transform.get("valid"):
            # The reference center already includes the uniform occurrence scale.
            world_center = _add(transform["translation"], _rotate_point(body_center, rotation))
        part_result = {
            "id": part_path,
            "candidates": candidates,
            "checks": {"display": display_check, "collision": collision_check, "dynamics": dynamics_check, "manufacture": manufacture_check},
            "transform": {"valid": transform_ok, "scale": transform.get("scale"), "rotation_xyzw": transform.get("quaternion")},
            "collider_coverage": coverage,
            "world_bounds": {
                "display_m": display_bounds,
                "collider_m": collider_bounds,
                "engineering_solid_m": solid_bounds,
            },
            "physical": {
                "mass_kg": observed_mass,
                "density_kg_m3": density,
                "volume_m3": calculated.get("volume_m3"),
                "inertia_kgm2": observed_tensor,
                "body_inertia_kgm2": observed_tensor,
                "world_inertia_kgm2": world_tensor,
                "principal_moments_kg_m2": moments,
                "center_of_mass_m": body_center,
                "center_of_mass_body_m": body_center,
                "center_of_mass_world_m": world_center,
                "declared_center_of_mass_m": declared_center,
                "declared_center_of_mass_frame": com_frame,
                "declared_center_of_mass_origin": com_origin,
                "declared_center_of_mass_status": com_status,
                "frame": "occurrence/body (xyzw rotation retained separately)",
                "method": calculated.get("method"),
            },
        }
        part_results.append(part_result)
        if solid_raw is not None:
            physical_parts.append(part_result["physical"])

    # Aggregate only one inertial record per occurrence; never sum geometry roles.
    aggregate_mass = None
    aggregate_inertia = None
    if len(part_results) == 1:
        aggregate_mass = part_results[0]["physical"]["mass_kg"]
        aggregate_inertia = part_results[0]["physical"]["inertia_kgm2"]
    elif part_results and all(part["physical"]["mass_kg"] is not None for part in part_results):
        aggregate_mass = sum(part["physical"]["mass_kg"] for part in part_results)
    verdicts: dict[str, dict[str, Any]] = {}
    for action in ACTIONS:
        relevant = [part for part in part_results if part["candidates"].get(action, False)]
        checks = [part["checks"].get(action) for part in relevant]
        allowed = bool(relevant) and all(check is True for check in checks) and not global_fatal and dependencies_complete
        action_diagnostics = diagnostics
        status = _status_for(allowed, action_diagnostics, effective_rights[action], action)
        if not relevant:
            status = "review_required"
        elif not allowed and status == "qualified":
            status = "review_required"
        evidence_measurements = [item for item in all_measurements if action in {"dynamics", "manufacture"} or item["name"].endswith("collider_coverage")]
        if action == "display":
            evidence_measurements = [item for item in all_measurements if item["name"].endswith("dimensions_m")]
        errors = [item["error"] for item in evidence_measurements if item.get("error") is not None]
        evidence = {
            "method": "independent offline package audit; no provider eligibility flag is trusted",
            "reference": "closed-form primitive / signed-mesh reference and caller reference when supplied",
            "error": max(errors) if errors else None,
            "numerical_error": errors,
            "measurements": evidence_measurements,
            "dependency_set_hash": dependency_hash,
            "rights": effective_rights[action],
            "colliders": [part["collider_coverage"] for part in part_results],
        }
        verdict = {
            "action": action,
            "allowed": allowed,
            "eligible": allowed,
            "status": status,
            "verdict": status,
            "reason": "qualified" if allowed else ("rights denied" if effective_rights[action] == "denied" else "required evidence is missing, unknown, or invalid"),
            "diagnostics": diagnostics.strings,
            "evidence": evidence,
            "measurements": evidence_measurements,
        }
        verdicts[action] = verdict
    result: dict[str, Any] = {
        "package_id": package_id,
        "revision": revision,
        "status": "qualified" if all(verdicts[action]["allowed"] for action in ACTIONS) else "not_qualified",
        "verdicts": verdicts,
        "eligible": {"preview": verdicts["display"]["allowed"], "display": verdicts["display"]["allowed"], "collision": verdicts["collision"]["allowed"], "dynamics": verdicts["dynamics"]["allowed"], "manufacture": verdicts["manufacture"]["allowed"]},
        "dependency_set_hash": dependency_hash,
        "dependency_set": {"sha256": dependency_hash, "complete": dependencies_complete, "dependencies": dependency_entries},
        "diagnostics": diagnostics.strings,
        "diagnostic_codes": diagnostics.codes,
        "diagnostic_details": diagnostics.entries,
        "parts": part_results,
        "measurements": all_measurements,
        "physical": physical_parts[0] if len(physical_parts) == 1 else {"parts": physical_parts},
        "mass_kg": aggregate_mass,
        "inertia_kgm2": aggregate_inertia,
        "units": {"length": "m", "mass": "kg", "density": "kg/m^3", "inertia": "kg*m^2"},
    }
    for action in ACTIONS:
        result[action] = verdicts[action]
    return result


def audit_package(
    record: Mapping[str, Any] | Any,
    *,
    reference: Mapping[str, Any] | None = None,
    provider_result: Mapping[str, Any] | Any | None = None,
    rel_tol: float = 1.0e-6,
    abs_tol: float = 1.0e-12,
    coverage_tolerance: float = 1.0e-6,
    tolerance: float | None = None,
    base: str | Path | None = None,
    provider_base: str | Path | None = None,
) -> dict[str, Any]:
    """Audit one package and optionally a separate provider result.

    The input is treated as read-only.  ``reference`` may contain independent
    ``mass_kg``, ``inertia_kgm2``, ``dimensions_m``, ``volume_m3`` or
    ``center_of_mass_m`` values.  ``provider_result`` is audited as a separate
    record under ``provider_result``; it never silently replaces the owned
    package's verdict.  ``tolerance`` is a convenience alias for both relative
    and absolute numerical tolerances.  ``base`` is the approved local package
    root for relative asset/geometry paths; ``provider_base`` optionally gives
    a separate provider result its own approved root.  No path is searched or
    fetched when these roots are omitted.
    """
    if tolerance is not None:
        value = _positive_number(tolerance)
        if value is None:
            raise ValueError("tolerance must be finite and positive")
        rel_tol = abs_tol = value
    numeric_tolerances = [_number(value) for value in (rel_tol, abs_tol, coverage_tolerance)]
    if any(value is None for value in numeric_tolerances) or any(value < 0.0 for value in numeric_tolerances if value is not None):
        raise ValueError("tolerances must be finite, non-negative numbers")
    rel_tol, abs_tol, coverage_tolerance = (float(value) for value in numeric_tolerances)  # type: ignore[misc]
    reference = _plain(reference) if reference is not None else None
    result = _audit_single(record, reference=reference, rel_tol=rel_tol, abs_tol=abs_tol, coverage_tolerance=coverage_tolerance, base=base)
    if provider_result is not None:
        provider = _audit_single(
            provider_result,
            reference=reference,
            rel_tol=rel_tol,
            abs_tol=abs_tol,
            coverage_tolerance=coverage_tolerance,
            base=provider_base if provider_base is not None else base,
        )
        result["provider_result"] = provider
        result["provider_verdicts"] = provider["verdicts"]
        result["diagnostics"] = sorted(result["diagnostics"] + ["provider_result_audited_separately: provider verdicts are independent"])
    return _json_safe(result)


def qualify_package(record: Mapping[str, Any] | Any, **kwargs: Any) -> dict[str, Any]:
    """Alias for :func:`audit_package` for service/registry call sites."""
    return audit_package(record, **kwargs)


def qualify_asset(record: Mapping[str, Any] | Any, **kwargs: Any) -> dict[str, Any]:
    """Asset-contract spelling of :func:`audit_package`."""
    return audit_package(record, **kwargs)
