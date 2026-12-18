"""Read a local MuJoCo MJCF assembly into a traceable Forge scene record.

MuJoCo is deliberately imported lazily: this adapter is optional until the
asset integration layer registers it. XML is inspected before the engine loads
it so includes and file-backed assets cannot escape the caller's approved
local root. Engine-resolved arrays (not a second hand-written MJCF parser) are
the authority for defaults, local frames, joint ranges and forward kinematics.
"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping


class MjcfError(ValueError):
    """Base error for rejected or unreadable MJCF scene inputs."""


class MjcfReferenceError(MjcfError):
    """An MJCF path reference is missing or outside the approved root."""


class JointLimitError(MjcfError):
    """Requested scalar joint coordinate is outside its compiled limits."""


class MuJoCoUnavailableError(MjcfError):
    """The optional MuJoCo Python runtime is not installed."""


_XML_SUFFIXES = {".xml", ".mjcf"}
_FILE_BACKED_ASSETS = {"mesh", "texture", "hfield", "skin"}
_MAX_INCLUDE_DEPTH = 32


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _resolve_local_reference(
    raw: str,
    *,
    base: Path,
    root: Path,
    label: str,
    must_exist: bool = True,
) -> Path:
    """Resolve one MJCF file or directory reference under the approved root."""
    value = raw.strip()
    candidate = Path(value)
    if not value or "\x00" in value or "://" in value:
        raise MjcfReferenceError(f"invalid {label} reference: {raw!r}")
    resolved = (candidate if candidate.is_absolute() else base / candidate).resolve(strict=False)
    if not _within(resolved, root):
        raise MjcfReferenceError(f"{label} reference escapes approved root: {raw!r}")
    if must_exist and not resolved.exists():
        raise MjcfReferenceError(f"{label} reference is missing: {raw!r}")
    return resolved


def _validate_mjcf_tree(xml_path: Path, root: Path) -> list[dict[str, Any]]:
    """Preflight includes/assets and hash every dependency in the approved tree."""
    visited: set[Path] = set()
    dependency_kinds: dict[Path, set[str]] = {}

    def visit(path: Path, depth: int) -> None:
        if depth > _MAX_INCLUDE_DEPTH:
            raise MjcfReferenceError(f"MJCF include depth exceeds {_MAX_INCLUDE_DEPTH}: {path}")
        if path in visited:
            return
        visited.add(path)
        try:
            tree = ET.parse(path)
        except (OSError, ET.ParseError) as exc:
            raise MjcfError(f"cannot read MJCF XML {path}: {exc}") from exc

        compiler = tree.getroot().find("compiler")
        meshdir = compiler.get("meshdir", "") if compiler is not None else ""
        texturedir = compiler.get("texturedir", "") if compiler is not None else ""
        if meshdir:
            _resolve_local_reference(meshdir, base=path.parent, root=root,
                                     label="compiler meshdir", must_exist=True)
        if texturedir:
            _resolve_local_reference(texturedir, base=path.parent, root=root,
                                     label="compiler texturedir", must_exist=True)

        includes: list[Path] = []
        for element in tree.iter():
            tag = element.tag.rsplit("}", 1)[-1]
            raw_file = element.attrib.get("file")
            if not raw_file:
                continue
            if tag == "include":
                target = _resolve_local_reference(raw_file, base=path.parent,
                                                  root=root, label="include")
                if not target.is_file():
                    raise MjcfReferenceError(f"include is not a file: {raw_file!r}")
                dependency_kinds.setdefault(target, set()).add("included_mjcf")
                includes.append(target)
            elif tag in _FILE_BACKED_ASSETS:
                directory = texturedir if tag == "texture" else meshdir
                asset_base = path.parent / directory if directory else path.parent
                target = _resolve_local_reference(raw_file, base=asset_base,
                                                  root=root, label=f"{tag} asset")
                if not target.is_file():
                    raise MjcfReferenceError(f"{tag} asset is not a file: {raw_file!r}")
                dependency_kinds.setdefault(target, set()).add(tag)

        for included in includes:
            visit(included, depth + 1)

    visit(xml_path, 0)
    return [
        {
            "path": path.relative_to(root).as_posix(),
            "sha256": sha256(path.read_bytes()).hexdigest(),
            "kinds": sorted(kinds),
        }
        for path, kinds in sorted(dependency_kinds.items(), key=lambda item: item[0].as_posix())
    ]


def _mj_name(mujoco: Any, model: Any, object_type: Any, object_id: int) -> str | None:
    return mujoco.mj_id2name(model, object_type, object_id)


def _as_list(values: Any) -> list[float]:
    return [float(value) for value in values]


def _normalize_rights(value: Mapping[str, str] | None, label: str) -> dict[str, str]:
    result = {"view": "unknown", "redistribute": "unknown"}
    if value is None:
        return result
    unexpected = set(value) - set(result)
    if unexpected:
        raise MjcfError(f"unsupported {label} rights action(s): {', '.join(sorted(unexpected))}")
    result.update(value)
    invalid = {decision for decision in result.values()
               if decision not in {"allowed", "denied", "unknown"}}
    if invalid:
        raise MjcfError(f"invalid {label} rights decision(s): {', '.join(sorted(invalid))}")
    return result


def _xyzw(quaternion_wxyz: Any) -> list[float]:
    values = _as_list(quaternion_wxyz)
    return [values[1], values[2], values[3], values[0]]


def _pose(position: Any, quaternion_wxyz: Any) -> dict[str, list[float]]:
    return {
        "position_m": _as_list(position),
        "rotation_xyzw": _xyzw(quaternion_wxyz),
    }


def _quat_from_matrix(mujoco: Any, rotation_matrix: Any) -> list[float]:
    import numpy as np

    quaternion_wxyz = np.zeros(4, dtype=float)
    mujoco.mju_mat2Quat(quaternion_wxyz, rotation_matrix)
    return _xyzw(quaternion_wxyz)


def _body_paths(mujoco: Any, model: Any) -> dict[int, str]:
    """Create stable named paths; unnamed bodies use parent-local ordinals."""
    paths: dict[int, str] = {0: "/world"}
    siblings: dict[int, int] = {}
    for body_id in range(1, int(model.nbody)):
        parent_id = int(model.body_parentid[body_id])
        sibling_index = siblings.get(parent_id, 0)
        siblings[parent_id] = sibling_index + 1
        name = _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_BODY, body_id)
        segment = name if name else f"body[{sibling_index}]"
        parent_path = paths.get(parent_id, f"/body[{parent_id}]")
        paths[body_id] = f"{parent_path.rstrip('/')}/{segment}"
    return paths


def _joint_kind(mujoco: Any, joint_type: int) -> tuple[str, str | None]:
    kinds = {
        int(mujoco.mjtJoint.mjJNT_FREE): ("free", None),
        int(mujoco.mjtJoint.mjJNT_BALL): ("ball", None),
        int(mujoco.mjtJoint.mjJNT_SLIDE): ("slide", "m"),
        int(mujoco.mjtJoint.mjJNT_HINGE): ("hinge", "rad"),
    }
    return kinds.get(int(joint_type), (f"unknown:{joint_type}", None))


def read_mjcf_scene(
    source: str | Path,
    *,
    approved_root: str | Path,
    joint_positions: Mapping[str, float] | None = None,
    rights: Mapping[str, str] | None = None,
    dependency_rights: Mapping[str, Mapping[str, str]] | None = None,
) -> dict[str, Any]:
    """Compile an approved local MJCF file and return separate scene records.

    `joint_positions` is keyed by compiled joint name. Hinge values are radians;
    slide values are metres. Scalar positions are checked against the limits
    resolved by MuJoCo before any kinematics are evaluated. Each invocation
    allocates its own `MjData`, so a rejected position cannot mutate a prior
    result.

    All MJCF geoms are exposed as display geometry; collision geometry is a
    separate overlapping collection selected by nonzero `contype` or
    `conaffinity`. Geoms do not contribute their mass here. Physical mass and
    inertia are reported only for bodies with an authored `<inertial>` element.
    Rights are caller-supplied (`view`, `redistribute`), defaulting to `unknown`;
    dependency rights are supplied by their root-relative paths. Parsing a local
    file does not grant permission to display or redistribute it.
    """
    try:
        root = Path(approved_root).expanduser().resolve(strict=True)
    except OSError as exc:
        raise MjcfReferenceError(f"approved_root does not exist: {approved_root}") from exc
    if not root.is_dir():
        raise MjcfReferenceError(f"approved_root is not a directory: {root}")
    try:
        xml_path = Path(source).expanduser().resolve(strict=True)
    except OSError as exc:
        raise MjcfReferenceError(f"MJCF source does not exist: {source}") from exc
    if not _within(xml_path, root):
        raise MjcfReferenceError(f"MJCF model is outside approved root: {xml_path}")
    if not xml_path.is_file() or xml_path.suffix.lower() not in _XML_SUFFIXES:
        raise MjcfError("source must be a local .xml or .mjcf file")

    dependencies = _validate_mjcf_tree(xml_path, root)
    resolved_rights = _normalize_rights(rights, "model")
    dependency_rights = dependency_rights or {}
    dependency_paths = {dependency["path"] for dependency in dependencies}
    unknown_dependency_rights = set(dependency_rights) - dependency_paths
    if unknown_dependency_rights:
        raise MjcfError(
            "rights supplied for unreferenced dependency path(s): "
            + ", ".join(sorted(unknown_dependency_rights))
        )
    for dependency in dependencies:
        dependency["rights"] = _normalize_rights(
            dependency_rights.get(dependency["path"]),
            f"dependency {dependency['path']!r}",
        )
    try:
        import mujoco
    except ImportError as exc:  # optional engine; never silently use a fake FK
        raise MuJoCoUnavailableError(
            "MuJoCo is required to compile MJCF and calculate forward kinematics"
        ) from exc

    try:
        model = mujoco.MjModel.from_xml_path(str(xml_path))
    except Exception as exc:  # MuJoCo exposes several parser exception classes
        raise MjcfError(f"MuJoCo rejected MJCF: {exc}") from exc

    data = mujoco.MjData(model)
    requested = dict(joint_positions or {})
    known_joint_names = {
        _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_JOINT, joint_id): joint_id
        for joint_id in range(int(model.njnt))
    }
    unknown_names = sorted(set(requested) - set(known_joint_names))
    if unknown_names:
        raise MjcfError(f"unknown joint name(s): {', '.join(unknown_names)}")

    for joint_name, raw_value in requested.items():
        joint_id = known_joint_names[joint_name]
        joint_type = int(model.jnt_type[joint_id])
        kind, coordinate_unit = _joint_kind(mujoco, joint_type)
        if kind not in ("hinge", "slide"):
            raise MjcfError(f"joint {joint_name!r} is {kind}; only scalar hinge/slide coordinates are accepted")
        value = float(raw_value)
        if not math.isfinite(value):
            raise MjcfError(f"joint {joint_name!r} position must be finite")
        if bool(model.jnt_limited[joint_id]):
            low, high = _as_list(model.jnt_range[joint_id])
            if value < low or value > high:
                raise JointLimitError(
                    f"joint {joint_name!r} position {value:g} {coordinate_unit} is outside "
                    f"[{low:g}, {high:g}] {coordinate_unit}"
                )
        qpos_address = int(model.jnt_qposadr[joint_id])
        data.qpos[qpos_address] = value

    mujoco.mj_forward(model, data)
    paths = _body_paths(mujoco, model)
    xml_root = ET.parse(xml_path).getroot()
    authored_inertials: set[str] = set()

    # XML body elements and MuJoCo body IDs are both depth-first ordered. Use
    # that pairing rather than guessing by local names (which may be omitted).
    compiled_body_ids = iter(range(1, int(model.nbody)))
    worldbody = xml_root.find("worldbody")
    for element in worldbody.iter() if worldbody is not None else ():
        if element.tag.rsplit("}", 1)[-1] != "body":
            continue
        body_id = next(compiled_body_ids, None)
        if body_id is not None and any(
            child.tag.rsplit("}", 1)[-1] == "inertial" for child in element
        ):
            authored_inertials.add(paths[body_id])

    links: list[dict[str, Any]] = []
    for body_id in range(1, int(model.nbody)):
        name = _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_BODY, body_id)
        body_path = paths[body_id]
        link: dict[str, Any] = {
            "id": f"body:{body_path}",
            "name": name,
            "parent_id": "body:/world" if int(model.body_parentid[body_id]) == 0
                          else f"body:{paths[int(model.body_parentid[body_id])]}",
            "local_frame": _pose(model.body_pos[body_id], model.body_quat[body_id]),
            "world_frame": _pose(data.xpos[body_id], data.xquat[body_id]),
        }
        if body_path in authored_inertials:
            link["inertia"] = {
                "status": "authored",
                "source": "MJCF <inertial>",
                "mass_kg": float(model.body_mass[body_id]),
                "center_of_mass_local_m": _as_list(model.body_ipos[body_id]),
                "principal_moments_kg_m2": _as_list(model.body_inertia[body_id]),
                "inertial_frame_rotation_xyzw": _xyzw(model.body_iquat[body_id]),
            }
        else:
            link["inertia"] = {
                "status": "unknown",
                "source": "no authored MJCF <inertial> element",
                "mass_kg": None,
                "center_of_mass_local_m": None,
                "principal_moments_kg_m2": None,
                "inertial_frame_rotation_xyzw": None,
            }
        links.append(link)

    joints: list[dict[str, Any]] = []
    for joint_id in range(int(model.njnt)):
        name = _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_JOINT, joint_id)
        body_id = int(model.jnt_bodyid[joint_id])
        kind, coordinate_unit = _joint_kind(mujoco, int(model.jnt_type[joint_id]))
        limited = bool(model.jnt_limited[joint_id])
        range_values = _as_list(model.jnt_range[joint_id]) if limited else None
        joints.append({
            "id": f"joint:{paths[body_id]}/{name or f'joint[{joint_id}]'}",
            "name": name,
            "body_id": f"body:{paths[body_id]}",
            "type": kind,
            "coordinate_unit": coordinate_unit,
            "local_frame": {
                "position_m": _as_list(model.jnt_pos[joint_id]),
                "axis": _as_list(model.jnt_axis[joint_id]),
            },
            "world_frame": {
                "position_m": _as_list(data.xpos[body_id] + data.xmat[body_id].reshape(3, 3) @ model.jnt_pos[joint_id]),
                "axis": _as_list(data.xmat[body_id].reshape(3, 3) @ model.jnt_axis[joint_id]),
            },
            "limited": limited,
            "range": {"min": range_values[0], "max": range_values[1], "unit": coordinate_unit}
                      if range_values is not None else None,
        })

    geometries: list[dict[str, Any]] = []
    collision_geometries: list[dict[str, Any]] = []
    geom_type_names = {
        int(mujoco.mjtGeom.mjGEOM_PLANE): "plane",
        int(mujoco.mjtGeom.mjGEOM_HFIELD): "heightfield",
        int(mujoco.mjtGeom.mjGEOM_SPHERE): "sphere",
        int(mujoco.mjtGeom.mjGEOM_CAPSULE): "capsule",
        int(mujoco.mjtGeom.mjGEOM_ELLIPSOID): "ellipsoid",
        int(mujoco.mjtGeom.mjGEOM_CYLINDER): "cylinder",
        int(mujoco.mjtGeom.mjGEOM_BOX): "box",
        int(mujoco.mjtGeom.mjGEOM_MESH): "mesh",
    }
    sdf_type = getattr(mujoco.mjtGeom, "mjGEOM_SDF", None)
    if sdf_type is not None:
        geom_type_names[int(sdf_type)] = "sdf"
    for geom_id in range(int(model.ngeom)):
        body_id = int(model.geom_bodyid[geom_id])
        name = _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_GEOM, geom_id)
        geom_type = geom_type_names.get(int(model.geom_type[geom_id]), f"unknown:{model.geom_type[geom_id]}")
        record = {
            "id": f"geom:{paths[body_id]}/{name or f'geom[{geom_id}]'}",
            "name": name,
            "body_id": f"body:{paths[body_id]}",
            "type": geom_type,
            "size_m": _as_list(model.geom_size[geom_id]),
            "local_frame": _pose(model.geom_pos[geom_id], model.geom_quat[geom_id]),
            "world_frame": {
                "position_m": _as_list(data.geom_xpos[geom_id]),
                "rotation_xyzw": _quat_from_matrix(mujoco, data.geom_xmat[geom_id]),
            },
            "group": int(model.geom_group[geom_id]),
            "contype": int(model.geom_contype[geom_id]),
            "conaffinity": int(model.geom_conaffinity[geom_id]),
        }
        geometries.append(record)
        if record["contype"] != 0 or record["conaffinity"] != 0:
            collision_geometries.append(record)

    actuators: list[dict[str, Any]] = []
    for actuator_id in range(int(model.nu)):
        name = _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_ACTUATOR, actuator_id)
        trn_type = int(model.actuator_trntype[actuator_id])
        joint_name = None
        if trn_type == int(mujoco.mjtTrn.mjTRN_JOINT):
            transmitted_joint = int(model.actuator_trnid[actuator_id][0])
            joint_name = _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_JOINT, transmitted_joint)
        actuators.append({
            "id": f"actuator:{name or actuator_id}",
            "name": name,
            "joint_name": joint_name,
            "type": int(model.actuator_trntype[actuator_id]),
            "status": "unsupported",
            "reason": "MJCF actuator dynamics are not mapped to Forge controls",
        })

    tip_sites: dict[str, list[float]] = {}
    for site_id in range(int(model.nsite)):
        name = _mj_name(mujoco, model, mujoco.mjtObj.mjOBJ_SITE, site_id)
        if name:
            tip_sites[name] = _as_list(data.site_xpos[site_id])

    digest = sha256(xml_path.read_bytes()).hexdigest()
    return {
        "provider": "mujoco",
        "package_id": xml_path.stem,
        "revision": "local",
        "path": xml_path.relative_to(root).as_posix(),
        "sha256": digest,
        "dependencies": dependencies,
        "engine": {"name": "MuJoCo", "version": str(mujoco.__version__)},
        "source": {"metres_per_unit": 1.0, "up": "unspecified", "hand": "right"},
        "links": links,
        "joints": joints,
        "visual_geometry": geometries,
        "collision_geometry": collision_geometries,
        "actuators": {"status": "unsupported", "items": actuators},
        "forward_kinematics": {"sites_m": tip_sites},
        "diagnostics": (
            ([f"{len(actuators)} actuator(s) are described but unsupported by this adapter"]
             if actuators else [])
            + ["MJCF does not declare an up axis; no axis conversion was applied"]
            + (["view rights are unknown; preview eligibility is withheld"]
               if resolved_rights["view"] == "unknown" else [])
        ),
        "rights": resolved_rights,
        "eligible": {
            "preview": resolved_rights["view"] == "allowed",
            "collision": resolved_rights["view"] == "allowed" and bool(collision_geometries),
            "dynamics": False,
            "manufacture": False,
        },
    }
