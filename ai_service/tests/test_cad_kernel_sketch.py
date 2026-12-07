"""Sketch tools and the 2D constraint solver (Plan 02 work packages 4 and 5)."""

from __future__ import annotations

import math

import pytest

from cad_kernel_support import assert_close, require_kernel

require_kernel()

from cad_kernel import constraints, properties  # noqa: E402
from cad_kernel.errors import InvalidProfile  # noqa: E402
from cad_kernel.sketch import Sketch  # noqa: E402


def test_rectangle_solves_fully_constrained():
    sketch = Sketch()
    sketch.add_rectangle(50.0, 30.0)
    solution = sketch.solve()
    assert solution["status"] == "fully_constrained"
    assert solution["dof"] == 0
    assert solution["max_residual"] <= 1e-9
    assert solution["internal_equations"] == 0


def test_under_constrained_rectangle_reports_dof():
    sketch = Sketch()
    points = [sketch.add_point(0, 0, fixed=True), sketch.add_point(40, 0),
              sketch.add_point(40, 20), sketch.add_point(0, 20)]
    bottom = sketch.add_line(points[0], points[1])
    sketch.add_line(points[1], points[2])
    sketch.add_line(points[2], points[3])
    sketch.add_line(points[3], points[0])
    sketch.add_constraint("horizontal", [bottom])
    solution = sketch.solve()
    assert solution["status"] == "under_constrained"
    assert solution["dof"] > 0


def test_inconsistent_constraints_detected():
    sketch = Sketch()
    sketch.add_rectangle(50.0, 30.0)
    # over-constrain: pin the free corner somewhere incompatible with the dimensions
    corner = sketch.add_constraint("fix", ["p2"])
    sketch.anchors["p2"] = (10.0, 10.0)
    solution = sketch.solve()
    assert solution["status"] == "over_constrained"
    assert corner in solution["conflicting_constraints"]


def test_dimension_edit_moves_geometry():
    sketch = Sketch()
    sketch.add_rectangle(50.0, 30.0)
    sketch.solve()
    width_constraint = next(c for c in sketch.constraints if c.kind == "distance")
    width_constraint.value = 70.0
    solution = sketch.solve()
    assert solution["status"] == "fully_constrained"
    p0 = sketch.point("p1")
    p1 = sketch.point("p2")
    assert_close(math.dist(p0, p1), 70.0, rel=1e-7, label="edited width")
    face = sketch.to_face()
    assert_close(properties.surface_area(face), 70.0 * 30.0, rel=1e-7, label="face area")


def test_perpendicular_and_tangent_constraints():
    sketch = Sketch()
    origin = sketch.add_point(0.0, 0.0, fixed=True)
    right = sketch.add_point(30.0, 0.0, fixed=True)
    up = sketch.add_point(30.0, 25.0)
    line1 = sketch.add_line(origin, right)
    line2 = sketch.add_line(right, up)
    sketch.add_constraint("perpendicular", [line1, line2])
    sketch.add_constraint("horizontal", [line1])
    solution = sketch.solve()
    assert solution["converged"]
    assert_close(sketch.point(up)[0], 30.0, abs_tol=1e-6, label="perpendicular x")

    tangent_sketch = Sketch()
    a = tangent_sketch.add_point(0.0, 0.0, fixed=True)
    b = tangent_sketch.add_point(50.0, 0.0, fixed=True)
    centre = tangent_sketch.add_point(25.0, 15.0)
    base = tangent_sketch.add_line(a, b)
    circle = tangent_sketch.add_circle(centre, 10.0)
    tangent_sketch.add_constraint("radius", [circle], value=10.0)
    tangent_sketch.add_constraint("tangent", [base, circle])
    tangent_sketch.solve()
    assert_close(tangent_sketch.point(centre)[1], 10.0, abs_tol=1e-6, label="tangent height")


def test_open_profile_is_rejected_with_diagnostics():
    sketch = Sketch()
    a = sketch.add_point(0.0, 0.0)
    b = sketch.add_point(10.0, 0.0)
    c = sketch.add_point(10.0, 10.0)
    sketch.add_line(a, b)
    sketch.add_line(b, c)
    report = sketch.validate_profile()
    assert report["valid"] is False
    assert report["closed"] is False
    assert any("open profile" in issue for issue in report["issues"])
    with pytest.raises(InvalidProfile) as excinfo:
        sketch.to_face()
    assert any("open profile" in item for item in excinfo.value.diagnostics)


def test_degenerate_and_self_intersecting_profiles_detected():
    degenerate = Sketch()
    p0 = degenerate.add_point(0.0, 0.0)
    p1 = degenerate.add_point(0.0, 0.0)
    degenerate.add_line(p0, p1)
    assert any("degenerate" in issue for issue in degenerate.validate_profile()["issues"])

    bowtie = Sketch()
    q = [bowtie.add_point(0, 0), bowtie.add_point(10, 10),
         bowtie.add_point(10, 0), bowtie.add_point(0, 10)]
    for index in range(4):
        bowtie.add_line(q[index], q[(index + 1) % 4])
    assert any("self intersection" in issue for issue in bowtie.validate_profile()["issues"])


def test_circle_profile_face_area_and_extrude():
    sketch = Sketch()
    centre = sketch.add_point(0.0, 0.0, fixed=True)
    circle = sketch.add_circle(centre, 10.0)
    # radius is a driving dimension: without it the sketch has one DOF left
    free_solution = sketch.solve()
    assert free_solution["status"] == "under_constrained"
    assert free_solution["dof"] == 1
    sketch.add_constraint("radius", [circle], value=10.0)
    solution = sketch.solve()
    assert solution["status"] == "fully_constrained", solution
    face = sketch.to_face()
    assert_close(properties.surface_area(face), math.pi * 100.0, rel=1e-9, label="circle area")

    from cad_kernel import operations

    solid = operations.extrude(face, 5.0)
    assert_close(properties.volume(solid), math.pi * 100.0 * 5.0, rel=1e-9, label="cylinder volume")


def test_arc_profile_builds_closed_face():
    sketch = Sketch()
    left = sketch.add_point(-10.0, 0.0, fixed=True)
    right = sketch.add_point(10.0, 0.0, fixed=True)
    top = sketch.add_point(0.0, 10.0)
    base = sketch.add_line(left, right)
    arc = sketch.add_arc(sketch.add_point(0.0, 0.0, fixed=True), right, top)
    closing = sketch.add_line(top, left)
    solution = sketch.solve()
    assert solution["converged"], solution
    report = sketch.validate_profile()
    assert report["valid"], report["issues"]
    face = sketch.to_face()
    assert properties.surface_area(face) > 0
    assert all(entity.id for entity in (sketch.entity(base), sketch.entity(arc), sketch.entity(closing)))


def test_unknown_constraint_raises():
    from cad_kernel.errors import ConstraintFailure

    sketch = Sketch()
    sketch.add_rectangle(10, 10)
    sketch.add_constraint("parallel_but_unsupported", ["l1", "l2"])
    with pytest.raises(ConstraintFailure):
        sketch.solve()


def test_supported_constraint_list_is_declared():
    assert "coincidence" in constraints.SUPPORTED_CONSTRAINTS
    assert "tangent" in constraints.SUPPORTED_CONSTRAINTS
    assert "symmetry" not in constraints.SUPPORTED_CONSTRAINTS  # named "symmetric"
