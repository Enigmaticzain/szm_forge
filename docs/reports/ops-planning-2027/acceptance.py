"""Check the 2027 evidence index offline. Never execute commands from the report.

Run at the repository root with --show 42.A to inspect a single requirement.
The cited commands reproduce the currently available evidence. Each acceptance
test describes the standard for review, including any work that remains.
"""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
import shlex

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASELINE = '534e4340d0a28c7eef06442cd15be605967133e0'
GAPS = {'planning implementation', 'historical execution', 'external authorization',
        'hardware', 'engineering uncertainty', 'future product work'}
FIELDS = {'id', 'original_requirement', 'current_implementation', 'actual_evidence',
          'reproduction_command', 'remaining_gap', 'gap_class', 'responsible_role',
          'corrective_action', 'acceptance_test', 'current_status'}


def unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f'Duplicate JSON key {name}')
        result[name] = value
    return result


def read():
    return json.loads((HERE / 'acceptance.json').read_text(encoding='utf-8'),
                      object_pairs_hook=unique)


def originals(directive):
    """Extract verbatim, including numbering. A change to either list needs review."""
    expected = {}
    for section, keys in [(41, [str(n) for n in range(1, 44)]),
                          (42, list('ABCDEFGHIJKLMNOPQRST'))]:
        matches = re.findall(rf'^## {section}\. .*?\n(.*?)(?=^## \d+\.)',
                             directive, re.MULTILINE | re.DOTALL)
        if len(matches) != 1:
            raise ValueError(f'Missing or repeated directive section {section}')
        lines = re.findall(r'^\w+\. .+$', matches[0], re.MULTILINE)
        if [line.split('.', 1)[0] for line in lines] != keys:
            raise ValueError(f'Directive section {section} numbering changed')
        for key, line in zip(keys, lines, strict=True):
            expected[f'{section}.{key}'] = line
    return expected


def check_text(value, field):
    if (not isinstance(value, str) or not value.strip() or not value.isprintable()
            or value.strip().casefold() in {'todo', 'tbd', 'none', 'n/a', 'unknown', '-'}):
        raise ValueError(f'Invalid {field}')


def check_test(name):
    """Resolve a test statically without importing code from an evidence file."""
    module, *target = name.split('.')
    path = ROOT / 'scripts' / f'{module}.py'
    if not path.is_file():
        return False
    body = ast.parse(path.read_text(encoding='utf-8')).body
    return any((not target or target == [cls.name, fn.name])
               for cls in body if isinstance(cls, ast.ClassDef)
               for fn in cls.body if isinstance(fn, ast.FunctionDef)
               and fn.name.startswith('test_'))


def check_command(command, evidence, ids):
    # Documentary evidence must point to exactly the cited text. Python commands
    # are restricted to offline checks and read-only lookups from the repo root.
    if command == shlex.join(['grep', '-nF', '--', evidence['excerpt'], evidence['path']]):
        return True
    if not command.startswith('python3 -B '):
        return False
    operation = command.removeprefix('python3 -B ')
    test = re.fullmatch(r'-m unittest scripts\.(test_\w+(?:\.\w+\.test_\w+)?)', operation)
    if test:
        return check_test(test[1])
    if operation.startswith('scripts/plan.py --annual '):
        args = operation.removeprefix('scripts/plan.py --annual ')
        if args in {'verify', 'operate'}:
            return True
        lookup = re.fullmatch(r'(?:inspect|prompt) (\d+B?\.\d{3})', args)
        return lookup is not None and lookup[1] in ids
    scripts = {
        'docs/reports/ops-planning-2027/scaling/compare.py --check',
        'docs/reports/ops-planning-2027/scaling/optimize.py --check',
        'docs/reports/ops-planning-2027/replacement/skills.py --check',
        'docs/reports/ops-planning-2027/replacement/cold.py --check',
        'docs/reports/ops-planning-2027/replacement/briefs.py --check',
        'docs/reports/ops-planning-2027/reconstruction/resolve.py --check',
        'docs/reports/ops-planning-2027/reconstruction/register.py --check',
        'docs/reports/ops-planning-2027/legacy/receiving.py',
        'docs/reports/ops-planning-2027/current.py --check',
        'scripts/annual_transition.py',
        'docs/reports/ops-planning-2027/reconstruction/index.py --check',
        'docs/reports/ops-planning-2027/reconstruction/test_index.py',
        'docs/reports/ops-planning-2027/test_acceptance.py AcceptanceTests.test_rehearsal_chain',
        'docs/reports/ops-planning-2027/pilot/rehearse.py',
        'docs/reports/ops-planning-2027/pilot/suspension/test_suspension.py',
        'docs/reports/ops-planning-2027/scheduling/model.py --check',
    }
    return operation in scripts and (ROOT / operation.split()[0]).is_file()


