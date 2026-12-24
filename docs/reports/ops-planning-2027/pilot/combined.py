"""Run inside the combined fixture repository, with only its modules on the test path."""
import math
import unittest

from belt import pulley
from gears import train
from motor import motor


class Combined(unittest.TestCase):
    def test_drive(self):
        # Ideal 12:1 reducer, 0.1 m output radius, same rotation direction.
        omega = 50
        _, current, torque = motor(24, 1, .2, omega, "rad/s")
        _, rpm = train(omega * 60 / math.tau, (20, 60, 18, 72), True)
        _, _, speed, alarm = pulley(.2, rpm, .417, .001)
        self.assertAlmostEqual(speed, 5 / 12, delta=1e-9)
        self.assertFalse(alarm)
        self.assertTrue(pulley(.2, rpm, .410, .001)[3])
        # Electrical power less winding loss equals tangential force times belt speed.
        power = torque * 12 / .1 * speed
        self.assertAlmostEqual(power, 24 * current - current**2, delta=1e-9)
        print(f"drive {rpm:.9f} rpm, {speed:.9f} m/s, {power:g} W, alarm at 0.410 m/s")


if __name__ == "__main__":
    unittest.main()
