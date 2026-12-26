"""Immutable installed-machine references and read-only telemetry, contract v1.

Identifiers refer to versioned records in their owning subsystem. This module
neither authors design values nor connects to equipment. Times are UTC epoch ms.
"""
from dataclasses import dataclass, replace
import math
from urllib.parse import quote


def _ids(*values: str) -> None:
    if any(type(v) is not str or not v.strip() for v in values):
        raise ValueError("expected nonempty reference")


def _integer(value: int) -> None:
    if type(value) is not int or not 0 <= value < 2**53:
        raise ValueError("expected nonnegative interoperable integer")


def _number(value: float) -> None:
    if type(value) not in (int, float) or abs(value) >= 2**53 or not math.isfinite(value):
        raise ValueError("invalid sensor number")


@dataclass(frozen=True)
class BuildSpec:
    """Immutable links to evidence. Presence of a link cannot certify a part."""
    project_id: str
    design_revision: int
    approval: str
    specification: str
    drawing: str
    bom: str
    process: str
    tolerances_gdt: str
    material: str
    tooling: str
    instructions: str
    inspection_plan: str
    supplier: str | None = None
    cost_estimate: str | None = None
    readiness_review: str | None = None

    def __post_init__(self):
        _integer(self.design_revision)
        _ids(self.project_id, self.approval, self.specification, self.drawing,
             self.bom, self.process, self.tolerances_gdt, self.material,
             self.tooling, self.instructions, self.inspection_plan)
        for ref in (self.supplier, self.cost_estimate, self.readiness_review):
            if ref is not None:
                _ids(ref)


@dataclass(frozen=True)
class Installation:
    build: BuildSpec
    asset_id: str
    asset_revision: int
    machine_serial: str
    occurrence_id: str
    component_serial: str
    inspection_record: str

    def __post_init__(self):
        if not isinstance(self.build, BuildSpec):
            raise ValueError("missing build reference")
        _integer(self.asset_revision)
        _ids(self.asset_id, self.machine_serial, self.occurrence_id,
             self.component_serial, self.inspection_record)


@dataclass(frozen=True)
class ServiceEvent:
    installed: Installation
    at_ms: int
    kind: str
    evidence: str
    replacement: Installation | None = None

    def __post_init__(self):
        _integer(self.at_ms)
        _ids(self.evidence)
        if not isinstance(self.installed, Installation):
            raise ValueError("missing installation")
        if self.kind not in ("schedule", "maintenance", "wear", "failure",
                             "reliability", "replacement", "retirement"):
            raise ValueError("unknown event")
        old, new = self.installed, self.replacement
        if self.kind != "replacement":
            if new is not None:
                raise ValueError("unexpected replacement")
            return
        if (not isinstance(new, Installation) or new.build.project_id != old.build.project_id
                or new.asset_id != old.asset_id or new.machine_serial != old.machine_serial
                or new.occurrence_id != old.occurrence_id or new.asset_revision <= old.asset_revision
                or new.component_serial == old.component_serial):
            raise ValueError("invalid replacement lineage")


@dataclass(frozen=True)
class Sensor:
    installed: Installation
    sensor_id: str
    location_frame: str
    calibration_record: str
    clock: str
    sample_hz: float
    unit: str
    minimum: float
    maximum: float

    def __post_init__(self):
        if not isinstance(self.installed, Installation):
            raise ValueError("missing installation")
        _ids(self.sensor_id, self.location_frame, self.calibration_record, self.clock)
        for n in (self.minimum, self.maximum, self.sample_hz):
            _number(n)
        if self.unit not in ("K", "Pa") or self.sample_hz <= 0 or self.minimum >= self.maximum:
            raise ValueError("unsupported sensor configuration")
        if self.unit == "K" and self.minimum < 0:
            raise ValueError("negative absolute temperature")

    def recalibrated(self, approved_record: str):
        """Host checks authorization and resolves the evidence before calling."""
        if approved_record == self.calibration_record:
            raise ValueError("calibration needs a new record")
        return replace(self, calibration_record=approved_record)


