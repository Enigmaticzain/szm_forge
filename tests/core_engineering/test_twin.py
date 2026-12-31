"""Synthetic telemetry and lifecycle. No physical inputs or commands."""
from dataclasses import FrozenInstanceError, replace
from datetime import datetime
import json
from pathlib import Path
import unittest

from experimental.core_engineering.twin import (
    BuildSpec, Installation, Observation, Sensor, ServiceEvent, Stream,
)


BUILD = BuildSpec("workshop", 3, "approval-3", "spec-3", "drawing-3", "bom-3",
                  "process-3", "tolerances-3", "material-3", "tool-3", "assembly-3", "qc-3")
INSTALLED = Installation(BUILD, "m1", 1, "9007199254740993", "a", "bearing-α", "inspect-1")
SENSOR = Sensor(INSTALLED, "probe", "bearing-face", "cal-1", "clock-a", 1, "K", 200, 500)
POINT = Observation(SENSOR, "reading-1", "simulated", "idle", 1000, 1002, 0, "K", 300.0, 0.1, "good")


def channel():
    return Stream(SENSOR, "simulated", freshness_ms=100, max_offset_ms=10)


class TwinTest(unittest.TestCase):
    def test_delay_replay_and_expiry(self):
        stream = channel()
        self.assertIsNone(stream.current(1002))
        stream.append(POINT)
        late = replace(POINT, observation_id="late", timestamp_ms=300, received_ms=1050)
        stream.append(late)
        self.assertEqual(stream.current(1050), POINT)
        self.assertIsNone(stream.current(1101))
        self.assertEqual(stream.replay(1001), ())
        self.assertEqual(stream.replay(1049), (POINT,))
        self.assertEqual(stream.replay(1050), (late, POINT))

    def test_duplicate_and_conflict_do_not_change_state(self):
        stream = channel()
        stream.append(POINT)
        for bad in [POINT, replace(POINT, timestamp_ms=999),
                    replace(POINT, observation_id="conflict", value=400)]:
            with self.assertRaisesRegex(ValueError, "duplicate"):
                stream.append(bad)
        self.assertEqual(stream.replay(1050), (POINT,))

    def test_explicit_missing_or_suspect_blocks_fallback(self):
        for change in [dict(quality="missing", value=None, uncertainty=None), dict(quality="suspect")]:
            stream = channel()
            stream.append(POINT)
            second = replace(POINT, observation_id="second", timestamp_ms=1003, received_ms=1004, **change)
            stream.append(second)
            self.assertIsNone(stream.current(1010))
            self.assertEqual(stream.replay(1010)[-1], second)
            self.assertEqual(len(stream.native_preview(1010)["data"]), 1)

    def test_offsets_and_invalid_values(self):
        stream = channel()
        for change in [dict(unit="Pa"), dict(value=501), dict(uncertainty=-1),
                       dict(value=None), dict(value=True), dict(value=float("nan")),
                       dict(quality="missing"), dict(offset_ms=11), dict(offset_ms=-3),
                       dict(timestamp_ms=2**53), dict(timestamp_ms=True), dict(received_ms=999),
                       dict(origin="observed"), dict(origin="predicted"), dict(origin="calibrated")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                stream.append(replace(POINT, **change))
        self.assertEqual(stream.replay(1050), ())
        stream.append(replace(POINT, offset_ms=10))
        self.assertEqual(stream.current(1002).utc_ms, 990)

    def test_sensor_replacement_and_calibration_partition_history(self):
        stream = channel()
        stream.append(POINT)
        for new in [replace(SENSOR, sensor_id="spare"), SENSOR.recalibrated("cal-2")]:
            new_channel = Stream(new, "simulated", freshness_ms=100, max_offset_ms=10)
            with self.assertRaisesRegex(ValueError, "binding"):
                new_channel.append(POINT)
            new_channel.append(replace(POINT, sensor=new))
            self.assertNotEqual(new_channel.native_preview(1002)["streamId"],
                                stream.native_preview(1002)["streamId"])
        self.assertEqual(stream.current(1002).sensor.calibration_record, "cal-1")
        with self.assertRaises(ValueError):
            SENSOR.recalibrated("cal-1")

    def test_asset_revision_and_component_replacement(self):
        new_build = replace(BUILD, design_revision=4, approval="approval-4", specification="spec-4")
        new = replace(INSTALLED, build=new_build, asset_revision=2,
                      component_serial="bearing-β", inspection_record="inspect-2")
        event = ServiceEvent(INSTALLED, 1300, "replacement", "repair-9", new)
        self.assertEqual(event.installed.build.design_revision, 3)
        self.assertEqual(event.replacement.build.design_revision, 4)
        with self.assertRaises(FrozenInstanceError):
            event.installed.build.design_revision = 4
        for change in [dict(asset_revision=1), dict(component_serial="bearing-α"),
                       dict(machine_serial="spare"), dict(occurrence_id="b")]:
            with self.assertRaises(ValueError):
                replace(event, replacement=replace(new, **change))
        stream = channel()
        for installed in [new, replace(INSTALLED, asset_revision=2), replace(INSTALLED, build=new_build)]:
            with self.assertRaisesRegex(ValueError, "binding"):
                stream.append(replace(POINT, sensor=replace(SENSOR, installed=installed)))

    def test_manufacturing_evidence(self):
        self.assertIsNone(BUILD.readiness_review)
        for invalid in [dict(approval=None), dict(drawing=""), dict(design_revision=1.5)]:
            with self.assertRaises(ValueError):
                replace(BUILD, **invalid)
        with self.assertRaises(ValueError):
            ServiceEvent(INSTALLED, 1200, "replacement", "repair-8")
        for kind in ["schedule", "maintenance", "wear", "failure", "reliability", "retirement"]:
            event = ServiceEvent(INSTALLED, 1200, kind, "record-2")
            self.assertEqual(event.installed, INSTALLED)

    def test_existing_simulated_fixture(self):
        # Explicit synthetic mapping m1 => fixture installation. No real calibration inferred.
        data = Path(__file__).resolve().parents[2] / ".data/simulated_telemetry_sample.json"
        fixture = json.loads(data.read_text())
        self.assertFalse(fixture["real_hardware_connected"])
        stream = channel()
        for i, record in enumerate(fixture["records"]):
            if record["machine_id"] == INSTALLED.asset_id:
                ts = int(datetime.fromisoformat(record["timestamp"]).timestamp() * 1000)
                stream.append(replace(POINT, timestamp_ms=ts, received_ms=ts, observation_id=str(i),
                                      value=record["temperature"]))
        preview = stream.native_preview(2**53 - 1)
        self.assertEqual([s["value"] for s in preview["data"]], [310.2, 312.5])
        self.assertEqual(preview["assetUUID"], "m1")
        self.assertEqual(preview["data"][1]["timestamp"] - preview["data"][0]["timestamp"], 60)
