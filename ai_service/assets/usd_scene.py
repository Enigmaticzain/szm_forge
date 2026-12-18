"""Read a local OpenUSD stage into the Forge metre / Z-up asset exchange.

OpenUSD is an optional runtime dependency. This adapter deliberately accepts
only local layer files and never follows an external resolver URI. Layers are
preflighted against an explicit dependency allow-list before a stage is
composed; payloads are unloaded by default and loaded only when individually
allow-listed.
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal, Sequence
from urllib.parse import urlsplit

Status = Literal["complete", "incomplete", "review_required", "unavailable"]

_PROJECT_NAMESPACE = uuid.UUID("3e655e4f-7af5-4a58-bff6-2d3cbb240016")


@dataclass(frozen=True)
class GeometryRecord:
    """A composed geometry occurrence and its Forge-frame world AABB."""

    prim_path: str
    bounds_min_m: tuple[float, float, float]
    bounds_max_m: tuple[float, float, float]
    purpose: str


@dataclass(frozen=True)
class Occurrence:
    """One composed prim occurrence, retaining hierarchy and prototype identity."""

    id: str
    path: str
    prototype: str | None
    prototype_chain: tuple[str, ...]
    parent: str | None
    translation_m: tuple[float, float, float]
    rotation_xyzw: tuple[float, float, float, float]
    scale: tuple[float, float, float]
    visible_geometry: tuple[GeometryRecord, ...] = ()
    collision_geometry: tuple[GeometryRecord, ...] = ()


@dataclass(frozen=True)
class ProviderResult:
    """Normalized local-USD provider result; it is not a project-store mutation."""

    provider: str
    package_id: str
    revision: str | None
    path: str
    sha256: str | None
    status: Status
    source: dict[str, Any]
    dependencies: tuple[dict[str, Any], ...] = ()
    attribution: dict[str, str] = field(default_factory=lambda: {"author": "unknown", "license": "unknown"})
    properties: dict[str, Any] = field(default_factory=dict)
    occurrences: tuple[Occurrence, ...] = ()
    unresolved: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
    rights: dict[str, str] = field(
        default_factory=lambda: {
            "view": "unknown",
            "collision": "unknown",
            "dynamics": "unknown",
            "manufacture": "unknown",
            "redistribute": "unknown",
            "commercial_use": "unknown",
            "training": "unknown",
        }
    )
    eligible: dict[str, bool] = field(
        default_factory=lambda: {
            "preview": False,
            "collision": False,
            "dynamics": False,
            "manufacture": False,
        }
    )

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready copy of this result."""
        return asdict(self)

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


def _result(
    *,
    package_id: str,
    path: Path,
    status: Status,
    diagnostics: Sequence[str] = (),
    unresolved: Sequence[str] = (),
    sha256: str | None = None,
    revision: str | None = None,
    source: dict[str, Any] | None = None,
    dependencies: Sequence[dict[str, Any]] = (),
    rights: dict[str, str] | None = None,
    occurrences: Sequence[Occurrence] = (),
) -> ProviderResult:
    selected_rights = {
        "view": "unknown",
        "collision": "unknown",
        "dynamics": "unknown",
        "manufacture": "unknown",
        "redistribute": "unknown",
        "commercial_use": "unknown",
        "training": "unknown",
    }
    if rights:
        selected_rights.update(rights)
    return ProviderResult(
        provider="local-usd",
        package_id=package_id,
        revision=revision,
        path=str(path),
        sha256=sha256,
        status=status,
        source=source or {"metres_per_unit": None, "up": None, "hand": "right"},
        dependencies=tuple(dependencies),
        occurrences=tuple(occurrences),
        unresolved=tuple(sorted(set(unresolved))),
        diagnostics=tuple(diagnostics),
        rights=selected_rights,
        eligible={
            "preview": status == "complete" and selected_rights["view"] == "allowed",
            "collision": status == "complete"
            and selected_rights["collision"] == "allowed"
            and any(o.collision_geometry for o in occurrences),
            "dynamics": False,
            "manufacture": False,
        },
    )


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _local_path(value: str | Path, *, relative_to: Path) -> Path | None:
    """Resolve a filesystem-only USD asset path; reject URI/resolver syntax."""
    raw = str(value)
    parsed = urlsplit(raw)
    if parsed.scheme and not (len(parsed.scheme) == 1 and raw[1:3] in (":\\", ":/")):
        return None
    if raw.startswith("//"):
        return None
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = relative_to / candidate
    try:
        return candidate.resolve(strict=False)
    except (OSError, RuntimeError, ValueError):
        return None


