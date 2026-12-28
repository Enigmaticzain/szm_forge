"""Isolated annual load test. No production claims, remote API or hosted CI calls."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from dataclasses import replace
import importlib.util
import io
import json
from pathlib import Path
import re
import resource
import sqlite3
import sys
import tempfile
from threading import Barrier, Lock
from time import monotonic

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[3]), str(HERE.parent), str(HERE.parent/'scheduling')]
from scripts import annual_schedule as schedule
import adopt
import model


def clock(t):
    return round(monotonic()-t, 5)


def ledger(path):
    # The exporter verifies the production module's pinned SHA-256 before import.
    with redirect_stdout(io.StringIO()):
        adopt.export(path)
    spec = importlib.util.spec_from_file_location('isolated_claims', path/'scripts/claims.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def contention(groups, n, claims):
    """One group at a time. Excess clients compete for the same IDs and must lose."""
    start = monotonic()
    count = Counter()
    ids = set()
    writers, _ = schedule.pools(n)
    peak = 0
    with ThreadPoolExecutor(max_workers=n) as executor:
        for rows, gate in groups:
            store = claims.MemoryStore()
            manager = claims.ClaimManager(store)

            def race(i):
                row = wave[i % len(wave)]
                barrier.wait(timeout=60)
                try:
                    return manager.claim(row['id'], holder=f'agent-{i}', files=row['scope'],
                                         branch='fixture/'+row['id'], exclusive_with=[gate['id']])
                except claims.ClaimConflict:
                    return None

            for offset in range(0, len(rows), writers):
                wave = rows[offset:offset+writers]
                barrier = Barrier(n)
                winners = [r for r in executor.map(race, range(n)) if r]
                count.update(attempts=n, refused=n-len(winners))
                current = manager.active_claims()
                assert len(winners) == len(wave) == len(current) and not ids.intersection(current)
                assert set(current) == {r['id'] for r in wave}
                ids.update(current)
                peak = max(peak, len(current))
                try:
                    manager.claim(gate['id'], holder='early', branch='early', exclusive_with=gate['inputs'])
                except claims.ClaimConflict:
                    count.update(early_gate_refused=1)
                else:
                    raise AssertionError('Concurrent integration')
                for r in winners:
                    manager.release(r['assignment'], session_id=r['session_id'])
            accepted = manager.claim(gate['id'], holder='integrator', files=gate['scope'],
                                     branch='fixture/'+gate['id'], exclusive_with=gate['inputs'])
            ids.add(gate['id'])
            manager.release(gate['id'], session_id=accepted['session_id'])
            assert not manager.active_claims()
            count.update(gates=1)
    assert len(ids)==10980 and count['gates']==532 and peak<=20
    return dict(count, peak_writers=peak, distinct_ids=len(ids), seconds=clock(start))


def simulate(groups, folder, n, workers=1):
    """Run the same full fixture through individual reads and the batched historical index."""
    from scripts import annual_index as idx
    from scripts.test_annual_index import fixture
    records = [row for rows, g in groups for row in [*rows, g]]
    numbers = list(range(1, len(records)+1))
    positions = {r['id']:i for i,r in enumerate(records)}
    assert len(positions)==10980 and sum(len(r['inputs']) for r in records)==38586
    _, reviewers = schedule.pools(n)
    altered, revoked = None, None
    calls = Counter()
    lock = Lock()

    def api(*args):
        if args[0] != 'graphql':
            calls.update(rights=1)
            return {'permission':'write'}
        with lock:
            calls.update(graphql=1)
        repo = dict(ref={'target':{'oid':'tip'}})
        for number in map(int, re.findall(r'pullRequest\(number:(\d+)\)', args[2])):
            pr = fixture(number)
            opinion = pr['latestOpinionatedReviews']['nodes'][0]
            opinion['author']['login'] = f'reviewer-{number%reviewers}'
            opinion['state'] = 'DISMISSED' if number==revoked else 'APPROVED'
            repo['p'+str(number)] = pr
        return dict(data=dict(repository=repo, rateLimit=dict(cost=0)))

    def verify(batch, evidence, cursor):
        for j, (row,(pr,rights)) in enumerate(zip(batch,evidence,strict=True), cursor):
            assert pr['number']==j+1 and all(
                dep=='57B.001' or positions[dep]<j for dep in row['inputs'])
            if not rights or pr['latestOpinionatedReviews']['nodes'][0]['state']!='APPROVED':
                raise ValueError('Revoked')

    def observe(stats):
        stream = idx.fresh('org/fixture', 'tip', numbers[:end], api, stats, workers=workers)
        cursor = 0
        for i,(rows,gate) in enumerate(groups):
            if cursor >= end:
                break
            batch = rows+[gate]
            evidence = [next(stream) for _ in batch]
            inputs = dict(receiving=str(i), dependencies=idx.digest([batch,i==altered]),
                          reviews=idx.digest(evidence))
            yield idx.Batch(gate['id'], len(batch), inputs,
                            lambda: verify(batch, evidence, cursor))
            cursor += len(batch)
        assert cursor==end

    results = {}

    def run(name, **kwargs):
        calls.clear()
        start = monotonic()
        try:
            result = idx.refresh(folder, 'tip', observe, **kwargs)
        except ValueError as exc:
            if name!='revocation' or str(exc)!='Revoked':
                raise
            with sqlite3.connect(folder/'history.sqlite') as conn:
                result = json.loads(conn.execute('SELECT result FROM events ORDER BY id DESC LIMIT 1').fetchone()[0])
        assert result['pages']==calls['graphql'] and result['rights']==calls['rights']
        result.pop('points', None)  # Test double, no measured GitHub expenditure.
        results[name] = result | dict(seconds=clock(start))
        return result

    t = monotonic()
    for i, row in enumerate(records):
        proof = list(idx.fresh('org/fixture', 'tip', [i+1], api, {}))
        verify([row], proof, i)
    results['individual'] = dict(seconds=clock(t), pages=calls['graphql'],
                                 rights=calls['rights'], checked=len(records))
    end = len(records) - len(groups[-1][0]) - 1
    assert run('cold')['checked']==end
    assert run('warm')['reused']==end
    end = len(records)
    assert run('append')['checked']==5
    assert run('full_warm')['reused']==10980
    altered = 266
    assert run('dependency_change')['checked']==5490
    revoked = 2
    assert run('revocation')['invalidated']==532
    revoked = None
    assert run('recovery')['checked']==10980
    assert run('full_rebuild', rebuild=True)['checked']==10980
    results['index_bytes'] = (folder/'history.sqlite').stat().st_size
    return results


def bench(n, workers=1):
    began = monotonic()
    groups = list(model.old.chain())
    with tempfile.TemporaryDirectory() as tmp:
        module = ledger(Path(tmp)/'approved')
        load = simulate(groups, Path(tmp)/'db', n, workers)
        data = contention(groups, n, module)
    service = replace(dict(model.old.variants(n))['combined'], reviewers=schedule.pools(n)[1])
    demand = sum((cost for _,cost in model.old.demand(groups,service)), Counter())
    return dict(clients=n, synthetic=True, ownership_source=adopt.PIN, history=load, claims=data,
                conditional_demand=dict(runner_hours=demand['runner']/60, review_hours=demand['reviewer']/60,
                                        owner_hours=demand['owner']/60, service_calls=demand['calls']),
                process_peak_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, seconds=clock(began))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clients', type=int, choices=model.old.TEAMS)
    parser.add_argument('--pages', type=int, choices=(1, 2, 3), default=1)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Assertions required')
    result = bench(args.clients, args.pages)
    if args.pages > 1:
        result['pages_in_flight'] = args.pages
    print(json.dumps(result, indent=2))
