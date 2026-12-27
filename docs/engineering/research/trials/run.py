"""Replay explicitly approved local controls. Never execute commands from records."""

import argparse
import json
import platform
from time import perf_counter_ns
import tracemalloc

from .. import register as reg


def run(only=None):
    from .assets import run as assets
    from .geometry import run as geometry
    from .mechanics import run as mechanics
    from .thermal import run as thermal
    from .verification import run as verification

    suites = dict(
        geometry=geometry,
        thermal=thermal,
        assets=assets,
        mechanics=mechanics,
        verification=verification,
    )
    results = {}
    for name, case in reg.trial_cases():
        key = case["id"]
        if only and only != key:
            continue
        reg.check(case.get("variant") != "unqualified", key + " unqualified source profile")
        tracemalloc.start()
        start = perf_counter_ns()
        try:
            if case.get("variant") == "fixed-placement":
                from .products.mesh import repaired

                values = {key: repaired()}
            else:
                values = suites[name].run(key)
            elapsed = perf_counter_ns() - start
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        reg.check(list(values) == [key], key + " runner selection")
        receipt = dict(
            actual=values[key],
            status="pass",
            negative_passed=True,
            duration_ns=elapsed,
            python_peak_bytes=peak,
        )
        reg.check_result(case, receipt)
        results[key] = receipt
    reg.check(results, "unknown experiment")
    return dict(
        python=platform.python_version(),
        system=platform.system(),
        machine=platform.machine(),
        hashes=reg.trial_hashes(),
        results=results,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("experiment", nargs="?")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    result = run(args.experiment)
    if args.check:
        reg.load_trials()
        print("Reproduced", len(result["results"]), "integration and analytical controls")
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
