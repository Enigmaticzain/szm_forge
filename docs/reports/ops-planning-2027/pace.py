"""Read-only sensitivity analysis on the annual registry. Never infers live acceptance."""
import argparse
from collections import defaultdict
import json

from pathlib import Path

from capacity import SCENARIOS

REGISTRY = Path(__file__).resolve().parents[3] / 'agent_plans/annual/registry.jsonl'
BRIDGE = '57B.001'


def chain():
    rows = []
    previous = BRIDGE
    for line in REGISTRY.read_text().splitlines():
        entry = json.loads(line)
        if 'B.' not in entry['id']:
            if entry['inputs'][0] != previous:
                raise ValueError(f'Invalid bridge for {entry["id"]}')
            rows.append(entry)
        else:
            if not rows or [r['id'] for r in rows] != entry['inputs']:
                raise ValueError('Run annual verify to diagnose incomplete gates')
            yield rows, entry
            previous, rows = entry['id'], []
    if rows or previous != '599B.001':
        raise ValueError('Incomplete year')


def elapsed_hours(rows, gate, width):
    # No overlap between a gate and its own workers or the next batch.
    waves = (rows[i:i+width] for i in range(0, len(rows), width))
    return sum(max(r['hours'] for r in wave) for wave in waves) + gate['hours']


def forecast(groups, scenario, after=BRIDGE, elapsed=0, recent=None, laptop=True):
    width, _, _, hours, reviewers, review, ci, run, api, calls, gb, size, loss = SCENARIOS[scenario]
    keys = [BRIDGE]+[g['id'] for _, g in groups]
    if after not in keys or not 0 <= elapsed <= 52:
        raise ValueError('Use the last accepted B gate and elapsed weeks from 0 to 52')
    start = keys.index(after)
    base = sum(len(rows) for rows, g in groups[:start] if g['phase'] != 11)
    if recent is not None and (len(recent) != min(elapsed, 4) or not recent or
                               min(recent) < 0 or sum(recent)>base):
        raise ValueError('Supply up to four completed weeks consistent with accepted core workers')
    # A pooled quota is optimistic about bursts. Charge integration as a reviewable record.
    quota = min(reviewers*hours/review, ci/run, api/calls, gb/size)
    left = 52-elapsed
    clock = records = core = 0
    last = after
    for rows, gate in groups[start:]:
        if not laptop and any('LAPTOP' in r['environment'] for r in [*rows, gate]):
            return last, base+core, 'device unavailable at '+gate['id']
        clock += elapsed_hours(rows, gate, width)
        records += len(rows)+1
        added = len(rows) if gate['phase'] != 11 else 0
        limits = {'serial work and gates':clock/hours/(1-loss),
                  'pooled quotas':records/quota/(1-loss)}
        if recent is not None and core+added:
            limits['observed pace'] = ((core+added)*len(recent)/sum(recent)
                                       if sum(recent) else float('inf'))
        bound = max(limits, key=limits.get)
        if limits[bound] > left:
            return last, base+core, bound+' before '+gate['id']
        last = gate['id']
        core += added
    return last, base+core, 'through final gate under assumptions'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--after', default=BRIDGE)
    parser.add_argument('--elapsed-weeks', type=int, default=0)
    parser.add_argument('--recent', type=int, nargs='+')
    parser.add_argument('--no-laptop', action='store_true')
    args = parser.parse_args()
    groups = list(chain())
    weeks = defaultdict(int)
    for rows, gate in groups:
        weeks[gate['week']] += elapsed_hours(rows, gate, 20)
    print('Scenario only. Assume accepted bridge. No claim, acceptance or dispatch.')
    print('Whole year at 20 lanes before losses', sum(weeks.values()), 'hours, weekly range',
          min(weeks.values()), max(weeks.values()))
    for name in SCENARIOS:
        try:
            last, core, reason = forecast(groups, name, args.after, args.elapsed_weeks,
                                          args.recent, not args.no_laptop)
        except ValueError as error:
            parser.error(str(error))
        print(name, last, core, 'cumulative core workers,', reason)


if __name__ == '__main__':
    main()
