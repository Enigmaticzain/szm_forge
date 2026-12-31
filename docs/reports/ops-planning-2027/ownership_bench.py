"""Use only in the isolated export of the independently reviewed input files."""
import importlib.util
import json
from pathlib import Path
import tempfile

path = Path('docs/reports/ops-readiness-2027-continuation/bench_concurrency.py')
spec = importlib.util.spec_from_file_location('bench', path)
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
for n in (20, 24, 50):
    bench.AGENTS = n
    for scenario in (bench.same_assignment, bench.overlapping_files, bench.separate_files,
                     bench.transfers, bench.expiry):
        with tempfile.TemporaryDirectory() as folder:
            result = scenario(folder)
            print(json.dumps(dict(clients=n, scenario=scenario.__name__, result=result)), flush=True)
