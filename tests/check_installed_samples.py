"""Exercise the actual Linux binary in both supported package layouts."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def exercise(exe, root):
    binary = root / "usr/bin/SZM_Forge"
    binary.parent.mkdir(parents=True)
    shutil.copy2(exe, binary)
    samples = Path(__file__).resolve().parents[1] / "machine_data"
    env = dict(os.environ, HOME=str(root), SZM_MACHINE_DATA_DIR=str(samples))

    def probe(ok):
        result = subprocess.run([binary, "--verify-machine-samples"], cwd=samples.parent,
                                env=env, capture_output=True, timeout=10)
        if ok:
            result.check_returncode()
            actual = json.loads(result.stdout)
            if [row[0] for row in actual] != ["cnc_mill_001", "cnc_mill_002", "robot_arm_001"]:
                raise AssertionError(actual)
        elif result.returncode != 1 or b"[SZM FATAL]" not in result.stderr:
            raise AssertionError(result)

    probe(False)  # Neither a development checkout nor an override can mask a missing package.
    installed = root / "usr/share/szm_forge/machine_data"
    installed.mkdir(parents=True)
    for path in samples.glob("sample_*.json"):
        shutil.copy2(path, installed)
    probe(True)
    installed.rename(binary.parent / "machine_data")
    probe(True)
    bad = binary.parent / "machine_data/sample_robot_arm.json"
    bad.write_text('{"name": "Standard Robot Arm"}')
    probe(False)
    bad.unlink()
    probe(False)
    if list(root.rglob("machine_learning_patterns.json")):
        raise AssertionError("Probe wrote learned data")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        exercise(Path(sys.argv[1]).resolve(), Path(folder))
