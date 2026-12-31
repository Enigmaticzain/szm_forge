"""Collect evidence without running report commands or issuing work."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import tempfile
import math

if __package__:
    from . import annual_runtime as rt, annual_tools as tools, plan, returns
else:
    import annual_runtime as rt, annual_tools as tools, plan, returns


def make_check(row, params, tested, read):
    """Build the extra row against an existing tested commit in the worker checkout."""
    task = row['id']
    fields = {name: getattr(params,name) for name in
              ('mode','technology','version','entry','alternative','before','after','rejection','artifact')}
    artifact = fields['artifact']
    plan.require(re.fullmatch('[A-Za-z0-9][A-Za-z0-9._-]{0,119}',artifact), 'Use a report file basename')
    fields['blob'] = read('rev-parse', f'{tested}:docs/reports/{task}/{artifact}')
    spec = tools.criterion(row)
    check = dict(expected='[reuse] '+spec, command=params.command, result='pass',
                 observed=json.dumps(fields, ensure_ascii=False))
    # This command prepares a row. The actual return, decisions and rights are
    # checked independently on the submitted Git objects.
    data = dict(task=task,tested=tested,checks=[check],sources_and_rights=params.source,decisions=params.choice)
    tools.verify_result(data,{'[reuse]':spec},read)
    return dict(sources_and_rights=params.source,decisions=params.choice,check=check)


def summary(group, row, raw, revision, read):
    task = row['id']
    data = returns.validate(returns.parse(raw),task)
    if data['status']!='ready':
        return dict(state=data['status'],reason=data['remaining'])
    criteria = rt.criteria(group,row)
    returns.coverage(data,criteria)
    result = tools.verify_result(data,criteria,read)
    path = f"docs/reports/{task}/{result['artifact']}"
    plan.require(read('ls-tree',revision,'--',path)==f"100644 blob {result['blob']}\t{path}",
                 'Receiving evidence differs')
    plan.require(read('merge-base',data['base'],data['tested'])==data['base'],'Tested revision outside base')
    plan.require(read('merge-base',data['tested'],revision)==data['tested'],'Tested revision outside history')
    check = next(c for c in data['checks'] if c['expected'].startswith('[reuse] '))
    return dict(state='reported',tested=data['tested'],source=data['sources_and_rights'],
                decision=data['decisions'],command=check['command'],**result)


def plate_edit():
    from cad_service.documents import DocumentStore, RevisionConflict
    import cadquery as cq

    def volume(doc):
        s = doc['spec']
        return cq.Workplane('XY').box(s['length'],s['width'],s['height']).val().Volume()

    with tempfile.TemporaryDirectory() as tmp:
        store = DocumentStore(tmp)
        spec = dict(kind='box',length=100,width=60,height=6)
        saved = store.create('plate',spec,'synthetic',7800)
        key = saved['id']
        edit = store.update(key,1,spec=spec | {'height':12})
        try:
            DocumentStore(tmp).update(key,1,name='stale edit')
        except RevisionConflict:
            pass
        else:
            raise ValueError('Accepted a stale revision')
        reopened = DocumentStore(tmp).get(key)
        before, after = volume(saved), volume(reopened)
        return dict(before=before,after=after,unit='mm³',rejection='Revision 1 edit refused after saving revision 2',
                    passed=reopened==edit and reopened['revision']==2 and math.isclose(before,36000)
                    and math.isclose(after,72000))


def step_export():
    from cad_service.capability import _probe_step_round_trip, evaluate_probe_cube
    import cadquery as cq
    result = _probe_step_round_trip(cq)
    if not result['ok']:
        raise ValueError(result.get('error') or result['problems'])
    issues = evaluate_probe_cube(900,(10,10,10))
    return dict(before=result['expected_volume_mm3'],after=result['reopened_volume_mm3'],unit='mm³',
                rejection='900 mm³ check · '+' '.join(issues),passed=bool(issues))


def examples():
    """Only run local service controls from the planning checkout on explicit opt-in."""
    results = []
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    try:
        for name, fn in [('Resize a plate and reopen it',plate_edit),('Export STEP and reopen with OCP',step_export)]:
            try:
                results.append(dict(name=name,**fn()))
            except Exception as exc:
                results.append(dict(name=name,passed=False,error=f'{type(exc).__name__}: {exc}'))
    finally:
        sys.path.pop(0)
    return results


def collect(groups, with_probes=False):
    """Read a single remote-tracking snapshot. Published reports do not confer approval."""
    revision = rt.git('rev-parse','--verify','origin/main^{commit}')
    entries = rt.git('ls-tree','-r','-z',revision,'--','docs/reports')
    published = {line.split('\t',1)[1] for line in entries.split('\0') if line.startswith('100644 blob ')}
    items = [(g,r) for g in groups for r in g if str(returns.path(r['id'])) in published]
    records = {}
    for start in range(0,len(items),128):
        batch = items[start:start+128]
        blobs = returns.main_blobs(plan.ROOT,[returns.path(r['id']) for _,r in batch])
        for (group,row), raw in zip(batch,blobs,strict=True):
            key = row['id']
            try:
                plan.require(raw, 'Return disappeared')
                records[key] = summary(group,row,raw,revision,rt.git)
            except (ValueError,TypeError,KeyError,IndexError) as exc:
                records[key] = dict(state='invalid',reason=str(exc))
    plan.require(rt.git('rev-parse','origin/main')==revision, 'Main moved. Refresh results.')
    rows = []
    for group in groups:
        for row in group:
            task = row['id']
            rows.append(dict(id=task,week=row['week'],case=row.get('requirement',f"gate-{row['set']}"),
                             title=row.get('title',row['demo']),role=row['role'],kind=tools.role(row),
                             op=row['operation'],host=row['anchor'],status=row.get('selection',{}).get('status',''),
                             target=row.get('target',row['demo']),negative=row.get('negative','Replay each adverse control'),
                             **records.get(task,dict(state='planned'))))
    ops = {r['op'] for r in rows}
    return dict(main=revision, control=rt.git('rev-parse','HEAD'),
                counts=dict(Counter(r['state'] for r in rows)), assignments=rows,
                operations={k:dict(api=tools.TOOLS[k][0]+'.'+tools.TOOLS[k][1],scope=tools.TOOLS[k][2]) for k in sorted(ops)},
                probes=tools.trials(ops) if with_probes else [],
                examples=examples() if with_probes else [])


def dashboard(snapshot):
    template = (Path(__file__).resolve().parents[1]/'docs/engineering/annual/results.html').read_text(encoding='utf8')
    plan.require(template.count('__FORGE_RESULTS__')==1,'Missing results template')
    return template.replace('__FORGE_RESULTS__',json.dumps(snapshot,ensure_ascii=False,allow_nan=False,
                                                          separators=(',',':')).replace('<','\\u003c'))


def cli(argv, groups):
    p = argparse.ArgumentParser(prog='plan.py --annual '+argv[0])
    if argv[0]=='results':
        p.add_argument('--html',action='store_true')
        p.add_argument('--with-probes',action='store_true')
        args = p.parse_args(argv[1:])
        snapshot = collect(groups,args.with_probes)
        print(dashboard(snapshot) if args.html else json.dumps(snapshot,ensure_ascii=False))
        if any(not p['passed'] for p in snapshot['probes']+snapshot['examples']) or snapshot['counts'].get('invalid'):
            raise SystemExit(1)
        return
    p.add_argument('id')
    if argv[0]=='evidence':
        for name in ('mode','technology','version','entry','alternative','before','after','rejection','artifact','command','source','choice'):
            p.add_argument('--'+name,required=True)
    args = p.parse_args(argv[1:])
    rows = {r['id']:r for group in groups for r in group}
    if argv[0]=='probe' and args.id=='all':
        keys = tools.TOOLS.keys()
    else:
        plan.require(args.id in rows,'Unknown annual ID')
        row = rows[args.id]
        if argv[0]=='evidence':
            # The caller may run CONTROL/scripts/plan.py from a separate product checkout.
            root = Path(returns.git('rev-parse','--show-toplevel'))
            def read(*cmd):
                return returns.git(*cmd,cwd=root)
            tested = read('rev-parse','HEAD')
            print(json.dumps(dict(tested=tested,**make_check(row,args,tested,read)),indent=2,ensure_ascii=False))
            return
        keys = [row['operation']]
    probes = tools.trials(keys)
    print(json.dumps(dict(scope='Library examples only',probes=probes),indent=2,ensure_ascii=False))
    if any(not item['passed'] for item in probes):
        raise SystemExit(1)
