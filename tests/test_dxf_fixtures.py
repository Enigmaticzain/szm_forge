"""Independent regression tests for the DXF metrology checker (assignment 006).

These run the checker as a subprocess so its exit status — not just its parsed
output — is part of the contract the reviewer relies on.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "measure_dxf_fixtures.py"
FIXTURES = ROOT / "desktop-ui" / "tests" / "fixtures" / "dxf"


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CHECKER), *args],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )


class DxfMetrologyTests(unittest.TestCase):
    def test_fixture_pack_passes(self):
        result = run()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "PASS")

    def test_reports_100_mm_and_10_mm_as_distinct(self):
        report = json.loads(run().stdout)
        measured = {
            r["file"]: r["measured_edges_mm"][0]
            for r in report["results"]
            if r.get("measured_edges_mm")
        }
        self.assertAlmostEqual(measured["square-10mm.dxf"], 10.0, places=6)
        self.assertAlmostEqual(measured["square-100mm.dxf"], 100.0, places=6)
        self.assertAlmostEqual(measured["square-100mm.dxf"] / measured["square-10mm.dxf"], 10.0, places=6)

    def test_inch_fixture_measures_25_4_mm_within_0_01(self):
        report = json.loads(run().stdout)
        inch = next(r for r in report["results"] if r["file"] == "square-1inch.dxf")
        for edge in inch["measured_edges_mm"]:
            self.assertLess(abs(edge - 25.4), 0.01)

    def test_unitless_fixture_is_deferred_not_guessed(self):
        report = json.loads(run().stdout)
        unitless = next(r for r in report["results"] if r["file"] == "square-1inch-unitless.dxf")
        self.assertEqual(unitless["discrepancies"], [])
        self.assertNotIn("measured_edges_mm", unitless)
        self.assertTrue(any("DEFERRED" in check for check in unitless["checks"]))

    def test_legacy_fit_reproduces_the_f01_defect(self):
        report = json.loads(run("--legacy-fit").stdout)
        defect = report["f01_legacy_defect"]
        self.assertTrue(defect["both_sizes_collapsed"])
        for row in defect["rows"]:
            self.assertAlmostEqual(row["legacy_model_edge_mm"], 168.0, places=6)

    def test_negative_control_rejects_a_mislabelled_drawing(self):
        result = run("--self-test")
        self.assertEqual(result.returncode, 0, result.stderr)
        control = json.loads(result.stdout)["negative_control"]
        self.assertTrue(control["checker_rejected"])
        self.assertGreater(control["measured_edges_mm"][0], 100.0)

    def test_fixture_pack_is_documented(self):
        readme = (FIXTURES / "README.md").read_text()
        for name in ("square-10mm.dxf", "square-100mm.dxf", "square-1inch.dxf", "square-1inch-unitless.dxf"):
            self.assertIn(name, readme)


if __name__ == "__main__":
    unittest.main()