def _preflight_layers(root_path: Path, allowed_paths: set[Path], Sdf: Any) -> tuple[list[str], list[str], list[Path]]:
    """Walk layer references without composing and enforce the approved file set."""
    try:
        root_layer = Sdf.Layer.FindOrOpen(str(root_path))
    except Exception:
        root_layer = None
    if root_layer is None:
        return [str(root_path)], [f"cannot_open_root_layer:{root_path.name}"], []
    unresolved: list[str] = []
    diagnostics: list[str] = []
    resolved_dependencies: set[Path] = set()
    pending = [root_layer]
    visited: set[str] = set()
    while pending:
        layer = pending.pop()
        layer_id = str(getattr(layer, "realPath", "") or getattr(layer, "identifier", ""))
        if layer_id in visited:
            continue
        visited.add(layer_id)
        layer_path = _local_path(layer_id, relative_to=root_path.parent)
        if layer_path is None:
            unresolved.append(layer_id)
            diagnostics.append("non_local_layer_identifier")
            continue
        for authored_path in sorted(set(layer.GetExternalReferences())):
            if not authored_path:  # An empty identifier is an internal layer reference.
                continue
            dependency = _local_path(authored_path, relative_to=layer_path.parent)
            if dependency is None:
                unresolved.append(authored_path)
                diagnostics.append("non_local_dependency_rejected")
                continue
            if not dependency.is_file():
                unresolved.append(authored_path)
                diagnostics.append("dependency_missing")
                continue
            if dependency not in allowed_paths:
                unresolved.append(authored_path)
                diagnostics.append("dependency_not_in_allow_list")
                continue
            try:
                child_layer = Sdf.Layer.FindOrOpen(str(dependency))
            except Exception:
                child_layer = None
            if child_layer is None:
                unresolved.append(authored_path)
                diagnostics.append("dependency_layer_unreadable")
                continue
            resolved_dependencies.add(dependency)
            pending.append(child_layer)
    return sorted(set(unresolved)), sorted(set(diagnostics)), sorted(resolved_dependencies)


def _as_float3(value: Any) -> tuple[float, float, float]:
    return (float(value[0]), float(value[1]), float(value[2]))


def _frame_rotation(up_axis: str, Gf: Any) -> Any:
    """Return row-vector basis transform to Forge's right-handed Z-up frame."""
    basis = Gf.Matrix4d(1)
    if up_axis == "Y":
        basis.SetRotate(Gf.Rotation(Gf.Vec3d(1, 0, 0), 90.0))
    elif up_axis != "Z":
        raise ValueError(f"unsupported_up_axis:{up_axis}")
    return basis


def _forge_point(point: Any, basis: Any, metres_per_unit: float) -> tuple[float, float, float]:
    converted = basis.Transform(point)
    return tuple(float(converted[i]) * metres_per_unit for i in range(3))


def _world_bounds(
    prim: Any, bbox_cache: Any, basis: Any, metres_per_unit: float
) -> tuple[tuple[float, float, float], tuple[float, float, float]] | None:
    bound = bbox_cache.ComputeWorldBound(prim)
    # ComputeWorldBound returns an oriented BBox (range plus matrix). Its raw
    # range is local to the box; ComputeAlignedRange is the composed world AABB.
    extent = bound.ComputeAlignedRange()
    if extent.IsEmpty():
        return None
    corners = [_forge_point(extent.GetCorner(i), basis, metres_per_unit) for i in range(8)]
    return (
        tuple(min(point[axis] for point in corners) for axis in range(3)),
        tuple(max(point[axis] for point in corners) for axis in range(3)),
    )


