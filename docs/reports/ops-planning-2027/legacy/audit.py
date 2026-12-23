"""Emit the historical migration ledger to stdout from the original control tree."""
import collections
import csv
import re
import subprocess
import sys
from pathlib import Path

import io
import tarfile
import tempfile

REPO = Path(__file__).resolve().parents[4]
CONTROL = 'd460619d3b59452c34334a6e7846a3cb313b80fb'
# Run the frozen parser on its matching frozen inputs even after planner upgrades.
snapshot_dir = tempfile.TemporaryDirectory()
ROOT = Path(snapshot_dir.name)
archive = subprocess.check_output(['git','archive', CONTROL, 'scripts', 'agent_plans',
    'docs/engineering/reviews', 'docs/reports/10B.001', 'docs/engineering/REUSE.md',
    '.agents/skills', '.claude/skills'], cwd=REPO)
with tarfile.open(fileobj=io.BytesIO(archive)) as files:
    files.extractall(ROOT, filter='data')
sys.path.insert(0, str(ROOT / 'scripts'))
import plan

jobs, record = plan.load()
batches = plan.cycle.execution_batches(jobs)
reviews = {}
for path in sorted((ROOT / 'docs/engineering/reviews').glob('*.md')):
    for number, line in enumerate(path.read_text().splitlines(), 1):
        for key in set(re.findall(r'(?<![\d.])\d+B?\.\d{3}(?!\d)', line)):
            reviews.setdefault(key, []).append(f'{path.name}:{number}')

import json
snapshot = json.loads(subprocess.check_output([
    'git','show','3b01700acc9011ff5fc75ecf3849823bdae68638:docs/reports/ops-readiness-2027-continuation/set11_reconciliation.json'
], cwd=REPO))['assignments']
if set(snapshot) != set(batches[11]):
    raise ValueError('Incomplete Set 11 map')
rows = []
decisions = collections.Counter()
for stage in range(1, max(batches)+1):
    workers = plan.set_keys(stage, jobs)
    for key in workers + ([f'{stage}B.001'] if stage in batches else []):
        job = jobs.get(key)
        path = 'agent_plans/' + (job.path if job else plan.cycle.card_path(stage))
        evidence = list(reviews.get(key, []))
        if key in record['accepted']:
            action = 'preserve'
            evidence.insert(0, 'record.json#/accepted/' + key)
        elif stage <= 9:
            action = 'reconcile'
        elif stage == 10:
            action = 'transfer'
            evidence.append('docs/reports/10B.001/progress.md')
        elif stage == 11:
            action = 'resume' if job else 'combine'
        else:
            action = 'retain'
        candidates = snapshot.get(key, [])
        if action == 'resume':
            if len(candidates) > 1:
                action = 'resolve duplicates'
            elif not candidates:
                action = 'recover'
        decisions[action] += 1
        rows.append([key, stage, 'worker' if job else 'integration', action, path,
                     ' '.join(job.inputs if job else workers), ' '.join(evidence),
                     ' '.join(f"#{x['number']}@{x['head']}={x['status']}" for x in candidates)])

cards = {str(p.relative_to(ROOT)) for p in (ROOT / 'agent_plans/sets').rglob('*.md')}
if (len(jobs),len(batches),max(batches),max(map(len,batches.values())),plan.cycle.MAX_PARALLEL,
    len(record['baseline']),len(rows),len(set(r[0] for r in rows))) != (252,48,57,24,24,14,300,300):
    raise ValueError('Unexpected population or concurrency')
for n in range(58,68):
    alias = 'agent_plans/' + plan.cycle.card_path(n)
    if 'Retired integration alias' not in (ROOT / alias).read_text():
        raise ValueError(alias)
    cards.remove(alias)
if len(cards) != len(rows) or cards != {r[4] for r in rows}:
    print(len(cards),list(cards ^ {r[4] for r in rows})[:8],file=sys.stderr)
    raise ValueError('Missing or unaccounted card')
print(dict(decisions), file=sys.stderr)
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['id','execution_batch','kind','decision','card','inputs','review_mentions','snapshot_pr155'])
writer.writerows(rows)
