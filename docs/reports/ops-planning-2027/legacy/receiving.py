"""Isolated 13B receipt rehearsal. Read local objects only. No production effects or credit."""
from contextlib import contextmanager, chdir, redirect_stdout, redirect_stderr
from io import StringIO
from copy import deepcopy
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts import annual_runtime, annual_transition as audit


def fixture(root, with_reuse):
    plan = audit.plan
    jobs, record = plan.load()
    snap = audit.latest()
    issued = snap['working_products']['12']
    remote = deepcopy({key: snap[key] for key in (
        'main', 'heads', 'pulls', 'ledger', 'main_protected', 'status_enforcement',
        'rules', 'receipts', 'claims', 'expired')})
    refusals = []

    def denied(label, expected, call):
        try:
            call()
        except ValueError as exc:
            if expected not in str(exc):
                raise
            refusals.append(label)
        else:
            raise AssertionError('Accepted ' + label)

    def git(*args, raw=None):
        return subprocess.check_output([
            'git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', *args],
            cwd=root, input=raw, text=True).strip()

    def commit(*parents):
        args = [arg for parent in parents for arg in ('-p', parent)]
        return git('commit-tree', git('write-tree'), '-m', 'transport fixture only', *args)

    def write(path, data):
        blob = git('hash-object', '-w', '--stdin', raw=data)
        git('update-index', '--add', '--cacheinfo', '100644', blob, str(path))

    git('init', '-q')
    objects = subprocess.check_output(
        ['git', 'rev-parse', '--path-format=absolute', '--git-path', 'objects'], cwd=ROOT, text=True)
    (root / '.git/objects/info/alternates').write_text(objects)
    git('read-tree', audit.CONTROL)
    git('restore', '--worktree', '--', 'agent_plans/sets', 'agent_plans/record.json', 'SECURITY.md', str(plan.REFERENCES))
    git('update-ref', 'refs/remotes/origin/main', audit.CONTROL)
    remote['claims'].pop('13B.001', None)  # Isolated release in the synthetic post-merge inventory.
    for key in ('13.002','13.003','13B.001'):
        remote['expired'].pop(key,None)
    with audit.current_tools() as original:
        old = audit.read_at(original.returns, '13.001', audit.CONTROL)
        assert original.base_accepted(issued, old['base'], root)
        denied('published worker with unchanged validator', 'Wrong input', lambda:
               original.returns.carried(dict(base=issued, tested=audit.CONTROL), old, root))
    tree = audit.SUBMISSION
    if with_reuse:
        tree = git('merge-tree', '--write-tree', '--name-only', audit.SUBMISSION, audit.REUSE)
        assert tree == audit.COMBINED
    git('read-tree', tree)
    for num in (['235','236'] if with_reuse else ['236']):
        row = remote['pulls'][num]
        row.update(draft=False, state='closed', closed_at='fixture', merged_at='fixture')
        remote['heads'].pop(row['branch'])
    first = commit(audit.CONTROL, audit.SUBMISSION, *([audit.REUSE] if with_reuse else []))
    with patch.object(plan, 'ROOT', root):
        assert audit.reviewed_control(first)
        assert not audit.reviewed_control(audit.REUSE)
        write('scripts/returns.py', audit.control_file('returns', first).decode() + '\n# unexpected edit\n')
        denied('unreviewed control edit', 'changed main policy', lambda: audit.reviewed_control(commit(first)))
        git('read-tree', first)
    with patch.object(plan, 'ROOT', root), audit.current_tools(revision=first) as dispatcher:
        validator = dispatcher.returns
        finish = import_module(dispatcher.__package__ + '.finish')
        claims = import_module(dispatcher.__package__ + '.claims')
        store = claims.MemoryStore()
        clients = {n: claims.ClaimManager(store) for n in ('190','193','216')}
        manager = clients['216']
        # Reproduce the exact blocked handoff with no production checkout.
        checkpoint = snap['pulls']['216']['head']
        assert validator.contains(audit.FAILED_13B, checkpoint, root)
        candidate = git('merge-tree','--write-tree',first,checkpoint)
        assert audit.profile(candidate) == audit.profile(first)
        for number in ('191','190','193'):
            worker = snap['pulls'][number]['task']
            assert git('rev-parse', candidate+':'+str(validator.path(worker))) == snap['reports'][number]['return_blob']
        git('read-tree', candidate)
        repair = commit(first, checkpoint)
        assert validator.published_input(repair, '13.001', root)
        for num in ('190','193'):
            assert snap['reports'][num]['status'] == 'blocked'
        # The production entry points read a private MemoryStore here. The
        # actual assignment scopes and mutual exclusions come from plan.py.
        def claim(number, *, conflict=False):
            client = clients[number]
            pr = remote['pulls'][number]
            key = pr['task']
            session = 'fixture-' + key
            with patch.object(claims,'open_manager',return_value=client), chdir(root), \
                    redirect_stdout(StringIO()), redirect_stderr(StringIO()) as errors:
                status = claims.main(['claim', key, '--session-id',session, '--holder','Fixture-'+number,
                                      '--branch',pr['branch'],'--base-sha',issued,'--pr',number])
            if conflict:
                assert status == 3 and 'cannot start' in errors.getvalue(), errors.getvalue()
                return
            assert status == 0 and client.held_here(key) == session, errors.getvalue()
            assert client.active_claims()[key]['branch'] == pr['branch']
            return session

        lead = claim('216')
        for number in ('190','193'):
            claim(number, conflict=True)
            refusals.append('worker #'+number+' while integrator holds gate')
        manager.release('13B.001', session_id=lead)

        assert validator.worker_input(old, issued, root)
        for edit in [dict(task='13B.001'), dict(task='13.002'), dict(base=audit.CONTROL)]:
            assert not validator.worker_input(old | edit, issued, root)

        def stamp(number, tested):
            pr = remote['pulls'][number]
            key, branch = pr['task'], pr['branch']
            session = claim(number)
            client = clients[number]
            if number != '216':
                claim('216', conflict=True)
                refusals.append('gate held back during #'+number+' repair')
            base = issued if number == '216' else snap['reports'][number]['base']
            git('symbolic-ref','HEAD','refs/heads/'+branch)
            git('update-ref','HEAD',tested)
            row = validator.template(key, base, tested)
            row.update(dict.fromkeys(validator.TEXT, 'Transport fixture only'))
            checks = validator.rows_for(validator.checklist(key))
            for check in checks:
                check.update(command='Synthetic fixture', observed='No product credit', result='pass')
            row.update(status='ready', owner='Fixture-'+number, checks=checks)
            file = root / validator.path(key)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(json.dumps(row))
            with chdir(root), patch.object(sys,'argv',['returns.py','stamp',key]), redirect_stdout(StringIO()):
                if number != '216':
                    with patch.object(claims,'open_manager',return_value=manager):
                        denied('integrator stamping worker #'+number, 'Do not stamp', validator.main)
                with patch.object(claims,'open_manager',return_value=client):
                    validator.main()
            row = validator.parse(file.read_bytes())
            receipt = row['ownership']
            assert receipt == client.receipts()[key] and receipt['branch'] == branch
            client.release(key, session_id=session)
            remote['receipts'][key] = {k:receipt[k] for k in ('branch','holder','base','tested')}
            write(validator.path(key), file.read_text())
            pr.update(draft=False, head=commit(tested))
            remote['heads'][branch] = pr['head']
            return pr['head'], row

        a, material = stamp('190', commit(repair, snap['pulls']['190']['head']))
        git('read-tree', repair)
        b, asset = stamp('193', commit(repair, snap['pulls']['193']['head']))
        write(validator.path(material['task']), (root / validator.path(material['task'])).read_text())
        tested = commit(a, b)
        head, gate = stamp('216', tested)
        received = commit(first, head)
        pr = remote['pulls']['216']
        pr.update(state='closed', closed_at='fixture', merged_at='fixture')
        review = dict(task=asset['task'], head=tested, reviewer='Second fixture participant',
                      verdict='pass', negative='Fixture rejection', scope='No product credit',
                      criteria=[dict(tag='C2', procedure='Fixture replay only', expected='Shape only',
                                     observed='Shape only', verdict='pass')])
        write(validator.review_file(asset['task']), json.dumps(review))
        main = commit(received)
        git('update-ref', 'refs/remotes/origin/main', main)
        remote['main'] = remote['heads']['main'] = main
        recorded = manager.receipts()

        def inventory(*, recorded=None):
            if recorded is not None:
                recorded.update(manager.receipts())
            return deepcopy(remote)

        def opened():
            result = {}
            for n, item in remote['pulls'].items():
                key = item['task']
                if item['state'] == 'open' and key:
                    result.setdefault(key, []).append(validator.PullRequest(
                        int(n), item['head'], '', item['branch'], validator.REPO, item['target'],
                        item['draft'], f'[{key}] fixture'))
            return result

        @contextmanager
        def tools(**kwargs):
            yield dispatcher

        def connection(rows):
            return dict(pageInfo={'hasNextPage':False}, nodes=rows)

        def checks(sha, merged):
            names = finish.BASE_CHECKS | annual_runtime.SECURITY | (
                {finish.FULL} if merged else {'required-return', annual_runtime.DEPENDENCY_CHECK})
            rows = []
            for name in sorted(names):
                run = dict(workflow={'name':finish.WORKFLOWS.get(name, 'Security gate')},
                           event='push' if merged else 'pull_request')
                rows.append(dict(name=name, status='COMPLETED', conclusion='SUCCESS',
                                 checkSuite={'branch':{'name':'main'}, 'workflowRun':run}))
            return dict(oid=sha, messageBody='', statusCheckRollup=dict(contexts=connection(rows)))

        tip, merge = checks(head, False), checks(received, True)
        approval = dict(author={'login':'reviewer'}, state='APPROVED', commit={'oid':head})
        hosted = dict(title='[13B.001] fixture', number=216, baseRefName='main',
                      headRef={'target':{'oid':head}}, state='MERGED', isDraft=False, headRefOid=head,
                      headRefName=pr['branch'], headRepository={'nameWithOwner':validator.REPO},
                      author={'login':'author'}, latestOpinionatedReviews=connection([approval]),
                      reviewDecision='APPROVED', reviewThreads=connection([]),
                      commits=connection([{'commit':tip}]), mergeCommit=merge)

        def report(task, sha):
            row = audit.read_at(validator, task, sha)
            validator.coverage(row, validator.checklist(task))
            return row

        def verify():
            return audit.receiving_evidence(snap, remote, jobs, recorded)

        responses = (dict(ref={'target':{'oid':main}}), hosted, gate['task'], 'reviewer')
        with patch.object(plan, 'ROOT', root), patch.object(plan, 'load', return_value=(jobs, record)), \
                patch.object(audit, 'current_tools', tools), patch.object(audit, 'remote_inventory', inventory), \
                patch.object(validator, 'pull_requests', opened), patch.object(dispatcher, 'remote_status', return_value='inspect'), \
                patch.object(finish, 'inspect', return_value=responses), patch.object(finish, 'api', return_value={'permission':'write'}), \
                patch.object(finish, 'published_replay', return_value=None), patch.object(finish, 'report', side_effect=report), \
                patch.object(finish, 'on_main', side_effect=lambda a,b: validator.contains(a,b,root)):
            assert verify()['tested'] == tested
            with patch.dict(pr, head=audit.FAILED_13B):
                denied('known failed head', 'Failed independent review', verify)
            with patch.dict(pr, head=audit.RECOVERY_13B):
                denied('blocked repair checkpoint', 'Blocked submission', verify)
            for key in ('13.002','13.003'):
                with patch.dict(recorded):
                    recorded.pop(key)
                    denied('missing worker receipt '+key, 'no submission', verify)
            with patch.dict(pr, draft=True):
                denied('draft', 'Require merged', verify)
            with patch.dict(remote['claims'], {'13.003': 'fixture'}):
                denied('active worker claim', 'active Set 13', verify)
            with patch.dict(hosted, reviewDecision='CHANGES_REQUESTED'):
                denied('revoked approval', 'REPAIR', verify)
            with patch.dict(hosted, headRefOid='e'*40):
                denied('moved review head', 'Refresh #216', verify)
            for checked, name, problem in [(tip, 'required-return', 'Recheck #216 CI'),
                                           (merge, finish.FULL, 'REPAIR')]:
                row = next(item for item in checked['statusCheckRollup']['contexts']['nodes'] if item['name']==name)
                with patch.dict(row, conclusion='FAILURE'):
                    denied('failed ' + name, problem, verify)
            rows = tip['statusCheckRollup']['contexts']['nodes']
            with patch.dict(next(r for r in rows if r['name'] == annual_runtime.DEPENDENCY_CHECK),
                            name='unrecognized'):
                denied('missing dependency review', 'Missing security', verify)
            with patch.dict(recorded[gate['task']], holder='Changed'):
                denied('revoked receipt', 'recorded submission', verify)
            read = audit.read_review
            with patch.object(audit, 'read_review', side_effect=lambda v,k,r:
                              review | {'head':first} if k=='13.003' else read(v,k,r)):
                denied('worker C2 from earlier tree', 'on the combined input', verify)
            maintenance = remote['pulls']['236']
            with patch.dict(maintenance,state='open',draft=True,closed_at=None,merged_at=None), \
                    patch.dict(remote['heads'], {maintenance['branch']:audit.SUBMISSION}):
                denied('unmerged receiving correction', 'merged maintenance', lambda:
                       audit.check_remote(snap, jobs))
            result = audit.check_remote(snap, jobs)
    assert result['current'] == '14' and result['current_ids'] == audit.cycle.execution_batches(jobs)[14]
    assert result['prior']['13B.001'][-1]['head'] == snap['pulls']['216']['head']
    assert not result['handoffs'] and result['published']['13.001'] == snap['published']['13.001']
    for key in result['current_ids']:
        board = annual_runtime.legacy(result, key)
        assert board['product_sha'] == board['packet']['product_sha'] == tested
        assert board['mode'] == 'disabled' and board['eligible'] == []
    assert not git('remote')
    return dict(kind='Synthetic receiving rehearsal only. No product credit.', control=audit.CONTROL,
                code=audit.CORRECTION, checkpoint=checkpoint, checkpoint_merge_tree=candidate,
                ownership='Three separate private keyrings. One in-memory store. Original PR branches.',
                branch_reuse=audit.REUSE if with_reuse else None,
                control_tree=tree, maintenance_diff_sha256=sha256(audit.control_patch().encode()).hexdigest(),
                published_13_001=snap['published']['13.001']['return_blob'],
                verified_refusals=refusals, successor=result['current_ids'],
                handoffs=0, production_eligible=[], configured_remotes=[])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    runs = []
    for reuse in (False, True):
        with TemporaryDirectory() as tmp:
            runs.append(fixture(Path(tmp), reuse))
    print(json.dumps(runs, indent=2))
