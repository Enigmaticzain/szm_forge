"""Disposable #155 transport rehearsal. No live credentials, repository writes or approval evidence."""
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from scripts import annual, annual_runtime as rt, annual_schedule, claims, plan, returns  # noqa: E402

# Only these four scoped controls run product code. All coverage rows are artificial test doubles.
CONTROLS = {
'68.003': '''
from cad_service.documents import DocumentStore
from cad_service.part_contract import definition_from_document
from tempfile import TemporaryDirectory
with TemporaryDirectory() as tmp:
    store = DocumentStore(tmp)
    doc = store.create("plate", dict(kind="box", length=100, width=60, height=6), "synthetic", 7500)
    first = definition_from_document(doc)
    edit = store.update(doc["id"], 1, density_kg_m3=7800)
    def revisions(current):
        after = definition_from_document(current, previous=first)
        return after["shapeRevision"], after["material"]["revision"]
    assert revisions(edit) == (1, 2)
    assert DocumentStore(tmp).get(doc["id"]) == edit
    print("Density edit reopened with shape 1, material 2")
''',
'68.017': '''
from verification import beam
result = beam()
assert result["fine_relative"] < .001 < result["coarse_relative"]
print("EXP-0241", result)
''',
'69.003': '''
from cad_service.documents import DocumentStore, DocumentError
from tempfile import TemporaryDirectory
with TemporaryDirectory() as tmp:
    spec = dict(kind="box", length=100, width=60, height=6)
    store = DocumentStore(tmp)
    doc = store.create("plate", spec, "synthetic", 7800)
    edit = store.update(doc["id"], 1, spec=spec | {"height": 12})
    reopened = DocumentStore(tmp)
    try:
        reopened.update(doc["id"], 1, name="late")
    except DocumentError:
        assert reopened.get(doc["id"]) == edit and edit["revision"] == 2
    else:
        raise AssertionError("Accepted stale edit")
    print("Resize survived stale revision and second read")
''',
'69.017': '''
from math import isclose
from verification import solve_cantilever_fe_static, SolveContext
from cad_service.documents import DocumentStore
from tempfile import TemporaryDirectory
with TemporaryDirectory() as tmp:
    spec = dict(kind="box", length=1000, width=20, height=40)
    store = DocumentStore(tmp)
    doc = store.create("beam", spec, "synthetic", 7800)
    outputs = []
    for revision in (1,2):
        saved = DocumentStore(tmp).get(doc["id"])
        assert saved["revision"] == revision
        inp = {name: saved["spec"][name]/1000 for name in ("length","width","height")}
        inp.update(youngs_modulus=2e11, tip_force=0., distributed_load=120., poisson_ratio=.3, element_count=16)
        value, quality, _ = solve_cantilever_fe_static(inp, SolveContext())
        assert quality.converged and all(c.passed for c in quality.conservation)
        outputs.append(value["tip_deflection"])
        if revision == 1:
            store.update(doc["id"], revision, spec=spec | {"height": 80})
    assert isclose(outputs[0], .000703125, abs_tol=1e-12)
    assert isclose(outputs[0]/outputs[1], 8, rel_tol=1e-8)
    print("Reopened CAD height doubled, solved deflections in m", outputs)
'''}


def refuse(fn, reason):
    try:
        fn()
    except ValueError as exc:
        if reason.casefold() not in str(exc).casefold():
            raise
    else:
        raise AssertionError('Unsafe acceptance of '+reason)


