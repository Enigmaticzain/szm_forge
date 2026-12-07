"""Contract tests for the FastAPI CalculiX endpoint (solver mocked)."""

import asyncio
import unittest
from unittest.mock import patch

from fastapi import HTTPException

import external_engine_bridge as bridge


MESH = {
    "nodes": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
    "elements": [[0, 1, 2, 3]],
    "boundary_conditions": [{"node_id": 0}, {"node_id": 2}, {"node_id": 3}],
    "loads": [{"node_id": 1, "force_n": [1000, 0, 0]}],
}
RESULT = {
    "node_stresses_pa": [0, 10, 20, 30],
    "element_stresses_pa": [30],
    "nodal_displacements_m": [[0, 0, 0]] * 4,
    "max_stress_pa": 30,
    "max_displacement_m": 0,
    "stress_ratio": 1.2e-7,
    "is_dangerous": False,
}


class CalculiXEndpointTests(unittest.TestCase):
    def test_explicit_mesh_runs_and_returns_spatial_fields(self):
        request = bridge.FEARequest(component_id=7, mesh=MESH)
        with patch("calculix_fea.run_calculix", return_value=RESULT) as run_solver:
            response = asyncio.run(bridge.run_fea(request))
        self.assertEqual(response["status"], "success")
        self.assertEqual(response["engine_used"], "CalculiX")
        self.assertEqual(response["component_id"], 7)
        self.assertEqual(response["mesh_source"], "client_mesh")
        self.assertEqual(response["node_stresses_pa"], RESULT["node_stresses_pa"])
        self.assertEqual(response["elements"], ((0, 1, 2, 3),))
        run_solver.assert_called_once()

    def test_explicit_beam_proxy_uses_proxy_mesh_but_never_analytical_success(self):
        request = bridge.FEARequest(
            component_id=8, force_n=10_000, area_m2=1e-4, thickness_m=0.1,
            idealization="cantilever_beam_proxy",
        )
        with patch("calculix_fea.run_calculix", return_value=RESULT) as run_solver:
            response = asyncio.run(bridge.run_fea(request))
        self.assertEqual(response["mesh_source"], "rectangular_beam_proxy")
        self.assertGreater(len(response["node_positions_m"]), 4)
        self.assertGreater(len(response["elements"]), 1)
        run_solver.assert_called_once()

    def test_unmapped_legacy_request_without_mesh_or_idealization_is_422(self):
        request = bridge.FEARequest(
            component_id=8, force_n=10_000, area_m2=1e-4, thickness_m=0.1
        )
        with self.assertRaises(HTTPException) as raised:
            asyncio.run(bridge.run_fea(request))
        self.assertEqual(raised.exception.status_code, 422)

    def test_unavailable_solver_is_http_503_not_fake_result(self):
        request = bridge.FEARequest(component_id=9, mesh=MESH)
        with patch("calculix_fea.find_calculix", return_value=None):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(bridge.run_fea(request))
        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("not installed", raised.exception.detail)

    def test_bad_mesh_is_http_422(self):
        bad = dict(MESH)
        bad["elements"] = [[0, 1, 2, 99]]
        request = bridge.FEARequest(component_id=10, mesh=bad)
        with self.assertRaises(HTTPException) as raised:
            asyncio.run(bridge.run_fea(request))
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("outside the mesh", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
