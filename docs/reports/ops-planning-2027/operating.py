"""Offline queue and resource sensitivities for the proposed annual chain. No dispatch."""
import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass, replace
from heapq import heapreplace
import json
from pathlib import Path

from capacity import SCENARIOS
from pace import BRIDGE, chain, forecast

HERE = Path(__file__).resolve().parent
TEAMS = (20, 24, 30, 50)
# capacity.py middle assumptions. The queue model replaces its pooled loss.
_, _, _, HOURS, REVIEWERS, REVIEW, CI, RUN, API, CALLS, GB, SIZE, _ = SCENARIOS['expected']


@dataclass(frozen=True)
class Service:
    agents: int
    reviewers: int = REVIEWERS
    runners: int = 4
    worker_ci: int = int(RUN * 60)
    gate_ci: int = int(RUN * 60)
    review: int = int(REVIEW * 60)
    streamed: bool = True
    minutes_per_hour: int = 60  # active work in phases 1–9 under contract reuse
    admin: int = 15
    reserve: int = 10  # percentage of staffed time withheld for external delays
    retry_workers: int = 10  # one late repair per N workers, zero disables
    retry_gate: int = 20  # one failed combined candidate per N gates
    staffed: int = HOURS
    runner_budget: int = CI
    calls: int = API
    scratch: int = GB

    @property
    def writers(self):
        return min(20, self.agents - self.reviewers)

    def __post_init__(self):
        if min(self.writers, self.reviewers, self.runners, self.worker_ci, self.gate_ci,
               self.review, self.staffed, self.minutes_per_hour) < 1 or self.reviewers > 20 or self.staffed > 168:
            raise ValueError('Use separate writer and review pools, positive times and physical hours')
        if min(self.admin, self.reserve, self.retry_workers, self.retry_gate,
               self.runner_budget, self.calls, self.scratch) < 0 or self.reserve >= 100:
            raise ValueError('Invalid reserve, retry interval or quota')


def schedule(ready, lanes, minutes, streamed=True):
    """Earliest free slot, in minutes. Durations are paired with readiness times."""
    available = [0] * lanes
    done = []
    barrier = 0 if streamed else max(ready)
    for start, duration in sorted(zip(ready, minutes, strict=True), key=lambda x: (x[0], -x[1])):
        end = max(available[0], start, barrier) + duration
        heapreplace(available, end)
        done.append(end)
    return done


def pipeline(rows, s):
    """Only frozen, tested candidates enter the independent reviewer queue."""
    n = len(rows)
    if not n:
        return 0
    # The author cap applies to each working set. Above 24 available agents
    # larger combined pools require all authors to finish before review.
    times = [r['hours'] * (s.minutes_per_hour if r['phase'] < 10 else 60) for r in rows]
    writes = schedule([0] * n, s.writers, times)
    tests = schedule(writes, s.runners, [s.worker_ci] * n, s.streamed)
    if s.writers + s.reviewers > 24:
        tests = [max(max(writes), t) for t in tests]
    return max(schedule(tests, s.reviewers, [s.review] * n, s.streamed))


def demand(groups, s):
    """One row per B, enforcing the barrier through review and main verification."""
    workers = 0
    for number, (rows, gate) in enumerate(groups, 1):
        retries = [row for i, row in enumerate(rows, workers + 1)
                   if s.retry_workers and i % s.retry_workers == 0]
        workers += len(rows)
        attempts = 1 + int(bool(s.retry_gate and number % s.retry_gate == 0))
        # A failed combined candidate repeats integration, candidate CI and
        # independent review. The successful one also needs main verification.
        integration = gate['hours'] * (s.minutes_per_hour if gate['phase'] < 10 else 60)
        candidate = integration + s.gate_ci + s.review
        owner = 60 if gate['phase'] == 11 else 15
        n = len(rows) + len(retries)
        # Include one fresh main verification in mutable resource budgets.
        services = n + attempts + 1
        yield gate, Counter(
            workers=pipeline(rows, s), repair=pipeline(retries, s),
            combined=candidate + s.admin + owner + s.gate_ci,
            failed=(attempts - 1) * (candidate + s.admin),
            runner=n * s.worker_ci + (attempts + 1) * s.gate_ci,
            calls=services * CALLS, scratch=services * SIZE,
            reviewer=(n + attempts) * s.review, owner=owner,
            core=len(rows) if gate['phase'] != 11 else 0,
            cases=len(rows) if gate['phase'] == 10 else 0,
            releases=int(gate['phase'] == 11))


def limits(s):
    return dict(clock=s.staffed * 60 * (100 - s.reserve) / 100,
                runner=s.runner_budget * 60, calls=s.calls, scratch=s.scratch)


def elapsed(row):
    return sum(row[k] for k in ('workers', 'repair', 'combined', 'failed'))


def prefix(groups, s, *, laptop=True, bridge=True, hold=None):
    """Reserve a group's runner/API/scratch demand at admission. No borrowing."""
    budget = limits(s)
    week, time = 1, 0
    used, result = Counter(), Counter()
    last = BRIDGE if bridge else None
    blocked = 'bridge'
    if bridge:
        for gate, row in demand(groups, s):
            blocked = gate['id']
            if gate['id'] == hold or (not laptop and gate['phase'] == 11):
                break
            pools = ('runner', 'calls', 'scratch')
            if any(row[k] > budget[k] for k in pools):
                break
            if time >= budget['clock'] or any(used[k] + row[k] > budget[k] for k in pools):
                week, time, used = week + 1, 0, Counter()
            used.update(row)
            final = gate['dates'][0] == '2027-12-31'
            time += elapsed(row) - (row['combined'] + row['failed'] if final else 0)
            while time > budget['clock']:
                week, time, used = week + 1, time - budget['clock'], Counter()
            if week > 52 or (final and row['combined'] + row['failed'] > 24 * 60):
                break
            last, blocked = gate['id'], None
            result.update(row)
    return dict(last=last, core=result['core'], cases=result['cases'],
                releases=result['releases'], stopped_before=blocked)


