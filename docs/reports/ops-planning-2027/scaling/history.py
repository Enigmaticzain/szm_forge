"""Read-only legacy history survey. No production journal, claims or acceptance."""
import argparse
from contextlib import closing
from copy import deepcopy
from datetime import datetime, timezone
from functools import partial
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from scripts import annual_index as index, annual_transition as legacy, returns
from scripts.annual_index import require

MAIN = legacy.CONTROL
START = 'd460619d3b59452c34334a6e7846a3cb313b80fb'
SAMPLE = [186, 187, 191, 217, 223, 224]


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, timeout=30).decode().strip()


def survey():
    """Select first-parent merges with numbered task returns in the recorded inventory."""
    inventory = legacy.read(legacy.HERE / 'dec27.json')
    grafts = Path(git('rev-parse', '--path-format=absolute', '--git-path', 'info/grafts'))
    require(inventory['main'] == MAIN and git('rev-parse', '--is-shallow-repository') == 'false'
            and not git('replace', '-l') and not grafts.exists(), 'Require the original full history')
    chain = git('log', '--reverse', '--first-parent', '--format=%H %s', START + '..' + MAIN)
    rows = []
    for line in chain.splitlines():
        match = re.match(r'([a-f0-9]{40}) Merge pull request #(\d+) from ', line)
        require(match, 'Reconcile first-parent history')
        sha, n = match.groups()
        if n in inventory['reports']:
            pr = inventory['pulls'][n]
            require(pr['merged_at'] and pr['state'] == 'closed' and pr['target'] == 'main',
                    f'Reconcile recorded PR #{n}')
            rows.append(dict(number=int(n), receiving=sha, pull=pr, report=inventory['reports'][n]))
    require([r['number'] for r in rows] == SAMPLE, 'Reconcile legacy sample')
    return rows


def capture(rows):
    """Query GitHub once and retain only matched identities, counts and digests."""
    stats = dict(bytes=0)

    def api(*args):
        raw = subprocess.check_output(['gh', 'api', *args], cwd=ROOT, timeout=45)
        stats['bytes'] += len(raw)
        return json.loads(raw, object_pairs_hook=returns.unique)

    start = monotonic()
    observed = list(index.fresh(returns.REPO, MAIN, SAMPLE, api, stats))
    stats.update(seconds=round(monotonic()-start, 5), utc=datetime.now(timezone.utc).isoformat(),
                 main=MAIN, repository=returns.REPO, rows=[])
    for row, (pr, rights) in zip(rows, observed, strict=True):
        saved = row['pull']
        title = returns.TITLE.match(pr['title'])
        head = pr['commits']['nodes'][0]['commit']
        merge = pr['mergeCommit']
        require(pr['number'] == row['number'] and title and title[1] == saved['task']
                and pr['headRepository']['nameWithOwner'] == returns.REPO
                and pr['state'] == 'MERGED' and pr['isDraft'] == saved['draft']
                and pr['headRefName'] == saved['branch'] and merge['oid'] == row['receiving']
                and pr['headRefOid'] == saved['head'] == head['oid'], 'GitHub identity drift')
        counts = [len(c['statusCheckRollup']['contexts']['nodes'])
                  if c['statusCheckRollup'] else None for c in (head, merge)]
        stats['rows'].append(dict(number=pr['number'], task=title[1], head=head['oid'],
                                  receiving=merge['oid'], head_and_merge_contexts=counts,
                                  latest_opinions=len(pr['latestOpinionatedReviews']['nodes']),
                                  evidence_sha256=index.digest([pr, rights])))
    return stats


def verify(tools, row):
    """Check identity and return integrity. Working reports stay working."""
    pr, report, observation = row['pull'], row['report'], row['github']
    task, head, receiving = pr['task'], pr['head'], row['receiving']
    require((row['number'], task, head, receiving) ==
            tuple(observation[k] for k in ('number', 'task', 'head', 'receiving')),
            'Changed GitHub identity')
    parents = git('show', '-s', '--format=%P', receiving).split()
    require(len(parents) == 2 and parents[1] == head, 'Unexpected second parent')
    path = str(tools.path(task))
    blob = report['return_blob']
    for ref in (head, receiving):
        require(git('ls-tree', ref, '--', path) == f'100644 blob {blob}\t{path}',
                'Changed return blob')
    data = tools.validate(tools.parse(git('cat-file', 'blob', blob)), task)
    require(all(data[k] == report[k] for k in ('status', 'base', 'tested'))
            and data['owner'] == report['reported_owner'], 'Changed return summary')
    tools.verify_git(data, head, cwd=ROOT)
    brief = git('show', f"{MAIN}:agent_plans/sets/{task.split('.')[0]}/{task}.md")
    tools.coverage(data, tools.requirements(task, brief))