def confirm_history(groups, start, received, manager, results):
    """Replay the real merged-PR path, replacing hosted responses with explicit fixtures."""
    from scripts import finish
    hosted = {}

    def connection(rows):
        return dict(pageInfo={'hasNextPage':False}, nodes=rows)

    def checks(sha, merged):
        names = finish.BASE_CHECKS | rt.SECURITY | ({finish.FULL} if merged else {'required-return',rt.DEPENDENCY_CHECK})
        rows = []
        for name in sorted(names):
            run = dict(workflow={'name':finish.WORKFLOWS.get(name,'Security gate')}, event='push' if merged else 'pull_request')
            rows.append(dict(name=name,status='COMPLETED',conclusion='SUCCESS',
                             checkSuite={'branch':{'name':'main'},'workflowRun':run}))
        return dict(oid=sha, messageBody='', statusCheckRollup=dict(contexts=connection(rows)))

    # Reconstruct after process loss from first-parent commits, independent of the open PR list.
    for g,sha in zip(groups,rt.git('rev-list','--first-parent','--reverse',start+'..'+received).splitlines()):
        gate = g[-1]['id']
        saved = rt.load_at(sha,rt.bundle_path(gate))
        links = saved['workers'] | {gate:[saved['number'],rt.git('rev-parse',sha+'^2')]}
        for key,(number,tip) in links.items():
            review = dict(author={'login':'reviewer'},state='APPROVED',commit={'oid':tip})
            hosted[number] = (dict(ref={'target':{'oid':received}}),
                dict(title=f'[{key}] fixture',number=number,baseRefName='main',
                     headRef={'target':{'oid':tip}},state='MERGED',isDraft=False,headRefOid=tip,
                     headRefName='fixture/'+key, headRepository={'nameWithOwner':rt.REPO},
                     author={'login':'author'},latestOpinionatedReviews=connection([review]),
                     reviewDecision='APPROVED',reviewThreads=connection([]),
                     commits=connection([{'commit':checks(tip,False)}]),mergeCommit=checks(sha,True)),
                key,'reviewer')

    permission = dict(permission='write')

    def api(path,*args):
        if path=='graphql':
            numbers = re.findall(r'pullRequest\(number:(\d+)\)',args[1])
            repo = dict(ref={'target':{'oid':received}})
            repo.update({'p'+n:hosted[int(n)][1] for n in numbers})
            return dict(data=dict(repository=repo,rateLimit={'cost':0}))
        assert path.endswith('/collaborators/reviewer/permission')
        return permission

    def report(task, sha):
        row = returns.validate(rt.load_at(sha,returns.path(task)),task,ready=True)
        returns.coverage(row,rt.issue(next(g for g in groups if g[-1]['id']==task))[task])
        return row

    def ancestor(older,newer):
        return returns.contains(older,newer,cwd=plan.ROOT)

    with patch.object(finish,'published_replay',return_value=None,create=True), \
            patch.object(finish,'inspect',side_effect=hosted.__getitem__),patch.object(finish,'api',side_effect=api), \
            patch.object(finish,'on_main',side_effect=ancestor),patch.object(finish,'report',side_effect=report):
        number = saved['number']
        gate_pr = hosted[number][1]
        CI = gate_pr['mergeCommit']['statusCheckRollup']['contexts']['nodes'][0]
        with patch.dict(CI,conclusion='FAILURE'):
            assert finish.follow(number)[0]=='REPAIR'
        with patch.dict(gate_pr,reviewDecision='CHANGES_REQUESTED'):
            assert finish.follow(number)[0]=='REPAIR'
        start_clock = monotonic()
        reference = rt.accepted_history(groups,start,received,manager.receipts(),finish)
        timings = results['history'] = {'reference_seconds': round(monotonic()-start_clock,4)}

        def run(**kwargs):
            return rt.indexed_history(groups,start,received,manager.receipts(),finish,{},**kwargs)

        for label in ('append','warm','rebuild'):
            clock = monotonic()
            following, stats = run(rebuild=label=='rebuild')
            assert following == reference
            timings[label] = dict(seconds=round(monotonic()-clock,4), **stats)
        assert timings['warm']['checked'] == 0 and timings['append']['checked'] == 21
        assert timings['rebuild']['checked'] == len(hosted)
        with patch.dict(permission,permission='read'):
            refuse(run,'approval')
        assert run()[1]['checked']==len(hosted)
        with patch.dict(gate_pr,reviewDecision='CHANGES_REQUESTED'):
            refuse(run,'approval')
        assert run()[1]['checked']==21
        with patch.dict(gate_pr['headRef'],target={'oid':'d'*40}):
            refuse(run,'Moved branch')
        assert run()[1]['checked']==21
        with patch.dict(CI,conclusion='FAILURE'):
            refuse(run,'REPAIR')
        assert run()[1]['checked']==21
        results['controls'].append('indexed permission loss, review refusal, moved branch and failed receiving CI held')
        key = saved['gate']
        recorded = manager.receipts()
        recorded[key]['holder']='different owner'
        refuse(lambda:rt.indexed_history(groups,start,received,recorded,finish,{}),'recorded submission')
        assert run()[1]['checked']==21
        duplicate = returns.PullRequest(number+1000,'a'*40,'','other',rt.REPO,'main',False,f'[{key}] other')
        refuse(lambda:rt.indexed_history(groups,start,received,manager.receipts(),finish,{key:[duplicate]}),
               'Superseded')
        assert run()[1]['checked']==21
        # Isolate protected entry checks. Use real Git before and after the simulated boundary.
        info = {}
        policy = rt.transition.read(plan.ROOT/rt.POLICY) | dict(bridge=start)
        with patch.object(rt,'protection',return_value=received), \
                patch.object(plan,'load',return_value=({},{})),patch.object(plan,'current',return_value=(58,start)), \
                patch.object(annual,'generate',side_effect=lambda:iter(groups)), \
                patch.object(rt.transition,'published',return_value=({},{})),patch.object(rt,'verify_policy'), \
                patch.object(rt.transition,'read',return_value=policy),patch.object(rt,'activation',return_value=start), \
                patch.object(plan.ownership,'open_manager',return_value=manager), \
                patch.object(returns,'pull_requests',return_value={}):
            group, main, _, _, stages, _ = rt.resolve(report=info)
            assert group==reference and main==received and stages[group[-1]['id']]=='hold'
            assert info['accepted']['integrations']==len(hosted)//21
            assert set(k for k,v in stages.items() if v=='ready')==set(group[-1]['inputs'])
        results['controls'].append('changed receipt and superseding PR held, resolver verified one subsequent group')
        return reference


