"""Supplemental analytical checks and optional, bounded data-only provider verification."""
import argparse
import json
from math import expm1, isfinite
import time

from .. import register as reg
from ..trials.early.refresh import verify
from . import benchmarks as b, sources
from .ledger import check


def parallel(steps):
    # Equal capacity rates. Midpoint heat flux in each cell for NTU=1.
    hot, cold = 1., 0.
    for _ in range(steps):
        exchange = (hot-cold)/(steps+1)
        hot -= exchange
        cold += exchange
    check(abs(hot+cold-1) < 1e-12, "enthalpy imbalance")
    return cold


def sizing(target, capacity):
    check(0 <= target < 1 and isfinite(capacity) and capacity > 0, "finite area and rates")
    return capacity * target / (1-target)


def crossflow(mixed):
    check(mixed in ("max", "min"), "unknown mixed stream")
    a, b = (0.5, 1) if mixed == "max" else (2, 0.5)
    return -expm1(a*expm1(-b)) / (a if mixed == "max" else 1)


def folds(data):
    check(data["dataset_name"] == "matbench_steels", "task identity")
    rows = data["results"]
    check(set(rows) == {f"fold_{i}" for i in range(5)}, "fold identity")
    ids = set()
    sizes = []
    for key in sorted(rows):
        block = rows[key]["data"]
        check(not ids.intersection(block), "repeated test ID")
        check(all(type(v) in (float, int) and isfinite(v) for v in block.values()), "prediction")
        sizes.append(len(block))
        ids.update(block)
    check(ids == {f"mb-steels-{i:03d}" for i in range(1, 313)}, "steel ID coverage")
    check(sizes == [63, 63, 62, 62, 62], "fold sizes")
    return sizes


def controls():
    values = {k: b.reference(k) for k in b.RULES}
    q = parallel(128)
    check(abs(q - 0.43233) < 0.0001 and abs(q + expm1(-2)/2) < abs(parallel(64)+expm1(-2)/2)
          and abs(q-0.5) > 0.06, "parallel convergence and wrong layout")
    ua = sizing(0.75, 2)
    check(ua == 6 and ua/(2+ua) == 0.75, "balanced counterflow")
    try:
        sizing(1, 2)
    except ValueError:
        pass
    else:
        raise ValueError("accepted infinite area")
    check(abs(crossflow("min")-0.544764) < 1e-6, "mixed minimum capacity")
    check(abs(crossflow("max")-0.54197) < .001 < abs(crossflow("min")-0.54197), "mixing side")
    return dict(materials=values, parallel_64=parallel(64), parallel_128=q, UA_kW_K=ua,
                mixed_max=crossflow("max"), mixed_min=crossflow("min"))


def refresh():
    seen = {}
    records = reg.read("knowledge/references.json")
    for row in records:
        if "supporting_files" not in row:
            continue
        for item in [row, *row["supporting_files"]] + ([row["submission"]] if "submission" in row else []):
            if item["source"] in seen:
                check(seen[item["source"]] == item["sha256"], "conflicting source")
                continue
            raw = verify(item["source"], item["blob"], item["bytes"], item["sha256"])
            seen[item["source"]] = item["sha256"]
            if item["source"].endswith("msonability_matbench_steels.json"):
                result = json.loads(raw, object_pairs_hook=reg.catalog.unique)
                print("Steel result fold sizes", folds(result))
                a, b = [result["results"][f"fold_{i}"]["data"] for i in range(2)]
                a[next(iter(b))] = a.pop(next(iter(a)))
                try:
                    folds(result)
                except ValueError as exc:
                    check("repeated test ID" in str(exc), "unexpected rejection")
                else:
                    raise ValueError("overlap was accepted")
            time.sleep(1)
    print(len(seen), "unique supporting files checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--verify-software", type=reg.Path, metavar="EXTERNAL_CACHE")
    args = parser.parse_args()
    print(json.dumps(controls(), indent=2))
    if args.refresh:
        refresh()
    if args.verify_software:
        check(not args.verify_software.resolve().is_relative_to(reg.ROOT), "external cache")
        for item in reg.read("knowledge/references.json"):
            if item["id"].startswith("SRC-"):
                info = sources.proof(item, args.verify_software, online=True)
                print(item["id"], len(info["files"]), "file roles")
