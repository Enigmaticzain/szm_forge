"""Local, owned MJCF scene contract and engine-forward-kinematics tests."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import pytest

from ai_service.assets.mjcf import (
    JointLimitError,
    MjcfReferenceError,
    read_mjcf_scene,
)

FIXTURE = Path(__file__).parent / "fixtures" / "mjcf_scene" / "two_link_arm.xml"
ASSET_ROOT = FIXTURE.parent


def _joint(scene: dict, name: str) -> dict:
    return next(item for item in scene["joints"] if item["name"] == name)


def _link(scene: dict, name: str) -> dict:
    return next(item for item in scene["links"] if item["name"] == name)


def test_engine_fk_moves_owned_100mm_arm_by_90_degrees():
    at_zero = read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT)
    at_ninety = read_mjcf_scene(
        FIXTURE, approved_root=ASSET_ROOT,
        joint_positions={"shoulder": math.pi / 2},
    )

    start = at_zero["forward_kinematics"]["sites_m"]["arm_tip"]
    end = at_ninety["forward_kinematics"]["sites_m"]["arm_tip"]
    assert start == pytest.approx([0.1, 0.0, 0.0], abs=1e-10)
    assert end == pytest.approx([0.0, 0.1, 0.0], abs=1e-10)
    # 0.01 mm = 1e-5 m; observed engine error must stay well inside it.
    assert math.dist(end, [0.0, 0.1, 0.0]) < 1e-5


def test_ids_frames_and_default_hinge_limits_are_engine_resolved():
    scene = read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT)
    links = {link["name"]: link["id"] for link in scene["links"]}

    assert links["link1"] == "body:/world/base/link1"
    assert links["link2"] == "body:/world/base/link1/link2"
    assert _link(scene, "link2")["parent_id"] == links["link1"]
    shoulder = _joint(scene, "shoulder")
    assert shoulder["id"] == "joint:/world/base/link1/shoulder"
    assert shoulder["coordinate_unit"] == "rad"
    assert shoulder["limited"] is True
    assert shoulder["range"]["min"] == pytest.approx(-math.pi / 2)
    assert shoulder["range"]["max"] == pytest.approx(math.pi / 2)
    assert shoulder["local_frame"]["axis"] == [0.0, 0.0, 1.0]
    assert shoulder["world_frame"]["position_m"] == pytest.approx([0, 0, 0])
    elbow_at_zero = _joint(scene, "elbow")
    elbow_at_ninety = _joint(read_mjcf_scene(
        FIXTURE, approved_root=ASSET_ROOT,
        joint_positions={"shoulder": math.pi / 2},
    ), "elbow")
    assert elbow_at_zero["world_frame"]["position_m"] == pytest.approx([0.1, 0, 0])
    assert elbow_at_ninety["world_frame"]["position_m"] == pytest.approx([0, 0.1, 0])


def test_visual_and_collision_geometry_are_separate_and_mass_not_double_counted():
    scene = read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT)
    visual_ids = {geom["id"] for geom in scene["visual_geometry"]}
    collision_ids = {geom["id"] for geom in scene["collision_geometry"]}

    assert "geom:/world/base/link1/link1_visual" in visual_ids
    assert "geom:/world/base/link1/link1_collision" in collision_ids
    assert "geom:/world/base/link1/link1_collision" in visual_ids
    assert "geom:/world/base/link1/link1_visual" not in collision_ids
    link1 = _link(scene, "link1")
    assert link1["inertia"]["status"] == "authored"
    assert link1["inertia"]["mass_kg"] == pytest.approx(1.0)
    assert link1["inertia"]["principal_moments_kg_m2"] == pytest.approx(
        [0.0005, 0.0005, 0.001]
    )
    # The engine did not add the identical visual and collision geoms to mass.
    assert scene["actuators"]["status"] == "unsupported"
    assert scene["actuators"]["items"][0]["name"] == "shoulder_motor"
    assert scene["actuators"]["items"][0]["status"] == "unsupported"


def test_absent_authored_inertia_is_unknown_not_guessed_from_visual_meshes():
    scene = read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT)
    visual_only = _link(scene, "visual_only")["inertia"]

    assert visual_only["status"] == "unknown"
    assert visual_only["mass_kg"] is None
    assert visual_only["principal_moments_kg_m2"] is None
    assert "no authored" in visual_only["source"]


def test_limit_rejection_does_not_mutate_prior_result():
    accepted = read_mjcf_scene(
        FIXTURE, approved_root=ASSET_ROOT,
        joint_positions={"shoulder": math.pi / 2},
    )
    prior_tip = list(accepted["forward_kinematics"]["sites_m"]["arm_tip"])

    with pytest.raises(JointLimitError, match="elbow.*outside"):
        read_mjcf_scene(
            FIXTURE, approved_root=ASSET_ROOT,
            joint_positions={"elbow": 1.01},
        )

    assert accepted["forward_kinematics"]["sites_m"]["arm_tip"] == prior_tip


def test_unresolved_rights_withhold_preview_and_collision_eligibility():
    unknown = read_mjcf_scene(FIXTURE, approved_root=ASSET_ROOT)
    permitted = read_mjcf_scene(
        FIXTURE, approved_root=ASSET_ROOT,
        rights={"view": "allowed", "redistribute": "unknown"},
    )

    assert unknown["rights"]["view"] == "unknown"
    assert unknown["eligible"]["preview"] is False
    assert unknown["eligible"]["collision"] is False
    assert permitted["eligible"]["preview"] is True
    assert permitted["eligible"]["collision"] is True


def test_file_references_cannot_escape_approved_root(tmp_path: Path):
    root = tmp_path / "approved"
    root.mkdir()
    outside = tmp_path / "outside.xml"
    outside.write_text("<mujoco model='outside'><worldbody/></mujoco>", encoding="utf-8")
    model = root / "escape.xml"
    model.write_text(
        "<mujoco model='escape'><include file='../outside.xml'/><worldbody/></mujoco>",
        encoding="utf-8",
    )

    with pytest.raises(MjcfReferenceError, match="escapes approved root"):
        read_mjcf_scene(model, approved_root=root)


def test_approved_include_hashes_dependency_and_records_its_rights(tmp_path: Path):
    root = tmp_path / "approved"
    root.mkdir()
    dependency = root / "defaults.xml"
    dependency.write_text(
        "<mujoco><default><geom rgba='0.2 0.3 0.4 1'/></default></mujoco>",
        encoding="utf-8",
    )
    model = root / "included.xml"
    model.write_text(
        "<mujoco model='included'><include file='defaults.xml'/>"
        "<worldbody><geom type='plane' size='1 1 0.1'/></worldbody></mujoco>",
        encoding="utf-8",
    )

    scene = read_mjcf_scene(
        model,
        approved_root=root,
        rights={"view": "allowed", "redistribute": "unknown"},
        dependency_rights={"defaults.xml": {"view": "allowed", "redistribute": "unknown"}},
    )

    assert scene["dependencies"] == [{
        "path": "defaults.xml",
        "sha256": hashlib.sha256(dependency.read_bytes()).hexdigest(),
        "kinds": ["included_mjcf"],
        "rights": {"view": "allowed", "redistribute": "unknown"},
    }]


def test_missing_local_asset_is_rejected_before_engine_load(tmp_path: Path):
    root = tmp_path / "approved"
    root.mkdir()
    model = root / "missing.xml"
    model.write_text(
        "<mujoco model='missing'><asset><mesh name='part' file='absent.stl'/></asset>"
        "<worldbody><body><geom type='mesh' mesh='part'/></body></worldbody></mujoco>",
        encoding="utf-8",
    )

    with pytest.raises(MjcfReferenceError, match="reference is missing"):
        read_mjcf_scene(model, approved_root=root)
