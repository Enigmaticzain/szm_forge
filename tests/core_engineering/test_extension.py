from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from cad_service.part_contract import PartContractError, load_part_contract
from experimental.core_engineering.extension import Extensions


class TestExtension(TestCase):
    def setUp(self):
        self.grants = {"read:box-dimensions"}
        self.available = {"part.v1", "geometry.dimensions_mm"}
        self.host = Extensions("0.2.1", self.grants, self.available)
        self.args = ("forge.box-diagonal", "1.0.0")
        self.parts = load_part_contract()
        self.query = ("box.diagonal.v1", self.parts, "def-bolted-plate")

    def test_read_only_measurement(self):
        before = deepcopy(self.parts)
        self.assertEqual(self.host.capabilities(), [])
        self.host.register(*self.args)
        manifest, = self.host.capabilities()
        self.assertEqual(manifest["provides"], self.query[0])
        manifest["permissions"].clear()
        result = self.host.run(*self.query)
        self.assertAlmostEqual(result["value"], 18100 ** 0.5, delta=1e-12)
        self.assertEqual((result["unit"], result["shapeRevision"]), ("mm", 2))
        self.host.disable()
        with self.assertRaises(LookupError):
            self.host.run(*self.query)
        self.assertEqual(self.parts, before)

    def test_reject_unsupported_host_rights_code_and_dependencies(self):
        with self.assertRaises(ValueError):
            Extensions("9", self.grants, self.available).register(*self.args)
        with self.assertRaises(ValueError):
            self.host.register(self.args[0], "2.0.0")
        with self.assertRaises(LookupError):
            Extensions("0.2.1", self.grants, {"part.v1"}).register(*self.args)
        with self.assertRaises(PermissionError):
            Extensions("0.2.1", set(), self.available).register(*self.args)
        with self.assertRaises(PermissionError):
            self.host.register("unknown", "1.0.0")
        self.assertEqual(self.host.capabilities(), [])

    def test_failed_calls_preserve_project(self):
        self.host.register(*self.args)
        before = deepcopy(self.parts)
        with self.assertRaises(ValueError):
            self.host.run(self.query[0], self.parts, "missing")
        with self.assertRaises(PartContractError):
            self.host.run(self.query[0], {**self.parts, "contractVersion": 2}, self.query[2])
        with patch("experimental.core_engineering.extension.hypot", return_value=float("nan")):
            with self.assertRaises(RuntimeError):
                self.host.run(*self.query)
        self.assertEqual(self.parts, before)
