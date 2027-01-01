"""Generate a candidate on stdout only. Never apply new pins or execute a metadata command."""

import argparse
from collections import Counter
import importlib
import json
import platform
from time import perf_counter_ns
import tracemalloc

from .. import evidence as ev, register as reg


def run_one(key, suite, case):
    reg.check(case.get("variant") != "unqualified", key + " unqualified source profile")
    if suite == "pilots":
        from .. import pilots

        return pilots.run(key)["results"][key]
    if suite == "lab":
        from ..lab import run as lab

        return lab.execute(case)
    reg.check(suite in (*reg.TRIALS, *ev.EXTENSIONS), "unexpected suite")
    if case.get("variant") == "fixed-placement":
        from .products import mesh

        def runner(_):
            return {key: mesh.repaired()}
    else:
        runner = importlib.import_module("." + suite + ".run", __package__).run
    tracemalloc.start()
    start = perf_counter_ns()
    try:
        values = runner(key)
        reg.check(list(values) == [key], "wrong experiment selected")
        return dict(
            status="pass",
            negative_passed=True,
            actual=values[key],
            duration_ns=perf_counter_ns() - start,
            python_peak_bytes=tracemalloc.get_traced_memory()[1],
        )
    finally:
        tracemalloc.stop()


def replay(cases, prior=None):
    now = ev.inventory(cases)
    results = {}
    carried = []
    for key, (suite, case) in cases.items():
        state = ev.classify(key, suite, case, now, prior or {})
        if state in ("unqualified", "regressed"):
            results[key] = dict(status=state, reason="Review source profile before replay")
            continue
        if state == "incompatible":
            results[key] = dict(status="incompatible", reason="required file absent")
            continue
        if prior and state == "valid":
            carried.append(key)
            results[key] = prior["results"][key]
            continue
        try:
            row = run_one(key, suite, case)
            ev.outcome(key, case, row)
            results[key] = row
        except (ImportError, ModuleNotFoundError, FileNotFoundError) as exc:
            results[key] = dict(status="unavailable", reason=str(exc))
        except Exception as exc:
            results[key] = dict(status="failed", reason=type(exc).__name__ + ": " + str(exc))
    reg.check(now == ev.inventory(cases), "inputs changed during replay")
    return dict(
        **now,
        results=results,
        carried=carried,
        from_product=prior["product"] if prior else None,
        python=platform.python_version(),
        machine=platform.machine(),
        system=platform.system(),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", nargs="?")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--status", metavar="PRIOR_SHA")
    group.add_argument("--capture", metavar="PRODUCT_SHA")
    group.add_argument("--check", action="store_true")
    parser.add_argument("--changed-from", metavar="PRIOR_SHA")
    opts = parser.parse_args()
    cases = ev.definitions()
    if opts.experiment:
        reg.check(
            not opts.capture and opts.experiment in cases, "use a registered ID or capture all"
        )
        cases = {opts.experiment: cases[opts.experiment]}
    reg.check(not opts.changed_from or opts.capture, "incremental replay requires --capture")
    current = ev.inventory(cases)
    if opts.status:
        prior = ev.approved(opts.status)
        changed = {k: ev.classify(k, s, c, current, prior) for k, (s, c) in cases.items()}
        paths = [p for p, h in current["hashes"].items() if h != prior["hashes"].get(p)]
        print(
            json.dumps(
                dict(
                    cases=changed,
                    changed=paths,
                    variants=current["variants"],
                    summary=Counter(changed.values()),
                ),
                indent=2,
            )
        )
        return
    if opts.capture:
        from .environment import snapshot

        reg.check(
            snapshot() == reg.read("trials/environment.json"), "unavailable reviewed environment"
        )
        ev.verify_product(opts.capture, current["hashes"])
    if opts.check:
        saved = ev.select()
    prior = ev.approved(opts.changed_from) if opts.changed_from else None
    if prior:
        reg.check(
            (prior["python"], prior["machine"], prior["system"])
            == (platform.python_version(), platform.machine(), platform.system()),
            "incompatible replay environment",
        )
    live = replay(cases, prior)
    failed = {k: r for k, r in live["results"].items() if r["status"] != "pass"}
    if opts.check and not failed:
        print("Reproduced", len(cases), "experiments against", saved["product"])
    else:
        print(
            json.dumps(
                dict(product=opts.capture, **live), indent=2, sort_keys=True, allow_nan=False
            )
        )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
