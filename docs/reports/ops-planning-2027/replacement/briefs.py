"""Consume the committed annual library and its linked protocols without importing the compiler."""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[4]
PREFIX = 'agent_plans/annual/'


def require(ok, issue):
    if not ok:
        raise ValueError(issue)


def library():
    rev = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    paths = ['library', 'registry.jsonl', 'protocol.txt', 'integration.txt']
    raw = subprocess.check_output(['git', '--no-lazy-fetch', '--no-replace-objects', 'archive',
                                   rev, '--', *(PREFIX + name for name in paths)], cwd=ROOT)
    with tarfile.open(fileobj=BytesIO(raw)) as archive:
        files = {m.name.removeprefix(PREFIX): archive.extractfile(m).read().decode('utf-8')
                 for m in archive if m.isfile()}
    return rev, files


def worker(row, section):
    key = row['id']
    blocks = section.strip().split('\n\n')

    def field(name):
        prefix = '**' + name + '** '
        hits = [b[len(prefix):].strip() for b in blocks if b.startswith(prefix)]
        require(len(hits) == 1 and hits[0], f'{key} missing {name}')
        return hits[0]

    require(section.startswith(key + ' · ') and row['environment'] in blocks[1]
            and row['requirement'] in blocks[1], f'{key} heading')
    inputs = field('Inputs').split(', ')
    scope = field('Scope')
    require(inputs and inputs == row['inputs'], f'{key} dependencies')
    require(scope == ' · '.join(f'`{p}`' for p in row['scope']), f'{key} scope')
    index = blocks.index('**Scope** ' + scope)
    action = blocks[index+1].strip() if index + 1 < len(blocks) else ''
    require(action and not action.startswith('**'), f'{key} missing action')
    return dict(id=key, inputs=inputs, scope=row['scope'], adapter=field('Adapter'), action=action,
                evidence=field('Stage evidence'), expected=field('Prove'), failure=field('Challenge'))


def gate(row, section, matrix, protocol):
    key = row['id']
    require(section.startswith(f"Integration\n\n{key} · {row['environment']} · ")
            and '[integration protocol](../integration.txt)' in section
            and f'--annual prompt {key}`' in section, f'{key} gate instructions')
    require(row['inputs'] and row['inputs'] == [item['id'] for item in matrix], f'{key} inputs')
    require('docs/reports/' + key in row['scope'], f'{key} scope')
    require('replay every matrix row on the same candidate' in protocol
            and 'Preserve the original ID through repair and review' in protocol
            and 'For a failed check return the smallest counterexample' in protocol,
            f'{key} replay and recovery')
    require(all(item.get('expected') and item.get('failure') and item.get('evidence')
                for item in matrix), f'{key} incomplete matrix')
    return dict(id=key, inputs=row['inputs'], scope=row['scope'], action=section,
                replay=matrix, integration=protocol)


def recovery(header, protocol):
    require('[Shared requirements](../protocol.txt)' in header and '## Entry and recovery' in protocol
            and 'repair on the same ID' in protocol and 'resume the first unverified check' in protocol
            and 'Preserve existing branches and evidence' in protocol, 'Missing recovery route')
    return protocol


def reject(function, *args):
    try:
        function(*args)
    except ValueError:
        return 1
    raise ValueError(f'{function.__name__} accepted a missing field')


def check(files, show=None):
    records = [json.loads(line) for line in files['registry.jsonl'].splitlines()]
    by_id = {r['id']: r for r in records}
    require(len(records) == len(by_id) == 10980, 'Missing or duplicate ID')
    protocol = files['protocol.txt']
    integration = files['integration.txt']
    counts = Counter()
    refused = 0
    seen = set()
    selected = None
    for n in range(68, 600):
        page = f'library/{n}.md'
        header, *sections, tail = files[page].split('\n## ')
        gate_id = f'{n}B.001'
        entry = '57B.001' if n == 68 else f'{n-1}B.001'
        require(f'**Entry** {entry} · **Integration** [{gate_id}](#integration)' in header,
                f'{page} entry')
        shared = recovery(header, protocol)
        refused += reject(recovery, header, protocol.replace('resume the first unverified check', ''))
        matrix = []
        for i, section in enumerate(sections, 1):
            key = f'{n}.{i:03}'
            row = by_id[key]
            item = worker(row, section)
            require(row['page'] == page and item['inputs'][0] == entry
                    and 'docs/reports/' + key in item['scope'], f'{key} lineage')
            if row['phase'] >= 10:
                require(item['scope'] == ['docs/reports/' + key], f'{key} report only')
            for name in ('Inputs', 'Scope', 'Stage evidence', 'Prove', 'Challenge'):
                damaged = re.sub(r'^\*\*' + name + r'\*\* .*$', '', section, flags=re.M)
                refused += reject(worker, row, damaged)
            refused += reject(worker, row, section.replace(item['action'], ''))
            matrix.append(item)
            counts['monthly' if row['phase'] == 11 else 'core'] += 1
            if show == key:
                selected = dict(**item, header=header, recovery=shared)
            seen.add(key)
        row = by_id[gate_id]
        require(row['page'] == page, gate_id)
        item = gate(row, tail, matrix, integration)
        for field in ('inputs', 'scope'):
            refused += reject(gate, dict(row, **{field: []}), tail, matrix, integration)
        for field in ('expected', 'failure', 'evidence'):
            damaged = [dict(matrix[0], **{field: ''}), *matrix[1:]]
            refused += reject(gate, row, tail, damaged, integration)
        for phrase in ('replay every matrix row on the same candidate',
                       'Preserve the original ID through repair and review'):
            refused += reject(gate, row, tail, matrix, integration.replace(phrase, ''))
        if show == gate_id:
            selected = dict(**item, header=header, recovery=shared)
        seen.add(gate_id)
        counts['gates'] += 1
    require(seen == by_id.keys() and counts == dict(core=10400, monthly=48, gates=532),
            'Reconcile coverage')
    if show is not None:
        require(selected, 'Unknown assignment')
        return selected
    return dict(**counts, assignments=len(seen), missing_fields_rejected=refused)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--show', metavar='ID')
    args = parser.parse_args()
    revision, data = library()
    print(json.dumps(dict(head=revision, **check(data, args.show)), ensure_ascii=False, indent=2))