def validate(data, directive):
    expected = originals(directive)
    if (not isinstance(data, dict) or set(data) != {'version', 'reviewed_baseline', 'scope', 'rows'}
            or type(data['version']) is not int or data['version'] != 1
            or data['reviewed_baseline'] != BASELINE
            or not isinstance(data['scope'], str) or not data['scope'].startswith('Planning evidence only.')):
        raise ValueError('Invalid planning matrix header')
    rows = data['rows']
    if (not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows)
            or [row.get('id') for row in rows] != list(expected)):
        raise ValueError('Expected 43 deliverables and 20 acceptance requirements in directive order')
    with (ROOT / 'agent_plans/annual/registry.jsonl').open(encoding='utf-8') as stream:
        ids = {json.loads(line)['id'] for line in stream}
    for row in rows:
        key = row['id']
        if set(row) != FIELDS or row['original_requirement'] != expected[key]:
            raise ValueError(f'{key} missing fields or altered original requirement')
        status = row['current_status']
        if status == 'documented':
            if row['remaining_gap'] is not None or row['gap_class'] is not None:
                raise ValueError(f'{key} unresolved gap marked documented')
        elif status in ('partial', 'blocked'):
            check_text(row['remaining_gap'], f'{key} remaining gap')
            if not isinstance(row['gap_class'], str) or row['gap_class'] not in GAPS:
                raise ValueError(f'{key} unclassified gap')
        else:
            raise ValueError(f'{key} invalid status')
        for field in FIELDS - {'actual_evidence', 'remaining_gap', 'gap_class'}:
            check_text(row[field], f'{key} {field}')
        evidence = row['actual_evidence']
        if not isinstance(evidence, dict) or set(evidence) != {'path', 'excerpt', 'observation'}:
            raise ValueError(f'{key} malformed evidence')
        for field, value in evidence.items():
            check_text(value, f'{key} evidence {field}')
        path = (ROOT / evidence['path']).resolve()
        if (not path.is_relative_to(ROOT) or path.relative_to(ROOT).as_posix() != evidence['path']
                or not path.is_file() or path in {HERE / 'acceptance.json', HERE / 'DIRECTIVE.md'}):
            raise ValueError(f'{key} invalid evidence path')
        if evidence['excerpt'] not in path.read_text(encoding='utf-8'):
            raise ValueError(f'{key} stale evidence excerpt')
        if not check_command(row['reproduction_command'], evidence, ids):
            raise ValueError(f'{key} invalid reproduction command')
    return {row['id']: row for row in rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--show', metavar='ID', help='Print a row, for example 41.1 or 42.A')
    args = parser.parse_args()
    try:
        matrix = validate(read(), (HERE / 'DIRECTIVE.md').read_text(encoding='utf-8'))
    except (ValueError, OSError, SyntaxError) as error:
        parser.error(str(error))
    if args.show:
        if args.show not in matrix:
            parser.error(f'Unknown requirement {args.show}')
        print(json.dumps(matrix[args.show], indent=2, ensure_ascii=False))
    else:
        print(json.dumps({
            'planning_evidence_only': True,
            'requirements': len(matrix),
            'status': Counter(row['current_status'] for row in matrix.values()),
            'gaps': Counter(row['gap_class'] for row in matrix.values() if row['gap_class']),
        }, indent=2))


if __name__ == '__main__':
    main()
