"""Regression checks for the isolated machine controls. Run as a module at repo root."""
import copy
import json
import math
import unittest

from ai_service.solvers import FailureCode, SolverError, create_default_registry
from docs.engineering.research.lab import run


def cases():
    return json.loads(run.FIXTURES.read_text(encoding="utf-8"))


class MachineTests(unittest.TestCase):
    def test_records_and_invalid_inputs(self):
        records = cases()
        self.assertEqual(len({case["machine"] for case in records}), 10)
        for key in ("id", "experiment", "method"):
            self.assertEqual(len(records), len({case[key] for case in records}))
        self.assertEqual(set(run.METHODS), {case["method"] for case in records})
        for case in records:
            with self.subTest(case=case["id"]):
                for path in case["forge"]:
                    self.assertTrue((run.ROOT / path).is_file(), path)
                self.assertTrue(0 < case["tolerance"] <= 1e-7)
                self.assertLessEqual(case["reject"].keys(), case["inputs"].keys())
                self.assertEqual(case["units"].keys(), case["expected"].keys())
                self.assertEqual(run.execute(case)["status"], "pass")

    def test_invalid_comparisons_cannot_pass(self):
        case = cases()[0]
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            run.evaluate(case, case["inputs"] | {"turns": math.nan}, case["expected"])
        with self.assertRaisesRegex(ValueError, "nonnumeric"):
            run.evaluate(case, case["inputs"] | {"turns": True}, case["expected"])
        damaged = copy.deepcopy(case)
        damaged["expected"]["travel_mm"] *= 1000
        with self.assertRaisesRegex(AssertionError, "travel_mm"):
            run.execute(damaged)
        with self.assertRaisesRegex(ValueError, "unit"):
            run.execute(case | {"units": {}})
        with self.assertRaisesRegex(AssertionError, "accepted invalid"):
            run.execute(case | {"reject": {}})

    def test_gearbox_registry_units_and_loss(self):
        registry = create_default_registry()
        command = "mechanism.gear_train.analytic"
        inputs = dict(input_speed={"value": 1200, "unit": "rpm"}, input_torque=10,
                      stages=[{"driver_teeth": 20, "driven_teeth": wheel}
                              for wheel in [60, 80]], efficiency=0.855, efficiency_basis="assumed")
        case = next(case for case in cases() if case["method"] == "train")
        loss = next(v for v in case["variants"] if v["name"] == "loss")
        report = registry.solve_sync(command, inputs)
        self.assertTrue(any("ASSUMED" in note for note in report.quality.warnings))
        self.assertFalse(report.outputs["direction_reversed"])
        self.assertAlmostEqual(report.outputs["output_speed"] * 60 / math.tau, 100)
        self.assertAlmostEqual(report.outputs["output_torque"], loss["expected"]["torque_Nm"])
        self.assertAlmostEqual(report.outputs["output_power"] + report.outputs["power_loss"],
                               loss["expected"]["input_W"])
        with self.assertRaises(SolverError) as rejected:
            registry.solve_sync(command, inputs | {"efficiency_basis": "ideal"})
        self.assertEqual(rejected.exception.code, FailureCode.INVALID_INPUT)
        with self.assertRaises(SolverError) as rejected:
            run.forge_train(**(case["inputs"] | case["reject"]))
        self.assertEqual(rejected.exception.code, FailureCode.OUT_OF_RANGE)
        self.assertEqual(rejected.exception.field, "stages[1].driven_teeth")
        with self.assertRaisesRegex(ValueError, "efficiency"):
            run.train(**(case["inputs"] | {"efficiencies": [1.01, 1]}))
        self.assertAlmostEqual(registry.solve_sync(command, inputs).outputs["output_torque"], 102.6)

    def test_pitch_edit_keeps_old_results_separate(self):
        case = cases()[0]
        original = run.thread(**case["inputs"])
        changed = run.thread(**case["inputs"] | {"pitch_mm": 1, "nut_pitch_mm": 1})
        self.assertEqual((original["travel_mm"], changed["travel_mm"]), (5, 4))
        with self.assertRaisesRegex(ValueError, "unmatched pitch"):
            run.thread(**case["inputs"] | {"pitch_mm": 1})
        self.assertEqual(original, case["expected"])

    def test_support_force_and_moment_equilibrium(self):
        data = next(case["inputs"] for case in cases() if case["method"] == "bearings")
        for offset in (0.05, 0.15, 0.25):
            result = run.bearings(**data | {"offset_m": offset})
            self.assertAlmostEqual(result["left_N"] + result["right_N"], data["force_N"])
            self.assertAlmostEqual(result["left_N"] * data["span_m"],
                                   data["force_N"] * (data["span_m"] - offset))


if __name__ == "__main__":
    unittest.main()
