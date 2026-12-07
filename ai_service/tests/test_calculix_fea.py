"""Independent validation tests for the CalculiX Tet4 bridge."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import calculix_fea as fea


BASE = {
    "nodes": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]],
    "elements": [[0, 1, 2, 3]],
    "boundary_conditions": [
        {"node_id": 0}, {"node_id": 2}, {"node_id": 3},
        {"node_id": 1, "dofs": [2, 3]},
    ],
    "loads": [{"node_id": 1, "force_n": [1000, 0, 0]}],
    "youngs_modulus_pa": 210e9,
    "poissons_ratio": 0.3,
    "yield_strength_pa": 250e6,
    "density_kg_m3": 7850,
}


class CalculiXFEATests(unittest.TestCase):
    def setUp(self):
        self.model = fea.validate_static_model(BASE)

    def test_legacy_beam_proxy_is_a_well_formed_bounded_mesh(self):
        mesh = fea.build_cantilever_beam_proxy(10_000.0, 1e-4, 0.1)
        model = fea.validate_static_model(mesh)
        self.assertEqual(len(model.nodes), 81)
        self.assertEqual(len(model.elements), 192)
        self.assertEqual(len(model.fixed_nodes), 9)
        applied = tuple(sum(load.force[i] for load in model.loads) for i in range(3))
        self.assertAlmostEqual(applied[0], 0.0)
        self.assertAlmostEqual(applied[1], 0.0)
        self.assertAlmostEqual(applied[2], -10_000.0)
        with self.assertRaisesRegex(fea.FEAInputError, "must be positive"):
            fea.build_cantilever_beam_proxy(100.0, 0.0, 1.0)

    def test_generates_real_tet4_calculix_deck(self):
        deck = fea.build_calculix_deck(self.model)
        self.assertIn("*ELEMENT, TYPE=C3D4, ELSET=EALL", deck)
        self.assertIn("*MATERIAL, NAME=SZM_MAT", deck)
        self.assertIn("210000000000, 0.3", deck)
        self.assertIn("1, 2, 3, 4", deck)
        self.assertIn("*NODE PRINT, NSET=NALL\nU", deck)
        self.assertIn("*EL PRINT, ELSET=EALL\nS", deck)
        self.assertIn("2, 1, 1000", deck)

    def test_reorients_negative_tet_connectivity_for_calculix(self):
        inverted = dict(BASE)
        inverted["elements"] = [[0, 2, 1, 3]]
        model = fea.validate_static_model(inverted)
        points = [model.nodes[node] for node in model.elements[0]]
        a = [points[1][i] - points[0][i] for i in range(3)]
        b = [points[2][i] - points[0][i] for i in range(3)]
        c = [points[3][i] - points[0][i] for i in range(3)]
        signed_volume6 = (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        )
        self.assertGreater(signed_volume6, 0)

    def test_rejects_degenerate_mesh(self):
        bad = dict(BASE)
        bad["nodes"] = [*BASE["nodes"]]
        bad["nodes"][3] = [0, 1, 0]
        with self.assertRaisesRegex(fea.FEAInputError, "degenerate"):
            fea.validate_static_model(bad)

    def test_rejects_invalid_references_and_unconnected_nodes(self):
        bad_ref = dict(BASE)
        bad_ref["elements"] = [[0, 1, 2, 4]]
        with self.assertRaisesRegex(fea.FEAInputError, "outside the mesh"):
            fea.validate_static_model(bad_ref)
        unused = dict(BASE)
        unused["nodes"] = [*BASE["nodes"], [3, 3, 3]]
        with self.assertRaisesRegex(fea.FEAInputError, "unconnected"):
            fea.validate_static_model(unused)

    def test_rejects_invalid_boundary_conditions_material_and_nonfinite_data(self):
        bad_bc = dict(BASE)
        bad_bc["boundary_conditions"] = [{"node_id": 12}]
        with self.assertRaisesRegex(fea.FEAInputError, "invalid node_id"):
            fea.validate_static_model(bad_bc)
        bad_material = dict(BASE)
        bad_material["poissons_ratio"] = 0.5
        with self.assertRaisesRegex(fea.FEAInputError, "Poisson"):
            fea.validate_static_model(bad_material)
        bad_coord = dict(BASE)
        bad_coord["nodes"] = [*BASE["nodes"]]
        bad_coord["nodes"][1] = [float("nan"), 0, 0]
        with self.assertRaisesRegex(fea.FEAInputError, "finite"):
            fea.validate_static_model(bad_coord)

    def test_parses_dat_stress_and_displacement_fields(self):
        output = """
 displacements (vx,vy,vz)
 1 0.000000E+00 0.000000E+00 0.000000E+00
 2 1.000000E-04 0.000000E+00 0.000000E+00
 3 0.000000E+00 0.000000E+00 0.000000E+00
 4 0.000000E+00 0.000000E+00 0.000000E+00
 stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz)
 1 1 6.000000E+03 0 0 0 0 0
 1 2 6.000000D+03 0 0 0 0 0
"""
        result = fea.parse_calculix_dat(output, self.model)
        self.assertEqual(result["max_stress_pa"], 6000)
        self.assertAlmostEqual(result["max_displacement_m"], 1e-4)
        self.assertEqual(result["node_stresses_pa"], [6000] * 4)
        self.assertTrue(result["is_dangerous"] is False)

    def test_missing_results_are_not_reported_as_success(self):
        with self.assertRaisesRegex(fea.CalculiXRunError, "displacement field is incomplete"):
            fea.parse_calculix_dat("no solver results here", self.model)

    def test_subprocess_boundary_and_output_parse(self):
        # A deterministic fake ccx executable verifies subprocess handling and
        # file naming. It does not claim to verify CalculiX's numerical solver.
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "fake_ccx"
            executable.write_text(
                "#!/usr/bin/env python3\n"
                "from pathlib import Path\n"
                "Path('szm_job.dat').write_text('''\\n"
                " displacements (vx,vy,vz)\\n"
                " 1 0 0 0\\n 2 0.001 0 0\\n 3 0 0 0\\n 4 0 0 0\\n"
                " stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz)\\n"
                " 1 1 6000 0 0 0 0 0\\n''')\n"
            )
            executable.chmod(0o755)
            with patch.object(fea, "find_calculix", return_value=str(executable)):
                result = fea.run_calculix(self.model)
            self.assertEqual(result["max_stress_pa"], 6000)
            self.assertAlmostEqual(result["max_displacement_m"], 0.001)


if __name__ == "__main__":
    unittest.main()