@dataclass(frozen=True)
class Observation:
    sensor: Sensor
    observation_id: str
    origin: str
    condition: str
    timestamp_ms: int
    received_ms: int
    offset_ms: int  # sensor clock minus trusted UTC at acquisition
    unit: str
    value: float | None
    uncertainty: float | None
    quality: str

    @property
    def utc_ms(self):
        return self.timestamp_ms - self.offset_ms


class Stream:
    """Single-writer fixture for one binding and evidence class, with replay."""

    def __init__(self, sensor: Sensor, origin: str, *, freshness_ms: int, max_offset_ms: int):
        if not isinstance(sensor, Sensor) or origin not in (
                "simulated", "observed", "calibrated", "estimated", "predicted"):
            raise ValueError("invalid stream")
        _integer(freshness_ms)
        _integer(max_offset_ms)
        self._sensor, self._origin = sensor, origin
        self._freshness, self._offset = freshness_ms, max_offset_ms
        self._by_time: dict[int, Observation] = {}
        self._ids: set[str] = set()

    def append(self, point: Observation) -> None:
        if not isinstance(point, Observation) or point.sensor != self._sensor or point.origin != self._origin:
            raise ValueError("wrong binding or evidence class")
        _ids(point.observation_id, point.condition)
        _integer(point.timestamp_ms)
        _integer(point.received_ms)
        if type(point.offset_ms) is not int or abs(point.offset_ms) > self._offset:
            raise ValueError("clock skew")
        if not 0 <= point.utc_ms <= point.received_ms:
            raise ValueError("invalid event time")
        if point.observation_id in self._ids or point.utc_ms in self._by_time:
            raise ValueError("duplicate observation or conflicting event time")
        if point.unit != self._sensor.unit:
            raise ValueError("unexpected unit")
        if point.quality == "missing":
            if point.value is not None or point.uncertainty is not None:
                raise ValueError("missing sample must be null")
        elif point.quality in ("good", "suspect"):
            _number(point.value)
            _number(point.uncertainty)
            if not self._sensor.minimum <= point.value <= self._sensor.maximum or point.uncertainty < 0:
                raise ValueError("outside range")
        else:
            raise ValueError("unknown quality")
        self._ids.add(point.observation_id)
        self._by_time[point.utc_ms] = point

    def replay(self, as_of_ms: int) -> tuple[Observation, ...]:
        _integer(as_of_ms)
        return tuple(p for _, p in sorted(self._by_time.items()) if p.received_ms <= as_of_ms)

    def current(self, now_ms: int) -> Observation | None:
        history = self.replay(now_ms)
        if not history:
            return None
        last = history[-1]
        if last.quality != "good" or now_ms - last.utc_ms > self._freshness:
            return None
        return last

    def native_preview(self, as_of_ms: int) -> dict:
        """Lossy historical plot for SensorTelemetry::ImportFromJSON, never an archive."""
        s = self._sensor
        i = s.installed
        identity = ["twin-v1", i.build.project_id, i.build.design_revision, i.asset_id,
                    i.asset_revision, i.machine_serial, i.occurrence_id, i.component_serial,
                    s.sensor_id, s.calibration_record, s.location_frame, s.clock, s.unit, self._origin]
        data = []
        for p in self.replay(as_of_ms):
            if p.quality != "good":
                continue
            seconds = p.utc_ms / 1000
            if round(seconds * 1000) != p.utc_ms:
                raise ValueError("native seconds lose timestamp precision")
            data.append({"timestamp": seconds, "sensorType": f"{p.origin} [{p.unit}]", "value": p.value})
        return {"streamId": "/".join(quote(str(v), safe="") for v in identity),
                "assetUUID": i.asset_id, "data": data}
