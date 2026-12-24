"""Synthetic W35-08/09 planning experiment. No Forge imports or project state."""

import math
import unittest
from decimal import Decimal as D


def response(travel, unit="mm", *, constant=False):
    """Return compression, local ratio and tangent in the input length unit."""
    if unit not in ("mm", "m"):
        raise ValueError("unsupported unit")
    scale = 1000 if unit == "m" else 1  # mm per input unit
    if not math.isfinite(travel) or not 0 <= travel <= 40 / scale:
        raise ValueError("outside travel stops")
    k = 50 * scale
    b = 0 if constant else 0.001 * scale
    compression = travel * (0.8 + b * travel)
    ratio = 0.8 + 2 * b * travel
    tangent = k * ratio**2 + k * compression * (2 * b)
    return compression, ratio, tangent


def reference(mm, step):
    """Difference compression and stored energy independently in mm and N mm."""
    z, h = D(str(mm)), D(step)

    def sample(x):
        if not 0 <= x <= 40:
            raise ValueError("stencil crosses a stop")
        s = (800 * x + x**2) / 1000
        return s, 25 * s**2

    s, u = sample(z)
    if z in (0, 40):
        d = h if z == 0 else -h
        s1, u1 = sample(z + d)
        s2, u2 = sample(z + 2 * d)
        _, u3 = sample(z + 3 * d)
        ratio = (-3 * s + 4 * s1 - s2) / (2 * d)
        rate = (2 * u - 5 * u1 + 4 * u2 - u3) / d**2
    else:
        sp, up = sample(z + h)
        sm, um = sample(z - h)
        ratio = (sp - sm) / (2 * h)
        rate = (up - 2 * u + um) / h**2
    return float(ratio), float(rate)


def checked(mm, candidate):
    """Admit only complete, finite results matching the local energy reference."""
    if len(candidate) != 3 or not all(map(math.isfinite, candidate)):
        raise ValueError("incomplete result")
    ratio, rate = reference(mm, "0.0025")
    if abs(candidate[1] - ratio) > 0.0001 or abs(candidate[2] - rate) > 0.001:
        raise ValueError("motion ratio or tangent mismatch")
    return candidate


class Suspension(unittest.TestCase):
    def test_original_controls_and_joint_case(self):
        self.assertAlmostEqual(response(20, constant=True)[2], 32, delta=0.001)
        s, ratio, rate = response(20)
        self.assertAlmostEqual(s / 20, 0.82, delta=1e-12)
        self.assertAlmostEqual(ratio, 0.84, delta=0.0001)
        self.assertAlmostEqual(rate, 36.92, delta=0.001)

    def test_stops_and_step_refinement(self):
        for z in (-0.01, 0, 0.01, 20, 39.99, 40, 40.01):
            with self.subTest(mm=z):
                if z < 0 or z > 40:
                    with self.assertRaisesRegex(ValueError, "outside travel stops"):
                        response(z)
                    print(f"{z:g} mm refused")
                    continue
                _, ratio, rate = response(z)
                errors = []
                for step in ("0.005", "0.0025", "0.00125"):
                    r, t = reference(z, step)
                    self.assertAlmostEqual(ratio, r, delta=1e-12)
                    errors.append(abs(t - rate))
                print(f"{z:g} mm, rate {rate:g} N/mm, residuals {errors}")
                self.assertLess(errors[0], 3e-8)
                for coarse, fine in zip(errors, errors[1:]):
                    self.assertAlmostEqual(coarse / fine, 4, delta=0.001)

    def test_units_and_loss(self):
        for z in (20, 20.4, 40):
            s, r, t = response(z / 1000, "m")
            converted = (1000 * s, r, t / 1000)
            for actual, expected in zip(converted, response(z)):
                self.assertAlmostEqual(actual, expected, delta=1e-12)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            s, r, t = response(round(0.0204, 3), "m")
            checked(20.4, (1000 * s, r, t / 1000))
        with self.assertRaisesRegex(ValueError, "unsupported"):
            response(20, "inch")

    def test_rejection_and_recovery(self):
        last = original = checked(20, response(20))
        s, r, _ = original
        for z, compute, error in (
            (20, lambda: (s, r, 50 * r**2), "mismatch"),
            (20, lambda: response(20, constant=True), "mismatch"),
            (20, lambda: (s, r), "incomplete"),
            (40.01, lambda: response(40.01), "outside"),
        ):
            with self.assertRaisesRegex(ValueError, error):
                last = checked(z, compute())
            self.assertIs(last, original)
        last = checked(21, response(21))
        self.assertNotEqual(last, original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
