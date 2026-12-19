"""Gazebo SDF scene adapter for the industrial model importer (job 10.018).

Separates visual, inertial and collision geometry of an SDF model and returns the
normalized exchange record of the asset contract (agent_plans/README.md#asset-contract).

Design rules enforced here:

* Adapter inputs are read-only local files (or manifest bytes) with a bounded,
  offline resolver. ``model://`` URIs resolve only inside the allowlisted model
  root; escapes, absolute paths and foreign schemes are rejected explicitly.
* Translation and geometry normalize to metres exactly once at this scene
  boundary (SDF is authored in metres, ``source.metres_per_unit`` is 1.0).
  Display units are a presentation concern (see :func:`to_mm`).
* Display mesh, collider, engineering solid, joint, mass (kg), centre of mass
  (m) and inertia (kg·m^2, with frame and origin) are separate fields. Every
  field carries a source and a status; missing properties stay unknown.
* Each approximation and its origin stay in the occurrence metadata. A missing
  collision model is never silently replaced by a display mesh.
* Non-rigid transforms are rejected explicitly; uniform mesh scale is preserved.
* Capability flags cover preview, collision, dynamics, manufacture and
  redistribution. ``manufacture`` stays false: an SDF scene reference carries no
  witnessed manufacturing parameters (for gear_part the tooth parameters were
  never independently witnessed).

Source decisions (see docs/engineering/REUSE.md#asset-discovery-and-physical-models):

* Gazebo models ``gear_part/model.sdf`` (git blob
  ``8aa17e131a2197331685f8183efd3e7e8f1bff74``) was inspected as provider data,
  not copied. Its ``<collision name="collision">`` cylinder tag (line 18) shows
  the separation pattern this adapter reproduces: a primitive collider next to a
  display mesh. Repository terms are Creative Commons Attribution 3.0 Unported
  (Copyright 2012 Nathan Koenig); nested mesh attribution is unconfirmed, so
  redistribution is recorded as unknown by default. No third-party payload is
  committed to this repository.
* Three.js ``Object3D.updateWorldMatrix`` (codes/three.js-dev/src/core/Object3D.js
  L1212, MIT) was used as an independent reference for the composition order
  ``world = parent_world x local``. The transform math here is implemented from
  that specification; no Three.js code was copied.
"""

from __future__ import annotations

import hashlib
import math
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

__all__ = [
    "load_scene",
    "load_scene_from_bytes",
    "world_transforms",
    "resolve_model_uri",
    "parse_pose",
    "quat_from_rpy",
    "quat_mul",
    "quat_rotate",
    "to_mm",
]

# Top-level keys of the asset-contract exchange record.
EXCHANGE_KEYS = (
    "provider",
    "package_id",
    "revision",
    "path",
    "sha256",
    "dependencies",
    "source",
    "occurrences",
    "properties",
    "rights",
    "eligible",
    "diagnostics",
)

_SOURCE = {"metres_per_unit": 1.0, "up": "Z", "hand": "right"}

_DIAG_ERROR = "error"
_DIAG_WARNING = "warning"


# ---------------------------------------------------------------------------
# small math helpers (quaternions are xyzw, scalar last, unit length)
# ---------------------------------------------------------------------------

def quat_from_rpy(roll: float, pitch: float, yaw: float) -> Tuple[float, float, float, float]:
    """Return the xyzw quaternion for intrinsic roll-pitch-yaw (SDF pose order)."""
    cr, sr = math.cos(roll / 2.0), math.sin(roll / 2.0)
    cp, sp = math.cos(pitch / 2.0), math.sin(pitch / 2.0)
    cy, sy = math.cos(yaw / 2.0), math.sin(yaw / 2.0)
    # q = qz(yaw) * qy(pitch) * qx(roll)
    x = sr * cp * cy - cr * sp * sy
    y = cr * sp * cy + sr * cp * sy
    z = cr * cp * sy - sr * sp * cy
    w = cr * cp * cy + sr * sp * sy
    return (x, y, z, w)


