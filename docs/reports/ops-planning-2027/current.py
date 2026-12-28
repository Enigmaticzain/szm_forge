"""Compare source and defect coverage against immutable products without executing them."""
import argparse
import ast
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0,str(ROOT))
from scripts import annual, annual_transition as legacy

REVISIONS = dict(baseline=annual.handoff.BASELINE, issued=legacy.latest()['working_products']['12'],
                 main=legacy.CONTROL, candidate='20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98')


@lru_cache(maxsize=None)
def read(rev,path):
    return subprocess.check_output(['git','--no-lazy-fetch','--no-replace-objects','show',rev+':'+path],
                                   cwd=ROOT,timeout=30)


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


@lru_cache(maxsize=None)
def symbols(rev,path):
    text = read(rev,path).decode()
    if path.endswith('.py'):
        return {node.name for node in ast.walk(ast.parse(text))
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}
    text = re.sub(r'//[^\n]*|/\*.*?\*/','',text,flags=re.S)
    return set(re.findall(r'\b\w+::(\w+)\s*\([^;{}]*\)\s*(?:const\s*)?\{',text))


def inventory():
    groups = list(annual.generate())
    refs = {r[k] for group in groups for r in group for k in ('anchor','adapter') if k in r}
    paths = {ref.split(':')[0] for ref in refs}
    tests = {annual.semantics.regression(g[-1]) for g in groups}
    files = {}
    for path in sorted(paths | tests):
        files[path] = {}
        for label,rev in REVISIONS.items():
            found = symbols(rev,path)
            expected = {ref.split(':')[1] for ref in refs if ref.startswith(path+':')}
            require(expected<=found and (path not in tests or any(k.startswith('test_') for k in found)),
                    f'Reconcile {path} at {rev}')
            files[path][label]=sha256(read(rev,path)).hexdigest()
    weeks = {}
    for group in groups:
        row = group[0]
        if row['phase']!=1:
            continue
        w = row['week']
        path = row['anchor'].split(':')[0]
        changed = files[path]['baseline']!=files[path]['main']
        weeks[str(w)] = dict(domain=row['domain'],scope=row['demo'],entry=row['anchor'],
            adapters=sorted({r['adapter'] for r in group[:-1]}),regression=annual.semantics.regression(row),
            boundary=row['reason'],baseline_changed=changed,
            current='source changed, requalify' if changed else 'source identical, runtime unverified',
            target='M6 static benchmark only' if w==14 else 'M5 independent replay',
            example=row['requirement'],expected=row['target'],adverse=row['negative'])
    require(len(weeks)==52 and len(refs)==46 and len(tests)==27,'Review changed host inventory')
    replay = annual.defect_replays((ROOT/'docs/engineering/annual/DEFECTS.md').read_text())
    main = read(legacy.CONTROL,'docs/engineering/DEFECTS.md').decode()
    ids = re.findall(r'^## (F\d+) ',main,re.M)
    require(len(ids)==38 and len(set(ids))==38,'Triage additional main findings')
    results = {}
    assignments = {r['id']:r for group in groups for r in group}
    for key,controls in replay.items():
        r = assignments[key]
        for case,label,test in controls:
            require(case==r['requirement'] and r['phase']==10 and test in r['action'],
                    'Reconcile historical regression '+label)
            item = dict(assignee=key,gate=f"{r['set']}B.001",case=case,test=test,
                        disposition='retain and replay, no repair credit')
            if label in ids:
                block = main.split('## '+label+' ',1)[1].split('\n## ',1)[0].strip()
                item.update(main_title=block.splitlines()[0],main_section_sha256=sha256(block.encode()).hexdigest())
            results[label]=item
    require(set(ids)<=results.keys() and len(results)==48,'Unassigned issue')
    return dict(revisions=REVISIONS,source_definitions=len(refs),regression_modules=len(tests),
                changed_hosts=sorted(p for p in paths if files[p]['main']!=files[p]['baseline']),
                weeks=weeks,findings=results,files=files)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    result=inventory()
    if args.check:
        require(json.loads((HERE/'current.json').read_text())==result,'Review changed current inventory')
        print('52 weeks, 46 definitions, 27 regressions and 48 replay assignments verified at source level')
    else:
        print(json.dumps(result,indent=2,ensure_ascii=False))
