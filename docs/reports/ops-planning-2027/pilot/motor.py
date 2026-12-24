"""283.003. Steady brushed DC motor, ideal SI constants, motoring quadrant only."""
import math
import unittest


def motor(volts, ohms, k, speed, unit):
    """k in V·s/rad = N·m/A. Return back EMF in V, current in A and torque in N·m."""
    if unit != "rad/s":
        raise ValueError("expected rad/s")
    if not all(map(math.isfinite, (volts, ohms, k, speed))) or min(ohms, k) <= 0 or speed < 0:
        raise ValueError("invalid motor input")
    emf = speed * k
    if emf > volts:
        raise ValueError("outside motoring range")
    amps = (volts - emf) / ohms
    return emf, amps, k * amps


class Motor(unittest.TestCase):
    def test_proof(self):
        emf, amps, torque = motor(24, 1, .2, 50, "rad/s")
        self.assertAlmostEqual(emf, 10, delta=.001)
        self.assertAlmostEqual(amps, 14, delta=.001)
        self.assertAlmostEqual(torque, 2.8, delta=.001)
        self.assertAlmostEqual(24 * amps, amps**2 + torque * 50, delta=1e-9)
        print(f"{emf:g} V, {amps:g} A, {torque:g} N·m")

    def test_challenge(self):
        with self.assertRaisesRegex(ValueError, "expected rad/s"):
            motor(24, 1, .2, 50, "rpm")
        with self.assertRaisesRegex(ValueError, "motoring range"):
            motor(24, 1, .2, 121, "rad/s")
        self.assertEqual(motor(24, 1, .2, 120, "rad/s"), (24, 0, 0))
        print("rejected rpm and overspeed, 0 A at 120 rad/s")

    def test_stall(self):
        # At rest, back EMF is zero. 24 V / 2 Ω = 12 A, so torque is 0.2 × 12 = 2.4 N·m.
        emf, amps, torque = motor(24, 2, .2, 0, "rad/s")
        self.assertEqual(emf, 0)
        self.assertEqual(amps, 12)
        self.assertAlmostEqual(torque, 2.4, delta=.001)