def quat_mul(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def quat_rotate(q: Tuple[float, float, float, float], v: List[float]) -> List[float]:
    x, y, z, w = q
    vx, vy, vz = v
    # v' = q * v * conj(q), expanded
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return [
        vx + w * tx + (y * tz - z * ty),
        vy + w * ty + (z * tx - x * tz),
        vz + w * tz + (x * ty - y * tx),
    ]


def compose_pose(
    parent_t: List[float],
    parent_q: Tuple[float, float, float, float],
    local_t: List[float],
    local_q: Tuple[float, float, float, float],
) -> Tuple[List[float], Tuple[float, float, float, float]]:
    """Compose child-on-parent transforms: world = parent_world x local.

    Same order as Three.js ``Object3D.updateWorldMatrix``:
    ``matrixWorld.multiplyMatrices( parent.matrixWorld, this.matrix )``.
    """
    world_t = [parent_t[i] + quat_rotate(parent_q, local_t)[i] for i in range(3)]
    world_q = quat_mul(parent_q, local_q)
    return world_t, world_q


def to_mm(value_m: float) -> float:
    """Display helper: metres to millimetres (presentation only)."""
    return value_m * 1000.0


# ---------------------------------------------------------------------------
# bounded offline resolver
# ---------------------------------------------------------------------------

_ALLOWED_SCHEMES = ("model",)


def _diag(code: str, message: str, *, severity: str = _DIAG_ERROR, path: Optional[str] = None, **detail: Any) -> Dict[str, Any]:
    entry: Dict[str, Any] = {"code": code, "severity": severity, "message": message}
    if path is not None:
        entry["path"] = path
    if detail:
        entry["detail"] = detail
    return entry


def resolve_model_uri(
    uri: str,
    model_root: Union[str, Path],
    *,
    base_dir: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Resolve an SDF URI against an allowlisted model root. Offline only.

    ``model://<package>/<relative>`` resolves inside ``model_root``. A bare
    relative path resolves against ``base_dir`` (the loading model's folder).
    Anything that escapes the root, is absolute, or uses a foreign scheme is
    rejected; a URI inside the root without a payload is unavailable.
    """
    root = Path(model_root).resolve()
    result: Dict[str, Any] = {"uri": uri, "status": "rejected", "code": None, "path": None, "resolved": None, "sha256": None, "kind": None}
    raw = (uri or "").strip()
    if not raw:
        result.update(status="rejected", code="missing_uri")
        return result

    if "://" in raw:
        scheme = raw.split("://", 1)[0].lower()
        if scheme not in _ALLOWED_SCHEMES:
            result.update(code="unsupported_uri_scheme")
            return result
        rest = raw.split("://", 1)[1]
        parts = rest.split("/", 1)
        package = parts[0]
        rel = parts[1] if len(parts) > 1 else ""
        if not package or "\\" in rest or ".." in package.split("/"):
            result.update(code="path_escape_rejected")
            return result
        target = root / package / rel
    else:
        if raw.startswith("/") or raw.startswith("\\") or ":" in raw.split("/", 1)[0]:
            result.update(code="path_escape_rejected")
            return result
        if base_dir is None:
            result.update(code="path_escape_rejected")
            return result
        target = Path(base_dir) / raw

    try:
        resolved = target.resolve()
    except OSError:
        result.update(code="path_escape_rejected")
        return result
    if not resolved.is_relative_to(root):
        result.update(code="path_escape_rejected")
        return result

    result["path"] = str(resolved.relative_to(root))
    if resolved.is_file():
        digest = hashlib.sha256()
        with resolved.open("rb") as handle:
            for block in iter(lambda: handle.read(1048576), b""):
                digest.update(block)
        result.update(status="resolved", code=None, resolved=str(resolved), sha256=digest.hexdigest(), kind="file")
    elif resolved.is_dir():
        result.update(status="resolved", code=None, resolved=str(resolved), sha256=None, kind="directory")
    else:
        result.update(status="unavailable", code="missing_uri")
    return result


# ---------------------------------------------------------------------------
# SDF element parsing
# ---------------------------------------------------------------------------

def parse_pose(text: str) -> Tuple[List[float], Tuple[float, float, float, float]]:
    """Parse an SDF pose string: ``x y z roll pitch yaw`` (metres, radians)."""
    numbers = [float(part) for part in text.split()]
    if len(numbers) != 6:
        raise ValueError(f"SDF pose needs 6 numbers, got {len(numbers)}: {text!r}")
    x, y, z, roll, pitch, yaw = numbers
    return [x, y, z], quat_from_rpy(roll, pitch, yaw)


def _pose_element(elem: ET.Element) -> Tuple[List[float], Tuple[float, float, float, float], Optional[Dict[str, Any]]]:
    """Return (translation_m, rotation_xyzw, diagnostic) for a <pose> element."""
    relative_to = (elem.get("relative_to") or "").strip()
    if relative_to:
        # Explicit rejection: frames outside the parent chain are not resolved here.
        t, q = parse_pose(elem.text or "0 0 0 0 0 0")
        return t, q, _diag(
            "unsupported_pose_reference",
            f"pose relative_to={relative_to!r} is not resolved by this adapter; occurrence marked rejected",
        )
    t, q = parse_pose(elem.text or "0 0 0 0 0 0")
    return t, q, None


def _field(value: Any, source: str, status: str, *, frame: Optional[str] = None, origin: Optional[str] = None) -> Dict[str, Any]:
    return {"value": value, "source": source, "status": status, "frame": frame, "origin": origin}


def _parse_geometry(geom: ET.Element, resolved: Dict[str, Any], *, origin_path: str, role: str, diagnostics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build one geometry field record (display mesh or collider)."""
    child = None
    for tag in ("mesh", "box", "cylinder", "sphere", "plane", "polyline", "heightmap"):
        found = geom.find(tag)
        if found is not None:
            child = found
            break
    if child is None:
        diagnostics.append(_diag("unsupported_geometry", f"{role}: empty <geometry>", path=origin_path))
        return {"approximation": "none", "origin": "declared", "source": "declared", "status": "unsupported"}

    kind = child.tag
    if kind == "mesh":
        uri_elem = child.find("uri")
        uri = (uri_elem.text or "").strip() if uri_elem is not None else ""
        entry: Dict[str, Any] = {
            "approximation": "mesh",
            "origin": "declared",
            "source": "declared",
            "uri": uri,
            "path": resolved.get("path"),
            "resolved": resolved.get("path") if resolved.get("status") == "resolved" else None,
            "sha256": resolved.get("sha256"),
            "scale": [1.0, 1.0, 1.0],
        }
        scale_elem = child.find("scale")
        if scale_elem is not None and scale_elem.text:
            scale = [float(part) for part in scale_elem.text.split()]
            if len(scale) != 3 or min(scale) <= 0 or max(scale) - min(scale) > 1e-12:
                # Non-rigid transform: rejected explicitly, never applied silently.
                entry.update(status="rejected", scale=scale)
                diagnostics.append(
                    _diag("non_uniform_scale_rejected", f"{role}: mesh scale {scale} is not a uniform positive scale", path=origin_path)
                )
                return entry
            entry["scale"] = scale
        entry["status"] = "resolved" if resolved["status"] == "resolved" else resolved["status"]
        if resolved["status"] == "unavailable":
            entry["status"] = "unavailable"
            diagnostics.append(_diag("missing_uri", f"{role}: mesh payload missing for {uri!r}", path=origin_path, uri=uri))
        elif resolved["status"] == "rejected":
            entry["status"] = "rejected"
            diagnostics.append(_diag(resolved.get("code") or "path_escape_rejected", f"{role}: mesh uri rejected {uri!r}", path=origin_path, uri=uri))
        return entry

    if kind == "box":
        size = [float(part) for part in (child.findtext("size") or "0 0 0").split()]
        return {"approximation": "primitive_box", "origin": "declared", "source": "declared", "status": "resolved", "size_m": size}
    if kind == "cylinder":
        return {
            "approximation": "primitive_cylinder",
            "origin": "declared",
            "source": "declared",
            "status": "resolved",
            "radius_m": float(child.findtext("radius") or 0.0),
            "length_m": float(child.findtext("length") or 0.0),
        }
    if kind == "sphere":
        return {"approximation": "primitive_sphere", "origin": "declared", "source": "declared", "status": "resolved", "radius_m": float(child.findtext("radius") or 0.0)}

    diagnostics.append(_diag("unsupported_geometry", f"{role}: geometry <{kind}> is not supported", path=origin_path))
    return {"approximation": kind, "origin": "declared", "source": "declared", "status": "unsupported"}


def _parse_inertial(inertial: Optional[ET.Element], *, origin_path: str, diagnostics: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Parse <inertial> into separate mass / COM / inertia records with source and status."""
    missing = {
        "mass_kg": _field(None, "missing", "unknown", frame="inertial", origin=None),
        "com_m": _field(None, "missing", "unknown", frame="inertial", origin=None),
        "inertia_kgm2": _field(None, "missing", "unknown", frame="inertial", origin=None),
    }
    if inertial is None:
        return missing

    base = f"{origin_path}/inertial"
    t = [0.0, 0.0, 0.0]
    q = (0.0, 0.0, 0.0, 1.0)
    pose_elem = inertial.find("pose")
    pose_diag = None
    if pose_elem is not None:
        t, q, pose_diag = _pose_element(pose_elem)
        if pose_diag is not None:
            pose_diag["path"] = base
            diagnostics.append(pose_diag)

    mass_elem = inertial.find("mass")
    mass_val: Optional[float]
    try:
        mass_val = float(mass_elem.text) if mass_elem is not None else None
    except (TypeError, ValueError):
        mass_val = None
    if mass_val is None:
        mass_record = _field(None, "declared", "unknown", frame="inertial", origin=f"{base}/mass")
        diagnostics.append(_diag("invalid_mass", f"{base}: declared mass is missing or not a number", path=base))
    elif not math.isfinite(mass_val) or mass_val <= 0:
        mass_record = _field(mass_val, "declared", "invalid", frame="inertial", origin=f"{base}/mass")
        diagnostics.append(_diag("invalid_mass", f"{base}: mass {mass_val} must be finite and positive", path=base))
    else:
        mass_record = _field(mass_val, "declared", "valid", frame="inertial", origin=f"{base}/mass")

    com_record = _field(list(t), "declared", "valid" if pose_diag is None else "rejected", frame="link", origin=f"{base}/pose")

    inertia_elem = inertial.find("inertia")
    if inertia_elem is None:
        inertia_record = _field(None, "missing", "unknown", frame="inertial", origin=base)
        diagnostics.append(_diag("invalid_inertia", f"{base}: <inertia> block missing", path=base))
    else:
        try:
            tensor = {
                "ixx": float(inertia_elem.findtext("ixx")),
                "ixy": float(inertia_elem.findtext("ixy")),
                "ixz": float(inertia_elem.findtext("ixz")),
                "iyy": float(inertia_elem.findtext("iyy")),
                "iyz": float(inertia_elem.findtext("iyz")),
                "izz": float(inertia_elem.findtext("izz")),
            }
        except (TypeError, ValueError):
            tensor = None
        if tensor is None:
            inertia_record = _field(None, "declared", "invalid", frame="inertial", origin=f"{base}/inertia")
            diagnostics.append(_diag("invalid_inertia", f"{base}: inertia entries must all be numbers", path=base))
        else:
            problems = []
            for key in ("ixx", "iyy", "izz"):
                if not math.isfinite(tensor[key]) or tensor[key] <= 0:
                    problems.append(f"{key} must be finite and positive")
            for key in ("ixy", "ixz", "iyz"):
                if not math.isfinite(tensor[key]):
                    problems.append(f"{key} must be finite")
            # Physical triangle inequalities for a rigid-body tensor.
            tol = 1e-12
            if tensor["ixx"] + tensor["iyy"] + tol < tensor["izz"]:
                problems.append("ixx + iyy < izz")
            if tensor["ixx"] + tensor["izz"] + tol < tensor["iyy"]:
                problems.append("ixx + izz < iyy")
            if tensor["iyy"] + tensor["izz"] + tol < tensor["ixx"]:
                problems.append("iyy + izz < ixx")
            if problems:
                inertia_record = _field(tensor, "declared", "invalid", frame="inertial", origin=f"{base}/inertia")
                diagnostics.append(_diag("invalid_inertia", f"{base}: invalid inertia ({'; '.join(problems)})", path=base))
            else:
                inertia_record = _field(tensor, "declared", "valid", frame="inertial", origin=f"{base}/inertia")

    return {"mass_kg": mass_record, "com_m": com_record, "inertia_kgm2": inertia_record}


# ---------------------------------------------------------------------------
# scene loading
# ---------------------------------------------------------------------------

def _read_source(source: Union[str, Path, bytes], model_root: Path, path_label: Optional[str]) -> Tuple[bytes, str, Path]:
    """Return (xml bytes, relative path label, model directory)."""
    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
        label = path_label or "<manifest-bytes>"
        return data, label, model_root.resolve()
    path = Path(source).resolve()
    if not path.is_file():
        raise ValueError(f"SDF source is not a readable file: {path}")
    if not path.is_relative_to(model_root.resolve()):
        raise ValueError(f"SDF source {path} is outside the allowlisted model root {model_root}")
    data = path.read_bytes()
    label = str(path.relative_to(model_root.resolve()))
    return data, label, path.parent


def load_scene(
    source: Union[str, Path, bytes],
    model_root: Union[str, Path],
    *,
    provider: str = "owned",
    package_id: Optional[str] = None,
    revision: str = "r1",
    rights: Optional[Dict[str, str]] = None,
    attribution: Optional[Dict[str, str]] = None,
    path_label: Optional[str] = None,
) -> Dict[str, Any]:
    """Load one SDF model into the asset-contract exchange record.

    ``source`` is a read-only local file inside the allowlisted ``model_root``
    (or manifest bytes). Returns the record with ``diagnostics`` and capability
    flags. Malformed XML and unsupported roots raise ``ValueError`` — rejected
    input never produces a partial record.
    """
    root = Path(model_root).resolve()
    data, label, model_dir = _read_source(source, root, path_label)
    digest = hashlib.sha256(data).hexdigest()

    try:
        xml_root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"malformed SDF XML in {label}: {exc}") from exc

    if xml_root.tag == "sdf":
        sdf_version = xml_root.get("version", "unknown")
        model_elem = xml_root.find("model")
    elif xml_root.tag == "model":
        sdf_version = "unknown"
        model_elem = xml_root
    else:
        raise ValueError(f"unsupported SDF root <{xml_root.tag}> in {label}; expected <sdf> or <model>")
    if model_elem is None:
        raise ValueError(f"no <model> element in {label}")

    diagnostics: List[Dict[str, Any]] = []
    dependencies: List[Dict[str, Any]] = []
    name = model_elem.get("name") or package_id or "model"
    pkg = package_id or name

    def resolve(uri: str) -> Dict[str, Any]:
        return resolve_model_uri(uri, root, base_dir=model_dir)

    def add_dependency(uri: str, resolution: Dict[str, Any]) -> None:
        dependencies.append(
            {
                "uri": uri,
                "path": resolution.get("path"),
                "sha256": resolution.get("sha256"),
                "kind": resolution.get("kind"),
                "status": resolution["status"],
                # Each dependency keeps its own permission record. Unknown
                # actions cannot proceed until a reviewer records them.
                "rights": {"view": "unknown", "redistribute": "unknown"},
            }
        )
        if resolution["status"] != "resolved":
            diagnostics.append(
                _diag(
                    "unresolved_dependency",
                    f"dependency {uri!r} is {resolution['status']} (kept visible; no payload fetched)",
                    severity=_DIAG_WARNING,
                    path=label,
                    uri=uri,
                )
            )

    # model frame pose
    model_pose_elem = model_elem.find("pose")
    model_t, model_q = [0.0, 0.0, 0.0], (0.0, 0.0, 0.0, 1.0)
    model_pose_status = "ok"
    if model_pose_elem is not None:
        model_t, model_q, pose_diag = _pose_element(model_pose_elem)
        if pose_diag is not None:
            pose_diag["path"] = f"/{name}"
            diagnostics.append(pose_diag)
            model_pose_status = "rejected"

    occurrences: List[Dict[str, Any]] = [
        {
            "path": f"/{name}",
            "prototype": f"model:{name}",
            "parent": None,
            "translation_m": list(model_t),
            "rotation_xyzw": list(model_q),
            "scale": [1.0, 1.0, 1.0],
            "kind": "model",
            "pose_status": model_pose_status,
            "approximations": [],
            "display_mesh": _field(None, "missing", "unknown"),
            "collider": _field(None, "missing", "unknown"),
            "engineering_solid": _field(None, "missing", "unknown", frame="link", origin=None),
            "mass_kg": _field(None, "missing", "unknown", frame="inertial", origin=None),
            "com_m": _field(None, "missing", "unknown", frame="inertial", origin=None),
            "inertia_kgm2": _field(None, "missing", "unknown", frame="inertial", origin=None),
        }
    ]

    joints: List[Dict[str, Any]] = []
    for link in model_elem.findall("link"):
        link_name = link.get("name") or f"link{len(occurrences)}"
        occ_path = f"/{name}/{link_name}"
        occ_t, occ_q = [0.0, 0.0, 0.0], (0.0, 0.0, 0.0, 1.0)
        pose_status = "ok"
        pose_elem = link.find("pose")
        if pose_elem is not None:
            occ_t, occ_q, pose_diag = _pose_element(pose_elem)
            if pose_diag is not None:
                pose_diag["path"] = occ_path
                diagnostics.append(pose_diag)
                pose_status = "rejected"

        occurrence: Dict[str, Any] = {
            "path": occ_path,
            "prototype": f"link:{name}:{link_name}",
            "parent": f"/{name}",
            "translation_m": [round(v, 15) for v in occ_t],
            "rotation_xyzw": [round(v, 15) for v in occ_q],
            "scale": [1.0, 1.0, 1.0],
            "kind": "link",
            "pose_status": pose_status,
            "approximations": [],
            "display_mesh": _field(None, "missing", "unknown"),
            "collider": _field(None, "missing", "unknown"),
            "engineering_solid": _field(None, "missing", "unknown", frame="link", origin=None),
        }

        visual = link.find("visual")
        if visual is not None:
            geom = visual.find("geometry")
            if geom is not None:
                uri_elem = geom.find("mesh/uri")
                uri = (uri_elem.text or "").strip() if uri_elem is not None else ""
                resolution = resolve(uri) if uri else {"uri": "", "status": "rejected", "code": "missing_uri", "path": None, "sha256": None}
                entry = _parse_geometry(geom, resolution, origin_path=f"{occ_path}/visual", role="display_mesh", diagnostics=diagnostics)
                occurrence["display_mesh"] = entry
                occurrence["approximations"].append(
                    {"role": "display_mesh", "approximation": entry.get("approximation"), "origin": entry.get("origin"), "status": entry.get("status")}
                )
            # material scripts are cross-package dependencies
            for dep_uri_elem in visual.findall("material/script/uri"):
                dep_uri = (dep_uri_elem.text or "").strip()
                if dep_uri:
                    add_dependency(dep_uri, resolve(dep_uri))

        collision = link.find("collision")
        if collision is not None:
            geom = collision.find("geometry")
            if geom is not None:
                uri_elem = geom.find("mesh/uri")
                uri = (uri_elem.text or "").strip() if uri_elem is not None else ""
                resolution = resolve(uri) if uri else {"uri": "", "status": "rejected", "code": "missing_uri", "path": None, "sha256": None}
                entry = _parse_geometry(geom, resolution, origin_path=f"{occ_path}/collision", role="collider", diagnostics=diagnostics)
                if entry.get("status") == "unavailable" and entry.get("approximation") == "mesh":
                    # Never substitute the display mesh for a missing collider.
                    diagnostics.append(
                        _diag(
                            "collision_unavailable",
                            f"{occ_path}: collision mesh unavailable; display mesh is NOT substituted as collider",
                            path=f"{occ_path}/collision",
                            uri=uri,
                        )
                    )
                occurrence["collider"] = entry
                occurrence["approximations"].append(
                    {"role": "collider", "approximation": entry.get("approximation"), "origin": entry.get("origin"), "status": entry.get("status")}
                )

        occurrence.update(_parse_inertial(link.find("inertial"), origin_path=occ_path, diagnostics=diagnostics))
        occurrences.append(occurrence)

    for joint in model_elem.findall("joint"):
        parent = (joint.findtext("parent") or "").strip()
        child = (joint.findtext("child") or "").strip()
        status = "ok"
        if not parent or not child:
            status = "invalid"
            diagnostics.append(_diag("invalid_joint", f"joint {joint.get('name')!r} misses parent or child", path=f"/{name}/{joint.get('name', 'joint')}"))
        jt, jq = [0.0, 0.0, 0.0], (0.0, 0.0, 0.0, 1.0)
        pose_elem = joint.find("pose")
        if pose_elem is not None:
            jt, jq, pose_diag = _pose_element(pose_elem)
            if pose_diag is not None:
                diagnostics.append(pose_diag)
                status = "rejected"
        joints.append(
            {
                "name": joint.get("name"),
                "type": joint.get("type", "unknown"),
                "parent": parent,
                "child": child,
                "translation_m": jt,
                "rotation_xyzw": list(jq),
                "source": "declared",
                "status": status,
            }
        )

    link_occurrences = [occ for occ in occurrences if occ["kind"] == "link"]
    valid_dynamics = [
        occ for occ in link_occurrences if occ["mass_kg"]["status"] == "valid" and occ["inertia_kgm2"]["status"] == "valid"
    ]
    declared_inertials = [occ for occ in link_occurrences if occ["mass_kg"]["source"] == "declared" or occ["inertia_kgm2"]["source"] == "declared"]
    preview = any(occ["display_mesh"]["status"] == "resolved" for occ in link_occurrences)
    collision_ok = any(occ["collider"]["status"] == "resolved" for occ in link_occurrences)
    dynamics = bool(valid_dynamics) and all(
        occ["mass_kg"]["status"] == "valid" and occ["inertia_kgm2"]["status"] == "valid" for occ in declared_inertials
    )

    record_rights = {"view": "unknown", "redistribute": "unknown"}
    if rights:
        for key in ("view", "redistribute"):
            if rights.get(key) in ("allowed", "denied", "unknown"):
                record_rights[key] = rights[key]

    record: Dict[str, Any] = {
        "provider": provider,
        "package_id": pkg,
        "revision": revision,
        "path": label,
        "sha256": digest,
        "dependencies": dependencies,
        "source": dict(_SOURCE),
        "occurrences": occurrences,
        "joints": joints,
        "properties": {"sdf_version": sdf_version, "model_name": name},
        "attribution": dict(attribution or {}),
        "rights": record_rights,
        "eligible": {
            "preview": preview,
            "collision": collision_ok,
            "dynamics": dynamics,
            # Scene reference only: no witnessed manufacturing parameters.
            "manufacture": False,
            "redistribution": record_rights["redistribute"] == "allowed",
        },
        "diagnostics": diagnostics,
    }
    return record


def load_scene_from_bytes(data: bytes, model_root: Union[str, Path], **kwargs: Any) -> Dict[str, Any]:
    """Load a scene from manifest bytes against an allowlisted model root."""
    return load_scene(data, model_root, **kwargs)


def world_transforms(record: Dict[str, Any]) -> Dict[str, Dict[str, List[float]]]:
    """Compose each occurrence's world transform (parent_world x local).

    Rejected poses are omitted from the result rather than guessed.
    """
    by_path = {occ["path"]: occ for occ in record["occurrences"]}
    resolved: Dict[str, Tuple[List[float], Tuple[float, float, float, float]]] = {}
    result: Dict[str, Dict[str, List[float]]] = {}

    def resolve_occ(path: str) -> Optional[Tuple[List[float], Tuple[float, float, float, float]]]:
        if path in resolved:
            return resolved[path]
        occ = by_path.get(path)
        if occ is None or occ.get("pose_status") == "rejected":
            return None
        local_t = list(occ["translation_m"])
        local_q = tuple(occ["rotation_xyzw"])
        parent = occ.get("parent")
        if parent is None:
            world = (local_t, local_q)
        else:
            parent_world = resolve_occ(parent)
            if parent_world is None:
                return None
            world = compose_pose(parent_world[0], parent_world[1], local_t, local_q)  # type: ignore[arg-type]
        resolved[path] = world
        return world

    for occ in record["occurrences"]:
        world = resolve_occ(occ["path"])
        if world is not None:
            result[occ["path"]] = {"translation_m": list(world[0]), "rotation_xyzw": list(world[1])}
    return result
