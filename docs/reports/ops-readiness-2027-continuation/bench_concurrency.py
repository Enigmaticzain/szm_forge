#!/usr/bin/env python3
"""Concurrency + indexing benchmark for 2027 scale (cloud, isolated).

50 simultaneous workers claim one assignment through the file store
and through a local bare git remote; 10,400 synthetic assignments are
indexed and looked up. Nothing outside a temporary directory is
written and no production branch/ref is touched.

Run: python3 -B docs/reports/ops-readiness-2027-continuation/bench_concurrency.py
"""
import json
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from scripts import claims  # noqa: E402


def race(mgr, n=50):
    def attempt(i):
        try:
            mgr.claim("11.009", session_id=f"s{i}", holder=f"agent-{i}",
                      branch=f"arena/{i}", now=1000.0)
            return "ok"
        except claims.ClaimConflict:
            return "conflict"
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=n) as pool:
        results = list(pool.map(attempt, range(n)))
    return {"seconds": round(time.perf_counter() - start, 3),
            "winners": results.count("ok"), "conflicts": results.count("conflict")}


def main():
    out = {}
    # 10,400-assignment index: build + 10,400 lookups.
    index = {f"{g}.{n:03d}": {"group": g, "number": n} for g in range(1, 500) for n in range(1, 22)}
    keys = list(index)
    start = time.perf_counter()
    for key in keys:
        index[key]
    out["index"] = {"assignments": len(index), "lookup_10400_seconds": round(time.perf_counter() - start, 4)}
    with tempfile.TemporaryDirectory() as tmp:
        out["file_store_50_workers"] = race(
            claims.ClaimManager(claims.FileStore(Path(tmp) / "claims.json"), ttl_seconds=100))
        bare = Path(tmp) / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        out["git_store_50_workers"] = race(
            claims.ClaimManager(claims.GitStore(str(bare)), ttl_seconds=100))
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
