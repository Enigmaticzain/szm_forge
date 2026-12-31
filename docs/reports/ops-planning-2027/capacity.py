"""Planning sensitivity only. Never dispatch or change assignment records."""
import argparse
import csv
import sys
from datetime import date, timedelta
from math import ceil, floor

# width, worker hours, integration hours, available hours, reviewers,
# review hours per card, weekly CI runner hours, runner hours per card,
# API requests available, calls per card, free GB, GB per weekly card,
# fraction of effort lost to repair and external delays
SCENARIOS = {
    'optimistic': (24, 3, 1, 48, 6, 1, 180, .5, 6000, 20, 180, .5, .10),
    'expected': (20, 4, 2, 42, 4, 1.5, 120, .75, 4000, 25, 120, .75, .20),
    'constrained': (12, 6, 3, 36, 3, 2, 80, 1, 2500, 30, 60, 1, .35),
}


def capacity(row):
    width, work, gate, hours, reviewers, review, ci, run, api, calls, gb, size, loss = row
    # Batches cannot overlap their own handoff. Pool review across lanes.
    limits = dict(waves=width * floor(hours / (work + gate)),
                  review=reviewers * hours / review, ci=ci / run,
                  api=api / calls, storage=gb / size)
    return floor(min(limits.values()) * (1 - loss)), min(limits, key=limits.get)


def schedule(actual):
    if len(actual) > 52 or any(v < 0 for v in actual):
        raise ValueError("Supply 0–52 consecutive nonnegative weekly acceptance counts")
    expected = capacity(SCENARIOS['expected'])[0]
    pace = min(expected, floor(sum(actual[-4:]) / min(len(actual), 4))) if actual else expected
    remaining = max(0, 10400 - sum(actual))
    for index in range(52):
        start = date(2027, 1, 1) + timedelta(weeks=index)
        done = index < len(actual)
        forecast = None if done else min(remaining, pace)
        if not done:
            remaining -= forecast
        yield (index + 1, start, start + timedelta(days=6), 200,
               actual[index] if done else None, forecast)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('accepted', type=int, nargs='*', help='Unique newly accepted workers by completed week')
    args = parser.parse_args()
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(('week', 'start', 'end', 'target', 'accepted', 'forecast'))
    out.writerows(schedule(args.accepted))
    for name, inputs in SCENARIOS.items():
        count, bound = capacity(inputs)
        print(name, count, count * 52, bound, 'waves required for 200',
              ceil(200 / inputs[0]), file=sys.stderr)
