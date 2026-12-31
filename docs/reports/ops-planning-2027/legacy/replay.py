"""Replay the pinned #155 classifier on committed Set 11 returns, including closed PRs."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CONTROL = '3b01700acc9011ff5fc75ecf3849823bdae68638'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def load_control(directory):
    # Extract only the reviewed #155 validator, dispatcher and Set 11 briefs.
    # Never put worker code or a worker checkout on the import path.
    for name in ['scripts/returns.py', 'scripts/dispatch.py'] + [
            f'agent_plans/sets/11/11.{n:03d}.md' for n in range(1, 25)]:
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git('show', CONTROL + ':' + name))
    sys.path.insert(0, str(directory / 'scripts'))
    import dispatch
    return dispatch


def inspect(dispatch, key, pr, main):
    returns = dispatch.returns
    head = pr['head']
    file = str(returns.path(key))
    raw = git('show', f'{head}:{file}')
    row = returns.validate(returns.parse(raw), key)
    returns.verify_git(row, head, ROOT)
    returns.require('ownership' not in row, 'Recheck the protected submission ledger')
    request = returns.PullRequest(pr['number'], head, '', pr['branch'], returns.REPO, 'main',
                                  pr['draft'], f'[{key}] replay')
    # Supply the original return bytes in place of the GitHub contents response.
    response = subprocess.CompletedProcess([], 0, stdout=raw)
    with patch.object(dispatch, 'subprocess') as api:
        api.run.return_value = response
        state = dispatch.remote_status((key, head, dispatch.SOURCE), {}, request, ROOT)
    changed = git('diff', '--no-renames', '--name-only', '-z', f'{main}...{head}', '--')
    files = sorted(p for p in changed.decode().split('\0') if p and not p.startswith(f'docs/reports/{key}/'))
    return dict(base=row['base'], tested=row['tested'], status=row['status'], pr155_dispatch=str(state),
                reported_owner=row['owner'], pending_review=returns.pending_review(row),
                return_blob=git('rev-parse', f'{head}:{file}').decode().strip(), product_files=files)


def main():
    data = json.loads((HERE / 'set11.json').read_bytes())
    frozen = json.loads((HERE / 'current.json').read_bytes())
    heads = {p['head'] for p in data['submissions']} | {CONTROL, frozen['alternate']['head']}
    missing = [sha for sha in sorted(heads) if subprocess.run(
        ['git', 'cat-file', '-e', sha + '^{commit}'], cwd=ROOT, capture_output=True).returncode]
    if missing:
        raise SystemExit('Fetch missing objects first\ngit fetch --no-tags --no-write-fetch-head '
                         '--refmap= origin ' + ' '.join(missing))
    with TemporaryDirectory() as folder:
        dispatch = load_control(Path(folder))
        for pr in data['submissions']:
            expected = inspect(dispatch, pr['task'], pr, frozen['main'])
            for field, value in expected.items():
                if pr[field] != value:
                    raise SystemExit(f"Reconcile #{pr['number']} {field}")
        for item in data['alternates']:
            path = dispatch.returns.path(item['task'])
            row = dispatch.returns.validate(dispatch.returns.parse(git('show', f"{item['head']}:{path}")), item['task'])
            dispatch.returns.verify_git(row, item['head'], ROOT)
            if any(row[k] != item[k] for k in ('base', 'tested', 'status')):
                raise SystemExit(f"Reconcile {item['branch']}")
    print(f"Verified {len(data['submissions'])} PR returns and {len(data['alternates'])} alternate branches")


if __name__ == '__main__':
    main()
