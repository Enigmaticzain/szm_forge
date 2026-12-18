"""F22 / 10.006 - non-finite placement rejection and world-frame assembly bounds.

These checks exercise the *product* path used by ``POST /cad/assembly-report``:
the real mesh builders, the real pattern expansion and the real request model
from :mod:`cad_service.main`, combined with the world-frame report in
:mod:`cad_service.assembly_report`. The route is mounted on a local FastAPI app
so the HTTP status (422) is asserted, not inferred.

Reference values (independent 8-corner world transform, mm):
* two 10 mm cubes centred at x = 0 and x = 100 span x = -5..105, width 110 mm,
  identical in either insertion order;
* a 20 x 10 x 5 mm block rotated 90 deg about Z exchanges X/Y extents
  (10 x 20 x 5) without changing its 1,000 mm3 volume.

Run from the product root with the project environment:

    python3 -B -m pytest -q tests/test_finite_placements.py
"""
from __future__ import annotations

import json
import math
import unittest
from unittest.mock import patch

import numpy as np
from fastapi import FastAPI
from fastapi.testclient import TestClient

from cad_service import main
from cad_service.assembly_report import (
    assembly_bounds_response,
    assembly_report_response,
    measure_occurrences,
)
from cad_service.bounds import (
    NonFinitePlacementError,
    aabb_of_transformed_box,
    merge_boxes,
    placement_matrix,
    transform_points,
)

# ---------------------------------------------------------------------------
# Local HTTP boundary: the exact handler the integrator registers in main.py.
# ---------------------------------------------------------------------------


def _make_app() -> FastAPI:
    app = FastAPI(title="SZM Forge world-bounds test boundary")

    @app.post("/cad/assembly-report")
    def assembly_report_route(request: main.AssemblyReportRequest):
        return assembly_report_response(
            request, build_mesh=main._build_mesh, expand_items=main._expand_items
        )

    @app.post("/cad/assembly-bounds")
    def assembly_bounds_route(request: main.AssemblyReportRequest):
        return assembly_bounds_response(
            request, build_mesh=main._build_mesh, expand_items=main._expand_items
        )

    return app


def cube(label: str, x: float = 0.0, y: float = 0.0, z: float = 0.0, size: float = 10.0, **placement):
    return {
        "label": label, "x": x, "y": y, "z": z,
        "spec": {"kind": "box", "length": size, "width": size, "height": size},
        **placement,
    }


def two_cube_spec(order: str = "forward") -> dict:
    a = cube("cube-a", x=0.0)
    b = cube("cube-b", x=100.0)
    items = [a, b] if order == "forward" else [b, a]
    return {"kind": "assembly", "items": items}


def assembly_spec(spec: dict):
    """Parse a dict through the real request model, as the route does."""
    return main.AssemblySpec.model_validate(spec)


class FinitePlacementAndWorldBoundsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(_make_app())

    def post_report(self, spec: dict, route: str = "/cad/assembly-report"):
        """POST a raw JSON body.

        ``NaN``/``Infinity`` are not valid JSON tokens, so a browser reaches the
        same non-finite state with a valid JSON number that overflows to inf
        (``1e999``). Both are exercised: raw text for NaN, encoded JSON for the
        overflow literal.
        """
        body = json.dumps({"spec": spec})
        return self.client.post(route, content=body, headers={"content-type": "application/json"})

    # -- world envelope -----------------------------------------------------

    def test_two_translated_cubes_span_110mm_in_the_world_frame(self):
        response = self.post_report(two_cube_spec())
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        bounds = data["system"]["bounds"]
        self.assertEqual(bounds["min_mm"], [-5.0, -5.0, -5.0])
        self.assertEqual(bounds["max_mm"], [105.0, 5.0, 5.0])
        self.assertEqual(bounds["size_mm"], [110.0, 10.0, 10.0])
        # legacy keys stay populated with the corrected world values
        self.assertEqual(data["system"]["bbox_size_mm"], [110.0, 10.0, 10.0])
        self.assertEqual(data["frame"]["name"], "assembly_world")
        self.assertEqual(data["frame"]["units"], "mm")
        # each placed part keeps its authored local size and its own world box
        self.assertEqual(data["items"][1]["local_size_mm"], [10.0, 10.0, 10.0])
        self.assertEqual(data["items"][1]["world_bounds"]["min_mm"], [95.0, -5.0, -5.0])
        self.assertEqual(data["items"][1]["world_bounds"]["max_mm"], [105.0, 5.0, 5.0])
        self.assertEqual(data["items"][1]["placement"]["x"], 100.0)
        # the reported envelope contains every measured occurrence
        for item in data["items"]:
            for axis in range(3):
                self.assertLessEqual(bounds["min_mm"][axis], item["world_bounds"]["min_mm"][axis])
                self.assertGreaterEqual(bounds["max_mm"][axis], item["world_bounds"]["max_mm"][axis])

    def test_reversing_insertion_order_does_not_change_the_world_envelope(self):
        forward = self.post_report(two_cube_spec("forward")).json()
        reverse = self.post_report(two_cube_spec("reverse")).json()
        self.assertEqual(forward["system"]["bounds"], reverse["system"]["bounds"])
        self.assertEqual(forward["system"]["bounds"]["size_mm"], [110.0, 10.0, 10.0])

    def test_quarter_turn_interchanges_unequal_sides_of_rectangular_witness(self):
        spec = {"kind": "assembly", "items": [{
            "label": "block", "rz": 90,
            "spec": {"kind": "box", "length": 20, "width": 10, "height": 5},
        }]}
        data = self.post_report(spec).json()
        self.assertEqual(data["system"]["bounds"]["size_mm"], [10.0, 20.0, 5.0])
        self.assertEqual(data["items"][0]["local_size_mm"], [20.0, 10.0, 5.0])
        self.assertAlmostEqual(data["items"][0]["volume_mm3"], 1000.0, places=2)

    def test_pattern_occurrences_are_measured_where_they_are_placed(self):
        spec = {"kind": "assembly", "items": [{
            **cube("p"), "pattern": {"mode": "linear", "count": 3, "dx": 50.0},
        }]}
        data = self.post_report(spec).json()
        self.assertEqual(len(data["items"]), 3)
        self.assertEqual([i["world_bounds"]["min_mm"][0] for i in data["items"]], [-5.0, 45.0, 95.0])
        self.assertEqual(data["system"]["bounds"]["size_mm"], [110.0, 10.0, 10.0])

    def test_assembly_bounds_route_matches_the_report_envelope(self):
        spec = two_cube_spec()
        report = self.post_report(spec).json()
        response = self.post_report(spec, route="/cad/assembly-bounds")
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["frame"]["name"], "assembly_world")
        self.assertEqual(data["measurement"], "transformed_vertices")
        self.assertEqual(data["system"]["bounds"], report["system"]["bounds"])

    # -- rejection contract -------------------------------------------------

    def test_nan_placement_is_refused_with_422_before_serialization(self):
        spec = {"kind": "assembly", "items": [cube("a", x=float("nan"))]}
        response = self.post_report(spec)
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("finite", response.json()["detail"])

    def test_infinite_placement_is_refused_with_422(self):
        # 1e999 is a valid JSON number that overflows to +inf when decoded.
        for literal in ("1e999", "-1e999"):
            body = '{"spec":{"kind":"assembly","items":[{"label":"a","x":%s,' \
                   '"spec":{"kind":"box","length":10,"width":10,"height":10}}]}}' % literal
            response = self.client.post(
                "/cad/assembly-report", content=body, headers={"content-type": "application/json"}
            )
            self.assertEqual(response.status_code, 422, response.text)
            self.assertIn("finite", response.json()["detail"])

    def test_nonfinite_rotation_is_refused_with_422(self):
        spec = {"kind": "assembly", "items": [cube("a", rz=float("nan"))]}
        response = self.post_report(spec)
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("finite", response.json()["detail"])

    def test_finite_inputs_that_overflow_during_transformation_are_refused(self):
        # 1e308 mm cube (finite) placed at x = 1.5e308 mm (finite): the world
        # coordinate overflows to +inf during the transform.
        spec = {"kind": "assembly", "items": [cube("big", x=1.5e308, size=1e308)]}
        response = self.post_report(spec)
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("non-finite", response.json()["detail"])

    def test_rejected_request_writes_no_document_and_composes_nothing(self):
        # The rejection happens before the report is composed or serialized;
        # a rejected request must not build a report and must not touch the
        # document store.
        spec = {"kind": "assembly", "items": [cube("a", x=float("nan"))]}
        with patch.object(main, "DOCUMENT_STORE") as store, patch(
            "cad_service.assembly_report.build_assembly_report"
        ) as build:
            response = self.post_report(spec)
        self.assertEqual(response.status_code, 422, response.text)
        build.assert_not_called()
        store.create.assert_not_called()
        store.update.assert_not_called()

    def test_second_item_is_validated_after_a_valid_first_item(self):
        spec = {"kind": "assembly", "items": [cube("cube-a", x=0.0), cube("cube-b", x=float("nan"))]}
        response = self.post_report(spec)
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("cube-b", response.json()["detail"])

    # -- labelled local vs world values -------------------------------------

    def test_local_and_world_values_are_labelled_separately(self):
        data = self.post_report(two_cube_spec()).json()
        for item in data["items"]:
            self.assertEqual(item["local_size_mm"], [10.0, 10.0, 10.0])
            self.assertIn("world_bounds", item)
            self.assertEqual(item["world_bounds"]["size_mm"], [10.0, 10.0, 10.0])
            self.assertIn("local_bounds", item)
        self.assertIn("bounds_note", data)
        self.assertIn("local_size_mm", data["bounds_note"])

    # -- independent bounds reference ---------------------------------------

    def test_analytic_box_reference_matches_the_eight_corner_transform(self):
        lo, hi = np.array([-5.0, -5.0, -5.0]), np.array([5.0, 5.0, 5.0])
        tf = placement_matrix(100.0, 0.0, 0.0, 0.0, 0.0, 90.0)
        world_lo, world_hi = aabb_of_transformed_box(lo, hi, tf)
        self.assertTrue(np.allclose(world_lo, [95.0, -5.0, -5.0]))
        self.assertTrue(np.allclose(world_hi, [105.0, 5.0, 5.0]))
        # a 20 x 10 x 5 block quarter-turned about Z at the origin
        tf = placement_matrix(0.0, 0.0, 0.0, 0.0, 0.0, 90.0)
        world_lo, world_hi = aabb_of_transformed_box(
            np.array([-10.0, -5.0, -2.5]), np.array([10.0, 5.0, 2.5]), tf
        )
        self.assertTrue(np.allclose(world_hi - world_lo, [10.0, 20.0, 5.0]))

    def test_merge_boxes_is_order_independent(self):
        a = (np.array([-5.0, -5.0, -5.0]), np.array([5.0, 5.0, 5.0]))
        b = (np.array([95.0, -5.0, -5.0]), np.array([105.0, 5.0, 5.0]))
        lo1, hi1 = merge_boxes([a, b])
        lo2, hi2 = merge_boxes([b, a])
        self.assertTrue(np.allclose(lo1, lo2))
        self.assertTrue(np.allclose(hi1, hi2))
        self.assertTrue(np.allclose(hi1 - lo1, [110.0, 10.0, 10.0]))

    def test_transform_points_rejects_nonfinite_result(self):
        tf = placement_matrix(1.5e308, 0.0, 0.0)
        with self.assertRaises(NonFinitePlacementError):
            transform_points(np.array([[5e307, 0.0, 0.0]]), tf)

    def test_placement_matrix_rejects_nonfinite_inputs(self):
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(NonFinitePlacementError):
                placement_matrix(bad, 0.0, 0.0)

    def test_envelope_rejects_nonfinite_bounds(self):
        with self.assertRaises(NonFinitePlacementError):
            from cad_service.bounds import envelope
            envelope((np.array([0.0, 0.0, 0.0]), np.array([math.inf, 1.0, 1.0])))

    # -- failing control: the pre-fix local-bounds aggregation -------------

    def test_control_local_only_aggregation_would_underreport_110mm(self):
        """Reproduces F05: reading each mesh's local bounds ignores placement."""
        spec = assembly_spec(two_cube_spec())
        lo = np.full(3, np.inf)
        hi = np.full(3, -np.inf)
        for it in main._expand_items(spec):
            mesh = main._build_mesh(it.spec)
            item_lo, item_hi = mesh.bounds
            lo = np.minimum(lo, item_lo)
            hi = np.maximum(hi, item_hi)
        self.assertTrue(np.allclose(hi - lo, [10.0, 10.0, 10.0]))  # the trap
        self.assertFalse(np.allclose(hi - lo, [110.0, 10.0, 10.0]))

    def test_measure_occurrences_reports_the_measurement_path(self):
        spec = assembly_spec(two_cube_spec())
        measured = measure_occurrences(spec, main._build_mesh, main._expand_items)
        self.assertEqual(len(measured), 2)
        self.assertEqual(measured[0]["measurement"], "transformed_vertices")
        self.assertTrue(np.allclose(measured[1]["world_bounds"][0], [95.0, -5.0, -5.0]))


if __name__ == "__main__":
    unittest.main()
