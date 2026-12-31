"""Single-set event simulation. All output is conditional on bridge and capacity."""
import argparse
from collections import Counter
from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[3]))
import operating as old
from scripts.annual_schedule import ACTIVE, pools


@lru_cache(maxsize=8192)
def pipeline(minutes, retries, service):
    """A failed independent replay immediately queues a full same-ID retry."""
    now = 0
    active = {}
    repair = set(retries)
    waiting = {k: {} for k in ('write', 'test', 'review')}
    waiting['write'] = dict.fromkeys(range(len(minutes)), 0)
    delay = Counter()
    while active or any(waiting.values()):
        for task, (step, finish) in list(active.items()):
            if finish != now:
                continue
            del active[task]
            if step == 'write':
                waiting['test'][task] = now
            elif step == 'test':
                waiting['review'][task] = now
            elif task in repair:
                repair.remove(task)
                waiting['write'][task] = now
        used = Counter(step for step, _ in active.values())
        for step, lanes in [('write', service.writers), ('test', service.runners),
                            ('review', service.reviewers)]:
            if step != 'test':
                lanes = min(lanes, ACTIVE - used['review' if step == 'write' else 'write'])
            # Repairs precede fresh work, longest first. FIFO for CI and review.
            queue = waiting[step]
            order = sorted(queue, key=lambda i: (step == 'write' and queue[i] == 0,
                           -minutes[i] if step == 'write' else queue[i], i))
            for task in order[:lanes - used[step]]:
                delay[step] += now - queue.pop(task)
                duration = dict(write=minutes[task], test=service.worker_ci, review=service.review)[step]
                active[task] = step, now + duration
                used[step] += 1
        if active:
            now = min(done for _, done in active.values())
    return now, delay


def forecast(groups, service, *, offset=0, provider=None, queued=0, history=False):
    """Reserve a whole group at admission, matching operating.prefix."""
    limits = old.limits(service)
    resources = ['runner', 'calls', 'scratch']
    if provider is not None:
        resources.append('sessions')
        limits['sessions'] = provider
    count, week, clock = offset, 1, 0
    spent, total = Counter(), Counter()
    last = old.BRIDGE
    quota_wait = 0
    prior = 0
    for (rows, gate), (_, cost) in zip(groups, old.demand(groups, service), strict=True):
        retry = tuple(i for i in range(len(rows)) if service.retry_workers
                      and (i + count + 1) % service.retry_workers == 0)
        count += len(rows)
        scale = service.minutes_per_hour if gate['phase'] < 10 else 60
        duration, waits = pipeline(tuple(r['hours'] * scale for r in rows), retry, service)
        attempts = 1 + int(bool(cost['failed']))
        cost.update(worker_retries=len(retry), gate_retries=attempts - 1,
                    sessions=2 * (len(rows) + len(retry) + attempts),
                    test_wait=waits['test'], review_wait=waits['review'],
                    writer_wait=waits['write'], integration=gate['hours'] * scale * attempts)
        if callable(history):
            # Price each issue, B authorization and retry. A supplied page delay
            # models serialized requests on a single control machine.
            calls, seconds = history(prior, len(rows)+2+len(retry)+2*(attempts-1))
            if gate['dates'][0] == '2027-12-31':
                close_calls, close_seconds = history(prior + len(rows) + 1, 1)
                calls += close_calls
                seconds += close_seconds
            cost['calls'] += calls
            duration += seconds / 60
        elif history:
            # At least one protected history pass per launch and another for finish.
            # Each prior ID costs one inspect call. Exclude all other lookups here.
            cost['calls'] += prior * (len(rows) + 2)
        prior += len(rows) + 1
        if any(cost[k] > limits[k] for k in resources):
            break
        if clock >= limits['clock'] or any(spent[k] + cost[k] > limits[k] for k in resources):
            quota_wait += limits['clock'] - clock
            week, clock, spent = week + 1, 0, Counter()
        spent.update(cost)
        final = gate['dates'][0] == '2027-12-31'
        # Optional unbilled external queue stress per combined run and main check.
        gate_time = cost['combined'] + cost['failed'] + queued * (attempts + 1)
        clock += duration + (0 if final else gate_time)
        while clock > limits['clock']:
            week, clock, spent = week + 1, clock - limits['clock'], Counter()
        if week > 52 or (final and gate_time > 1440):
            break
        last = gate['id']
        total.update(cost)
    hours = {k: round(total[k] / 60, 2) for k in
             ('writer_wait', 'test_wait', 'review_wait', 'runner', 'reviewer',
              'owner', 'integration', 'combined', 'failed')}
    return dict(last=last, core=total['core'], cases=total['cases'], releases=total['releases'],
                worker_retries=total['worker_retries'], gate_retries=total['gate_retries'],
                sessions=total['sessions'], calls=total['calls'], hours=hours,
                quota_idle_hours=round(quota_wait / 60, 2))


def model(groups):
    result = {}
    for agents in old.TEAMS:
        base = dict(old.variants(agents))['combined']
        writers, reviewers = pools(agents)
        s = replace(base, reviewers=reviewers)
        same_order = forecast(groups, s)
        phases = [forecast(groups, s, offset=i)['core'] for i in range(10)]
        raw = replace(s, minutes_per_hour=60, worker_ci=45, admin=15)
        result[agents] = dict(
            writers=writers, reviewers=reviewers,
            old_combined=old.prefix(groups, base)['core'],
            pool_change_only=old.prefix(groups, s)['core'],
            immediate_repair=same_order, retry_offsets=phases,
            with_history_floor=forecast(groups, s, history=True),
            no_assumed_cuts=forecast(groups, raw)['core'],
            ci_40min=forecast(groups, replace(s, worker_ci=40, gate_ci=40))['core'],
            combined_queue_15min=forecast(groups, s, queued=15)['core'],
            provider_60_sessions=forecast(groups, s, provider=60)['core'],
            continuous=forecast(groups, replace(s, staffed=168)),
        )
    prior = calls = 0
    for rows, gate in groups:
        calls += prior * (len(rows) + 2)
        prior += len(rows) + 1
    return dict(planning_only=True, staffed_hours_per_week=42, agents=result,
                annual_history_inspections_minimum=calls+prior)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    output = json.dumps(model(list(old.chain())), indent=2) + '\n'
    if args.check:
        if (HERE / 'model.json').read_text() != output:
            parser.error('Inspect changed forecast and inputs')
        print('Queue scenarios reproduced')
    else:
        print(output, end='')