def needs(groups, s):
    """Demand at planned cadence, keeping the last owner gate on Dec 31."""
    weeks = defaultdict(Counter)
    annual = Counter()
    for g, row in demand(groups, s):
        weeks[g['week']].update(row)
        annual.update(row)
    last = row['combined'] + row['failed']
    weeks[52]['combined'] -= row['combined']
    weeks[52]['failed'] -= row['failed']
    scale = 60 * (1 - s.reserve / 100)
    peak = max(elapsed(w) for w in weeks.values())
    return dict(
        service_hours={k: round(annual[k] / 60, 3) for k in ('workers', 'repair', 'combined', 'failed')},
        mean_staffed_hours=round((elapsed(annual) - last) / 52 / scale, 2),
        peak_staffed_hours=round(peak / scale, 2), dec31_service_hours=round(last / 60, 3),
        peak_weekly={k: max(w[k] for w in weeks.values()) / (60 if k in
                     ('runner', 'reviewer', 'owner') else 1)
                     for k in ('runner', 'reviewer', 'owner', 'calls', 'scratch')},
        uniform_time_cut_pct=round(100 * max(0, 1 - limits(s)['clock'] / peak), 2))


def variants(agents):
    current = Service(agents)
    yield 'barriers', replace(current, streamed=False)
    yield 'streamed', current
    more = replace(current, reviewers=min(20, max(REVIEWERS, agents - 20)))
    yield 'review', more
    runners = replace(more, runners=8)
    yield 'runners', runners
    cache = replace(runners, worker_ci=30)
    yield 'cache', cache
    contracts = replace(cache, minutes_per_hour=45)
    yield 'contracts', contracts
    automatic = replace(contracts, admin=5)
    yield 'combined', automatic
    yield 'measured_ci_proxy', replace(automatic, worker_ci=40, gate_ci=40)
    yield 'no_worker_repairs', replace(automatic, retry_workers=0)
    yield 'no_repairs', replace(automatic, retry_workers=0, retry_gate=0)
    yield 'no_reserve_or_repairs', replace(automatic, retry_workers=0, retry_gate=0, reserve=0)
    yield 'continuous', replace(automatic, staffed=168)
    yield 'expanded_pools', replace(automatic, staffed=168, runner_budget=130, calls=6200, scratch=186)
    yield 'stretch', replace(automatic, staffed=168, runner_budget=121, calls=5725, scratch=172,
                             minutes_per_hour=30, retry_workers=100, retry_gate=50)


def inventory(groups):
    shared = Counter()
    seen = {BRIDGE}
    gates = work = span = owner_sets = 0
    for rows, gate in groups:
        if len(rows) > 20 or any(set(r['inputs']) - seen for r in rows):
            raise ValueError(f'Missing predecessors or excessive width at {gate["id"]}')
        seen.update(r['id'] for r in rows)
        seen.add(gate['id'])
        scope = set()
        for row in rows:
            for p in row['scope']:
                if any(p == q or p.startswith(q + '/') or q.startswith(p + '/') for q in scope):
                    raise ValueError(f'Conflicting paths at {row["id"]}')
                scope.add(p)
        extra = set(gate['scope']) - scope - {'docs/reports/' + gate['id']}
        shared.update(extra)
        owner_sets += bool(extra)
        work += sum(r['hours'] for r in rows)
        span += max(r['hours'] for r in rows)
        gates += gate['hours']
    return dict(worker_effort_h=work, worker_path_h=span, gate_path_h=gates,
                sets_with_shared_files=owner_sets, shared_reservations=shared.total(),
                distinct_shared_files=len(shared), busiest=shared.most_common(4))


def reviewer_sweep(groups, s):
    # Fixed roles per set. Keep at least one author, at most 20 reviewers.
    counts = {r: prefix(groups, replace(s, reviewers=r))['core']
              for r in range(1, min(21, s.agents))}
    best = max(counts.values())
    return dict(core=best, reviewers=[r for r in counts if counts[r] == best])


def report(groups):
    results = {}
    for agents in TEAMS:
        scenarios = dict(variants(agents))
        combined = scenarios['combined']
        results[agents] = dict(
            lanes=[combined.writers, combined.reviewers, combined.runners],
            core={k: prefix(groups, s)['core'] for k, s in scenarios.items()},
            combined=prefix(groups, combined), demand=needs(groups, combined),
            reviewer_sweep=reviewer_sweep(groups, combined),
            stretch=prefix(groups, scenarios['stretch']), stretch_demand=needs(groups, scenarios['stretch']))
    with (HERE / 'legacy/transition.csv').open() as source:
        workers = [r for r in csv.DictReader(source) if r['execution_batch'] == '11'
                   and r['kind'] == 'worker']
    return dict(
        planning_only=True, schedule=inventory(groups),
        old_expected=forecast(groups, 'expected')[:2],
        set11_decisions=Counter(r['decision'] for r in workers),
        set11_returns=Counter(pr.split('=')[-1] for r in workers for pr in r['snapshot_pr155'].split()),
        agents=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Compare with the committed scenario results')
    args = parser.parse_args()
    output = json.dumps(report(list(chain())), indent=2) + '\n'
    if args.check:
        if (HERE / 'operating.json').read_text() != output:
            parser.error('Scenario output changed. Inspect registry and assumptions.')
        print('Operating scenarios reproduced')
    else:
        print(output, end='')
