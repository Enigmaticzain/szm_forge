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
