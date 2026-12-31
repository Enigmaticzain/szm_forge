"""Compare resource reservation policies for one active set. No dispatch or live access."""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from math import ceil
import json

from compare import HERE, check, idx, model, schedule, verify_git, verify_load

old = model.old
SAMPLE = json.loads((HERE / 'probe.json').read_text())
TRANSFER = json.loads((HERE / 'transfer.json').read_text())['sets'][-1]
REBUILD = TRANSFER['history']['rebuild']['seconds'] / TRANSFER['history']['rebuild']['checked']


@dataclass(frozen=True)
class Policy:
    inflight: int = 3
    page_seconds: float = SAMPLE['seconds']
    permission_seconds: float = 0.25
    gate_separate: bool = False
    backups: int = 0
    duplicate_boards: bool = False
    interruption_interval: int = 0

    def __post_init__(self):
        if (type(self.inflight) is not int or not 1 <= self.inflight <= 3 or
                min(self.page_seconds, self.permission_seconds, self.backups, self.interruption_interval) < 0):
            raise ValueError('Invalid history assumptions')


def reads(prior, passes, identities, policy):
    """A new observation per action. Parallel pages never reduce calls or rights checks."""
    if min(prior, passes) < 0 or identities < 1:
        raise ValueError('Invalid history assumptions')
    pages = ceil(prior / idx.WIDTH)
    rights = min(prior, identities)
    seconds = (ceil(pages / policy.inflight) * policy.page_seconds +
               rights * policy.permission_seconds)
    return Counter(calls=(pages + rights) * passes, pages=pages * passes,
                   rights=rights * passes, observations=passes, history_s=seconds * passes)


def parts(rows, gate, service, cost, policy, prior, workers, number):
    """Charge original queue work at its actual barrier, without crossing into another set."""
    retries = tuple(i for i in range(len(rows)) if service.retry_workers and
                    (workers + i + 1) % service.retry_workers == 0)
    scale = service.minutes_per_hour if gate['phase'] < 10 else 60
    duration, waits = model.pipeline(tuple(r['hours'] * scale for r in rows), retries, service)
    n = len(rows) + len(retries)
    attempts = 1 + int(bool(cost['failed']))
    identities = service.reviewers + policy.backups
    worker = Counter(runner=n * service.worker_ci, scratch=n * old.SIZE, calls=n * old.CALLS,
                     reviewer=n * service.review, worker_retries=len(retries),
                     test_wait=waits['test'], review_wait=waits['review'], pipeline_s=duration * 60)
    combined = Counter({key: cost[key] - worker[key] for key in
                        ('runner', 'scratch', 'calls', 'reviewer', 'owner', 'core', 'cases', 'releases')})
    combined.update(gate_retries=attempts - 1, gate_s=(cost['combined'] + cost['failed']) * 60)
    worker.update(reads(prior, n, identities, policy))
    combined.update(reads(prior, 2 * attempts, identities, policy))
    if gate['dates'][0] == '2027-12-31':
        combined.update(reads(prior + len(rows) + 1, 1, identities, policy))
    if policy.duplicate_boards:
        # Use the same excess clients per wave as the recorded contention exercise.
        waves = ceil(len(rows) / service.writers)
        redundant = (service.agents + 1) * waves - len(rows)
        worker.update(reads(prior, redundant, identities, policy))
        worker.update(redundant=redundant)
    if policy.interruption_interval and number % policy.interruption_interval == 0:
        # One disputed observation and one independent restart after resolution.
        # Assume a full invalidation. An unresolved dispute stops all dependent work.
        worker.update(reads(prior, 2, identities, policy))
        worker.update(recovered=1, rebuilt=prior, recovery_s=3600 + prior * REBUILD)
    return worker, combined


def forecast(groups, service, policy, *, weeks=52):
    """Reserve either a whole group or workers then B. Credit only after receiving checks."""
    limits = old.limits(service)
    pools = ('runner', 'scratch', 'calls')
    window = limits['clock'] * 60
    week, clock, prior, workers, idle = 1, 0, 0, 0, 0
    spent, accepted = Counter(), Counter()
    by_week = [0] * weeks
    last = old.BRIDGE
    for number, ((rows, gate), (_, cost)) in enumerate(
            zip(groups, old.demand(groups, service), strict=True), 1):
        work, integration = parts(rows, gate, service, cost, policy, prior, workers, number)
        final = gate['dates'][0] == '2027-12-31'
        stages = [work, integration] if policy.gate_separate else [work + integration]
        for stage in stages:
            if any(stage[k] > limits[k] for k in pools):
                break
            if clock >= window or any(spent[k] + stage[k] > limits[k] for k in pools):
                idle += window - clock
                week, clock, spent = week + 1, 0, Counter()
            spent.update(stage)
            elapsed = sum(stage[k] for k in ('pipeline_s', 'gate_s', 'history_s', 'recovery_s'))
            if final and stage['gate_s']:
                closing = integration['gate_s'] + integration['history_s']
                if closing > 24 * 3600:
                    break
                elapsed -= closing
            clock += elapsed
            while clock > window:
                week, clock, spent = week + 1, clock - window, Counter()
            if week > weeks:
                break
        else:
            by_week[week-1] += integration['core']
            accepted.update(work)
            accepted.update(integration)
            workers += len(rows)
            prior += len(rows) + 1
            last = gate['id']
            continue
        break
    return dict(last=last, core=accepted['core'], weekly=round(accepted['core'] / weeks, 2),
                completions=by_week, cases=accepted['cases'], releases=accepted['releases'],
                worker_retries=accepted['worker_retries'], gate_retries=accepted['gate_retries'],
                calls=accepted['calls'], pages=accepted['pages'], permissions=accepted['rights'],
                recoveries=accepted['recovered'], rebuilt=accepted['rebuilt'],
                quota_idle_h=round(idle / 3600, 2),
                hours={k: round(accepted[k] / 60, 2) for k in
                       ('runner', 'reviewer', 'owner', 'test_wait', 'review_wait')} |
                      {k[:-2]: round(accepted[k] / 3600, 2) for k in
                       ('history_s', 'recovery_s', 'gate_s', 'pipeline_s')})


