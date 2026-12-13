"""
Assignment 013: Constrain the plate sketch in real units.

Verifies the constrained-plate sketch model/solver (ported from tested CAD
branch b823e123b423079952a4eb6fae13742354306248, cad_kernel/sketch.py +
constraints.py) against the acceptance criteria:

1. Editing width from 100 to 120 mm keeps height 60 mm and updates the
   measured profile. Reopening reproduces both dimensions.
2. A second incompatible width is identified and the original valid sketch
   remains usable.

Also verifies: rectangle, width, height, origin and centerline constraints are
present with stable element references; DOF is reported.
"""
from __future__ import annotations

import json
import math
import os
import sys

import pytest

# Run from repo root.
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from cad_kernel.sketch import Sketch  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from cad_service.main import app  # noqa: E402


def make_plate_sketch(width_mm: float = 100.0, height_mm: float = 60.0):
    """Create the plate sketch with explicit, stable element references.

    Constraints (assignment 013): rectangle, width, height, origin, centerline.
    - origin: fixed construction point at (0,0) (anchor)
    - centerlines: horizontal + vertical construction lines through origin,
      with symmetric constraints centering the rectangle
    - rectangle: 4 line entities in a closed loop
    - width/height: distance constraints with stable IDs
    """
    sketch = Sketch(name="plate-100x60")

    # Origin (fixed).
    sketch.add_point(0.0, 0.0, fixed=True, name="origin")
    # Centerline helper points (fixed, far away for stable direction).
    sketch.add_point(-1000.0, 0.0, fixed=True, name="hL")
    sketch.add_point(1000.0, 0.0, fixed=True, name="hR")
    sketch.add_point(0.0, -1000.0, fixed=True, name="vB")
    sketch.add_point(0.0, 1000.0, fixed=True, name="vT")

    # Centerline construction entities.
    hcl = sketch.add_line("hL", "hR", construction=True)
    vcl = sketch.add_line("vB", "vT", construction=True)
    # Give stable IDs by renaming (Sketch auto-ids; we record them).
    # (The solver uses the entity objects/IDs as created.)

    # Rectangle corners.
    hw, hh = width_mm / 2.0, height_mm / 2.0
    sketch.add_point(-hw, -hh, name="p1")
    sketch.add_point(hw, -hh, name="p2")
    sketch.add_point(hw, hh, name="p3")
    sketch.add_point(-hw, hh, name="p4")

    # Rectangle edges.
    sketch.add_line("p1", "p2")  # bottom
    sketch.add_line("p2", "p3")  # right
    sketch.add_line("p3", "p4")  # top
    sketch.add_line("p4", "p1")  # left

    # Centerline constraints (symmetry about centerlines).
    sketch.add_constraint("symmetric", ["p1", "p2", vcl])
    sketch.add_constraint("symmetric", ["p4", "p3", vcl])
    sketch.add_constraint("symmetric", ["p1", "p4", hcl])
    sketch.add_constraint("symmetric", ["p2", "p3", hcl])

    # Width / height dimensions.
    cw = sketch.add_constraint("distance", ["p1", "p2"], value=width_mm)
    ch = sketch.add_constraint("distance", ["p2", "p3"], value=height_mm)

    return sketch, cw, ch, hcl, vcl


def measure_profile(sketch: Sketch):
    p1 = sketch.point("p1")
    p2 = sketch.point("p2")
    p3 = sketch.point("p3")
    width = math.dist(p1, p2)
    height = math.dist(p2, p3)
    return width, height


def test_plate_fully_constrained():
    sketch, cw, ch, hcl, vcl = make_plate_sketch(100.0, 60.0)
    sol = sketch.solve()
    assert sol["status"] == "fully_constrained", sol
    assert sol["dof"] == 0, sol
    assert sol["converged"] is True
    width, height = measure_profile(sketch)
    assert math.isclose(width, 100.0, abs_tol=1e-6)
    assert math.isclose(height, 60.0, abs_tol=1e-6)


