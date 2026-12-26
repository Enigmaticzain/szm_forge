"""497.002. Ideal rigid drum, steady forward motion, absolute slip threshold."""
import math
import unittest


def pulley(diameter_m, rpm, measured_m_s, tolerance_m_s):
    """Return pitch perimeter (m/rev), rev/s, no-slip speed (m/s) and departure flag."""
    inputs = diameter_m, rpm, measured_m_s, tolerance_m_s
    if not all(map(math.isfinite, inputs)) or diameter_m <= 0 or min(inputs) < 0:
        raise ValueError("positive diameter and nonnegative speeds and tolerance required")
    perimeter = math.pi * diameter_m
    frequency = rpm / 60
    speed = perimeter * frequency
    if not math.isfinite(speed):
        raise ValueError("speed out of range")
    return perimeter, frequency, speed, abs(measured_m_s - speed) > tolerance_m_s


class Belt(unittest.TestCase):
    def test_proof(self):
        perimeter, frequency, speed, flag = pulley(.2, 60, .628319, .01)
        self.assertAlmostEqual(perimeter, .628319, delta=1e-5)
        self.assertEqual(frequency, 1)
        self.assertAlmostEqual(speed, .628319, delta=1e-5)
        self.assertFalse(flag)
        # Double rpm in isolation. An independent angular-speed check uses r = 0.1 m.
        self.assertAlmostEqual(pulley(.2, 120, 1.26, .01)[2], .1 * 4 * math.pi)
        print(f"{perimeter:.9f} m/rev at {frequency:g} rev/s gives {speed:.9f} m/s")

    def test_challenge(self):
        for sample in (.60, .65):
            self.assertTrue(pulley(.2, 60, sample, .01)[3])
            self.assertFalse(pulley(.2, 60, sample, .03)[3])
        # At rest the residual equals the measurement exactly.
        self.assertFalse(pulley(.2, 0, .01, .01)[3])
        self.assertTrue(pulley(.2, 0, math.nextafter(.01, math.inf), .01)[3])
        for diameter, reading, limit in ((0, 0, 0), (.2, math.nan, 0), (.2, 0, -.01)):
            with self.assertRaises(ValueError):
                pulley(diameter, 60, reading, limit)
        print("0.60 and 0.65 m/s flagged at 0.01, clear at 0.03 m/s. Equality clear.")
