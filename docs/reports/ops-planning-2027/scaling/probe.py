"""Measure one read-only history request. Retain no reviewer, branch or CI payloads."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from scripts import annual_index as idx, annual_runtime as rt

if __name__ == '__main__':
    pulls = json.loads((HERE.parent/'legacy/dec27.json').read_text())['pulls']
    numbers = sorted(map(int, pulls))[-idx.WIDTH:]
    start = monotonic()
    raw = subprocess.check_output(['gh','api','graphql','-f','query='+idx.query(rt.REPO,numbers)],timeout=45)
    data = json.loads(raw)
    if data.get('errors'):
        raise ValueError('Incomplete GitHub response')
    repo = data['data']['repository']
    if not all(repo['p'+str(n)]['number']==n for n in numbers):
        raise ValueError('Incomplete sample')
    print(json.dumps(dict(main=repo['ref']['target']['oid'], sample=numbers, seconds=round(monotonic()-start,4),
                          points=data['data']['rateLimit']['cost'], bytes=len(raw), requests=1,
                          observed_utc=datetime.now(timezone.utc).isoformat(timespec='seconds')), indent=2))
