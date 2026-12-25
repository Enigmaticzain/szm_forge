"""Reserved independent checks for asset package qualification (12.005).

The fixture is authored here as a tiny owned record; no third-party payload or
optional CAD/USD runtime is needed.  The expected cube values come from the
closed-form relations, not from the auditor's implementation.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from ai_service.assets.qualification import (
    audit_package,
    cube_properties,
    dependency_set_hash,
    transform_inertia,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
DENSITY = 7800.0
SIDE_MM = 10.0
EXPECTED_MASS = 0.0078
EXPECTED_INERTIA = 1.3e-7
RIGHTS = {
    "view": "allowed",
    "collision": "allowed",
    "dynamics": "allowed",
    "manufacture": "allowed",
}


def _record():
    # The owned manifest is a standalone report artifact.  Its asset and
    # dependency digests are checked against the actual repository bytes.
    manifest = REPO_ROOT / "docs" / "reports" / "12.005" / "owned_fixture.json"
    record = json.loads(manifest.read_text(encoding="utf-8"))
    asset = REPO_ROOT / record["path"]
    assert hashlib.sha256(asset.read_bytes()).hexdigest() == record["sha256"]
    for dependency in record["dependencies"]:
        payload = REPO_ROOT / dependency["path"]
        assert hashlib.sha256(payload.read_bytes()).hexdigest() == dependency["sha256"]
    return record


def _audit(record, **kwargs):
    """Replay with the same approved root used to read the owned fixtures."""
    kwargs.setdefault("base", REPO_ROOT)
    return audit_package(record, **kwargs)


def _assert_matrix_close(actual, expected, *, rel=1.0e-9, abs_tol=1.0e-18):
    assert len(actual) == len(expected)
    for actual_row, expected_row in zip(actual, expected):
        assert actual_row == pytest.approx(expected_row, rel=rel, abs=abs_tol)


def test_owned_cube_matches_independent_reference_and_separate_verdicts():
    record = _record()
    reference = cube_properties(SIDE_MM, DENSITY, metres_per_unit=0.001)
    before = copy.deepcopy(record)

    result = _audit(record, reference=reference)

    assert record == before  # auditing is read-only
    assert result["eligible"] == {
        "preview": True,
        "display": True,
        "collision": True,
        "dynamics": True,
        "manufacture": True,
    }
    assert result["mass_kg"] == pytest.approx(EXPECTED_MASS, rel=1.0e-12)
    assert result["physical"]["volume_m3"] == pytest.approx(1.0e-6, rel=1.0e-12)
    _assert_matrix_close(
        result["inertia_kgm2"],
        [[EXPECTED_INERTIA, 0.0, 0.0], [0.0, EXPECTED_INERTIA, 0.0], [0.0, 0.0, EXPECTED_INERTIA]],
    )
    # Independent reference: V=(0.01 m)^3 and I=m*(0.01 m)^2/6.
    assert reference["mass_kg"] == pytest.approx(7800.0 * (0.01**3), rel=1.0e-12)
    assert reference["inertia_kgm2"][0][0] == pytest.approx(EXPECTED_MASS * 0.01**2 / 6.0, rel=1.0e-12)
    mass_check = next(item for item in result["measurements"] if item["name"].endswith("/mass_kg"))
    inertia_check = next(item for item in result["measurements"] if item["name"].endswith("/inertia_kgm2"))
    assert mass_check["error"] == pytest.approx(0.0, abs=1.0e-15)
    assert inertia_check["error"] == pytest.approx(0.0, abs=1.0e-18)
    assert mass_check["within_tolerance"] is True
    assert inertia_check["within_tolerance"] is True
    assert result["dependency_set_hash"] == dependency_set_hash(record["dependencies"])
    assert len(result["dependency_set_hash"]) == 64
    for action in ("display", "collision", "dynamics", "manufacture"):
        verdict = result["verdicts"][action]
        assert verdict["allowed"] is True
        assert verdict["evidence"]["method"]
        assert verdict["evidence"]["reference"]
        assert verdict["evidence"]["dependency_set_hash"] == result["dependency_set_hash"]


def test_metre_suffix_is_not_converted_twice():
    record = _record()
    for role in ("display_mesh", "collider", "engineering_solid"):
        record["occurrences"][0][role] = {"kind": "box", "size_m": [0.01] * 3}

    result = _audit(record)

    assert result["mass_kg"] == pytest.approx(EXPECTED_MASS, rel=1.0e-12)
    assert result["inertia_kgm2"][0][0] == pytest.approx(EXPECTED_INERTIA, rel=1.0e-9)
    assert result["eligible"]["dynamics"] is True


def test_flipped_scale_is_rejected_without_mutating_prior_record():
    record = _record()
    record["occurrences"][0]["scale"] = [-1.0, 1.0, 1.0]
    before = copy.deepcopy(record)

    result = _audit(record)

    assert record == before
    assert "flipped_scale" in result["diagnostic_codes"]
    assert not any(result["eligible"][action] for action in ("display", "collision", "dynamics", "manufacture"))
    assert result["verdicts"]["dynamics"]["status"] == "rejected"


def test_impossible_tensor_is_rejected_without_hiding_other_verdicts():
    record = _record()
    part = record["occurrences"][0]
    part["mass_kg"] = EXPECTED_MASS
    part["inertia_kgm2"] = [
        [1.0e-7, 0.0, 0.0],
        [0.0, 1.0e-7, 0.0],
        [0.0, 0.0, 3.0e-7],
    ]

    result = _audit(record)

    assert "impossible_inertia" in result["diagnostic_codes"]
    assert result["eligible"]["dynamics"] is False
    assert result["verdicts"]["dynamics"]["status"] == "rejected"
    # A bad inertial tensor does not get to rewrite display/collision evidence.
    assert result["eligible"]["display"] is True
    assert result["eligible"]["collision"] is True


def test_visual_plus_collider_mass_is_never_summed():
    record = _record()
    part = record["occurrences"][0]
    part["display_mesh"]["mass_kg"] = EXPECTED_MASS / 2.0
    part["collider"]["mass_kg"] = EXPECTED_MASS / 2.0
    part["mass_kg"] = EXPECTED_MASS  # deliberately the duplicated sum

    result = _audit(record)

    assert "duplicated_visual_collider_mass" in result["diagnostic_codes"]
    assert result["eligible"]["dynamics"] is False
    assert result["mass_kg"] != pytest.approx(2.0 * EXPECTED_MASS)


def test_shader_or_collider_alone_cannot_qualify_precision_manufacture():
    record = _record()
    part = record["occurrences"][0]
    part.pop("engineering_solid")
    part["display_mesh"] = {"shader": "appearance-only", "status": "resolved"}

    result = _audit(record)

    assert result["eligible"]["display"] is False
    assert result["eligible"]["manufacture"] is False
    assert result["eligible"]["dynamics"] is False
    assert result["eligible"]["collision"] is False


def test_open_mesh_is_not_a_closed_engineering_solid():
    record = _record()
    vertices = [
        [-5.0, -5.0, -5.0], [5.0, -5.0, -5.0], [5.0, 5.0, -5.0], [-5.0, 5.0, -5.0],
        [-5.0, -5.0, 5.0], [5.0, -5.0, 5.0], [5.0, 5.0, 5.0], [-5.0, 5.0, 5.0],
    ]
    # One face is missing; the other faces are deliberately not a closed solid.
    triangles = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7]]
    record["occurrences"][0]["engineering_solid"] = {
        "kind": "mesh", "vertices": vertices, "triangles": triangles,
    }

    result = _audit(record)

    assert "open_solid" in result["diagnostic_codes"]
    assert result["eligible"]["dynamics"] is False
    assert result["eligible"]["manufacture"] is False
    assert result["verdicts"]["dynamics"]["status"] == "rejected"


def test_closed_indexed_cube_mesh_has_independent_mass_properties():
    record = _record()
    vertices = [
        [-5.0, -5.0, -5.0], [5.0, -5.0, -5.0], [5.0, 5.0, -5.0], [-5.0, 5.0, -5.0],
        [-5.0, -5.0, 5.0], [5.0, -5.0, 5.0], [5.0, 5.0, 5.0], [-5.0, 5.0, 5.0],
    ]
    triangles = [
        [0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
        [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7],
    ]
    mesh = {"kind": "mesh", "vertices": vertices, "triangles": triangles}
    part = record["occurrences"][0]
    part["display_mesh"] = copy.deepcopy(mesh)
    part["collider"] = copy.deepcopy(mesh)
    part["engineering_solid"] = copy.deepcopy(mesh)

    result = _audit(record)

    assert result["eligible"]["dynamics"] is True
    assert result["eligible"]["collision"] is True
    assert result["mass_kg"] == pytest.approx(EXPECTED_MASS, rel=1.0e-9)
    assert result["inertia_kgm2"][0][0] == pytest.approx(EXPECTED_INERTIA, rel=1.0e-9)
    assert result["parts"][0]["collider_coverage"] == pytest.approx(1.0)


def test_missing_dependency_and_unknown_rights_remain_visible():
    record = _record()
    record["dependencies"] = [{"path": "missing.mesh", "status": "unavailable"}]
    record["rights"]["dynamics"] = "unknown"

    result = _audit(record)

    assert "dependency_unavailable" in result["diagnostic_codes"]
    assert "invalid_dependency_hash" in result["diagnostic_codes"]
    assert result["dependency_set"]["complete"] is False
    assert not any(result["eligible"][action] for action in ("display", "collision", "dynamics", "manufacture"))

    record = _record()
    record["rights"].pop("dynamics")
    result = _audit(record)
    assert result["eligible"]["dynamics"] is False
    assert result["verdicts"]["dynamics"]["status"] == "review_required"
    assert result["eligible"]["display"] is True


def test_provider_result_is_audited_separately():
    owned = _record()
    provider_path = REPO_ROOT / "docs" / "reports" / "12.005" / "provider_result.json"
    provider_bytes = provider_path.read_bytes()
    provider = json.loads(provider_bytes)
    # The payload deliberately excludes its own path/digest metadata.  Add
    # those normalized fields only in memory, then hash the actual payload.
    provider["path"] = str(provider_path)
    provider["sha256"] = hashlib.sha256(provider_bytes).hexdigest()

    result = _audit(owned, provider_result=provider, provider_base=provider_path.parent)

    assert result["eligible"]["dynamics"] is True
    assert result["provider_result"]["eligible"]["dynamics"] is False
    assert result["provider_verdicts"]["dynamics"]["allowed"] is False
    assert result["provider_result"]["package_id"] == "provider_cube"


def test_dependency_hash_is_deterministic_and_sensitive_to_digest():
    first = {"path": "b.mesh", "sha256": "b" * 64}
    second = {"path": "a.mesh", "sha256": "a" * 64}

    assert dependency_set_hash([first, second]) == dependency_set_hash([second, first])
    changed = dict(second, sha256="c" * 64)
    assert dependency_set_hash([first, second]) != dependency_set_hash([first, changed])


def test_rigid_tensor_transform_and_parallel_axis_reference():
    inertia = [[1.0, 0.0, 0.0], [0.0, 2.0, 0.0], [0.0, 0.0, 3.0]]
    rotate_z_90 = [[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]
    _assert_matrix_close(transform_inertia(rotate_z_90, inertia), [[2.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 3.0]])

    homogeneous = [
        [1.0, 0.0, 0.0, 2.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
    _assert_matrix_close(
        transform_inertia(homogeneous, inertia, parallel_axis=True, mass=2.0),
        [[1.0, 0.0, 0.0], [0.0, 10.0, 0.0], [0.0, 0.0, 11.0]],
    )


def test_body_and_world_frames_include_local_rotation_scale_and_offset_com():
    record = _record()
    part = record["occurrences"][0]
    geometry = {
        "kind": "box",
        "size_m": [0.01, 0.02, 0.03],
        "center_m": [1.0, 2.0, 3.0],
        "rotation_xyzw": [0.0, 0.0, 2.0**0.5 / 2.0, 2.0**0.5 / 2.0],
    }
    part["display_mesh"] = copy.deepcopy(geometry)
    part["collider"] = copy.deepcopy(geometry)
    part["engineering_solid"] = copy.deepcopy(geometry)
    part["translation_m"] = [10.0, 20.0, 30.0]
    part["rotation_xyzw"] = [2.0**0.5 / 2.0, 0.0, 0.0, 2.0**0.5 / 2.0]
    part["scale"] = [2.0, 2.0, 2.0]

    result = _audit(record)

    assert result["eligible"]["dynamics"] is True
    physical = result["physical"]
    # Independent SI reference: dimensions become .02, .04, .06 m and
    # m=rho*V.  Local Z90 then occurrence X90 rotate the tensor and COM.
    expected_mass = 7800.0 * (0.02 * 0.04 * 0.06)
    assert physical["mass_kg"] == pytest.approx(expected_mass, rel=1.0e-12)
    assert physical["center_of_mass_body_m"] == pytest.approx([-4.0, 2.0, 6.0], abs=1.0e-12)
    assert physical["center_of_mass_world_m"] == pytest.approx([6.0, 14.0, 32.0], abs=1.0e-12)
    expected_body = [[0.0001248, 0.0, 0.0], [0.0, 0.00016224, 0.0], [0.0, 0.0, 0.0000624]]
    expected_world = [[0.0001248, 0.0, 0.0], [0.0, 0.0000624, 0.0], [0.0, 0.0, 0.00016224]]
    _assert_matrix_close(physical["body_inertia_kgm2"], expected_body, abs_tol=1.0e-15)
    _assert_matrix_close(physical["world_inertia_kgm2"], expected_world, abs_tol=1.0e-15)


def test_local_and_occurrence_scale_are_applied_exactly_once():
    record = _record()
    part = record["occurrences"][0]
    geometry = {
        "kind": "box",
        "size_m": [0.01, 0.01, 0.01],
        "translation_m": [0.1, 0.0, 0.0],
        "scale": [2.0, 2.0, 2.0],
    }
    for role in ("display_mesh", "collider", "engineering_solid"):
        part[role] = copy.deepcopy(geometry)
    part["scale"] = [3.0, 3.0, 3.0]
    part["translation_m"] = [1.0, 2.0, 3.0]

    result = _audit(record)

    assert result["eligible"]["dynamics"] is True
    physical = result["physical"]
    expected_mass = 7800.0 * 0.06**3
    assert physical["mass_kg"] == pytest.approx(expected_mass, rel=1.0e-12)
    assert physical["inertia_kgm2"][0][0] == pytest.approx(expected_mass * 0.06**2 / 6.0, rel=1.0e-12)
    assert physical["center_of_mass_body_m"] == pytest.approx([0.3, 0.0, 0.0], abs=1.0e-12)
    assert physical["center_of_mass_world_m"] == pytest.approx([1.3, 2.0, 3.0], abs=1.0e-12)
    bounds = result["parts"][0]["world_bounds"]["engineering_solid_m"]
    assert bounds[0] == pytest.approx([1.27, 1.97, 2.97], abs=1.0e-12)
    assert bounds[1] == pytest.approx([1.33, 2.03, 3.03], abs=1.0e-12)


def test_declared_com_is_compared_in_its_declared_body_frame():
    record = _record()
    record["occurrences"][0]["com_m"] = {
        "value": [0.0, 0.0, 0.0],
        "status": "valid",
        "frame": "link",
        "origin": "/owned_cube/body/inertial/pose",
    }
    assert _audit(record)["eligible"]["dynamics"] is True

    record["occurrences"][0]["com_m"]["value"] = [0.001, 0.0, 0.0]
    result = _audit(record)
    assert result["eligible"]["dynamics"] is False
    assert "center_of_mass_mismatch" in result["diagnostic_codes"]
    assert result["physical"]["declared_center_of_mass_frame"] == "link"


def test_collider_coverage_is_measured_and_insufficient_coverage_is_rejected():
    record = _record()
    record["occurrences"][0]["collider"] = {"kind": "box", "size": [5.0] * 3}

    result = _audit(record)

    assert "collider_coverage_insufficient" in result["diagnostic_codes"]
    assert result["eligible"]["collision"] is False
    assert result["parts"][0]["collider_coverage"] == pytest.approx(0.125)
    coverage = next(item for item in result["measurements"] if item["name"].endswith("collider_coverage"))
    assert coverage["reference"] == 1.0
    assert coverage["error"] == pytest.approx(0.875)
    # Collision coverage is a separate verdict, not a reason to invent mass.
    assert result["eligible"]["dynamics"] is True


@pytest.mark.parametrize(
    ("field", "value"),
    [("mass_kg", float("nan")), ("density_kg_m3", float("inf")), ("mass_kg", 10**1000)],
)
def test_nonfinite_inertial_input_cannot_be_hidden_by_fallback(field, value):
    record = _record()
    record["occurrences"][0][field] = value

    result = _audit(record)

    assert result["eligible"]["dynamics"] is False
    assert result["verdicts"]["dynamics"]["status"] == "rejected"
    assert "invalid_inertial_field" in result["diagnostic_codes"]


def test_malformed_geometry_status_is_rejected_without_exception():
    record = _record()
    record["occurrences"][0]["display_mesh"] = {"status": {"not": "a string"}}

    result = _audit(record)

    assert "invalid_geometry_status" in result["diagnostic_codes"]
    assert result["eligible"]["display"] is False
    json.dumps(result, allow_nan=False)


def test_empty_or_malformed_record_fails_closed():
    result = _audit({})
    assert result["status"] == "not_qualified"
    assert not any(result["eligible"][action] for action in ("display", "collision", "dynamics", "manufacture"))
    assert "invalid_package_identity" in result["diagnostic_codes"]


@pytest.mark.parametrize("target", ["package", "dependency"])
def test_missing_declared_file_cannot_qualify(target):
    record = _record()
    if target == "package":
        record["path"] = "/tmp/12.005-missing-package"
    else:
        record["dependencies"][0]["path"] = "/tmp/12.005-missing-dependency"

    result = _audit(record)

    expected = "package_unavailable" if target == "package" else "dependency_unavailable"
    assert expected in result["diagnostic_codes"]
    assert result["dependency_set"]["complete"] is False
    assert not any(result["eligible"][action] for action in ("display", "collision", "dynamics", "manufacture"))


def test_declared_hash_must_match_the_actual_owned_bytes():
    record = _record()
    record["dependencies"][0]["sha256"] = "0" * 64

    result = _audit(record)

    assert "dependency_hash_mismatch" in result["diagnostic_codes"]
    assert result["eligible"]["dynamics"] is False


def test_result_json_round_trip_preserves_verdict_and_input():
    record = _record()
    before = copy.deepcopy(record)
    result = _audit(record)

    reopened = json.loads(json.dumps(result, allow_nan=False))

    assert reopened["eligible"] == result["eligible"]
    assert reopened["mass_kg"] == pytest.approx(EXPECTED_MASS, rel=1.0e-12)
    assert record == before


def test_approved_root_rejects_absolute_escape_with_valid_hash(tmp_path):
    record = _record()
    outside = tmp_path / "outside.step"
    outside.write_bytes(b"outside owned test payload")
    record["path"] = str(outside)
    record["sha256"] = hashlib.sha256(outside.read_bytes()).hexdigest()

    result = _audit(record)

    assert "package_unavailable" in result["diagnostic_codes"]
    assert not any(result["eligible"][action] for action in ("display", "collision", "dynamics", "manufacture"))
