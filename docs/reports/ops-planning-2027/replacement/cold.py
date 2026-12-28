"""Rebuild the committed annual library in a disposable, offline export."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[4]
# Include the caller and regression sources the compiler checks. Exclude vendor trees.
PATHS = ('.agents', '.claude', '.gemini', '.github', 'AGENTS.md', 'SECURITY.md',
         'agent_plans', 'docs', 'scripts', 'cad_service', 'ai_service', 'tests', 'src', 'new ui/src')
OUTPUTS = ['calendar.md', 'registry.jsonl', *(f'library/{n}.md' for n in range(68, 600))]


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def hashes(folder):
    return {name: digest((folder / name).read_bytes()) for name in OUTPUTS}


def plan(tree, *args, stale=None):
    proc = subprocess.run([sys.executable, '-EsB', 'scripts/plan.py', '--annual', *args],
                          cwd=tree, text=True, capture_output=True, timeout=180)
    if stale:
        require(proc.returncode == 2 and 'Stale ' + stale in proc.stderr,
                f'Missed drift in {stale}: {proc.stdout} {proc.stderr}')
    else:
        require(proc.returncode == 0, proc.stderr)
    return proc.stdout


def board(tree):
    rows = json.loads(plan(tree, 'operate'))
    preview = json.loads(plan(tree, 'operate', '--task', '68.001'))
    require(rows['mode'] == preview['mode'] == 'disabled'
            and rows['eligible'] == preview['eligible'] == []
            and rows['active_ids'] == [] and rows['held_ids'] == ['13B.001'] and rows['current'] == '13B'
            and rows['handoffs'] == 0 and preview['annual_product_sha'] is None
            and rows['product_sha'] == '0ce7052bbedc9631c40f22b3e83373360ef70af0'
            and rows['control'] == 'ff73ca64526cb29b796ae9584efe8f7393f80638',
            'Reconcile the historical board before relying on this drill')
    job = rows['recovery']['13B.001']
    require(job['action'] == 'claimed' and job['owner']['pr_number'] == 216
            and job['existing'][0]['status'] == 'blocked' and
            [p['number'] for p in job['existing']] == [216], 'Check integration and ownership')
    return rows


def replay(tree):
    base = tree / 'agent_plans/annual'
    original = hashes(base)
    before = board(tree)
    # Discard all derived files in scratch. Do not use the existing pages as inputs.
    for name in OUTPUTS:
        (base / name).unlink()
    generated = plan(tree, 'generate').strip()
    require(hashes(base) == original, 'Clean regeneration differs from HEAD')
    for name in ('library/68.md', 'registry.jsonl'):
        with (base / name).open('ab') as f:
            f.write(b'corrupt\n')
        require(hashes(base)[name] != original[name], name)
        plan(tree, 'verify', stale=name)
        plan(tree, 'generate')
        require(hashes(base) == original, 'Incomplete recovery after ' + name)
    verified = plan(tree, 'verify').strip()
    ids = [json.loads(line)['id'] for line in (base / 'registry.jsonl').read_text().splitlines()]
    require(len(set(ids)) == len(ids) == 10980, 'Lost or duplicate IDs')
    require(board(tree) == before, 'Recovery changed decision state')
    return dict(generated=generated, verified=verified, files=len(original),
                registry_sha256=original['registry.jsonl'],
                manifest_sha256=digest(json.dumps(original, sort_keys=True).encode()),
                drift_rejected=['library/68.md', 'registry.jsonl'], active=before['active_ids'],
                mode=before['mode'], eligible=before['eligible'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true')
    mode.add_argument('--board-only', action='store_true',
                      help='Inspect the committed board without regenerating any files')
    args = parser.parse_args()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory(prefix='forge-cold-') as tree:
        with tempfile.TemporaryFile() as buf:
            subprocess.run(['git', '--no-lazy-fetch', '--no-replace-objects', 'archive', head, '--', *PATHS],
                           stdout=buf, check=True, cwd=ROOT)
            buf.seek(0)
            with tarfile.open(fileobj=buf) as archive:
                archive.extractall(tree, filter='data')
        if args.board_only:
            current = board(Path(tree))
            print(json.dumps(dict(head=head, **{k:current[k] for k in (
                'mode','current','product_sha','active_ids','held_ids','eligible','handoffs')}), indent=2))
        else:
            print(json.dumps(dict(head=head, **replay(Path(tree))), indent=2))


if __name__ == '__main__':
    main()
