"""Check the packaged desktop's explicit, read-only sample probe."""
import json
from pathlib import Path
import sys


def check(raw):
    expected = [["cnc_mill_001", "Standard CNC Mill"],
                ["cnc_mill_002", "Compact CNC Mill"],
                ["robot_arm_001", "Standard Robot Arm"]]
    if json.loads(raw) != expected:
        raise ValueError("Wrong machine samples in the executable layout")
    print("Verified all three installed machine samples", expected)


if __name__ == "__main__":
    check(Path(sys.argv[1]).read_bytes())
