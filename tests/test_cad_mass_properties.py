"""CAD-01: uniform, centered rectangular prism; no kernel in the reference math."""
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import trimesh
from fastapi.testclient import TestClient

from cad_service import main


BOX = dict(kind="box", length=100, width=60, height=6)
OFFSET = (17, -23, 11)
ANGLES = (20, -35, 30)
DENSITY = 7850
MASS_URL = "/cad/mass-properties"


def box_oracle(box, density, translation_mm, angles_deg):
    """Compute in SI, rotating the central tensor, not shifting to the world origin."""
    a, b, c = (box[key] / 1000 for key in ("length", "width", "height"))
    volume = a * b * c
    mass = density * volume
    local = mass / 12 * np.diag([b*b + c*c, a*a + c*c, a*a + b*b])
    x, y, z = map(math.radians, angles_deg)
    cx, cy, cz = map(math.cos, (x, y, z))
    sx, sy, sz = map(math.sin, (x, y, z))
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    rotation = rz @ ry @ rx
    return {
        "volume_mm3": volume * 1000**3,
        "surface_area_mm2": 2 * (a*b + a*c + b*c) * 1000**2,
        "center_of_mass_mm": translation_mm,  # R @ (0,0,0) + t
        "mass_kg": mass,
        "inertia_kg_m2": rotation @ local @ rotation.T,
    }


def placements(exact=False):
    zero = (0, 0, 0)
    yield BOX, zero, zero
    # Reuse the undrilled control from PR #27 (002), bottom face at z=0.
    yield dict(kind="translate", spec=BOX, z=3), (0, 0, 3), zero
    if exact:
        # Closest available extrusion fixture, not an editable 014 document.
        points = [[-50, -30], [50, -30], [50, 30], [-50, 30]]
        yield dict(kind="sketch", points=points, height=6), (0, 0, 3), zero
    position = dict(zip(("x", "y", "z"), OFFSET))
    yield dict(kind="translate", spec=BOX, **position), OFFSET, zero
    item = dict(spec=BOX, **position, **dict(zip(("rx", "ry", "rz"), ANGLES)))
    yield dict(kind="assembly", items=[item]), OFFSET, ANGLES


class BoxMeasurements(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)

    def check_route(self, exact):
        # Independent ceilings: a service change cannot relax its own test.
        precision = 1e-6 if exact else 1e-4
        limits = dict(volume_mm3=precision, surface_area_mm2=precision,
                      center_of_mass_mm=precision, mass_kg=1e-9 if exact else 1e-6,
                      inertia_kg_m2=1e-12)
        for spec, offset, angles in placements(exact):
            with self.subTest(spec=spec["kind"], offset=offset):
                expected = box_oracle(BOX, DENSITY, offset, angles)
                self.assertAlmostEqual(expected["mass_kg"], 0.2826, places=14)
                res = self.client.post(MASS_URL, json=dict(spec=spec, density_kg_m3=DENSITY))
                self.assertEqual(res.status_code, 200, res.text)
                data = res.json()
                self.assertEqual(data["measurement_method"], "OpenCascade_GProp" if exact else "mesh_integration")
                self.assertEqual(data["geometry_representation"], "exact_brep" if exact else "triangulated_solid")
                self.assertEqual(data["density_kg_m3"], DENSITY)
                self.assertEqual(data["units"]["density"], "kg/m^3")
                self.assertEqual(data["units"]["inertia_kg_m2"], "kg*m^2")
                self.assertEqual(data["frame"], dict(handedness="right", center_of_mass="world",
                                                     inertia_origin="center_of_mass", inertia_axes="world_xyz"))
                for key, reference in expected.items():
                    tol = data["absolute_tolerance"][key]
                    self.assertGreater(tol, 0)
                    self.assertLessEqual(tol, limits[key])
                    np.testing.assert_allclose(data[key], reference, rtol=0, atol=tol, err_msg=key)
                if not exact:
                    np.testing.assert_allclose(data["inertia_kg_mm2"], expected["inertia_kg_m2"] * 1e6,
                                               rtol=0, atol=0.00051)
                self.check_export(spec, expected)

        for density in (None, 1000, 0, -1):
            res = self.client.post(MASS_URL, json=dict(spec=BOX, density_kg_m3=density))
            if density is not None and density <= 0:
                self.assertEqual(res.status_code, 422)
                continue
            self.assertEqual(res.status_code, 200, res.text)
            if density is None:
                self.assertNotIn("mass_kg", res.json())
                self.assertNotIn("inertia_kg_m2", res.json())
            else:
                self.assertAlmostEqual(res.json()["mass_kg"], 0.036, places=9)
                self.assertAlmostEqual(res.json()["inertia_kg_m2"][0][0], 0.000010908, places=12)

    def check_export(self, spec, expected):
        res = self.client.post("/cad/export", json=dict(spec=spec, format="stl"))
        self.assertEqual(res.status_code, 200, res.content[:200])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plate.stl"
            path.write_bytes(res.content)
            mesh = trimesh.load_mesh(path)
        self.assertTrue(mesh.is_volume)
        # STL is unitless; Forge writes mm. Float32 vertices have separate limits.
        mesh.density = DENSITY / 1000**3
        observed = dict(volume_mm3=mesh.volume, surface_area_mm2=mesh.area,
                        center_of_mass_mm=mesh.center_mass, mass_kg=mesh.mass,
                        inertia_kg_m2=mesh.moment_inertia / 1000**2)
        limits = dict(volume_mm3=0.04, surface_area_mm2=0.01, center_of_mass_mm=1e-5,
                      mass_kg=4e-7, inertia_kg_m2=5e-10)
        for key, reference in expected.items():
            np.testing.assert_allclose(observed[key], reference, rtol=0, atol=limits[key], err_msg=key)

    @unittest.skipUnless(main.STEP_CAPABLE, "CadQuery/OCP unavailable; exact path NOT verified")
    def test_occt_box(self):
        self.check_route(exact=True)

    def test_mesh_box(self):
        with patch.multiple(main, cq=None, STEP_CAPABLE=False, KERNEL="manifold"):
            self.check_route(exact=False)

    def test_unsuitable_mesh(self):
        for damage in ("open", "reversed_face"):
            mesh = trimesh.creation.box(extents=(100, 60, 6))
            if damage == "open":
                mesh.update_faces(range(len(mesh.faces) - 1))
            else:
                mesh.faces[0] = mesh.faces[0, ::-1]
                self.assertTrue(mesh.is_watertight)
            # Fault injection at builder boundary: the API doesn't accept raw STL.
            with patch.object(main, "cq", None), patch.object(main, "_build_mesh", return_value=mesh):
                res = self.client.post(MASS_URL, json=dict(spec=BOX, density_kg_m3=DENSITY))
            self.assertEqual(res.status_code, 422, res.text)
            error = res.json()["detail"]
            self.assertFalse(error["solid_mass_suitable"])
            self.assertEqual(error["geometry_representation"], "triangulated_surface")
            self.assertNotIn("mass_kg", error)
