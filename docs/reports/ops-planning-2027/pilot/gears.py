"""160.013. Ideal rigid parallel shafts, two external meshes and no slip."""
import math
import unittest


def train(driver_rpm, teeth, coupled, axes=(1, 1, 1)):
    """Local shaft speeds. Each axis is its sign relative to common +Z."""
    if coupled is not True:
        raise ValueError("intermediate shaft disconnected or unresolved")
    if len(axes) != 3 or any(sign not in (-1, 1) for sign in axes):
        raise ValueError("unresolved local axis")
    if not math.isfinite(driver_rpm) or any(type(z) is not int or z <= 0 for z in teeth):
        raise ValueError("invalid speed or tooth count")
    driver, follower, pinion, output = teeth
    input_axis, mid_axis, output_axis = axes
    mid_global = -input_axis * driver_rpm * driver / follower
    out_global = -mid_global * pinion / output
    return mid_axis * mid_global, output_axis * out_global


class Gears(unittest.TestCase):
    def test_proof(self):
        mid, out = train(1200, (20, 60, 18, 72), True)
        self.assertAlmostEqual(mid, -400, delta=.01)
        self.assertAlmostEqual(out, 100, delta=.01)
        # Reverse only the intermediate coordinate axis, retaining the physical drive.
        self.assertEqual(train(1200, (20, 60, 18, 72), True, (1, -1, 1)), (400, 100))
        print(f"{mid:g} and {out:g} rpm, reversed local mid axis gives +400 rpm")

    def test_challenge(self):
        with self.assertRaisesRegex(ValueError, "disconnected"):
            train(1200, (20, 60, 18, 72), False)
        with self.assertRaisesRegex(ValueError, "axis"):
            train(1200, (20, 60, 18, 72), True, (1, 0, 1))
        print("rejected disconnected shaft and unknown frame")
