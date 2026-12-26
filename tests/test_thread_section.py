"""Regression tests for 6.003 bolt axial thread section inspection."""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import List, Tuple

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from cad_service import main as cad_main
from cad_service import standard_parts as sp


CLIENT = TestClient(cad_main.app)


def _post_standard(part: str, params: dict):
    return CLIENT.post("/cad/standard-part", json={"part": part, "params": params})


def _polyline_crest_centers(upper_mm: List[List[float]]) -> List[float]:
    """Independently locate complete interior crest midpoints on an SVG polyline."""
    rs = [pt[1] for pt in upper_mm]
    r_max = max(rs)
    r_min = min(rs)
    tol = max(1e-4, (r_max - r_min) * 1e-4)
    centers: List[float] = []
    for i in range(1, len(upper_mm) - 2):
        zb, rb = upper_mm[i]
        zc, rc = upper_mm[i + 1]
        if rb >= r_max - tol and rc >= r_max - tol and zc > zb + 1e-6:
            if upper_mm[i - 1][1] <= r_min + tol and upper_mm[i + 2][1] <= r_min + tol:
                centers.append(0.5 * (zb + zc))
    return centers


def test_m8_x_1_25_bolt_crests_and_dimensions() -> None:
    resp = _post_standard(
        "hex_bolt",
        {"size": "M8", "length": 40, "thread": "partial", "left_hand": False},
    )
    assert resp.status_code == 200, resp.text
    computed = resp.json()["computed"]
    ts = computed["thread_section"]

    assert ts["schema"] == "szm.thread-axial-section/1"
    assert ts["simplified"] is True
    assert ts["representation"] == "helical_simplified"
    assert re.fullmatch(r"[0-9a-f]{64}", ts["fingerprint"])
    assert "nominal" in ts and "measured" in ts
    assert ts["nominal"] is not ts["measured"]

    nom = ts["nominal"]
    assert nom["major_diameter_mm"] == pytest.approx(8.0, abs=1e-6)
    assert nom["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
    assert nom["lead_mm"] == pytest.approx(1.25, abs=1e-6)
    assert nom["starts"] == 1
    assert nom["profile"] == "iso"
    assert nom["profile_angle_deg"] == pytest.approx(60.0, abs=1e-6)
    assert nom["hand"] == "right"

    meas = ts["measured"]
    assert len(meas["crest_spacings_mm"]) >= 3
    for spacing in meas["crest_spacings_mm"]:
        assert spacing == pytest.approx(1.25, abs=1e-6)
    assert meas["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
    assert meas["major_diameter_mm"] == pytest.approx(8.0, abs=1e-6)
    assert meas["minor_diameter_mm"] == pytest.approx(6.4665, abs=1e-6)
    assert meas["profile_angle_deg"] == pytest.approx(60.0, abs=1e-3)
    assert meas["crest_width_mm"] == pytest.approx(1.25 / 8.0, abs=1e-6)
    assert abs(meas["opposite_side_offset_mm"]) == pytest.approx(0.625, abs=1e-6)

    # Verify raw polyline geometry matches reported labels
    s0 = next(s for s in ts["slices"] if s["angle_deg"] == 0.0)
    raw_crests = _polyline_crest_centers(s0["upper_mm"])
    assert raw_crests == pytest.approx(meas["crest_z_mm"], abs=1e-6)
    raw_spacings = [raw_crests[i + 1] - raw_crests[i] for i in range(len(raw_crests) - 1)]
    assert all(abs(sp_mm - 1.25) < 1e-6 for sp_mm in raw_spacings)

    # Disclaimers must clearly state simplified scope and exclude tolerance/fit/load claims
    joined = " ".join(ts["disclaimers"]).lower()
    assert "simplified" in joined
    assert "tolerance" in joined
    assert "fit" in joined
    assert "load rating" in joined


def test_pitch_and_profile_change_updates_geometry_and_labels() -> None:
    cases: List[Tuple[str, dict, float, float, float]] = [
        ("hex_bolt", {"size": "M8", "length": 40}, 8.0, 1.25, 60.0),
        ("hex_bolt", {"size": "M8x1", "length": 40}, 8.0, 1.0, 60.0),
        ("hex_bolt", {"size": "M10x1.25", "length": 40}, 10.0, 1.25, 60.0),
        ("threaded_rod", {"size": "M12", "length": 20, "profile": "trapezoidal"}, 12.0, 1.75, 30.0),
        ("threaded_rod", {"size": "M12", "length": 20, "profile": "acme"}, 12.0, 1.75, 29.0),
    ]
    fingerprints = set()
    for part, params, exp_d, exp_p, exp_ang in cases:
        resp = _post_standard(part, params)
        assert resp.status_code == 200, (part, params, resp.text)
        ts = resp.json()["computed"]["thread_section"]
        fingerprints.add(ts["fingerprint"])
        assert ts["nominal"]["major_diameter_mm"] == pytest.approx(exp_d, abs=1e-6)
        assert ts["nominal"]["pitch_mm"] == pytest.approx(exp_p, abs=1e-6)
        assert ts["measured"]["major_diameter_mm"] == pytest.approx(exp_d, abs=1e-6)
        assert ts["measured"]["pitch_mm"] == pytest.approx(exp_p, abs=1e-6)
        assert ts["measured"]["profile_angle_deg"] == pytest.approx(exp_ang, abs=1e-3)
        s0 = next(s for s in ts["slices"] if s["angle_deg"] == 0.0)
        raw = _polyline_crest_centers(s0["upper_mm"])
        assert len(raw) >= 2
        for i in range(len(raw) - 1):
            assert raw[i + 1] - raw[i] == pytest.approx(exp_p, abs=1e-6)
    assert len(fingerprints) == len(cases)

    # M2 trapezoidal hits root_half = 0.48*P clamp; measured flank angle must stay truthful
    ts_m2 = sp.thread_axial_section("M2", 10.0, profile_kind="trapezoidal")
    assert ts_m2["nominal"]["profile_angle_deg"] == pytest.approx(30.0, abs=1e-6)
    assert ts_m2["measured"]["profile_angle_deg"] < 24.0
    assert ts_m2["measured"]["profile_angle_deg"] == pytest.approx(23.109, abs=0.05)


def test_hand_reversal_at_two_angles_preserves_pitch_magnitude() -> None:
    rh_resp = _post_standard("hex_bolt", {"size": "M8", "length": 40, "left_hand": False})
    lh_resp = _post_standard("hex_bolt", {"size": "M8", "length": 40, "left_hand": True})
    assert rh_resp.status_code == 200
    assert lh_resp.status_code == 200

    rh = rh_resp.json()["computed"]["thread_section"]
    lh = lh_resp.json()["computed"]["thread_section"]
    assert rh["fingerprint"] != lh["fingerprint"]
    assert rh["nominal"]["hand"] == "right"
    assert lh["nominal"]["hand"] == "left"

    for angle_deg, expected_mag in [(45.0, 1.25 / 8.0), (90.0, 1.25 / 4.0)]:
        s_rh = next(s for s in rh["slices"] if s["angle_deg"] == angle_deg)
        s_lh = next(s for s in lh["slices"] if s["angle_deg"] == angle_deg)
        assert s_rh["measured"]["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
        assert s_lh["measured"]["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
        assert s_rh["measured"]["crest_shift_from_0deg_mm"] == pytest.approx(+expected_mag, abs=1e-6)
        assert s_lh["measured"]["crest_shift_from_0deg_mm"] == pytest.approx(-expected_mag, abs=1e-6)

    # Arbitrary finite angle (30 deg) via direct Python API
    arb_rh = sp.thread_axial_section("M8", 10.0, left_hand=False, angle_deg=30.0)
    arb_lh = sp.thread_axial_section("M8", 10.0, left_hand=True, angle_deg=30.0)
    assert arb_rh["measured"]["crest_shift_from_0deg_mm"] == pytest.approx(+1.25 / 12.0, abs=1e-6)
    assert arb_lh["measured"]["crest_shift_from_0deg_mm"] == pytest.approx(-1.25 / 12.0, abs=1e-6)

    # F04 regression: left-hand helical solid keeps full outer diameter and watertight mesh
    m_rh, _ = sp.thread_solid("M8", 10.0, left_hand=False)
    m_lh, _ = sp.thread_solid("M8", 10.0, left_hand=True)
    assert m_lh.is_watertight
    assert list(m_lh.extents) == pytest.approx([8.0, 8.0, 10.0], abs=0.05)
    assert len(m_lh.faces) > 0.8 * len(m_rh.faces)


@pytest.mark.parametrize(
    "bad_size",
    ["M8x1.001", "M8x0", "M8x-1", "M8xNaN", "M8xinf", "M0x1", "M99", "not-a-thread"],
)
def test_invalid_pitch_rejected(bad_size: str) -> None:
    with pytest.raises(HTTPException) as exc_info:
        sp.thread_diameter_pitch(bad_size)
    assert exc_info.value.status_code == 422

    resp = _post_standard("hex_bolt", {"size": bad_size, "length": 40})
    assert resp.status_code == 422


def test_invalid_section_arguments_rejected_and_unicode_accepted() -> None:
    for kwargs in [
        {"starts": 0},
        {"profile_kind": "whitworth"},
        {"display": "wireframe"},
        {"angle_deg": float("nan")},
        {"clearance": -0.1},
    ]:
        with pytest.raises(HTTPException) as exc_info:
            sp.thread_axial_section("M8", 10.0, **kwargs)
        assert exc_info.value.status_code == 422

    with pytest.raises(HTTPException):
        sp.thread_axial_section("M8", 0.0)
    with pytest.raises(HTTPException):
        sp.thread_axial_section("M8", -5.0)
    with pytest.raises(HTTPException):
        sp.thread_axial_section("M8", 10.0, threaded_length=12.0)

    # Unicode multiply sign + spaces accepted
    d, p = sp.thread_diameter_pitch("M8 × 1.25")
    assert (d, p) == pytest.approx((8.0, 1.25), abs=1e-9)
    ts_uni = sp.thread_axial_section("M8 × 1.25", 10.0)
    assert ts_uni["measured"]["pitch_mm"] == pytest.approx(1.25, abs=1e-6)


@pytest.mark.parametrize(
    "part,params,exp_p,exp_shift90",
    [
        ("hex_bolt", {"size": "M8", "length": 40, "thread": "partial", "left_hand": False}, 1.25, +0.3125),
        ("hex_bolt", {"size": "M8", "length": 40, "thread": "partial", "left_hand": True}, 1.25, -0.3125),
        ("hex_bolt", {"size": "M8x1", "length": 40, "thread": "partial", "left_hand": False}, 1.0, +0.25),
        ("threaded_rod", {"size": "M12", "length": 20, "profile": "trapezoidal"}, 1.75, +0.4375),
        ("threaded_rod", {"size": "M12", "length": 20, "profile": "acme"}, 1.75, +0.4375),
    ],
)
def test_section_matches_mesh_plane_cross_check(
    part: str, params: dict, exp_p: float, exp_shift90: float
) -> None:
    resp = _post_standard(part, params)
    assert resp.status_code == 200, resp.text
    mc = resp.json()["computed"]["thread_section"]["mesh_check"]
    assert mc is not None
    assert mc["method"] == "trimesh.intersections.mesh_plane"
    assert mc["pitch_mm"] == pytest.approx(exp_p, abs=0.005)
    assert mc["shift_0_to_90_mm"] == pytest.approx(exp_shift90, abs=0.005)


def test_cq_warehouse_iso_reference_comparison() -> None:
    ts = sp.thread_axial_section("M8", 10.0)
    ref = ts["reference_comparison"]
    assert ref is not None
    assert ref["project"] == "cq_warehouse"
    assert ref["revision"] == "a57bb7a24762d367d66369f280a24c38a64e73dd"
    assert ref["license"] == "Apache-2.0"
    assert ref["reference_only"] is True

    h_tri = math.sqrt(3.0) / 2.0 * 1.25
    d1 = 8.0 - (5.0 / 4.0) * h_tri
    d3 = 8.0 - (17.0 / 12.0) * h_tri
    assert ref["cq_minor_diameter_d1_mm"] == pytest.approx(d1, abs=1e-6)
    assert ref["iso_external_minor_d3_mm"] == pytest.approx(d3, abs=1e-6)
    assert ref["delta_measured_minus_cq_d1_mm"] == pytest.approx(6.4665 - d1, abs=1e-6)
    assert ref["delta_measured_minus_iso_d3_mm"] == pytest.approx(6.4665 - d3, abs=1e-6)

    assert sp.thread_axial_section("M12", 20.0, profile_kind="trapezoidal")["reference_comparison"] is None
    assert sp.thread_axial_section("M12", 20.0, profile_kind="acme")["reference_comparison"] is None


def test_thread_none_simplified_and_other_fasteners() -> None:
    none_resp = _post_standard("hex_bolt", {"size": "M8", "length": 40, "thread": "none"})
    assert none_resp.status_code == 200
    assert "thread_section" not in none_resp.json()["computed"]

    simp_resp = _post_standard("hex_bolt", {"size": "M8", "length": 40, "display": "simplified"})
    assert simp_resp.status_code == 200
    ts = simp_resp.json()["computed"]["thread_section"]
    assert ts["representation"] == "simplified_envelope"
    assert ts["simplified"] is True
    assert ts["measured"]["pitch_mm"] is None
    assert ts["measured"]["profile_angle_deg"] is None
    assert ts["measured"]["crest_z_mm"] == []
    assert ts["mesh_check"] is None
    assert len(ts["slices"][0]["upper_mm"]) == 2
    assert ts["slices"][0]["upper_mm"][0][1] == pytest.approx(4.0, abs=1e-6)

    for part, params in [
        ("shcs", {"size": "M8", "length": 30}),
        ("set_screw", {"size": "M6", "length": 10}),
    ]:
        r = _post_standard(part, params)
        assert r.status_code == 200, (part, r.text)
        assert "thread_section" in r.json()["computed"]

    washer = _post_standard("washer", {"size": "M8"})
    assert washer.status_code == 200
    assert "thread_section" not in washer.json()["computed"]

    # Internal and external M8 profiles use the same typed section schema.
    nut = _post_standard("hex_nut", {"size": "M8"})
    assert nut.status_code == 200, nut.text
    nut_section = nut.json()["computed"]["thread_section"]
    assert nut_section["schema"] == "szm.thread-axial-section/1"
    assert nut_section["nominal"]["internal"] is True
    assert nut_section["nominal"]["gender"] == "internal"
    assert nut_section["nominal"]["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
    assert nut_section["nominal"]["lead_mm"] == pytest.approx(1.25, abs=1e-6)


def test_fingerprint_determinism_and_spec_revision_stability() -> None:
    a = sp.thread_axial_section("M8", 40.0, threaded_length=22.0, left_hand=False)
    b = sp.thread_axial_section("M8", 40.0, threaded_length=22.0, left_hand=False)
    assert a == b

    # FastenerSpec serialization fingerprint used by assembly_report (5.001) depends only on spec
    spec_a = sp.FastenerSpec(part="hex_bolt", size="M8", length=40.0)
    spec_b = sp.FastenerSpec(part="hex_bolt", size="M8", length=40.0)
    spec_lh = sp.FastenerSpec(part="hex_bolt", size="M8", length=40.0, left_hand=True)
    digest = lambda s: hashlib.sha256(
        json.dumps(s.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert digest(spec_a) == digest(spec_b)
    assert digest(spec_a) != digest(spec_lh)
    # Build metadata does not mutate the spec object
    _, meta = sp.build_standard(spec_a)
    assert "thread_section" in meta
    assert digest(spec_a) == digest(spec_b)

    # Check catalog exposes left_hand & display for external fasteners
    fasteners = {entry["part"]: {p["key"] for p in entry["params"]} for entry in sp.CATALOG["Fasteners"]}
    for part in ("hex_bolt", "shcs", "set_screw"):
        assert "left_hand" in fasteners[part]
        assert "display" in fasteners[part]
    assert {"left_hand", "display", "profile"}.issubset(fasteners["threaded_rod"])


def test_full_profile_record_and_synthetic_two_start_lead() -> None:
    single = sp.thread_axial_section("M8", 10.0)
    assert single["nominal"]["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
    assert single["nominal"]["lead_mm"] == pytest.approx(1.25, abs=1e-6)
    assert single["nominal"]["hand_sign"] == 1
    assert single["nominal"]["root_radius_mm"] is None
    assert single["nominal"]["root_radius_label"] == "unknown"
    assert single["engineering_record"]["schema"] == "szm.thread-profile/1"
    assert single["nominal"]["major_diameter_mm"] >= single["nominal"]["pitch_diameter_mm"]
    assert single["nominal"]["pitch_diameter_mm"] >= single["nominal"]["minor_diameter_mm"]
    assert single["width_at_reference"]["axial_measurement_direction"] == "+z"
    assert single["width_at_reference"]["reference_diameter_mm"] == pytest.approx(
        single["nominal"]["pitch_diameter_mm"], abs=1e-6)
    assert single["measured"]["thread_width_mm"] == pytest.approx(0.625, abs=1e-6)
    assert {d["source"] for d in single["dimensions"]} >= {"nominal", "limit", "measured"}

    fixture = sp.thread_profile_fixtures()["synthetic_two_start_m8"]
    record = sp.make_thread_profile_record(fixture)
    assert record["synthetic"] is True
    assert record["designation"].startswith("SYNTHETIC")
    assert record["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
    assert record["lead_mm"] == pytest.approx(2.50, abs=1e-6)
    section = sp.thread_axial_section(fixture)
    assert section["nominal"]["lead_mm"] == pytest.approx(2.50, abs=1e-6)
    assert section["measured"]["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
    assert len(section["start_traces"]) == 2
    for trace in section["start_traces"]:
        assert trace["signed_advance_mm"] == pytest.approx(2.50, abs=1e-6)
        assert trace["measured_lead_mm"] == pytest.approx(2.50, abs=1e-6)
        assert trace["measured_lead_from_slice_mm"] == pytest.approx(2.50, abs=1e-6)
    left = sp.thread_axial_section(fixture, left_hand=True)
    assert all(trace["signed_advance_mm"] == pytest.approx(-2.50, abs=1e-6)
               for trace in left["start_traces"])


def test_m8_external_and_internal_fixtures_share_the_typed_schema() -> None:
    fixtures = sp.thread_profile_fixtures()
    for name, internal in (("external_m8", False), ("internal_m8", True)):
        section = sp.thread_axial_section(fixtures[name])
        assert section["schema"] == "szm.thread-axial-section/1"
        assert section["engineering_record"]["schema"] == "szm.thread-profile/1"
        assert section["nominal"]["internal"] is internal
        assert section["nominal"]["gender"] == ("internal" if internal else "external")
        assert section["nominal"]["pitch_mm"] == pytest.approx(1.25, abs=1e-6)
        assert section["nominal"]["lead_mm"] == pytest.approx(1.25, abs=1e-6)
        assert section["nominal"]["root_radius"]["label"] == "unknown"


def test_full_profile_rejects_inverted_diameters_zero_pitch_and_infeasible_radius() -> None:
    base = {
        "size": "SYNTHETIC-invalid", "synthetic": True,
        "major_diameter_mm": 8.0, "pitch_mm": 1.25,
        "pitch_diameter_mm": 7.0, "minor_diameter_mm": 6.0,
    }
    for changes in (
        {"pitch_diameter_mm": 9.0},
        {"minor_diameter_mm": 7.5},
        {"pitch_mm": 0.0},
        {"root_radius_mm": 100.0},
    ):
        with pytest.raises(HTTPException) as exc_info:
            sp.make_thread_profile_record({**base, **changes})
        assert exc_info.value.status_code == 422

    # The same validation is reachable through the section API, not just the
    # record helper used by the fixture above.
    with pytest.raises(HTTPException) as exc_info:
        sp.thread_axial_section({**base, "pitch_mm": 0.0})
    assert exc_info.value.status_code == 422