def _matrix_components(
    matrix: Any, basis: Any, Gf: Any
) -> tuple[tuple[float, float, float], tuple[float, float, float, float], tuple[float, float, float]]:
    # USD uses row vectors. Conjugation changes both local and world coordinate
    # bases; applying only the right side creates apparent shear with nonuniform scale.
    forge_matrix = basis.GetInverse() * matrix * basis
    if any(abs(float(forge_matrix[i][3])) > 1e-9 for i in range(3)) or abs(float(forge_matrix[3][3]) - 1.0) > 1e-9:
        raise ValueError("perspective_transform_rejected")
    rows = [Gf.Vec3d(*(float(forge_matrix[i][j]) for j in range(3))) for i in range(3)]
    scales = [row.GetLength() for row in rows]
    if any(not math.isfinite(scale) or scale <= 1e-12 for scale in scales):
        raise ValueError("singular_transform_rejected")
    unit_rows = [rows[index] / scales[index] for index in range(3)]
    if any(abs(float(Gf.Dot(unit_rows[i], unit_rows[j]))) > 1e-8 for i in range(3) for j in range(i + 1, 3)):
        raise ValueError("non_rigid_transform_rejected")
    determinant = float(Gf.Dot(unit_rows[0], Gf.Cross(unit_rows[1], unit_rows[2])))
    if determinant <= 0:
        raise ValueError("reflected_transform_rejected")
    rotation_matrix = Gf.Matrix4d(1)
    for index, row in enumerate(unit_rows):
        rotation_matrix.SetRow(index, Gf.Vec4d(row[0], row[1], row[2], 0.0))
    quat = rotation_matrix.ExtractRotationQuat()
    imaginary = quat.GetImaginary()
    rotation_xyzw = (float(imaginary[0]), float(imaginary[1]), float(imaginary[2]), float(quat.GetReal()))
    norm = math.sqrt(sum(component * component for component in rotation_xyzw))
    if not math.isfinite(norm) or norm <= 0:
        raise ValueError("invalid_rotation_quaternion")
    rotation_xyzw = tuple(component / norm for component in rotation_xyzw)
    return _as_float3(forge_matrix.ExtractTranslation()), rotation_xyzw, tuple(scales)


def _prototype_sources(instance: Any) -> tuple[str, ...]:
    """Return authored prototype references in composition order."""
    sources: list[str] = []
    for spec in instance.GetPrimStack():
        try:
            references = spec.GetInfo("references")
        except (AttributeError, RuntimeError):
            references = None
        if references is None:
            continue
        items = (
            tuple(getattr(references, "explicitItems", ()))
            + tuple(getattr(references, "prependedItems", ()))
            + tuple(getattr(references, "appendedItems", ()))
            + tuple(getattr(references, "addedItems", ()))
        )
        for reference in items:
            asset = str(getattr(reference, "assetPath", "") or "")
            prim_path = str(getattr(reference, "primPath", "") or "")
            label = f"{asset}::{prim_path}" if asset else prim_path
            if label and label not in sources:
                sources.append(label)
    return tuple(sources)


def _instance_root(prim: Any) -> Any | None:
    instance = prim
    while instance and not instance.IsPseudoRoot() and not instance.IsInstance():
        instance = instance.GetParent()
    return None if not instance or instance.IsPseudoRoot() or not instance.IsInstance() else instance


def _prototype_identity(prim: Any) -> str | None:
    """Resolve source-authored prototype paths rather than generated __Prototype IDs."""
    instance = _instance_root(prim)
    if instance is None:
        return None
    sources = _prototype_sources(instance)
    identity = sources[0] if sources else str(instance.GetPrototype().GetPath())
    if prim == instance:
        return identity
    relative = prim.GetPath().MakeRelativePath(instance.GetPath())
    return f"{identity}::{relative}"


def _prototype_chain(prim: Any) -> tuple[str, ...]:
    instance = _instance_root(prim)
    return () if instance is None else _prototype_sources(instance)


def _is_geometry_prim(prim: Any, UsdGeom: Any) -> bool:
    return prim.IsA(UsdGeom.Gprim)


def _is_collision_prim(prim: Any, UsdPhysics: Any) -> bool:
    cursor = prim
    while cursor and not cursor.IsPseudoRoot():
        if cursor.HasAPI(UsdPhysics.CollisionAPI):
            api = UsdPhysics.CollisionAPI(cursor)
            enabled = api.GetCollisionEnabledAttr()
            return not enabled or enabled.Get() is not False
        cursor = cursor.GetParent()
    return False