def sweep(groups, service, policy, historic_minimum):
    """Sizing a new team cannot remove approvers from existing history."""
    counts = {}
    for r in range(1, min(21, service.agents)):
        assumed = replace(policy, backups=max(0, historic_minimum - r))
        counts[str(r)] = forecast(groups, replace(service, reviewers=r), assumed)['core']
    best = max(counts.values())
    return dict(core=best, weekly=round(best / 52, 2), counts=counts,
                ties=[int(r) for r, count in counts.items() if count == best])


def scenario(groups, n):
    track = json.loads((HERE / f'{n}.json').read_text())
    verify_load(track, n)
    reviewers = schedule.pools(n)[1]
    fast = replace(dict(old.variants(n))['combined'], reviewers=reviewers)
    base = replace(fast, minutes_per_hour=60, worker_ci=45, admin=15)
    serial = Policy(inflight=1, permission_seconds=0)
    reference = forecast(groups, base, serial)
    previous = json.loads((HERE / 'comparison.json').read_text())['annual_teams'][str(n)]
    check(all(reference[k] == v for k, v in previous['indexed_original_serial'].items()),
          'Baseline disagrees with independent serial forecast')
    standard = Policy()
    split = replace(standard, gate_separate=True)
    all_attempts = sum((n + 1) * ceil(len(rows) / base.writers) - len(rows) for rows, _ in groups)
    check(all_attempts == track['claims']['refused'] + track['claims']['early_gate_refused'],
          'Duplicate load changed')
    variants = {
        'old_serial': (base, serial),
        'serial': (base, replace(standard, inflight=1)),
        'parallel': (base, standard),
        'separate_gate': (base, split),
        'duplicate_boards': (base, replace(split, duplicate_boards=True)),
        'interrupted': (base, replace(split, interruption_interval=10)),
        'rotating_reviewers': (base, replace(split, backups=20)),
        'twice_latency': (base, replace(split, page_seconds=2*SAMPLE['seconds'], permission_seconds=.5)),
        'four_runners': (replace(base, runners=4), split),
        'ci_40_minutes': (replace(base, worker_ci=40, gate_ci=40), split),
        'double_retries': (replace(base, retry_workers=5, retry_gate=10), split),
        'half_quota': (replace(base, calls=base.calls//2), split),
        'double_quota': (replace(base, calls=2*base.calls), split),
        'faster_service': (fast, split),
    }
    results = {name: forecast(groups, service, policy) for name, (service, policy) in variants.items()}
    check(all(results['separate_gate'][k] == v for k, v in
              project_baseline(groups, base, results['separate_gate']['last']).items()),
          'Reservation changes cannot remove any required checks or retries')
    return dict(writers=base.writers, reviewers=reviewers, redundant_events=all_attempts,
                core={k: v['core'] for k, v in results.items()},
                new_roster=sweep(groups, base, split, 0),
                retained_approvers=sweep(groups, base, split, reviewers),
                split=results['separate_gate'], interrupted=results['interrupted'])


def project_baseline(groups, service, last):
    """Independently count service and observation calls through the resulting gate."""
    previous = workers = pages = rights = services = 0
    for i, (rows, gate) in enumerate(groups, 1):
        workers += len(rows)
        retry = (workers // service.retry_workers -
                 (workers - len(rows)) // service.retry_workers) if service.retry_workers else 0
        repeated = int(bool(service.retry_gate and i % service.retry_gate == 0))
        observations = len(rows) + retry + 2 + 2 * repeated
        services += len(rows) + retry + 2 + repeated
        pages += observations * ceil(previous / idx.WIDTH)
        rights += observations * min(previous, service.reviewers)
        previous += len(rows) + 1
        if gate['dates'][0] == '2027-12-31':
            pages += ceil(previous / idx.WIDTH)
            rights += min(previous, service.reviewers)
        if gate['id'] == last:
            return dict(calls=services * old.CALLS + pages + rights, permissions=rights, pages=pages)
    raise ValueError('Missing completed gate')


def calculate():
    groups = list(old.chain())
    verify_git('transfer.json')
    check(SAMPLE['seconds'] > 0 and len(SAMPLE['sample']) == idx.WIDTH and SAMPLE['requests'] == 1,
          'Unexpected history sample')
    return dict(projection_only=True, seconds_per_page=SAMPLE['seconds'],
                teams={str(n): scenario(groups, n) for n in old.TEAMS})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    result = calculate()
    if args.check:
        check(result == json.loads((HERE / 'operating.json').read_text()), 'Inspect changed costs')
        print('Reproduced four serial baselines and reservation sensitivities')
    else:
        print(json.dumps(result, indent=2))