def test_plate_has_required_constraints_and_stable_refs():
    sketch, cw, ch, hcl, vcl = make_plate_sketch(100.0, 60.0)
    sol = sketch.solve()
    assert sol["status"] == "fully_constrained"

    kinds = {c.kind for c in sketch.constraints}
    assert "distance" in kinds  # width/height
    assert "symmetric" in kinds  # centerline constraints

    # Origin is fixed (anchor) with stable id.
    assert "origin" in sketch.anchors
    assert sketch.anchors["origin"] == (0.0, 0.0)

    # Centerlines are construction entities with stable refs.
    centerlines = [e for e in sketch.entities if e.construction and e.kind == "line"]
    assert len(centerlines) == 2
    centerline_ids = {e.id for e in centerlines}
    assert hcl in centerline_ids
    assert vcl in centerline_ids

    # Rectangle edges exist.
    rect_lines = [e for e in sketch.entities if not e.construction and e.kind == "line"]
    assert len(rect_lines) == 4

    # Dimension constraints have stable IDs and reference the expected points.
    constraints_by_id = {c.id: c for c in sketch.constraints}
    assert cw in constraints_by_id
    assert ch in constraints_by_id
    assert constraints_by_id[cw].value == 100.0
    assert constraints_by_id[ch].value == 60.0
    assert constraints_by_id[cw].refs == ["p1", "p2"]
    assert constraints_by_id[ch].refs == ["p2", "p3"]


def test_edit_width_keeps_height_and_updates_profile():
    sketch, cw, ch, _, _ = make_plate_sketch(100.0, 60.0)
    sol = sketch.solve()
    assert sol["status"] == "fully_constrained"

    # Edit width from 100 -> 120 mm.
    for c in sketch.constraints:
        if c.id == cw:
            c.value = 120.0
            break
    sol2 = sketch.solve()
    assert sol2["status"] == "fully_constrained", sol2
    assert sol2["dof"] == 0

    width, height = measure_profile(sketch)
    assert math.isclose(width, 120.0, abs_tol=1e-6), (width, height)
    assert math.isclose(height, 60.0, abs_tol=1e-6), (width, height)


def test_reopen_preserves_dimensions():
    sketch, cw, ch, _, _ = make_plate_sketch(100.0, 60.0)
    sketch.solve()
    # Edit width.
    for c in sketch.constraints:
        if c.id == cw:
            c.value = 120.0
    sketch.solve()

    payload = sketch.to_dict()
    raw = json.dumps(payload)
    reopened_payload = json.loads(raw)
    sketch2 = Sketch.from_dict(reopened_payload)
    sol = sketch2.solve()

    assert sol["status"] == "fully_constrained", sol
    width, height = measure_profile(sketch2)
    assert math.isclose(width, 120.0, abs_tol=1e-6), (width, height)
    assert math.isclose(height, 60.0, abs_tol=1e-6), (width, height)

    # Dimensions (constraint values) survive the round trip.
    constraints_by_id = {c.id: c for c in sketch2.constraints}
    assert math.isclose(constraints_by_id[cw].value, 120.0, abs_tol=1e-9)
    assert math.isclose(constraints_by_id[ch].value, 60.0, abs_tol=1e-9)


def test_conflicting_width_identified_and_original_remains_usable():
    sketch, cw, ch, _, _ = make_plate_sketch(100.0, 60.0)
    sol = sketch.solve()
    assert sol["status"] == "fully_constrained"

    # Add a second incompatible width constraint (conflicts with 100mm width).
    bad = sketch.add_constraint("distance", ["p3", "p4"], value=150.0)
    sol2 = sketch.solve()

    assert sol2["status"] == "over_constrained", sol2
    assert sol2["converged"] is False
    # The conflict is identified (the bad constraint is implicated).
    all_conflicts = set(sol2["conflicting_constraints"])
    assert len(all_conflicts) >= 1
    assert bad in all_conflicts or cw in all_conflicts, (bad, all_conflicts)

    # Original valid sketch remains usable: remove conflicting constraint and solve.
    sketch.remove_constraint(bad)
    sol3 = sketch.solve()
    assert sol3["status"] == "fully_constrained", sol3
    width, height = measure_profile(sketch)
    assert math.isclose(width, 100.0, abs_tol=1e-6), (width, height)
    assert math.isclose(height, 60.0, abs_tol=1e-6), (width, height)


