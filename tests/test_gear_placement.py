"""Installed external spur meshes. Dimensions in mm, angles in radians."""
import math

import numpy as np
import pytest
from fastapi.testclient import TestClient
from shapely import Point, Polygon, affinity, minimum_bounding_circle, union_all

from cad_service.main import app
from cad_service.standard_parts import build_gear_pair


def sections(mesh):
    """Measure the extruded material, including holes, from upward triangles."""
    bodies = sorted(mesh.split(only_watertight=False), key=lambda p: p.bounds[0, 0])
    assert len(bodies) == 2
    result = []
    for body in bodies:
        assert body.is_volume and body.volume > 0
        assert body.bounds[:, 2] == pytest.approx([-5, 5], abs=1e-9, rel=0)
        faces = body.triangles[body.face_normals[:, 2] > 0.99]
        cap = union_all([Polygon(t[:, :2]) for t in faces])
        assert cap.is_valid and cap.geom_type == "Polygon"
        assert cap.area * 10 == pytest.approx(body.volume, rel=1e-10)
        result.append(cap)
    return tuple(result)


def shaft(cap):
    # The tip circle is concentric even when a keyway shifts the mass centre.
    return minimum_bounding_circle(cap).centroid.coords[0]


def roll(pair, wheel_axis, z2, driver_angle):
    # Equal, opposite pitch arc lengths on parallel, stationary shafts.
    return (affinity.rotate(pair[0], driver_angle, (0, 0), use_radians=True),
            affinity.rotate(pair[1], -driver_angle * 20 / z2, wheel_axis, use_radians=True))


def sweep(pair, wheel_axis, z2, count=512):
    areas = []
    for i in range(count):
        a, b = roll(pair, wheel_axis, z2, math.tau * i / (20 * count))
        areas.append(a.intersection(b).area)
    return np.array(areas)


def check_orientation(cap, center, teeth, tip_radius, expected, module, lost):
    # Fold all sampled tip arcs into one pitch. Their angular bisector gives
    # tooth direction modulo pitch, independently of the parity branch.
    x, y = (np.asarray(cap.exterior.coords[:-1]) - center).T
    tip = np.abs(np.hypot(x, y) - tip_radius) < 1e-9
    angles = np.arctan2(y[tip], x[tip])
    assert np.count_nonzero(tip & ~np.roll(tip, 1)) == teeth
    phase = np.mean(np.exp(1j * teeth * (angles - expected)))
    assert phase.real > 0
    assert abs(np.angle(phase) / teeth) < 1e-10
    # Recover circular thickness by unwinding the measured tip span back
    # to the pitch circle. Each gear gives up half the requested lost motion.
    half_span = np.max(abs(np.angle(np.exp(1j * teeth * (angles - expected))))) / teeth
    pitch = module * teeth / 2
    base = pitch * math.cos(math.radians(20))

    def unwind(radius):
        t = math.sqrt((radius / base) ** 2 - 1)
        return t - math.atan(t)

    thickness = 2 * pitch * (half_span + unwind(tip_radius) - unwind(pitch))
    assert thickness == pytest.approx((math.pi * module - lost) / 2, abs=1e-9, rel=0)


@pytest.mark.parametrize("z2,module,lost", [
    (60, 2, 0), (59, 2, 0), (60, 2, 0.1), (59, 2, 0.1), (60, 1, 0),
])
def test_installed_rolling(z2, module, lost):
    mesh, meta = build_gear_pair(module, 20, z2, 20, 10, 0, 0, False, lost)
    pair = sections(mesh)
    r, R = 10 * module, z2 * module / 2
    center = (r + R, 0)
    assert meta["center_distance_mm"] == r + R
    assert meta["ratio"] == z2 / 20
    if z2 == 60:
        assert -90 / meta["ratio"] == -30
        assert -1200 / meta["ratio"] == -400
    assert meta["backlash_mm"] == lost
    assert pair[0].contains(Point(r, 0)) and not pair[1].covers(Point(r, 0))
    for angle in (0, math.pi / 37, math.pi / 2):
        pinion, wheel = roll(pair, center, z2, angle)
        assert shaft(pinion) == pytest.approx((0, 0), abs=1e-9, rel=0)
        assert shaft(wheel) == pytest.approx(center, abs=1e-9, rel=0)
        check_orientation(pinion, (0, 0), 20, r + module, angle, module, lost)
        # At rest a gap faces -X, plus the existing half-backlash offset.
        tooth = math.pi - math.pi / z2 + (lost / 2 - r * angle) / R
        check_orientation(wheel, center, z2, R + module, tooth, module, lost)
    # Nested grids include every 64/128/256 station and 256 half-steps.
    assert max(sweep(pair, center, z2)) < 1e-10


