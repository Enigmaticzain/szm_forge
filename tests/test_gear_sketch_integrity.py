"""Production replays for PR 158 EXP-0231 and EXP-0232."""
import math

import pytest
from fastapi.testclient import TestClient
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

from cad_kernel.sketch import Sketch
from cad_service.main import AssemblySpec, BoxSpec, _derived_value, app
from cad_service.result_validity import ResultRequestRegistry, result_stale_reason
from cad_service.standard_parts import GearSpec, build_gear_pair


def _sections(z2, backlash=0):
    mesh, meta = build_gear_pair(2, 20, z2, 20, 10, 0, 0, False, backlash)
    driver, wheel = sorted(mesh.split(), key=lambda part: part.center_mass[0])
    assert driver.is_volume and wheel.is_volume

    def top(part):
        caps = part.triangles[part.face_normals[:, 2] > 0.99]
        return unary_union([Polygon(t[:, :2]) for t in caps])

    return top(driver), top(wheel), tuple(wheel.center_mass[:2]), meta


def _peak(first, second, center, z2, samples):
    """Projected material overlap over one pitch, not a continuous bound."""
    return max(
        affinity.rotate(first, 360 * i / (20 * samples), origin=(0, 0))
        .intersection(affinity.rotate(second, -360 * i / (z2 * samples), origin=center)).area
        for i in range(samples)
    )


@pytest.mark.parametrize("z2,backlash", [(60, 0.0), (59, 0.0), (60, 0.1)])
def test_gear_installed_center_and_root_transition(z2, backlash):
    driver, wheel, measured, meta = _sections(z2, backlash)
    pitch = 20 + z2
    assert meta["center_distance_mm"] == pitch
    assert measured == pytest.approx((pitch, 0), abs=1e-9, rel=0)
    # Keep the original 64 phases, then double twice, including half-step probes.
    for samples in (64, 128, 256):
        assert _peak(driver, wheel, measured, z2, samples) < 1e-10
    if z2 == 60 and not backlash:
        # The old transform rotates the wheel's center as well as its profile.
        angle = math.pi / z2
        old_center = (pitch * math.cos(angle), pitch * math.sin(angle))
        misplaced = affinity.translate(wheel, old_center[0] - pitch, old_center[1])
        assert _peak(driver, misplaced, old_center, z2, 64) > 10


def test_gear_report_distinguishes_dedendum_allowance_from_measured_clearance():
    with TestClient(app) as client:
        data = client.post("/cad/standard-part", json={
            "part": "gear_pair", "params": {"module": "2", "z1": 20, "z2": 60, "backlash_mm": 0},
        }).raise_for_status().json()
        meta = data["computed"]
        assert data["mesh_stats"]["watertight"]
        assert meta["theoretical_clearance_mm"] == 0.5
        assert meta["clearance_verified"] is False
        assert "zero-interference" not in meta["source"]
        assert meta["gear1"]["undercut_risk"] is False
    # The radial approximation cannot represent an undercut. Retain a
    # genuinely interfering control even after the placement repair.
    first, second, center, meta = _sections(12)
    assert meta["gear2"]["undercut_risk"] is True
    assert _peak(first, second, center, 12, 128) > 1e-5


@pytest.mark.parametrize("spec,old_key,stale", [
    ({"kind": "gear", "teeth": 20},
     "73ed3c86cb39d383b91bbf3351fc867479a23aeff91d994ba8ffdb6adb5951e2", True),
    ({"kind": "assembly", "items": [{"spec": {"kind": "gear_pair", "z1": 20, "z2": 60}}]},
     "ee4952c807afbe3cbd05b0c36d44b9220d25251bd4d49051a32ea241f437e8a4", True),
    ({"kind": "box", "length": 100, "width": 20, "height": 10},
     "b1a69edf40027f32f38337491537c3abc6f4fb9d16bfa65359367ea3f39c059b", False),
])
def test_only_affected_geometry_requires_rebuild(spec, old_key, stale):
    # Historical geometry keys measured at a65c9ab12 on the three authored specs.
    doc = {"id": "assembly", "revision": 1, "spec": spec}
    jobs = ResultRequestRegistry()
    model = {"gear": GearSpec, "assembly": AssemblySpec, "box": BoxSpec}[spec["kind"]](**spec)
    record = jobs.publish(doc, jobs.begin(doc, "volume"), _derived_value(model, "volume", None))
    assert result_stale_reason(doc, record) is None
    record["fingerprints"]["geometry"] = old_key
    expected = "input_fingerprint_changed:geometry" if stale else None
    assert result_stale_reason(doc, record) == expected