def witnesses(row):
    return dict(receiving=row['receiving'], inventory=index.digest(row['pull']),
                report=index.digest(row['report']), github=index.digest(row['github']))


def exercise(tools, folder, rows):
    trials = {}
    start = monotonic()
    for row in rows:
        verify(tools, row)
    trials['exhaustive'] = dict(seconds=round(monotonic()-start, 5), checked=len(rows))
    expected = [(r['pull']['task'], witnesses(r)) for r in rows]

    def run(name, sample, checks, *, denial=None, rebuild=False, path=folder):
        calls = []

        def replay(row):
            calls.append(row['number'])
            verify(tools, row)

        def observe(stats):
            for row in sample:
                yield index.Batch(row['pull']['task'], 1, witnesses(row), partial(replay, row))

        start = monotonic()
        try:
            stats = index.refresh(path, MAIN, observe, rebuild=rebuild)
        except ValueError as error:
            if not denial or str(error) != denial:
                raise
            stats = index.audit(path, 1)[0]['stats']
            require(stats['invalidated'] == len(rows)-2 and stats['reused'] == 2,
                    'Wrong denied suffix')
            stats['reason'] = denial
        else:
            require(not denial and stats['checked'] == len(checks)
                    and stats['reused'] == len(sample)-len(checks), 'Unexpected replay result')
        elapsed = round(monotonic()-start, 5)
        require(calls == checks, 'Unexpected deep checks')
        with closing(sqlite3.connect((path/'history.sqlite').as_uri()+'?mode=ro', uri=True)) as db:
            actual = [(key, json.loads(raw)) for key, raw in db.execute(
                'SELECT gate, inputs FROM verified ORDER BY position')]
        require(actual == expected[:2 if denial else len(sample)], 'Index differs from exhaustive pass')
        trials[name] = dict(seconds=elapsed, **stats)

    run('cold', rows, SAMPLE)
    run('warm', rows, [])
    run('rebuild', rows, SAMPLE, rebuild=True)
    run('prefix', rows[:3], SAMPLE[:3], path=folder/'growing')
    run('append', rows, SAMPLE[3:], path=folder/'growing')
    for name, field, message, calls in (
            ('swapped_blob', ('report', 'return_blob'), 'Changed return blob', SAMPLE[2:3]),
            ('moved_head', ('github', 'head'), 'Changed GitHub identity', SAMPLE[2:3]),
            ('rewritten_merge', ('receiving',), 'Published receiving history rewritten', [])):
        changed = deepcopy(rows)
        if len(field) == 2:
            changed[2][field[0]][field[1]] = rows[3][field[0]][field[1]]
        else:
            changed[2][field[0]] = rows[3][field[0]]
        run(name, changed, calls, denial=message)
        run(name+'_recovery', rows, SAMPLE[2:])
    return dict(witness_sha256=index.digest(expected), trials=trials,
                journal_bytes=(folder/'history.sqlite').stat().st_size)


def stable(result):
    """The host and SQLite build affect durations and database size."""
    return dict(main=result['main'], sample=result['sample'], witness=result['witness_sha256'],
                trials={k: {f: v for f, v in trial.items() if f != 'seconds'}
                        for k, trial in result['trials'].items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--github', action='store_true', help='Print a new read-only GitHub sample only')
    mode.add_argument('--check', action='store_true', help='Compare offline with the recorded decisions')
    args = parser.parse_args()
    rows = survey()
    if args.github:
        return capture(rows)
    remote = legacy.read(HERE/'history_github.json')
    require(remote['main'] == MAIN and remote['repository'] == returns.REPO
            and remote['observed'] == len(rows), 'Reconcile recorded sample')
    for row, evidence in zip(rows, remote['rows'], strict=True):
        row['github'] = evidence
    with TemporaryDirectory() as tmp, legacy.current_tools() as tools:
        result = dict(main=MAIN, sample=SAMPLE, **exercise(tools.returns, Path(tmp), rows))
    if args.check:
        require(stable(result) == stable(legacy.read(HERE/'history.json')), 'Historical replay drift')
    return result


if __name__ == '__main__':
    print(json.dumps(main(), indent=2))