def test_underconstrained_without_dimensions():
    """An under-constrained rectangle reports remaining DOF."""
    sketch = Sketch()
    sketch.add_point(0.0, 0.0, fixed=True, name="p1")
    sketch.add_point(100.0, 0.0, name="p2")
    sketch.add_point(100.0, 60.0, name="p3")
    sketch.add_point(0.0, 60.0, name="p4")
    l1 = sketch.add_line("p1", "p2")
    l2 = sketch.add_line("p2", "p3")
    l3 = sketch.add_line("p3", "p4")
    l4 = sketch.add_line("p4", "p1")
    sketch.add_constraint("horizontal", [l1])
    sketch.add_constraint("vertical", [l2])
    sketch.add_constraint("horizontal", [l3])
    sketch.add_constraint("vertical", [l4])
    # Only width, no height -> under-constrained.
    sketch.add_constraint("distance", ["p1", "p2"], value=100.0)

    sol = sketch.solve()
    assert sol["status"] == "under_constrained", sol
    assert sol["dof"] > 0
    assert sol["converged"] is True


def test_sketch_service_solves_and_extrudes_the_constrained_plate_over_http():
    sketch, width_constraint, height_constraint, _, _ = make_plate_sketch(100.0, 60.0)
    client = TestClient(app)

    solved = client.post("/cad/sketch/solve", json=sketch.to_dict())
    assert solved.status_code == 200, solved.text
    solution = solved.json()
    assert solution["status"] == "fully_constrained"
    assert solution["dof"] == 0
    dimensions = {item["id"]: item["value"] for item in solution["dimensions"]}
    assert dimensions[width_constraint] == 100.0
    assert dimensions[height_constraint] == 60.0

    extruded = client.post("/cad/sketch/extrude", json={
        "sketch": sketch.to_dict(),
        "distance": 0.006,
    })
    assert extruded.status_code == 200, extruded.text
    assert extruded.json()["ok"] is True, extruded.json()
    # 100 x 60 x 6 mm = 36,000 mm³ = 3.6e-5 m³ (no through-hole yet).
    assert abs(extruded.json()["volume_m3"] - 36_000 / 1e9) < 1e-9


@pytest.mark.parametrize("route", ["/api/sketch/solve", "/cad/sketch/solve"])
def test_constrained_plate_solve_aliases_return_zero_dof(route):
    sketch = make_plate_sketch(100.0, 60.0)[0].to_dict()
    response = TestClient(app).post(route, json=sketch)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "fully_constrained"
    assert response.json()["dof"] == 0


@pytest.mark.parametrize("route", ["/api/sketch/extrude", "/cad/sketch/extrude"])
@pytest.mark.parametrize(
    ("distance_m", "depth_mm"),
    [(0.0005, 0.5), (0.006, 6.0), (0.999, 999.0), (1.0, 1000.0), (1.001, 1001.0)],
)
def test_constrained_plate_extrusion_distance_is_metres(route, distance_m, depth_mm):
    sketch = make_plate_sketch(100.0, 60.0)[0].to_dict()
    response = TestClient(app).post(route, json={"sketch": sketch, "distance": distance_m})
    assert response.status_code == 200, response.text
    expected_volume_m3 = 100.0 * 60.0 * depth_mm / 1e9
    assert response.json()["ok"] is True, response.json()
    assert response.json()["status"] == "fully_constrained"
    assert response.json()["dof"] == 0
    assert response.json()["volume_m3"] == pytest.approx(expected_volume_m3, rel=1e-8, abs=1e-12)


@pytest.mark.parametrize("route", ["/api/sketch/extrude", "/cad/sketch/extrude"])
@pytest.mark.parametrize(("distance", "unit", "depth_mm"), [(0.006, "mm", 0.006), (1.0, "mm", 1.0), (6.0, "mm", 6.0), (0.001, "m", 1.0)])
def test_constrained_plate_extrusion_supports_explicit_distance_units(route, distance, unit, depth_mm):
    sketch = make_plate_sketch(100.0, 60.0)[0].to_dict()
    response = TestClient(app).post(
        route,
        json={"sketch": sketch, "distance": distance, "distance_unit": unit},
    )
    assert response.status_code == 200, response.text
    expected_volume_m3 = 100.0 * 60.0 * depth_mm / 1e9
    assert response.json()["volume_m3"] == pytest.approx(expected_volume_m3, rel=1e-8, abs=1e-12)


@pytest.mark.parametrize("route", ["/api/sketch/extrude", "/cad/sketch/extrude"])
def test_missing_sketch_extrusion_depth_keeps_the_historical_10mm_default(route):
    sketch = make_plate_sketch(100.0, 60.0)[0].to_dict()
    response = TestClient(app).post(route, json={"sketch": sketch})
    assert response.status_code == 200, response.text
    assert response.json()["volume_m3"] == pytest.approx(100.0 * 60.0 * 10.0 / 1e9)


