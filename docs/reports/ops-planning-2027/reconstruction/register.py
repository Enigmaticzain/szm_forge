"""Rebuild a read-only annual technical and rights intake from pinned local evidence."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import index
from index import ensure

REV = '694cb7d66c16deac635892aa600bacf23070368e'
SNAPSHOT = index.HERE / 'intake.json'
ACTIONS = ('view', 'download', 'modify', 'local use', 'commercial use',
           'redistribute', 'export', 'convert', 'train', 'derived dataset')
FILES = ('registry/design', 'registry/numerics', 'registry/tooling', 'registry/expansion',
         'trials/discovery/src', 'trials/early/src', 'trials/geometry/src',
         'trials/lineage/src', 'trials/rotation/src', 'trials/thermal/src')
DATA = ('registry/resources', 'trials/assets/datasets', 'trials/early/external',
        'trials/supplier/datasets')


def read(path):
    return subprocess.check_output(
        ['git', '--no-lazy-fetch', '--no-replace-objects', 'cat-file', 'blob',
         REV + ':docs/engineering/research/' + path], cwd=index.ROOT)


def load(name):
    return json.loads(read(name + '.json'))


def require_pin(item):
    version = item['version']
    ensure(re.fullmatch('[a-f0-9]{40}', version) and re.fullmatch('[a-f0-9]{40}', item['blob'])
           and all('/blob/' + version + '/' in item[k] for k in ('source', 'terms', 'tests'))
           and item['symbol'], 'Unbound file or test ' + item['source'])


def implementations(manifest):
    result = {}
    for path in FILES:
        for item in load(path):
            require_pin(item)
            key = item['id']
            if key == 'SRC-0202' and path == 'registry/numerics':
                # Earlier SciPy revision stays in the annual U070 record.
                continue
            ensure(key not in result and all(item[k] == v for k, v in manifest['sources'][key].items()),
                   'Review changed implementation ' + key)
            result[key] = dict(item, evidence_path=path + '.json')
    old = load('manifest')['records']
    for row in load('registry/legacy'):
        key = row['id']
        original = old[row['legacy']]
        source, terms = original['source'], original['license']
        entry = manifest['sources'][key]
        ensure(key not in result and manifest['aliases'][row['legacy']] == key
               and entry['source'] == source['url'] and entry['symbol'] == source['symbol']
               and entry['license'] == terms['id'] and entry['commercial'] == row['commercial'],
               'Different legacy record ' + key)
        version = source['url'].split('/blob/')[1].split('/')[0]
        ensure(version in terms['url'], 'Different legacy terms ' + key)
        result[key] = dict(row, **{k: v for k, v in entry.items() if k not in row},
                           version=version, blob=source['git_blob'], terms=terms['url'],
                           obligations=terms['conditions'], record=original,
                           evidence_path='registry/legacy.json + manifest.json')
    ensure(len(result) == 65 and result.keys() == manifest['sources'].keys(), 'Source inventory drift')
    return result


def held_record(kind, evidence):
    incompatible = evidence.get('commercial') == 'incompatible'
    return dict(kind=kind, evidence=evidence, cases=[],
                actions={op: 'incompatible' if incompatible and op == 'commercial use'
                         else 'hold' for op in ACTIONS})


def materials(library):
    result = {}
    for key, item in library.sources.items():
        pin = item['pin']
        ensure(pin['permission'].startswith('research only') and pin['matches']
               and pin['inspection']['git_blob'] == pin['blob'], 'Unreviewed annual pin ' + key)
        result[key] = held_record('annual file', item)
    for path in DATA:
        for item in load(path):
            key = item['id']
            if key.startswith('DAT-'):
                ensure(key not in result and item['rights'], 'Ambiguous dataset ' + key)
                result[key] = held_record('dataset', dict(item, evidence_path=path + '.json'))
    ensure({k for k in result if k.startswith('DAT-')} ==
           {f'DAT-{i:04}' for i in range(1, 21)}, 'Missing dataset')
    historic = {r['research_id']: r for r in library.leads.values()}
    screens = load('registry/screens')
    for item in load('registry/leads'):
        key = item['id']
        if key in historic:
            lead = historic.pop(key)
            ensure(item['origin'] == 'PR120 line ' + str(lead['line'])
                   and item['revision'] == lead['revision']
                   and item['commercial'] == lead['research_commercial']
                   and item['terms_reported'] == lead['reported_terms'], 'Lead changed ' + key)
            item['annual_inventory'] = lead
        if key in screens:
            screen = screens.pop(key)
            ensure(screen['revision'] == item['revision'], 'Stale screen ' + key)
            item['screen'] = screen
        # Some leads subsequently received a separate implementation review.
        name = 'lead/' + key
        ensure(name not in result, 'Duplicate lead ' + key)
        result[name] = held_record('discovery', item)
    ensure(not historic and not screens and len(result) == 242, 'Discovery coverage changed')
    return result


def missing(row):
    """Presence of a review field proves neither adequacy nor current authorization."""
    evidence = row['evidence']
    detail = {**evidence.get('record', {}), **evidence.get('screen', {}),
              **evidence.get('historical_assessment', {}), **evidence.get('pin', {}), **evidence}
    fields = ('docs', 'tests', 'symbol', 'hardware', 'dependencies', 'install', 'maintenance',
              'risks', 'license', 'terms', 'obligations', 'limits', 'alternatives',
              'integration', 'verified', 'method')
    # Compare only explicit review fields. A reported license or model size alone is insufficient.
    aliases = {'obligations': 'rights', 'limits': 'insufficient_for', 'alternatives': 'alternative',
               'verified': 'accessed', 'method': 'compare_only'}
    gaps = [key for key in fields if not (detail.get(key) or detail.get(aliases.get(key)))]
    if not row['cases']:
        gaps.append('direct annual selection')
    return gaps


def build():
    ensure(index.handoff.RESEARCH_HEAD == REV, 'Review new research before intake')
    library = index.Index(history=True)
    manifest = load('planning-interface/EXPANDED_RESEARCH_MANIFEST')
    rows = list(csv.DictReader(read('planning-interface/coverage.csv').decode().splitlines()))
    ensure(len(rows) == len(library.cases) == 1040 and {r['case'] for r in rows} == library.cases.keys(),
           'Incomplete annual crosswalk')
    records = materials(library)
    for key, item in implementations(manifest).items():
        records[key] = held_record('implementation', item)
    science = load('trials/discovery/science')
    cases = {}
    for row in rows:
        name = row['case']
        workers = library.cases[name]
        first = workers[0]
        ids = row['implementations'].split()
        status = first['selection']['status']
        ensure(first['pins'] == row['planning_pins'].split() and first['title'] == row['title']
               and [row['first_worker'], row['last_worker']] == [first['id'], workers[-1]['id']]
               and len(workers) == 10, 'Different annual target ' + name)
        ensure((status == 'held') == (name in index.handoff.HELD)
               and (status != 'held' or not (ids or row['experiments'])), 'Held source ' + name)
        case = dict(matrix=row, workers=[w['id'] for w in workers], planning_status=status,
                    earlier_hold=index.semantics.decision(first)['quarantine'],
                    intended_check=first['method'], expected=first['target'], reject=first['negative'])
        for key in ids + first['pins']:
            records[key]['cases'].append(name)
        for field, collection in [('module', manifest['annual_modules']), ('receipt', science['cases'])]:
            if name in collection:
                evidence = collection.pop(name)
                key = evidence['repository_id']
                source = records[key]['evidence']
                ensure(key in ids and source['version'] == evidence['version']
                       and source['source'].split('/blob/')[0] == evidence['source'].split('/blob/')[0],
                       'Wrong benchmark repository ' + name)
                require_pin(dict(evidence, terms=evidence.get('terms', source['terms'])))
                case[field] = evidence
        cases[name] = case
    ensure(not manifest['annual_modules'] and not science['cases'], 'Orphan module or receipt')
    for row in records.values():
        row['missing_review_fields'] = missing(row)
    return dict(research_revision=REV, science_run=science, records=records, cases=cases)


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def snapshot(data):
    records, cases = data['records'], data['cases']
    for key, row in records.items():
        ensure(row['actions'] == held_record(row['kind'], row['evidence'])['actions'],
               'Unreviewed permission ' + key)
    return dict(revision=data['research_revision'], sha256=digest(data),
                records=Counter(r['kind'] for r in records.values()),
                missing_fields=Counter(k for r in records.values() for k in r['missing_review_fields']),
                decisions=Counter(v for r in records.values() for v in r['actions'].values()),
                actions=list(ACTIONS), planning_status=Counter(r['planning_status'] for r in cases.values()),
                modules=sum('module' in r for r in cases.values()),
                measured_comparisons=sum('receipt' in r for r in cases.values()),
                earlier_holds=sum(bool(r['earlier_hold']) for r in cases.values()),
                incompatible=sorted(k for k, r in records.items() if 'incompatible' in r['actions'].values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    option = parser.add_mutually_exclusive_group(required=True)
    for flag in ('check', 'snapshot', 'export'):
        option.add_argument('--' + flag, action='store_true')
    option.add_argument('--record')
    option.add_argument('--case')
    args = parser.parse_args()
    data = build()
    summary = snapshot(data)
    if args.snapshot:
        output = summary
    else:
        ensure(summary == json.loads(SNAPSHOT.read_text()), 'Review changed evidence and holds')
        if args.check:
            print('307 evidence records, 3,070 action decisions, 1,040 cases. Zero new grants.')
            return
        if args.record is not None:
            output = data['records'][args.record]
        elif args.case is not None:
            output = data['cases'][args.case]
        else:
            output = data
    print(json.dumps(output, indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == '__main__':
    main()
