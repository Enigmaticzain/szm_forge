"""Resolve exact reference locations and teaching steps. Never fetch a supplier file."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

import register
from index import Index, annual, ensure, semantics

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import current


def resolve(library, data, hosts, name):
    """Join the separate owner registry to each effective choice, including overrides."""
    case = data['cases'][name]
    workers = library.cases[name]
    first = workers[0]
    text = first['selection']['text']
    sources = case['matrix']['implementations'].split()
    ensure(set(re.findall(r'SRC-\d{4}', text)) == set(sources), 'Unmapped source in ' + name)
    if case['planning_status']=='held':
        ensure(not sources and 'Do not use' in text, 'Lost hold ' + name)
    if name=='W37-11':
        ensure('EXP-0251' in text and 'Inertia.mo' in text and 'EXP-0117' not in text
               and 'Reject zero inertia' in text, 'Wrong rotational comparator')
    choices = {}
    for key in sources:
        record = data['records'][key]
        original = record['evidence']
        options = [case[k] for k in ('module','receipt') if k in case and case[k]['repository_id']==key]
        selected = next((t for t in options+[original] if t['source'] in text and t['symbol'] in text), None)
        ensure(selected and original['license'] in text and original['commercial'] in text,
               'Wrong term, symbol or file in ' + name + ' ' + key)
        if 'legacy' in selected:
            ensure(re.fullmatch(r'[0-9a-f]{40}',selected['version'])
                   and re.fullmatch(r'[0-9a-f]{40}',selected['blob'])
                   and selected['version'] in selected['terms']
                   and selected['record']['source']['url']==selected['source'], 'Review legacy pin ' + key)
        else:
            register.require_pin(dict(selected, terms=selected.get('terms', original['terms'])))
        choices[key] = {k:selected[k] for k in ('version','source','symbol','blob')}
        choices[key].update(tests=selected.get('tests'),terms=selected.get('terms',original['terms']),actions=record['actions'])
    comparison = semantics.decision(first)['comparison_pin']
    if comparison:
        item = data['records'][comparison]['evidence']
        pin = item['pin']
        ensure(name in item['comparisons'] and pin['symbol']
               and '/blob/'+pin['revision']+'/'+pin['file'] in pin['url']
               and pin['blob']==pin['inspection']['git_blob'] and item['insufficient_for']
               and item['alternative'], 'Reconcile comparison ' + name)
    local = {}
    stages = {}
    for worker in workers:
        key = worker['id']
        guide = library.guides['forge-'+worker['track']]
        ensure(worker['selection']==first['selection'] and guide['step'] and guide['recovery']
               and worker['negative'] and guide['path'] in annual.worker(worker), 'Incomplete stage ' + key)
        stages[key] = dict(guide=guide['path'], step=guide['step'], reject=worker['negative'])
        for ref in (worker['anchor'],worker['adapter']):
            if ref in local:
                continue
            path, symbol = ref.split(':')
            for label, rev in hosts['revisions'].items():
                ensure(symbol in current.symbols(rev,path), 'Unresolved '+ref+' on '+label)
            local[ref] = hosts['files'][path]
    return dict(case=name, status=case['planning_status'], local=local, stages=stages,
                upstream=choices, comparison=pin if comparison else None,
                caution='Location only. Independently validate against the issued product. No rights granted.')


def run(key=None):
    hosts = current.inventory()
    ensure(hosts==json.loads((HERE.parent/'current.json').read_text()), 'Changed Forge hosts')
    library = Index()
    data = register.build()
    ensure(register.snapshot(data)==json.loads(register.SNAPSHOT.read_text()), 'Unreviewed register')
    if key:
        return resolve(library,data,hosts,library.workers.get(key,key)) | dict(revisions=hosts['revisions'])
    totals = Counter()
    for name in library.cases:
        row = resolve(library,data,hosts,name)
        totals.update(cases=1, workers=len(row['stages']), research_locations=len(row['upstream']),
                      annual_comparisons=int(bool(row['comparison'])), without_research_source=int(not row['upstream']))
    return dict(totals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    option = parser.add_mutually_exclusive_group(required=True)
    option.add_argument('--case')
    option.add_argument('--check',action='store_true')
    args = parser.parse_args()
    result = run(args.case)
    if args.check:
        ensure(result==json.loads((HERE/'locations.json').read_text()), 'Recheck annual selections')
    print(json.dumps(result, indent=2, ensure_ascii=False))