@pytest.mark.parametrize("route", ["/api/sketch/extrude", "/cad/sketch/extrude"])
@pytest.mark.parametrize(
    ("distance", "unit"),
    [(0.0, "m"), (-0.006, "m"), ("nan", "m"), ("inf", "m"), ("not-a-number", "m"), (1.0, "inch")],
)
def test_constrained_plate_extrusion_rejects_invalid_depth_or_units(route, distance, unit):
    sketch = make_plate_sketch(100.0, 60.0)[0].to_dict()
    response = TestClient(app).post(
        route,
        json={"sketch": sketch, "distance": distance, "distance_unit": unit},
    )
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("route", ["/api/sketch/extrude", "/cad/sketch/extrude"])
@pytest.mark.parametrize("units", ["mm", "m"])
@pytest.mark.parametrize("width_mm,height_mm,gap_mm", [
    (10, 6, 0), (63, 17, 0), (100, 60, 1), (100, 60, 10),
])
def test_line_profile_validation_is_independent_of_length_unit(
    route, units, width_mm, height_mm, gap_mm,
):
    # All dimensions and the analytic reference are authored in millimetres.
    mm_per_unit = 1000 if units == "m" else 1
    points = [
        [x / mm_per_unit, y / mm_per_unit]
        for x, y in ((0, 0), (width_mm, 0), (width_mm, height_mm),
                     (0, height_mm), (0, gap_mm))
    ]
    edges = [
        {"id": str(i), "type": "line", "p1": start, "p2": end}
        for i, (start, end) in enumerate(zip(points, points[1:]))
    ]
    # Test a valid unordered loop with an independently reversed edge too.
    if gap_mm == 0:
        edges[1]["p1"], edges[1]["p2"] = edges[1]["p2"], edges[1]["p1"]
        edges[1], edges[2] = edges[2], edges[1]
    result = TestClient(app).post(route, json={
        "sketch": {"units": units, "entities": edges},
        "distance": 6, "distance_unit": "mm",
    })
    data = result.json()
    if gap_mm:
        assert result.status_code == 422, data
        assert data["detail"]["code"] == "invalid_sketch_profile"
        assert "volume_m3" not in data
    else:
        assert result.status_code == 200 and data["ok"] is True, data
        assert data["volume_m3"] == pytest.approx(
            width_mm * height_mm * 6 / 1e9, rel=1e-7, abs=1e-12,
        )


@pytest.fixture(params=["/api/sketch/extrude", "/cad/sketch/extrude"])
def preview(request):
    """Submit the same authored millimetre geometry in both supported units."""
    client = TestClient(app, raise_server_exceptions=False)

    def check(entities, expected_mm3=None, *, rel=1e-8):
        for units, scale in (("mm", 1), ("m", 1000)):
            scaled = [
                {k: [x / scale for x in v] if k in ("p1", "p2") else v
                 for k, v in entity.items()}
                for entity in entities
            ]
            result = client.post(request.param, json={
                "sketch": {"units": units, "entities": scaled}, "distance": .007,
            })
            if expected_mm3 is None:
                assert result.status_code == 422, result.text
                assert result.json()["detail"]["code"] == "invalid_sketch_profile"
                assert "volume_m3" not in result.json()
            else:
                assert result.status_code == 200, result.text
                assert result.json()["ok"] is True
                assert result.json()["volume_m3"] * 1e9 == pytest.approx(expected_mm3, rel=rel)

    return check


def _lines(*points):
    return [{"type": "line", "p1": a, "p2": b} for a, b in zip(points, points[1:])]


@pytest.mark.parametrize("origin", [0, .02, -38.625])
@pytest.mark.parametrize("gap", [.01, .05, .05001])
def test_simple_profile_gap_is_physical_at_every_corner(preview, origin, gap):
    edges = _lines((0, origin), (37, origin), (37, origin+13), (0, origin+13), (0, origin+gap))
    expected = 37 * 13 * 7 if gap <= .05 else None
    preview(edges, expected)
    edges[3]["p1"], edges[3]["p2"] = edges[3]["p2"], edges[3]["p1"]
    preview([edges[i] for i in (1, 3, 2, 0)], expected)