def _bar():
    sketch = Sketch(name="bar")
    sketch.add_point(0, 0, fixed=True, name="a")
    sketch.add_point(10, 0, name="b")
    line = sketch.add_line("a", "b")
    sketch.add_constraint("horizontal", [line])
    return sketch


@pytest.mark.parametrize("route", ["/cad/sketch/solve", "/api/sketch/solve"])
def test_solve_transport_rank_duplicate_and_conflict(route):
    sketch = _bar()
    with TestClient(app) as client:
        def solve():
            response = client.post(route, json=sketch.to_dict())
            assert response.status_code == 200, response.text
            return response.json()

        assert solve()["dof"] == 1
        first = sketch.add_constraint("distance", ["a", "b"], 10)
        locked = solve()
        assert locked["solved"] and locked["dof"] == 0 and not locked["redundant_constraints"]
        duplicate = sketch.add_constraint("distance", ["a", "b"], 10)
        redundant = solve()
        assert redundant["solved"] and redundant["dof"] == 0
        assert redundant["solution"]["residual_rank"] == 2
        assert redundant["redundant_constraints"] == [duplicate]
        conflict = sketch.add_constraint("distance", ["a", "b"], 12)
        failed = solve()
        assert not failed["solved"] and failed["status"] == "over_constrained"
        assert failed["max_residual"] == pytest.approx(4 / 3, abs=1e-6, rel=0)
        assert {first, conflict} <= set(failed["conflicting_constraints"])
        assert conflict not in failed["redundant_constraints"]
        assert failed["sketch"]["parameters"] == sketch.parameters
        assert failed["entities"][0]["p2"] == [10, 0]


def test_kernel_preserves_parameters_on_conflict_and_reports_reversed_duplicate():
    sketch = _bar()
    sketch.add_constraint("distance", ["a", "b"], 10)
    duplicate = sketch.add_constraint("distance", ["b", "a"], 10)
    assert sketch.solve()["redundant_constraints"] == [duplicate]
    before = sketch.parameters.copy()
    sketch.add_constraint("distance", ["a", "b"], 12)
    assert sketch.solve()["converged"] is False
    assert sketch.parameters == before


def test_malformed_constraint_identity_is_not_a_duplicate_equation():
    sketch = _bar()
    sketch.add_constraint("distance", ["a", "b"], 10)
    sketch.constraints[-1].id = sketch.constraints[0].id
    assert TestClient(app).post("/cad/sketch/solve", json=sketch.to_dict()).status_code == 422


def test_unsolved_closed_profile_cannot_become_an_extrusion():
    plate = Sketch()
    rectangle = plate.add_rectangle(100, 60)
    with TestClient(app) as client:
        def extrude():
            return client.post("/cad/sketch/extrude", json={
                "sketch": plate.to_dict(), "distance": 6, "distance_unit": "mm",
            })

        assert extrude().raise_for_status().json()["volume_m3"] == pytest.approx(36_000 / 1e9)
        plate.add_constraint("distance", rectangle["points"][:2], 120)
        rejected = extrude()
        assert rejected.status_code == 422 and "volume_m3" not in rejected.json()


def test_stationary_bar_still_checks_constraint_consistency():
    sketch = _bar()
    sketch.anchors["b"] = (10, 0)
    sketch.add_constraint("distance", ["a", "b"], 10)
    assert sketch.solve()["converged"]
    conflict = sketch.add_constraint("distance", ["a", "b"], 12)
    result = sketch.solve()
    assert not result["converged"] and result["conflicting_constraints"] == [conflict]


@pytest.mark.parametrize("value", [True, -1, None, "10"])
def test_missing_or_malformed_distance_is_not_a_solve(value):
    sketch = _bar()
    sketch.add_constraint("distance", ["a", "b"], value)
    assert TestClient(app).post("/cad/sketch/solve", json=sketch.to_dict()).status_code == 422


@pytest.mark.parametrize("wrapped", [False, True])
def test_model_beats_flat_cache_even_on_the_editor_solve_route(wrapped):
    sketch = _bar()
    sketch.add_constraint("distance", ["a", "b"], 10)
    bad = sketch.add_constraint("distance", ["a", "b"], 12)
    body = {"model": sketch.to_dict(), "entities": [], "units": "mm"}
    with TestClient(app) as client:
        def solve():
            return client.post("/api/sketch/solve", json={"sketch": body} if wrapped else body)

        result = solve().raise_for_status().json()
        assert not result["solved"] and bad in result["conflicting_constraints"]
        body["units"] = "m"
        assert solve().status_code == 422
        body["units"] = "mm"
        body["model"] = {}
        assert solve().status_code == 422
