"""Robotics simulation helpers (Group 10)."""
from __future__ import annotations

import logging
import os
import tempfile
from typing import Any, Dict, List, Optional

logger = logging.getLogger("RoboticsEngine")

_HAS_URDFPY = False
_HAS_PYBULLET = False

try:
    import urdfpy
    _HAS_URDFPY = True
except ImportError:
    urdfpy = None

try:
    import pybullet as p
    import pybullet_data
    _HAS_PYBULLET = True
except ImportError:
    p = None
    pybullet_data = None


def available_backends() -> Dict[str, bool]:
    return {"urdfpy": _HAS_URDFPY, "pybullet": _HAS_PYBULLET}


def parse_urdf(content: str) -> Dict[str, Any]:
    if not _HAS_URDFPY:
        return {"status": "error", "message": "urdfpy not installed"}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".urdf", delete=False) as f:
        f.write(content)
        path = f.name
    try:
        robot = urdfpy.URDF.load(path)
        links = [l.name for l in robot.links]
        joints = [j.name for j in robot.joints]
        return {"status": "success", "links": links, "joints": joints, "link_count": len(links)}
    finally:
        os.unlink(path)


def parse_urdf_detailed(content: str) -> Dict[str, Any]:
    """Rich URDF summary: link inertias, joint types/limits, tree structure."""
    if not _HAS_URDFPY:
        return {"status": "error", "message": "urdfpy not installed"}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".urdf", delete=False) as f:
        f.write(content)
        path = f.name
    try:
        robot = urdfpy.URDF.load(path)
        link_out = []
        total_mass = 0.0
        for link in robot.links:
            mass = None
            com = None
            inertial = getattr(link, "inertial", None)
            if inertial is not None:
                try:
                    mass = float(inertial.mass) if inertial.mass else None
                except Exception:
                    mass = None
                try:
                    if inertial.origin is not None:
                        com = [round(float(v), 4) for v in inertial.origin[:3, 3]]
                except Exception:
                    com = None
            if mass:
                total_mass += mass
            link_out.append({"name": link.name, "mass_kg": mass, "com_m": com})
        joint_out = []
        actuated = 0
        for joint in robot.joints:
            jtype = str(getattr(joint, "joint_type", "unknown"))
            parent = getattr(joint, "parent", None)
            child = getattr(joint, "child", None)
            entry: Dict[str, Any] = {
                "name": joint.name,
                "type": jtype,
                # urdfpy 0.0.22 exposes parent/child as link-name strings
                "parent": parent if isinstance(parent, str) else getattr(parent, "name", None),
                "child": child if isinstance(child, str) else getattr(child, "name", None),
            }
            limit = getattr(joint, "limit", None)
            if limit is not None:
                try:
                    entry["limits"] = {
                        "lower_rad": round(float(limit.lower), 4),
                        "upper_rad": round(float(limit.upper), 4),
                        "effort_n": round(float(limit.effort), 2),
                        "velocity_rad_s": round(float(limit.velocity), 3),
                    }
                except Exception:
                    pass
            if jtype in ("revolute", "continuous", "prismatic"):
                actuated += 1
            joint_out.append(entry)
        root = robot.base_link.name if getattr(robot, "base_link", None) else (link_out[0]["name"] if link_out else None)
        return {
            "status": "success",
            "robot": getattr(robot, "name", None),
            "root_link": root,
            "link_count": len(link_out),
            "joint_count": len(joint_out),
            "actuated_joints": actuated,
            "total_mass_kg": round(total_mass, 4),
            "links": link_out,
            "joints": joint_out,
        }
    except Exception as exc:
        return {"status": "error", "message": f"{type(exc).__name__}: {exc}"}
    finally:
        os.unlink(path)


def simulate_pybullet(
    steps: int = 240,
    gravity: float = -9.81,
    model: str = "r2d2.urdf",
    sample_every: int = 4,
    drop_height: float = 0.5,
) -> Dict[str, Any]:
    """Drop-test a pybullet model and record the base trajectory.

    NOTE: the body id must come from loadURDF — it is not a fixed number.
    Models are spawned at `drop_height` so ground-penetrating spawn poses
    (e.g. r2d2 wheels below the base) don't launch the body upward.
    """
    if not _HAS_PYBULLET:
        return {"status": "error", "message": "pybullet not installed"}
    cid = p.connect(p.DIRECT)
    try:
        p.setAdditionalSearchPath(pybullet_data.getDataPath())
        p.setGravity(0, 0, gravity)
        p.loadURDF("plane.urdf")
        body_id = p.loadURDF(model, [0.0, 0.0, max(drop_height, 0.0)])
        positions: List[List[float]] = []
        for i in range(steps):
            p.stepSimulation()
            if i % max(sample_every, 1) == 0:
                pos, _ = p.getBasePositionAndOrientation(body_id)
                positions.append([round(c, 5) for c in pos])
        final = positions[-1] if positions else [0, 0, 0]
        return {
            "status": "success",
            "steps": steps,
            "model": model,
            "body_id": body_id,
            "dt_s": 1 / 240,
            "final_position": final,
            "drop_height_m": final[2],
            "trajectory": positions,
        }
    finally:
        p.disconnect(cid)