def test_keyed_bores_remain_on_their_own_shafts():
    mesh, _ = build_gear_pair(2, 20, 59, 20, 10, 10, 16, True, 0.1)
    for cap, x, radius in zip(sections(mesh), (0, 79), (5, 8)):
        assert shaft(cap) == pytest.approx((x, 0), abs=1e-9, rel=0)
        hole, = cap.interiors
        radii = np.linalg.norm(np.asarray(hole.coords) - (x, 0), axis=1)
        assert np.count_nonzero(abs(radii - radius) < 1e-9) > 150
        assert radii.max() > radius + 1 and not cap.covers(Point(x, 0))


def test_wrong_transform_and_separated_control():
    mesh, _ = build_gear_pair(2, 20, 60, 20, 10, 0, 0, False, 0)
    a, b = sections(mesh)
    # Undo the local phase, then rotate the installed wheel about the origin.
    old = affinity.rotate(affinity.rotate(b, -3, (80, 0)), 3, (0, 0))
    xy = shaft(old)
    assert xy == pytest.approx((79.89036278, 4.18687650), abs=1e-8, rel=0)
    assert math.hypot(*xy) == pytest.approx(80, abs=1e-9, rel=0)
    assert max(sweep((a, old), xy, 60, 64)) > 10
    far = affinity.translate(b, 10, 0)  # 90 > sum of tip radii (84)
    assert max(sweep((a, far), (90, 0), 60, 64)) == 0


def test_undercut_is_a_real_counterexample():
    mesh, meta = build_gear_pair(2, 20, 12, 20, 10, 0, 0, False, 0)
    pair = sections(mesh)
    assert shaft(pair[1]) == pytest.approx((32, 0), abs=1e-9, rel=0)
    assert max(sweep(pair, (32, 0), 12)) > 1e-5
    assert meta["gear2"]["undercut_risk"] is True
    assert meta["clearance_verified"] is False


def test_standard_part_reports_theory_only():
    params = dict(module="2", z1=20, z2=60, face_width=10, bore1=0, bore2=0, backlash_mm=0)
    with TestClient(app) as client:
        url = "/cad/standard-part"
        data = client.post(url, json={"part": "gear_pair", "params": params}).raise_for_status().json()
        assert data["mesh_stats"]["watertight"]
        bounds = data["mesh_stats"]["bbox_mm"]
        # The 60-tooth wheel has a space along both Y extrema, not a tip.
        assert bounds["min"][1] == -bounds["max"][1]
        assert 61.9 < bounds["max"][1] < 62
        assert bounds["max"][0] == pytest.approx(80 + bounds["max"][1])
        assert data["spec"]["pressure_angle_deg"] == 20
        meta = data["computed"]
        assert meta["gear1"]["undercut_risk"] is False
        assert meta["theoretical_clearance_mm"] == 0.5
        assert meta["clearance_verified"] is False
        assert "zero-interference" not in meta["source"]
        bad = client.post(url, json={"part": "gear_pair", "params": dict(params, z2=9)})
        assert bad.status_code == 422


@pytest.mark.parametrize("module,pressure,backlash", [
    (float("inf"), 20, 0), (2, 0, 0), (2, 90, 0), (2, 20, -0.1), (2, 20, float("nan")),
])
def test_invalid_involute_parameters(module, pressure, backlash):
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as error:
        build_gear_pair(module, 20, 60, pressure, 10, 0, 0, False, backlash)
    assert error.value.status_code == 422
