"""Run native regression probes and verify Python → C++ → Python plot exchange."""
from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

from test_twin import INSTALLED, POINT, SENSOR
from experimental.core_engineering.twin import Stream


def exchange(directory: Path) -> int:
    sensor = replace(SENSOR, installed=replace(INSTALLED, asset_id="机-1"))
    stream = Stream(sensor, "simulated", freshness_ms=1000, max_offset_ms=10)
    stamp = 1_800_000_000_123
    stream.append(replace(POINT, sensor=sensor, value=310.1234567890123,
                          timestamp_ms=stamp, received_ms=stamp))
    expected = stream.native_preview(stamp)
    (directory / "preview.json").write_text(json.dumps(expected), encoding="utf-8")
    probe = subprocess.run([directory / "probe", directory], check=False)
    if probe.returncode not in (0, 1):
        return probe.returncode
    replay = json.loads((directory / "replay.json").read_text(encoding="utf-8"))
    if replay != [expected] or INSTALLED.machine_serial not in replay[0]["streamId"]:
        raise ValueError("native telemetry projection changed during disk round trip")
    print("Synthetic telemetry preview round trip passed")
    return probe.returncode


if __name__ == "__main__":
    sys.exit(exchange(Path(sys.argv[1])))