def exercise(root, tools, source, interpreter):
    # Read reviewed sources by object identity. No archive is extracted into CONTROL.
    def obj(commit, path):
        return subprocess.check_output(['git','show',commit+':'+path],cwd=source)

    def write(path, raw):
        file = root/path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(raw)

    def git(*args):
        return subprocess.check_output(['git',*args],cwd=root,text=True).strip()

    def commit(msg):
        git('add','-A')
        git('commit','-qm',msg)
        return git('rev-parse','HEAD')

    def elapsed(start):
        return round(monotonic()-start,3)

    def replay(paths, bad=False):
        result = subprocess.run([interpreter,'-B','-c',
                                 'import runpy,sys\nfor path in sys.argv[1:]: runpy.run_path(path)',*paths],
                                cwd=root, text=True, capture_output=True, timeout=90,
                                env=dict(PATH=os.environ['PATH'], HOME=str(tools), PYTHONPATH=f'{tools}:{root}',
                                         OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1'))
        if bad:
            assert result.returncode and 'AssertionError' in result.stderr, result.stderr
        elif result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip().splitlines()

    def eligible(number, *, expected):
        assert number and len(expected)==40
        return 'ELIGIBLE','TEST DOUBLE ONLY'

    def done(number, *, expected):
        return 'DONE','TEST DOUBLE ONLY'

    def observed(group):
        return rt.state(group, base, pulls, manager.active_claims(), manager.receipts(), eligible)[0]

    git('init','-q')
    assert not git('remote')
    git('config','user.email','fixture@example.invalid')
    git('config','user.name','Isolated fixture')
    materials = "data/knowledge/materials.json"
    write(materials, obj(annual.handoff.CURRENT, materials))
    verification = obj(annual.handoff.LATEST_RESEARCH, 'docs/engineering/research/trials/verification/run.py')
    (tools/'verification.py').write_bytes(verification)
    for package in ('cad_service','ai_service/solvers'):
        files = subprocess.check_output(['git','ls-tree','-r','--name-only',annual.handoff.CURRENT,package],
                                        cwd=source,text=True)
        for path in files.splitlines():
            if path.endswith('.py'):
                write(path,obj(annual.handoff.CURRENT,path))
    groups = list(annual.generate())[:3]
    policy = dict(repository=rt.REPO, enabled=True, issues={})
    for group in groups:
        raw = rt.encoded(rt.issue(group))
        name = f"{group[-1]['set']}.json"
        policy['issues'][name] = sha256(raw).hexdigest()
        write(rt.ISSUES/name,raw)
    write(rt.POLICY,rt.encoded(policy))
    start = base = commit('Simulated bridge in an isolated repository')
    log = dict(scope='Disposable transport only. Synthetic bridge, coverage, CI and approvals. No production credit.',
               ownership=rt.OWNERSHIP, product=annual.handoff.CURRENT, research=annual.handoff.LATEST_RESEARCH,
               trial_sha256=sha256(verification).hexdigest(), sets=[])
    store = claims.FileStore(tools/'ownership.json')
    manager = claims.ClaimManager(store)
    paths = []
    for i, group in enumerate(groups[:2]):
        pulls = {}
        gate = group[-1]['id']
        n = group[-1]['set']
        results = dict(batch=n, input=base, observations={}, controls=[], transport_rows=0)
        log['sets'].append(results)
        began = monotonic()
        stages = observed(group)
        for j, row in enumerate(group):
            key = row['id']
            number = 1000+n*100+j
            branch = 'fixture/'+key
            is_gate = key==gate
            if is_gate:
                integration = monotonic()
                stages = observed(group)
                assert stages[key]=='ready', stages
                assert annual_schedule.routes(group,stages)['write']==[gate]
            assert key in annual_schedule.routes(group,stages,50)['write']
            git('checkout','-q','--detach',base)
            token = rt.reserve(manager,group,key,base,pulls,stages,'fixture',branch)
            assert 'token' not in token
            session = token['session_id']
            if j==0:
                try:
                    rt.reserve(manager,group,key,base,pulls,stages,'competing',branch+'-other')
                except claims.ClaimConflict:
                    assert manager.held_here(key)==session
                    results['controls'].append('duplicate owner refused')
                else:
                    raise AssertionError('duplicate claim')
                try:
                    manager.claim('other',holder='second',branch='competing',files=[row['scope'][0]])
                except claims.ClaimConflict:
                    results['controls'].append('overlapping scope refused')
                else:
                    raise AssertionError('overlap accepted')
                previous_secret = manager.keyring.get(key, session)
                manager.transfer(key,session_id=session,to_holder='replacement',to_session_id='next-'+key)
                session = 'next-'+key
                assert manager.held_here(key)==session
                results['controls'].append('replacement acquired original branch')
            if is_gate:
                parents = []
                for worker in group[:-1]:
                    tip = pulls[worker['id']][0].head
                    parents.extend(['-p',tip])
                    for path in worker['scope']:
                        if git('ls-tree',tip,'--',path):
                            git('checkout',tip,'--',path)
                pulls[key]=[returns.PullRequest(number,base,'',branch,rt.REPO,'main',True,f'[{key}] fixture')]
                write(rt.bundle_path(key),rt.encoded(rt.bundle(group,base,pulls)))
                write(returns.path(key).with_name('fixture.txt'),b'Synthetic combined trial only. No credit.\n')
                git('add','-A')
                tested = git('commit-tree',git('write-tree'),'-p',base,*parents,'-m','Disposable combination')
                git('checkout','-q','--detach',tested)
                results['combined'] = replay(paths)
            else:
                if key in CONTROLS:
                    path = row['scope'][2]+'/'+key+'.py'
                    paths.append(path)
                    if key=='68.003':
                        write(path,CONTROLS[key].replace('current, previous=first','current').encode())
                        commit('Incorrect projection omitted prior material state')
                        replay([path],bad=True)
                        results['controls'].append('wrong revision failed, repaired on same ID')
                    write(path,CONTROLS[key].encode())
                    results['observations'][key] = replay([path])
                write(returns.path(key).with_name('fixture.txt'),b'Only tests receipt transport. No credit.\n')
                tested = commit('Synthetic fixture '+key)
            if j == 0:
                assert previous_secret
                refuse(lambda: manager.submit(key, session_id=token['session_id'], token=previous_secret,
                                               branch=branch, base=base, tested=tested, continues=lambda _: False),
                       'stale owner')
                assert key not in manager.receipts() and manager.held_here(key) == session
                results['controls'].append('former owner could not stamp after transfer')
            receipt = manager.submit(key,session_id=session,branch=branch,base=base,tested=tested,continues=lambda s:False)
            data = returns.template(key,base,tested)
            data.update({k:'Transport fixture only' for k in returns.TEXT})
            checks = returns.rows_for(rt.issue(group)[key])
            for check in checks:
                check.update(command='Synthetic fixture',observed='Shape only, no product credit',result='pass')
            criterion = next(c for c in checks if c['expected'].startswith('[reuse] '))
            evidence = returns.path(key).with_name('fixture.txt')
            criterion['observed'] = json.dumps(dict(
                mode='integration' if is_gate else 'extend', technology='Synthetic fixture', version='1',
                entry='disposable transport', alternative='synthetic comparison', before='untested fixture', after='fixture transported',
                rejection='stale input refused', artifact=evidence.name, blob=git('rev-parse',tested+':'+str(evidence))))
            results['transport_rows'] += len(checks)
            data.update(status='ready',ownership=receipt,checks=checks)
            write(returns.path(key),rt.encoded(data))
            head = commit('Synthetic receipt only')
            pr = returns.PullRequest(number,head,'',branch,rt.REPO,'main',False,f'[{key}] fixture')
            pulls[key] = [pr]
            manager.release(key,session_id=session)
            if not j:
                reject = lambda *a,**kw: ('REPAIR','Injected CI failure')
                failed = rt.state(group,base,pulls,{},manager.receipts(),reject)[0]
                assert failed[key]=='repair' and failed[gate]=='hold'
                assert observed(group)[key]=='accepted'
                results['controls'].append('failed CI routed and exact head rechecked')
                assert rt.state(group,base,{key:[pr,pr]}, {},manager.receipts(),eligible)[0][key]=='hold'
                results['controls'].append('duplicate PR held')
            stages[key]='accepted'
        assert observed(group)[gate]=='accepted'
        results['integration_s']=elapsed(integration)
        received = git('commit-tree',git('rev-parse',head+'^{tree}'),'-p',base,'-p',head,'-m','Fixture receiving commit')
        bad = git('commit-tree',git('rev-parse',base+'^{tree}'),'-p',base,'-p',head,'-m','Mismatched receiving tree')
        refuse(lambda: rt.receive(group,base,bad,pulls,manager.receipts(),done),'receiving')
        results['controls'].append('wrong receiving tree refused')
        git('checkout','-q','--detach',received)
        assert results['combined']==replay(paths)
        manager = claims.ClaimManager(claims.FileStore(tools/'ownership.json'))
        clock = monotonic()
        next_group = confirm_history(groups,start,received,manager,results)
        results['controls'].append('receiving CI failure and changes requested both refused')
        results.update(resume_s=elapsed(clock),next=next_group[0]['id'],received=received,gate_head=head)
        assert next_group==groups[i+1]
        old = group[0]
        refuse(lambda: rt.submission(group,old,received,pulls[old['id']][0],manager.receipts()),'commit')
        results['controls'].append('old report rejected on new base')
        results['total_s']=elapsed(began)
        base = received
    return log


if __name__ == '__main__':
    if not hasattr(returns, 'annual_criteria') or not __debug__:
        raise SystemExit('Use the isolated #155 adapter and enable assertions')
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)/'fixture'
        root.mkdir()
        annual.sources()
        with patch.object(plan,'ROOT',root):
            report = exercise(root,Path(directory),Path(sys.argv[1]).resolve(),sys.executable)
        print(json.dumps(report,indent=2))
