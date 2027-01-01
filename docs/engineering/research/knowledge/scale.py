"""Run an offline contention and retrieval rehearsal in a disposable coordinator."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sqlite3
import threading

from .. import library, register as reg
from . import ledger, operations


def contend(path, count):
    barrier = threading.Barrier(count, timeout=60)

    def one(i):
        barrier.wait()
        with ledger.transaction(path) as db:
            return ledger.claim(db, f"worker{i:02d}")

    start = perf_counter_ns()
    with ThreadPoolExecutor(max_workers=count) as pool:
        batch = list(pool.map(one, range(count)))
    ms = (perf_counter_ns()-start)/1e6
    lanes = operations.distribution(count)
    expected = {lane["cases"][0] for lane in lanes}
    reg.check({packet["case"] for packet in batch} == expected, "lost, reordered or duplicated claim")
    reg.check(len({packet["scope"] for packet in batch}) == count, "duplicate write scope")
    return dict(clients=count, elapsed_ms=ms, leases_per_second=1000*count/ms,
                packet_bytes=sum(len(ledger.encode(packet).encode()) for packet in batch),
                database_bytes=path.stat().st_size, unique_cases=count, conflicts=0)


def search():
    db = sqlite3.connect(":memory:")
    try:
        records = reg.register()
        start = perf_counter_ns()
        library.index(db, records)
        setup_ms = (perf_counter_ns()-start)/1e6
        runs = []
        matched = {}
        for word in ("gear", "thermal", "lineage", "yield stress"):
            for _ in range(25):
                start = perf_counter_ns()
                hits = list(library.search(db, records, word, kind="SRC"))
                runs.append((perf_counter_ns()-start)/1e6)
            matched[word] = len(hits)
        size = db.execute("PRAGMA page_size").fetchone()[0]*db.execute("PRAGMA page_count").fetchone()[0]
        return dict(sqlite=sqlite3.sqlite_version, records=len(records), bytes=size, setup_ms=setup_ms,
                    hits=matched, queries=len(runs), median_ms=median(runs), p95_ms=sorted(runs)[94])
    finally:
        db.close()


if __name__ == "__main__":
    measurements = []
    with TemporaryDirectory() as folder:
        for n in [20, 50]:
            path = Path(folder) / f"rehearsal-{n}.db"
            ledger.init(path)
            measurements.append(contend(path, n))
    print(json.dumps(dict(claims=measurements, search=search()), indent=2))
