"""Time ordered history reads with 5 ms synthetic delay. No GitHub or production authority."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tempfile
from time import monotonic, sleep

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts import annual_index as idx
from scripts.test_annual_index import fixture

DELAY = 0.005


def exercise(directory):
    raw = (ROOT / 'agent_plans/annual/registry.jsonl').read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    numbers = range(1, len(rows)+1)
    seen = {'57B.001'}
    gates = []
    for n, row in zip(numbers, rows):
        key = row['id']
        idx.require(key not in seen and seen.issuperset(row['inputs']), 'Invalid assignment order')
        seen.add(key)
        if key.endswith('B.001'):
            gates.append((n, key))
    idx.require(len(rows) == 10980 and len(gates) == 532 and gates[-1][0] == len(rows), 'Incomplete year')
    results = {}
    for name, workers in [('serial', 1), ('parallel', 3), ('last_page_drift', 3), ('recovery', 3)]:
        def api(path, *args):
            if path != 'graphql':
                return dict(permission='write')
            sleep(DELAY)
            page = list(map(int, re.findall(r'pullRequest\(number:(\d+)\)', args[1])))
            moved = name == 'last_page_drift' and page[-1] == len(rows)
            repo = dict(ref=dict(target=dict(oid='moved' if moved else 'tip')))
            for n in page:
                pr = fixture(n)
                pr['latestOpinionatedReviews']['nodes'][0]['author']['login'] = f'fixture-{n%10}'
                repo[f'p{n}'] = pr
            return dict(data=dict(repository=repo, rateLimit=dict(cost=0)))

        def observe(stats):
            stream = idx.fresh('org/fixture', 'tip', numbers, api, stats, workers=workers)
            begin = 0
            for end, gate in gates:
                evidence = [next(stream) for _ in range(begin, end)]

                def replay():
                    for n, (pr, roles) in enumerate(evidence, begin+1):
                        idx.require(pr['number'] == n and roles == {f'fixture-{n%10}':'write'},
                                    'Out-of-order or missing fixture evidence')

                inputs = dict(receiving=gate, dependencies=idx.digest(rows[begin:end]),
                              reviews=idx.digest(evidence))
                yield idx.Batch(gate, end-begin, inputs, replay)
                begin = end

        start = monotonic()
        try:
            stats = idx.refresh(directory, 'tip', observe, rebuild=name in ('serial','parallel'))
        except ValueError as exc:
            if name != 'last_page_drift' or str(exc) != 'Main moved during refresh':
                raise
            stats = idx.audit(directory, 1)[0]['stats']
            idx.require(stats['invalidated'] == 2 and stats['reused'] == 10954, 'Wrong dirty suffix')
        else:
            expected = 26 if name == 'recovery' else len(rows)
            idx.require(name != 'last_page_drift' and stats['observed'] == len(rows)
                        and stats['checked'] == expected, 'Invalid decision or replay count')
        idx.require(stats['pages'] == 549 and stats['rights'] == 10, 'Incorrect request count')
        results[name] = dict(workers=workers, seconds=round(monotonic()-start, 5),
                             **{k:v for k,v in stats.items() if k != 'points'})
    return dict(synthetic=True, registry_sha256=sha256(raw).hexdigest(),
                simulated_page_delay_seconds=DELAY, runs=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare decisions and counts, excluding timings')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result = exercise(Path(tmp))
    if args.check:
        saved = json.loads((HERE/'pages.json').read_text())
        for capture in (saved, result):
            for run in capture['runs'].values():
                idx.require(run.pop('seconds') > 0, 'Missing timing')
        idx.require(saved == result, 'Changed decisions or request counts')
        print('Verified 549 pages in both modes and recovery after a moved main on page 549')
    else:
        print(json.dumps(result, indent=2))
