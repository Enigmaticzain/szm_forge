"""Read the pinned worker returns using Git objects. Print a fresh capture only on request."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts import annual_transition as audit


def reports(pulls, jobs):
    with audit.current_tools() as dispatcher:
        return inspect(pulls, jobs, dispatcher.returns)


def inspect(pulls, jobs, validator):
    batches = audit.cycle.execution_batches(jobs)
    keys = set(audit.cycle.batch_ids(batches))
    for n, workers in batches.items():
        if n > 10:
            keys.update(workers)
    tracked = {num: pr for num, pr in pulls.items() if pr['task'] in keys}
    heads = sorted({p['head'] for p in tracked.values()})
    missing = [sha for sha in heads if not audit.plan.git_ok('cat-file', '-e', sha + '^{commit}')]
    if missing:
        raise SystemExit('Fetch missing objects first\ngit fetch --no-tags --no-write-fetch-head '
                         '--refmap= origin ' + ' '.join(missing))

    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT)

    result = {}
    for num, pr in tracked.items():
        key = pr['task']
        item = git('ls-tree', pr['head'], '--', str(audit.plan.returns.path(key)))
        if not item:
            result[num] = dict(status=None, base=None, tested=None, reported_owner=None,
                               return_blob=None, problem='Missing return.json')
            continue
        audit.require(item.startswith(b'100644 blob '), f'Non-regular checkpoint #{num}')
        blob = item.split()[2].decode()
        result[num] = audit.summary(key, git('cat-file', 'blob', blob), blob, validator)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh', action='store_true', help='Read GitHub and write a proposed inventory to stdout')
    args = parser.parse_args()
    jobs, _ = audit.plan.load()
    if args.refresh:
        recorded = {}
        snapshot = audit.remote_inventory(recorded=recorded)
        snapshot.update(audit.control_evidence(jobs, snapshot['main'], remote=snapshot, recorded=recorded))
        snapshot.update(reports=reports(snapshot['pulls'], jobs), read_utc=datetime.now(timezone.utc).isoformat())
        print(json.dumps(snapshot, indent=2, ensure_ascii=False))
    else:
        snapshot = audit.latest()
        observed = reports(snapshot['pulls'], jobs)
        audit.require(snapshot['reports'] == observed, 'Recheck worker returns at the recorded heads')
        print(f'Inspected {len(observed)} PRs including missing or incomplete returns')


if __name__ == '__main__':
    main()