def import_usd_scene(
    stage_path: str | Path,
    *,
    package_id: str | None = None,
    permitted_dependencies: Sequence[str | Path] = (),
    load_payloads: bool = False,
    rights: dict[str, str] | None = None,
) -> ProviderResult:
    """Import a local USD hierarchy into a normalized, read-only provider result.

    ``stage_path`` is a local `.usd`, `.usda`, or `.usdc` path. Dependency paths
    are exact local files (relative to the root layer or absolute). Payloads stay
    unloaded unless requested and each payload file is permitted explicitly.
    Rights decisions are `allowed`, `denied`, or `unknown`; unknown actions are
    never eligible. Missing/unauthorized layers return `incomplete` with the
    authored unresolved identifier. Missing scale metadata returns
    `review_required`, not USD's silent fallback.
    """
    root = Path(stage_path).expanduser().resolve(strict=False)
    resolved_package_id = package_id or root.stem
    selected_rights = rights or {}
    if any(value not in {"allowed", "denied", "unknown"} for value in selected_rights.values()):
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="review_required",
            diagnostics=("invalid_rights_decision",),
        )
    if root.suffix.lower() not in {".usd", ".usda", ".usdc"}:
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="review_required",
            diagnostics=("unsupported_usd_extension",),
        )
    if not root.is_file():
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="incomplete",
            unresolved=(str(stage_path),),
            diagnostics=("root_layer_missing",),
        )

    try:
        from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics
    except ImportError:
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="unavailable",
            diagnostics=("OpenUSD_python_runtime_unavailable:install_optional_usd_core",),
        )

    allowed: set[Path] = set()
    for dependency in permitted_dependencies:
        resolved = _local_path(dependency, relative_to=root.parent)
        if resolved is None:
            return _result(
                package_id=resolved_package_id,
                path=root,
                status="review_required",
                diagnostics=("non_local_allow_list_entry_rejected",),
            )
        allowed.add(resolved)
    allowed.add(root)

    unresolved, preflight_diagnostics, resolved_dependencies = _preflight_layers(root, allowed, Sdf)
    if unresolved:
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="incomplete",
            unresolved=unresolved,
            diagnostics=preflight_diagnostics or ("layer_dependency_unresolved",),
            sha256=_digest_file(root),
            rights=selected_rights,
        )
    dependency_records = tuple(
        {
            "path": str(dependency.relative_to(root.parent))
            if dependency.is_relative_to(root.parent)
            else str(dependency),
            "sha256": _digest_file(dependency),
            "rights_view": "unknown",
            "rights_collision": "unknown",
            "rights_dynamics": "unknown",
            "rights_manufacture": "unknown",
            "rights_redistribute": "unknown",
        }
        for dependency in resolved_dependencies
    )

    try:
        stage = Usd.Stage.Open(str(root), load=Usd.Stage.LoadNone)
    except Exception as exc:  # USD may surface malformed layer errors as runtime exceptions.
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="incomplete",
            unresolved=(str(root),),
            diagnostics=(f"stage_open_failed:{type(exc).__name__}",),
            sha256=_digest_file(root),
            rights=selected_rights,
        )
    if stage is None:
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="incomplete",
            unresolved=(str(root),),
            diagnostics=("stage_open_failed",),
            sha256=_digest_file(root),
            rights=selected_rights,
        )
    if not stage.HasAuthoredMetadata("metersPerUnit"):
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="review_required",
            diagnostics=("missing_meters_per_unit_metadata",),
            sha256=_digest_file(root),
            rights=selected_rights,
        )
    try:
        metres_per_unit = float(UsdGeom.GetStageMetersPerUnit(stage))
    except (TypeError, ValueError, RuntimeError):
        metres_per_unit = float("nan")
    if not math.isfinite(metres_per_unit) or metres_per_unit <= 0:
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="review_required",
            diagnostics=("invalid_meters_per_unit_metadata",),
            sha256=_digest_file(root),
            rights=selected_rights,
        )

    up_axis = str(UsdGeom.GetStageUpAxis(stage))
    try:
        basis = _frame_rotation(up_axis, Gf)
    except ValueError as exc:
        return _result(
            package_id=resolved_package_id,
            path=root,
            status="review_required",
            diagnostics=(str(exc),),
            sha256=_digest_file(root),
            rights=selected_rights,
            source={"metres_per_unit": metres_per_unit, "up": up_axis, "hand": "right"},
        )

    default_prim = stage.GetDefaultPrim()
    traversal_root = default_prim if default_prim else stage.GetPseudoRoot()
    if load_payloads:
        seen_payload_prims: set[str] = set()
        while True:
            to_load: list[str] = []
            unauthorized: list[str] = []
            payload_candidates = {str(prim.GetPath()): prim for prim in stage.TraverseAll()}
            for prim in Usd.PrimRange(traversal_root, Usd.TraverseInstanceProxies()):
                payload_candidates[str(prim.GetPath())] = prim
            for prim_path in sorted(payload_candidates):
                prim = payload_candidates[prim_path]
                if not prim.GetPath().HasPrefix(traversal_root.GetPath()):
                    continue
                if prim_path in seen_payload_prims:
                    continue
                payload_paths: set[str] = set()
                for spec in prim.GetPrimStack():
                    try:
                        payload_op = spec.GetInfo("payload")
                    except (AttributeError, RuntimeError):
                        payload_op = None
                    if payload_op is None:
                        continue
                    for payload in (
                        tuple(getattr(payload_op, "prependedItems", ()))
                        + tuple(getattr(payload_op, "appendedItems", ()))
                        + tuple(getattr(payload_op, "addedItems", ()))
                    ):
                        payload_paths.add(str(getattr(payload, "assetPath", "") or "") or str(root))
                if payload_paths:
                    seen_payload_prims.add(prim_path)
                    for authored_asset in payload_paths:
                        asset_file = _local_path(authored_asset, relative_to=root.parent)
                        if asset_file is None or asset_file not in allowed or not asset_file.is_file():
                            unauthorized.append(authored_asset)
                        else:
                            to_load.append(prim_path)
            if unauthorized:
                return _result(
                    package_id=resolved_package_id,
                    path=root,
                    status="incomplete",
                    unresolved=unauthorized,
                    diagnostics=("payload_dependency_not_permitted_or_missing",),
                    sha256=_digest_file(root),
                    rights=selected_rights,
                    source={"metres_per_unit": metres_per_unit, "up": up_axis, "hand": "right"},
                )
            if not to_load:
                break
            for prim_path in sorted(set(to_load)):
                stage.Load(Sdf.Path(prim_path))

    time = Usd.TimeCode.Default()
    bbox_cache = UsdGeom.BBoxCache(time, ["default", "render", "proxy", "guide"], useExtentsHint=True)
    prims = {str(prim.GetPath()): prim for prim in Usd.PrimRange(traversal_root)}
    for prim in Usd.PrimRange(traversal_root, Usd.TraverseInstanceProxies()):
        prims[str(prim.GetPath())] = prim
    occurrences: list[Occurrence] = []
    diagnostics: list[str] = []

    for path_value in sorted(prims):
        prim = prims[path_value]
        if not prim or prim.IsPseudoRoot():
            continue
        prototype = _prototype_identity(prim)
        parent_prim = prim.GetParent()
        parent = None if not parent_prim or parent_prim.IsPseudoRoot() else str(parent_prim.GetPath())
        try:
            xformable = UsdGeom.Xformable(prim)
            local_matrix = xformable.GetLocalTransformation() if xformable else Gf.Matrix4d(1)
            translation_in_stage_units, rotation_xyzw, scale = _matrix_components(local_matrix, basis, Gf)
            translation_m = tuple(value * metres_per_unit for value in translation_in_stage_units)
        except (RuntimeError, ValueError, TypeError) as exc:
            diagnostics.append(f"{path_value}:{str(exc)}")
            continue

        visible: list[GeometryRecord] = []
        collision: list[GeometryRecord] = []
        if _is_geometry_prim(prim, UsdGeom):
            imageable = UsdGeom.Imageable(prim)
            purpose = str(imageable.GetPurposeAttr().Get() or UsdGeom.Tokens.default_)
            visible_in_stage = str(imageable.ComputeVisibility(time)) != str(UsdGeom.Tokens.invisible)
            world_bounds = _world_bounds(prim, bbox_cache, basis, metres_per_unit)
            if world_bounds is not None:
                record = GeometryRecord(path_value, world_bounds[0], world_bounds[1], purpose)
                if visible_in_stage and purpose != str(UsdGeom.Tokens.guide):
                    visible.append(record)
                if _is_collision_prim(prim, UsdPhysics):
                    collision.append(record)

        stable_id = str(uuid.uuid5(_PROJECT_NAMESPACE, f"{resolved_package_id}:{path_value}"))
        occurrences.append(
            Occurrence(
                id=stable_id,
                path=path_value,
                prototype=prototype,
                prototype_chain=_prototype_chain(prim),
                parent=parent,
                translation_m=tuple(float(v) for v in translation_m),
                rotation_xyzw=tuple(float(v) for v in rotation_xyzw),
                scale=tuple(float(v) for v in scale),
                visible_geometry=tuple(visible),
                collision_geometry=tuple(collision),
            )
        )

    source = {"metres_per_unit": metres_per_unit, "up": up_axis, "hand": "right"}
    stage_digest = _digest_file(root)
    return _result(
        package_id=resolved_package_id,
        path=root,
        status="complete" if not diagnostics else "review_required",
        diagnostics=diagnostics,
        sha256=stage_digest,
        revision=stage_digest,
        source=source,
        dependencies=dependency_records,
        rights=selected_rights,
        occurrences=occurrences,
    )
