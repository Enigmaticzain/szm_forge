"""Measure validation of generated reports, excluding JSON, I/O and kernel startup.

Run with PYTHONPATH=. .venv-cad/bin/python tests/core_engineering/measure_integrity.py
"""
from __future__ import annotations

import json
from statistics import median
from time import perf_counter_ns

from cad_service import main, measurement_validation
from cad_service.bom_validation import validate_bom


def measure(count):
    # Use patterns within the real 64 source / 64 copies per source limits.
    items = []
    for i in range(0, count, 64):
        item = {"label": f"plate {i}", "x": i * 110,
                "spec": {"kind": "box", "length": 100, "width": 60, "height": 6}}
        n = min(count - i, 64)
        if n > 1:
            item["pattern"] = {"mode": "linear", "dx": 110, "count": n}
        items.append(item)
    req = main.AssemblyReportRequest(spec={"kind": "assembly", "items": items}, density_kg_m3=7500)
    source = {"spec": req.spec.model_dump(mode="json"), "density_kg_m3": req.density_kg_m3}
    occurrences = main._measure_occurrences(req.spec)
    report = main.assembly_report(req)
    assert report["total"]["count"] == count
    assert abs(report["total"]["mass_kg"] - count*.27) < 1e-10

    def time_ms(fn, repetitions):
        times = []
        for _ in range(repetitions):
            start = perf_counter_ns()
            fn()
            times.append((perf_counter_ns() - start) / 1e6)
        return round(median(times), 4)

    return {"occurrences": count,
            "bom_ms": time_ms(lambda: validate_bom(report, source), 11),
            "report_validation_ms": time_ms(lambda: measurement_validation.assembly(report, occurrences=occurrences), 11),
            "complete_handler_ms": time_ms(lambda: main.assembly_report(req), 3)}


if __name__ == "__main__":
    for count in (1, 100, 1000):
        print(json.dumps(measure(count)), flush=True)
