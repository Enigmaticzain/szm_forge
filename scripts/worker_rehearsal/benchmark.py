"""Paired offline bundle timings. One fresh child per variant and trial."""
from collections import Counter
import json
from math import ceil
from pathlib import Path
import resource
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from scripts import annual, annual_index
from .lab import ROOT, environment, fixture
from .preflight import rehearsal, require


def trial(fast):
    start = perf_counter()
    group = next(annual.generate())
    with TemporaryDirectory() as folder:
        root = Path(folder)
        snapshot = fixture(root, group)
        setup = perf_counter() - start
        cost = Counter()
        # The child exits after this pair. Count actual client invocations, never arguments.
        def count_git(event, args):
            if event == "subprocess.Popen" and args[0] == "git":
                cost["git_total"] += 1

        sys.addaudithook(count_git)
        results = []
        for permission in ("write", "read"):
            start = perf_counter()
            result = rehearsal(root, group, snapshot, fast, permission=permission, cost=cost)
            results.append((result, perf_counter() - start))
        require([x["result"] for x, _ in results] == ["consistent fixture", "hold"], "Wrong decision")
        return dict(setup=setup, valid=results[0][1], denied=results[1][1],
                    identity=annual_index.digest([snapshot, *[x for x, _ in results]]),
                    cost=cost, rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    disk_bytes=sum(p.stat().st_size for p in root.rglob("*") if p.is_file()))


def benchmark(count):
    require(3 <= count <= 50, "Choose 3–50 pairs")
    rows = {"baseline": [], "batched": []}
    for i in range(count):
        for mode in list(rows)[::1 if i % 2 == 0 else -1]:
            tic = perf_counter()
            raw = subprocess.check_output([sys.executable, "-IB", str(ROOT/"scripts/worker_rehearsal"),
                                           "_trial", mode], cwd=ROOT, env=environment(ROOT/".git"),
                                          timeout=120)
            rows[mode].append(json.loads(raw) | dict(wall=perf_counter()-tic))
    require(len({x["identity"] for trials in rows.values() for x in trials}) == 1,
            "Inputs or verdicts differ")
    summary = {}
    for mode, trials in rows.items():
        require(all(t["cost"] == trials[0]["cost"] for t in trials), "Unstable observation counts")
        summary[mode] = dict(cost=trials[0]["cost"])
        for field in ("setup", "wall", "valid", "denied", "rss_kib", "disk_bytes"):
            values = sorted(x[field] for x in trials)
            summary[mode][field] = [round(x, 5) for x in (median(values), values[ceil(.95*count)-1])]
    return dict(pairs=count, median_p95=summary, identity=rows["baseline"][0]["identity"])