def test_simple_profile_rejects_internal_diagonal_gap(preview):
    # Both endpoints round to (37, 0) but the gap is sqrt(2) * .04 > .05 mm.
    edges = _lines((-.02, -.02), (36.98, -.02), (36.98, 12.98), (-.02, 12.98), (-.02, -.02))
    edges[1]["p1"] = (37.02, .02)
    preview(edges)
    preview(edges[1:] + edges[:1])


def test_simple_profile_classifies_every_entity(preview):
    rect = _lines((0, 0), (37, 0), (37, 13), (0, 13), (0, 0))
    circle = {"type": "circle", "p1": (5, 5), "p2": (7, 5)}
    diagonal = {"type": "line", "p1": (0, 0), "p2": (37, 13), "construction": True}
    preview(rect + [diagonal, dict(circle, construction=True)], 37 * 13 * 7)
    preview([circle, diagonal], math.pi * 2**2 * 7, rel=.003)  # tessellated cylinder
    preview(_lines((0, 0), (37, 0), (37, 5), (15, 5), (15, 13), (0, 13), (0, 0)), 2135)
    preview([diagonal])
    preview([circle, dict(circle, p1=(25, 5), p2=(27, 5))])
    preview([dict(circle, p2=(5, 5))])
    preview(rect + [circle])
    preview(rect + [dict(circle, type="arc")])
    preview(rect + [{"type": "line", "p1": (2, 6)}])
    preview(rect + [dict(diagonal, construction="false")])


def test_simple_profile_rejects_ambiguous_or_invalid_loops(preview):
    rect = _lines((0, 0), (37, 0), (37, 13), (0, 13), (0, 0))
    preview(rect + _lines((0, 0), (0, 0)))
    preview(rect + _lines((2, 2), (3, 2), (3, 3), (2, 2)))
    preview(_lines((0, 0), (37, 13), (0, 13), (37, 0), (0, 0)))
    preview(_lines((0, 0), (8, 0), (22, 0), (0, 0)))
    preview(_lines((0, 0), (37, 0), (37, 13), (0, .02), (0, 0)))


@pytest.mark.parametrize("route", ["/api/sketch/extrude", "/cad/sketch/extrude"])
@pytest.mark.parametrize("wrapped", [False, True])
@pytest.mark.parametrize("case", [
    "missing_edge", "two_edges", "disconnected", "circle", "unsupported", "construction",
    "unknown_units", "metres", "legacy", "bad_flag",
])
def test_constrained_profile_contract(route, wrapped, case):
    factor = .001 if case == "metres" else 1
    model = make_plate_sketch(100 * factor, 60 * factor)[0]
    if case == "missing_edge":
        model.entities.pop()
    if case == "two_edges":
        model.entities = model.entities[:-2]
    if case in ("disconnected", "construction"):
        model.add_line("hL", "vT", construction=case == "construction")
    if case == "circle":
        model.add_circle("origin", 4.5)
    dto = model.to_dict()
    if case == "unsupported":
        dto["entities"].append(dict(dto["entities"][-1], id="new", kind="spline"))
    if case == "bad_flag":
        dto["entities"][0]["construction"] = "false"
    if case == "unknown_units":
        dto["units"] = "ft"
    if case == "metres":
        dto["units"] = "m"
    if case == "legacy":
        dto.pop("units")
    body = {"model": dto, "units": dto.get("units", "mm")} if wrapped else dto
    res = TestClient(app).post(route, json={"sketch": body, "distance": .006})
    if case in ("metres", "legacy", "construction"):
        assert res.status_code == 200, res.text
        assert res.json()["solved"] is True
        assert res.json()["dof"] == 0
        assert res.json()["volume_m3"] == pytest.approx(36_000 / 1e9, rel=1e-8)
    else:
        assert res.status_code == 422, res.text
        code = "invalid_sketch_units" if case == "unknown_units" else "invalid_sketch_profile"
        assert res.json()["detail"]["code"] == code
        assert "volume_m3" not in res.json()


@pytest.mark.parametrize("units", ["m", "ft", None])
def test_constrained_profile_rejects_conflicting_wrapper_units(units):
    sketch = {"model": make_plate_sketch()[0].to_dict(), "units": units}
    res = TestClient(app).post("/api/sketch/extrude", json={"sketch": sketch})
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "invalid_sketch_units"
    assert "volume_m3" not in res.json()
