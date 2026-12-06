"""Tests for the dependency-free Virtual Workshop engine.

Runs under both pytest and the stdlib unittest runner:
    python -m unittest discover -s ai_service/tests -p 'test_virtual_workshop_engine.py'
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from virtual_workshop_engine import (  # noqa: E402
    TelemetrySimulator,
    catalog_map,
    inventory_summary,
    make_prng,
    profiles_map,
)


class TestCatalogue(unittest.TestCase):
    def test_catalogue_and_profiles_load(self):
        self.assertGreaterEqual(len(catalog_map()), 20)
        self.assertEqual(len(profiles_map()), 4)

    def test_machines_have_capabilities(self):
        for item in catalog_map().values():
            if item["category"] == "machine":
                self.assertIn("machine", item)
                self.assertGreaterEqual(item["machine"]["axes"], 0)

    def test_prng_is_reproducible(self):
        a = make_prng(1)
        b = make_prng(1)
        self.assertEqual([a() for _ in range(5)], [b() for _ in range(5)])


class TestTelemetry(unittest.TestCase):
    def setUp(self):
        self.mill = catalog_map()["mac-cnc-mill"]
        self.lathe = catalog_map()["mac-cnc-lathe"]

    def test_run_in_passes(self):
        sim = TelemetrySimulator(self.mill, profiles_map()["prof-runin"], seed=7)
        sim.run_to_end()
        self.assertTrue(sim.evaluate()["passed"])

    def test_acceptance_passes(self):
        sim = TelemetrySimulator(self.mill, profiles_map()["prof-acceptance"], seed=7)
        sim.run_to_end()
        self.assertTrue(sim.evaluate()["passed"])

    def test_overload_trips_and_passes(self):
        sim = TelemetrySimulator(self.mill, profiles_map()["prof-overload"], seed=7)
        samples = sim.run_to_end()
        self.assertTrue(sim.tripped)
        self.assertTrue(sim.evaluate()["passed"])
        trip = sim.trip_time
        self.assertLess(max(s["rpm"] for s in samples if s["t"] >= trip), 1.0)

    def test_bearing_wear_fails_temperature(self):
        sim = TelemetrySimulator(
            self.mill, profiles_map()["prof-acceptance"], seed=7, fault="bearing-wear"
        )
        sim.run_to_end()
        result = sim.evaluate()
        self.assertFalse(result["passed"])
        self.assertFalse(next(r for r in result["results"] if r["checkId"] == "acc-temp")["passed"])

    def test_unbalance_fails_vibration(self):
        sim = TelemetrySimulator(
            self.mill, profiles_map()["prof-acceptance"], seed=7, fault="spindle-unbalance"
        )
        sim.run_to_end()
        result = sim.evaluate()
        self.assertFalse(result["passed"])
        self.assertFalse(next(r for r in result["results"] if r["checkId"] == "acc-vib")["passed"])

    def test_rated_speed_is_respected(self):
        sim = TelemetrySimulator(self.lathe, profiles_map()["prof-runin"], seed=11)
        samples = sim.run_to_end()
        self.assertTrue(samples)
        self.assertLessEqual(max(s["rpm"] for s in samples), self.lathe["machine"]["spindleRpm"][1] * 1.05)

    def test_abort_stops_early(self):
        sim = TelemetrySimulator(self.mill, profiles_map()["prof-thermal"], seed=3)
        sim.step(2)
        sim.abort()
        self.assertTrue(sim.finished)
        self.assertTrue(sim.was_aborted)

    def test_inventory_summary(self):
        session = {
            "placed": [
                {"catalogId": "mac-cnc-mill"},
                {"catalogId": "mat-steel-bar"},
            ],
            "runs": [{"status": "passed"}, {"status": "failed"}],
        }
        summary = inventory_summary(session)
        self.assertEqual(summary["placedCount"], 2)
        self.assertEqual(summary["byCategory"]["machine"], 1)
        self.assertEqual(summary["testRuns"], 2)
        self.assertEqual(summary["passedRuns"], 1)


if __name__ == "__main__":
    unittest.main()
