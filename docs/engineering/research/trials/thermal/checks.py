"""Additional tests for the isolated fin experiment and reduced model."""

import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from . import run as trial


class FinChecks(unittest.TestCase):
    def test_frozen_cases(self):
        """The 400-element field passes through shutdown, reopen and a stale read refusal."""
        here = Path(__file__).parent
        source = json.loads((here / "src.json").read_text())[0]
        self.assertEqual(
            set(source["runtime_blobs"]),
            {"base.py", "common.py", "dop853_coefficients.py", "ivp.py", "rk.py"},
        )
        cases = json.loads((here / "cases.json").read_text())
        observations = trial.run()
        self.assertEqual(set(observations), {row["id"] for row in cases})
        for row in cases:
            with self.subTest(experiment=row["id"]):
                expected = row["expected"]
                measured = observations[row["id"]]
                self.assertEqual(expected.keys(), measured.keys())
                self.assertEqual(expected.keys(), row["units"].keys())
                for field, value in expected.items():
                    self.assertAlmostEqual(
                        measured[field], value, delta=row["tolerance"], msg=field
                    )

    def test_zero_loss_limit(self):
        temp, power = trial.integrate(0, 20)
        np.testing.assert_allclose(temp, trial.BASE, atol=1e-12, rtol=0)
        self.assertEqual(power, 0)

    def test_truncated_success_even_without_event_flag(self):
        partial = SimpleNamespace(success=True, status=0, message="truncated", t=[1.0, 0.5])
        with patch.object(trial, "solve_ivp", return_value=partial):
            with self.assertRaisesRegex(AssertionError, "truncated"):
                trial.integrate(83, 2)

    def test_heat_rate_from_integral(self):
        # Independently integrate the spatial sink over the fin using Simpson's rule.
        for h in (7, 83):
            with self.subTest(h=h):
                temp, power = trial.integrate(h, 400)
                rise = temp - trial.AMBIENT
                integral = (
                    trial.L
                    / 1200
                    * (rise[0] + 4 * sum(rise[1:-1:2]) + 2 * sum(rise[2:-1:2]) + rise[-1])
                )
                self.assertAlmostEqual(power, h * trial.P * integral, delta=1e-9)
                self.assertGreater(power, 0)
                self.assertTrue(np.all(np.diff(temp) < 0))

    def test_detached_prediction(self):
        """The held-out predictor must work without calling the full model or its oracle."""
        seen = []
        registry = trial.create_default_registry()
        solve = registry.solve_sync

        def record(solver, inputs, **kwargs):
            seen.append(inputs["side_convection_coeff"])
            return solve(solver, inputs, **kwargs)

        with patch.object(trial, "reference", side_effect=AssertionError("oracle leaked")):
            with patch.object(trial, "create_default_registry", return_value=registry):
                with patch.object(registry, "solve_sync", side_effect=record):
                    model = trial.fit(4)
                with patch.object(registry, "solve_sync", side_effect=AssertionError("full solve")):
                    for h in trial.HOLDOUT:
                        self.assertEqual(model(h)[0], trial.BASE)
        self.assertEqual(tuple(seen), trial.TRAIN)
        self.assertTrue(set(seen).isdisjoint(trial.HOLDOUT))

    def test_interpolation_interval(self):
        model = trial.fit(4)
        for h in (5, 85):
            self.assertEqual(len(model(h)), trial.N + 1)
        for h in (4.999, 85.001, float("nan"), float("inf")):
            with self.subTest(h=h), self.assertRaises(ValueError):
                model(h)
