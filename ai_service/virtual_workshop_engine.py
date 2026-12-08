"""Virtual Workshop engine — dependency-free core.

This module mirrors the browser engine in
``desktop-ui/src/workshop/virtualWorkshop/telemetry.ts`` exactly: same PRNG, same
physics, same acceptance checks. It is deliberately free of FastAPI/Pydantic so
it can be used headlessly (batch evaluation, digital-twin feeds, tests).

The catalogue and test profiles live in ``ai_service/data/*.json`` and are
generated from the TypeScript source of truth.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

_DATA_DIR = Path(__file__).resolve().parent / "data"
_CATALOG_PATH = _DATA_DIR / "virtual_workshop_catalog.json"
_PROFILES_PATH = _DATA_DIR / "virtual_workshop_profiles.json"

_catalog_cache: Optional[Dict[str, Dict[str, Any]]] = None
_profiles_cache: Optional[Dict[str, Dict[str, Any]]] = None


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def catalog_map() -> Dict[str, Dict[str, Any]]:
    global _catalog_cache
    if _catalog_cache is None:
        _catalog_cache = {item["id"]: item for item in _load_json(_CATALOG_PATH)}
    return _catalog_cache


def catalog_items() -> List[Dict[str, Any]]:
    return list(catalog_map().values())


def profiles_map() -> Dict[str, Dict[str, Any]]:
    global _profiles_cache
    if _profiles_cache is None:
        _profiles_cache = {profile["id"]: profile for profile in _load_json(_PROFILES_PATH)}
    return _profiles_cache


def profiles() -> List[Dict[str, Any]]:
    return list(profiles_map().values())


# ── Deterministic PRNG (mirrors the TypeScript mulberry32) ───────────────────

_MASK = 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    return (a * b) & _MASK


def make_prng(seed: int) -> Callable[[], float]:
    state = [seed & _MASK]

    def nxt() -> float:
        state[0] = (state[0] + 0x6D2B79F5) & _MASK
        t = state[0]
        t = _imul(t ^ (t >> 15), t | 1)
        t = (t ^ ((t + _imul(t ^ (t >> 7), t | 61)) & _MASK)) & _MASK
        return ((t ^ (t >> 14)) & _MASK) / 4294967296

    return nxt


def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def _noise(prng: Callable[[], float], magnitude: float) -> float:
    return (prng() * 2 - 1) * magnitude


# ── Telemetry simulation ─────────────────────────────────────────────────────

class TelemetrySimulator:
    """Real-time / batch machine test simulator (see TypeScript equivalent)."""

    def __init__(
        self,
        item: Dict[str, Any],
        profile: Dict[str, Any],
        seed: int = 1337,
        fault: str = "none",
        sample_hz: float = 1.0,
        ambient_c: float = 22.0,
    ) -> None:
        self.item = item
        self.profile = profile
        self.seed = seed
        self.fault = fault
        self.sample_hz = sample_hz
        self.ambient_c = ambient_c
        caps = item.get("machine") or {}
        spindle = caps.get("spindleRpm") or [0, profile["targetRpm"]]
        self.max_rpm = max(float(spindle[1]), 1.0)
        self.rated_power = max(float(item.get("powerKw") or 1.0), 0.5)
        self.capacity = clamp(self.rated_power / 18.0, 0.35, 1.4)
        self.prng = make_prng(seed)
        self.t = 0.0
        self.temp = float(ambient_c)
        self.trip_at: Optional[float] = None
        self.aborted = False
        self.samples: List[Dict[str, float]] = []

    @property
    def finished(self) -> bool:
        return (
            self.t >= float(self.profile["durationSec"])
            or self.trip_at is not None
            or self.aborted
        )

    @property
    def tripped(self) -> bool:
        return self.trip_at is not None

    @property
    def was_aborted(self) -> bool:
        return self.aborted

    @property
    def trip_time(self) -> Optional[float]:
        return self.trip_at

    def step(self, dt: float) -> List[Dict[str, float]]:
        if self.finished:
            return []
        frame_dt = clamp(dt, 0.0, 1.0)
        steps = max(1, round(frame_dt * self.sample_hz))
        sub_dt = frame_dt / steps
        emitted: List[Dict[str, float]] = []
        for _ in range(steps):
            if self.finished:
                break
            self.t += sub_dt
            sample = self._sample(sub_dt)
            self.samples.append(sample)
            emitted.append(sample)
        return emitted

    def run_to_end(self) -> List[Dict[str, float]]:
        while not self.finished:
            self.step(0.5)
        return self.samples

    def abort(self) -> None:
        self.aborted = True

    def _sample(self, dt: float) -> Dict[str, float]:
        profile = self.profile
        ramp = clamp(self.t / 8.0, 0.0, 1.0)
        speed_ratio = clamp(profile["targetRpm"] / self.max_rpm, 0.0, 1.0)

        if profile["loadPercent"] > 100 and self.fault != "coolant-loss":
            trip_delay = 18.0 / self.capacity
            if self.trip_at is None and self.t >= trip_delay:
                self.trip_at = self.t

        wear = 1.8 if self.fault == "bearing-wear" else 1.0
        unbalance = 4.0 if self.fault == "spindle-unbalance" else 1.0
        cooling = 0.25 if self.fault == "coolant-loss" else 1.0

        rpm_target = 0.0 if self.trip_at is not None else profile["targetRpm"] * ramp
        rpm = clamp(
            max(0.0, rpm_target + _noise(self.prng, self.max_rpm * 0.004 * ramp)),
            0.0,
            self.max_rpm * 1.02,
        )

        parasitic = self.rated_power * 0.12
        load_factor = (profile["loadPercent"] / 100.0) * speed_ratio
        power = clamp(
            parasitic
            + self.rated_power * (0.25 + 0.9 * load_factor) * ramp
            + _noise(self.prng, self.rated_power * 0.03),
            0.0,
            self.rated_power * 1.6,
        )

        steady_temp = (
            self.ambient_c
            + 78.0 * (profile["loadPercent"] / 100.0) * speed_ratio * wear * cooling
            + (22.0 if self.fault == "coolant-loss" else 0.0)
        )
        self.temp += ((steady_temp - self.temp) * dt) / 45.0
        temp = max(self.ambient_c, self.temp + _noise(self.prng, 0.4))

        vibration = max(
            0.05,
            (0.25 + 2.6 * speed_ratio * speed_ratio * (0.6 + 0.4 * (profile["loadPercent"] / 100.0)))
            * unbalance
            * wear
            + _noise(self.prng, 0.18),
        )

        return {
            "t": round(self.t, 3),
            "rpm": round(rpm, 1),
            "tempC": round(temp, 2),
            "powerKw": round(power, 2),
            "vibrationMms": round(vibration, 3),
            "loadPercent": round(float(profile["loadPercent"]), 1),
        }

    def evaluate(self) -> Dict[str, Any]:
        results = [self._evaluate_check(check) for check in self.profile["checks"]]
        passed = all(r["passed"] for r in results)
        failed = [r for r in results if not r["passed"]]
        if self.trip_at is not None:
            summary = (
                f"Protection tripped at {self.trip_at:.1f} s — "
                f"{len(failed)} limit(s) exceeded."
            )
        elif not failed:
            summary = f"All {len(results)} acceptance checks passed over {self.t:.0f} s."
        else:
            summary = (
                f"{len(failed)} of {len(results)} checks exceeded limits: "
                f"{', '.join(f['label'] for f in failed)}."
            )
        return {"passed": passed, "results": results, "summary": summary}

    def _evaluate_check(self, check: Dict[str, Any]) -> Dict[str, Any]:
        kind = check["kind"]
        limit = float(check["limit"])
        if kind == "temperature":
            observed = max((s["tempC"] for s in self.samples), default=self.temp)
            passed = observed <= limit
            detail = f"Peak {observed:.1f} °C vs {limit:.0f} °C"
        elif kind == "vibration":
            observed = max((s["vibrationMms"] for s in self.samples), default=0.0)
            passed = observed <= limit
            detail = f"Peak {observed:.2f} mm/s vs {limit:g} mm/s"
        elif kind == "power":
            observed = max((s["powerKw"] for s in self.samples), default=0.0)
            passed = observed <= limit
            detail = f"Peak {observed:.2f} kW vs {limit:g} kW"
        elif kind == "rpm":
            target = float(self.profile["targetRpm"])
            steady = [s for s in self.samples if s["t"] > 8]
            observed = (
                max(((abs(s["rpm"] - target) / target) * 100.0 for s in steady if target > 0), default=0.0)
                if steady
                else 0.0
            )
            passed = observed <= limit
            detail = f"Max deviation {observed:.2f} % vs ±{limit:g} %"
        elif kind == "safety":
            trips_as_expected = (
                self.trip_at is not None
                if self.profile["loadPercent"] > 100
                else self.fault == "none"
            )
            observed = 0.0 if trips_as_expected else 1.0
            passed = trips_as_expected
            if trips_as_expected:
                detail = (
                    f"Protection tripped at {self.trip_at:.1f} s"
                    if self.trip_at is not None
                    else "No fault present — protection armed"
                )
            else:
                detail = "Safety function did not respond as required"
        else:
            observed, passed, detail = 0.0, False, "Unknown check kind"

        return {
            "checkId": check["id"],
            "label": check["label"],
            "passed": bool(passed),
            "observed": round(float(observed), 3),
            "limit": check["limit"],
            "unit": check["unit"],
            "detail": detail,
        }


# ── Inventory summary ────────────────────────────────────────────────────────

def inventory_summary(session: Dict[str, Any]) -> Dict[str, Any]:
    placed = session.get("placed", []) if isinstance(session, dict) else []
    by_category: Dict[str, int] = {}
    total_mass = 0.0
    total_power = 0.0
    for entry in placed:
        item = catalog_map().get(entry.get("catalogId", ""))
        if not item:
            continue
        category = item.get("category", "unknown")
        by_category[category] = by_category.get(category, 0) + 1
        total_mass += float(item.get("massKg", 0.0))
        total_power += float(item.get("powerKw") or 0.0)
    runs = session.get("runs", []) if isinstance(session, dict) else []
    return {
        "placedCount": len(placed),
        "byCategory": by_category,
        "totalMassKg": round(total_mass),
        "totalPowerKw": round(total_power, 2),
        "testRuns": len(runs),
        "passedRuns": sum(1 for r in runs if r.get("status") == "passed"),
    }
