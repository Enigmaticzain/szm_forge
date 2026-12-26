"""Offline cross-check of the frozen audit after fetching the two PR objects."""
import json
from datetime import date
from pathlib import Path
from subprocess import check_output
import sys

from capacity import schedule

root = Path(__file__).resolve().parent
progress = json.loads((root / 'progress.json').read_text())
github = json.loads((root / 'github.json').read_text())
assert github['main'] == progress['base']
for n, head in progress['heads'].items():
    assert github['pulls'][n]['head'] == head
assert github['pulls']['154']['branch'] == github['pulls']['155']['base']
path = 'docs/reports/ops-readiness-2027-continuation/set11_reconciliation.json'
old = json.loads(check_output(['git', 'show', progress['heads']['155'] + ':' + path]))
numbers = set()
for entries in old['assignments'].values():
    for entry in entries:
        pr = github['pulls'][str(entry['number'])]
        assert pr['state'] == 'open' and pr['head'] == entry['head']
        numbers.add(entry['number'])
assert len(numbers) == 25
assert check_output([sys.executable, '-B', 'audit.py'], cwd=root/'legacy') == (root/'legacy/transition.csv').read_bytes()
sources = json.loads((root/'research/inventory.json').read_text())
assert len(sources) == 75 and sum(bool(s['weight_file_size']) for s in sources.values()) == 8
assert check_output([sys.executable, '-B', 'capacity.py'], cwd=root) == (root/'weeks.csv').read_bytes()
weeks = list(schedule([]))
assert [str(weeks[i-1][1]) for i in (1,13,26,39,52)] == [
    '2027-01-01','2027-03-26','2027-06-25','2027-09-24','2027-12-24']
assert weeks[-1][2] == date(2027,12,30) and sum(w[3] for w in weeks) == 10400
assert list(schedule([150,10,20,30,40]))[5][-1] == 25
assert list(schedule([0]))[1][-1] == 0
assert all(row[-1] is None for row in schedule([200]*52))
for bad in ([-1], [0]*53):
    try:
        list(schedule(bad))
    except ValueError:
        continue
    raise AssertionError(bad)
print('Frozen audit, calendar and reforecast checks passed')

# Check the stricter forecast against actual gate widths, durations and holds.
from pace import chain, elapsed_hours, forecast

groups = list(chain())
assert sum(elapsed_hours(rows, gate, 20) for rows, gate in groups) == 4976
for mode, pair in [('optimistic', ('307B.001', 4700)), ('expected', ('254B.001', 3660)),
                   ('constrained', ('151B.001', 1640))]:
    assert forecast(groups, mode)[:2] == pair
    assert forecast(groups, mode, laptop=False)[:2] == ('107B.001', 800)
assert forecast(groups, 'expected', '77B.001', 4, [40,40,60,60])[:2] == ('200B.001', 2600)
assert forecast(groups, 'expected', '77B.001', 8, [0]*4)[:2] == ('77B.001', 200)
assert forecast(groups, 'expected', '599B.001', 52, [0]*4)[:2] == ('599B.001', 10400)
for inputs in [('77.001', 1, [20]), ('77B.001', 1, [201]), ('57B.001', 0, [-1])]:
    try:
        forecast(groups, 'expected', *inputs)
    except ValueError:
        continue
    raise AssertionError(inputs)
print('Gate durations, capacity limits, accepted prefix, failed device and stale input controls passed')
