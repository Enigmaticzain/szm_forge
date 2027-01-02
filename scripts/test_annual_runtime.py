"""Test the annual control surface with no network calls or live ownership."""
from argparse import Namespace
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from scripts import annual, annual_results, annual_runtime as rt, annual_transition as transition, plan, returns


def pr(number=88, **changes):
    args = dict(number=number, head='d'*40, branch='topic', source=rt.REPO, target='main', draft=False)
    return Namespace(**(args | changes))


class Operator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.group = next(annual.generate())
        cls.gate = cls.group[-1]['id']
        cls.base = 'a'*40
        cls.keys = cls.group[-1]['inputs']
        cls.all_prs = {key:[pr(i+1)] for i,key in enumerate(cls.keys)}

    def test_disabled_default_and_legacy_brief(self):
        snap = transition.latest()
        with patch.object(rt, 'resolve', side_effect=AssertionError('No production access')):
            for args in (['--launch'], ['--task','68.001','--holder','x','--branch','test','--launch','--live'],
                         ['--stage',str(plan.ROOT)], ['--stage','example','--live']):
                with self.assertRaises(ValueError):
                    rt.cli(args)
        result = rt.legacy(snap,'11.008')
        self.assertEqual(result['current'],'13B')
        self.assertEqual(result['eligible'],[])
        self.assertEqual(result['product_sha'],snap['working_products']['12'])
        self.assertEqual(result['packet']['product_sha'],plan.flow.SOURCE)
        self.assertEqual(result['package_source'],plan.flow.ARCHIVE)
        self.assertEqual(set(result['recovery']),{'13.001','13.002','13.003','13B.001'})
        self.assertIn('11.008',result['brief'])
        prior = result['assignment']
        self.assertTrue(prior['prior'] or prior['merged'])
        self.assertTrue(all(p['branch'] for p in prior['prior'] + prior['merged']))
        self.assertIsNone(rt.legacy(snap,'68.001')['annual_product_sha'])
        with self.assertRaises(ValueError):
            rt.legacy(snap,'68.999')

    def test_authority_requires_bridge_complete_index_and_matching_registry(self):
        jobs,_ = plan.load()
        products = {10:plan.flow.SOURCE, **{n: f'{n:040x}' for n in range(11,58)}}
        template = dict(enabled=True, repository=rt.REPO, ownership=rt.OWNERSHIP,
                        activation_pr=1, bridge=products[57], registry=rt.registry(), issues={'68.json':'x'})
        def verify(policy, signed):
            rt.verify_policy(policy,products,signed,jobs,[self.group])
        verify(template,products)
        for delta in (dict(enabled=1),dict(enabled=False),dict(repository='other'),dict(ownership='old'),
                      dict(bridge='b'*40),dict(registry='d'*64),dict(issues={}),dict(activation_pr=True)):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                verify(template|delta,products)
        for signed in ({},products|{56:'f'*40},{k:v for k,v in products.items() if k!=10}):
            with self.assertRaises(ValueError):
                verify(template,signed)

    def test_base_only_issue_pack(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/rt.ISSUES).mkdir(parents=True)
            index = rt.manifest([self.group],root)
            raw = (root/rt.ISSUES/'68.json').read_bytes()
            self.assertEqual(index,{'68.json':sha256(raw).hexdigest()})
            rows = json.loads(raw)
            self.assertEqual(sum(map(len,rows.values())),163)
            self.assertTrue(all('[reuse]' in checks for checks in rows.values()))
            self.assertEqual(rows['68.001']['[C2]'], self.group[0]['witness'])
            self.assertTrue(all(f'[{k}]' in rows[self.gate] for k in self.keys))

    def test_duplicate_stale_claim_draft_and_missing_receipt_source(self):
        active = {'68.002':dict(holder='first',branch='branch',base_sha='c'*40),
                  '68.003':dict(holder='last',branch='valid',base_sha=self.base)}
        pulls = {'68.001':[pr(),pr(90)], '68.005':[pr(draft=True)], '68.006':[pr(source='other')]}
        stages, details = rt.state(self.group,self.base,pulls,active,{'68.004':{'holder':'prior'}},None)
        self.assertEqual([stages[k] for k in self.keys[:7]],
                         ['hold','hold','writing','hold','repair','hold','ready'])
        self.assertEqual(stages[self.gate],'hold')
        self.assertEqual(details['68.003']['owner'],'last')
        self.assertIn('duplicate',details['68.001']['action'])

    def test_review_failures_block_integration_and_automatic_progression(self):
        def state(verdict):
            def inspect(n,expected):
                return (verdict if n==1 else 'ELIGIBLE','reason')
            return rt.state(self.group,self.base,self.all_prs,{}, {}, inspect)[0]
        with patch.object(rt,'submission'):
            for verdict, stage in [('REVIEW','review'),('REPAIR','repair'),('WAIT_CI','testing'),
                                   ('ROUTE','hold'),('DONE','hold')]:
                current = state(verdict)
                self.assertEqual(current['68.001'],stage)
                self.assertEqual(current[self.gate],'hold')
            self.assertEqual(state('ELIGIBLE')[self.gate],'ready')
        with patch.object(rt,'submission', side_effect=ValueError('stale input')):
            self.assertEqual(set(state('ELIGIBLE').values()),{'hold'})

    def test_only_one_ready_queue_and_no_token_output(self):
        stages, details = rt.state(self.group,self.base,{}, {},{},None)
        manager = Mock()
        args = Namespace(agents=20,task='68.001',launch=False,holder='me',branch='topic')
        ctx = (self.group,self.base,manager,{},stages,details)
        obj = rt.board(ctx,args)
        self.assertEqual(len(obj['eligible']),13)
        self.assertIn('## Handoff',obj['brief'])
        self.assertNotIn('reservation',obj)
        args.launch = True
        for key in ('68.020',self.gate,'69.001'):
            args.task = key
            with self.assertRaises(ValueError):
                rt.board(ctx,args)
        manager.claim.assert_not_called()
        args.task='68.001'
        with patch.object(rt,'reserve',return_value={'session_id':'test'}) as reserve:
            self.assertEqual(rt.board(ctx,args)['reservation'],{'session_id':'test'})
            reserve.assert_called_once()

    def test_wrong_gate_and_stale_submission_never_reach_finish(self):
        manager = Mock()
        manager.active_claims.return_value = {}
        pulls = self.all_prs | {self.gate:[pr()]}
        stages = dict.fromkeys(pulls,'accepted')
        with patch.object(rt,'resolve',return_value=(self.group,self.base,manager,pulls,stages,{})), \
                patch.object(rt,'combined') as replay:
            for key,n,head,main in [('68.001',1,'d'*40,self.base),(self.gate,88,'f'*40,self.base),
                                    (self.gate,90,'d'*40,self.base),(self.gate,88,'d'*40,'c'*40)]:
                with self.assertRaises(ValueError):
                    rt.authorize(key,n,head,main)
            manager.active_claims.return_value={'68.001':{}}
            with self.assertRaises(ValueError):
                rt.authorize(self.gate,88,'d'*40,self.base)
            replay.assert_not_called()
            manager.active_claims.return_value={}
            rt.authorize(self.gate,88,'d'*40,self.base)
            replay.assert_called_once()

    def test_protected_closeout_never_issues_the_next_group(self):
        from contextlib import ExitStack
        from scripts import closeout
        with ExitStack() as stack:
            def mock(obj, name, result):
                return stack.enter_context(patch.object(obj, name, return_value=result))
            main = 'f'*40
            bridge = 'a'*40
            mock(rt, 'protection', main)
            mock(plan, 'load', ({}, {}))
            mock(rt.annual, 'generate', [self.group])
            mock(rt.transition, 'read', {'bridge':bridge})
            mock(rt.transition, 'published', ({57:bridge}, {57:bridge}))
            mock(rt, 'verify_policy', None)
            mock(plan, 'current', (58,bridge))
            mock(rt, 'activation', main)
            mock(plan.ownership, 'open_manager', Mock(store=Mock(inactive=False),
                 receipts=Mock(return_value={}), active_claims=Mock(return_value={})))
            mock(rt.returns, 'pull_requests', {})
            history = mock(rt, 'indexed_history', (None, {'batches':1}))
            ready = mock(closeout, 'confirm', None)
            mock(rt, 'load_at', {'tested':main})
            self.assertEqual(rt.resolve(closing=self.gate), self.keys)
            ready.assert_not_called()
            with self.assertRaisesRegex(ValueError,'latest verified'):
                rt.resolve(closing='69B.001')
            self.assertIsNone(rt.resolve())
            ready.assert_called_once()
            history.return_value = self.group, {'batches':0}
            mock(plan.cycle, 'execution_batches', {57:['67.001']})
            check = mock(plan, 'confirm_previous', None)
            check.side_effect = ValueError('Unfinished 57B')
            with self.assertRaisesRegex(ValueError, 'Unfinished 57B'):
                rt.resolve()

    def test_correction_never_consumes_an_extra_annual_set(self):
        from scripts import closeout
        gate, fix, after = '1'*40, '2'*40, '3'*40
        task = 'ops-repair-68b'
        groups = list(annual.generate())[:2]
        check = Mock(inspect=Mock(return_value=({}, {'mergeCommit':{'oid':gate}}, self.gate, None)))
        def git(*args):
            return '\n'.join((gate,fix,after)) if args[0]=='rev-list' else str(returns.path(task))
        with patch.object(rt, 'git', side_effect=git), patch.object(rt, 'load_at', return_value={'number':1}), \
                patch.object(closeout, 'inventory', return_value=({2:()}, {})), \
                patch.object(closeout, 'verified_correction', return_value=({},fix,'d'*40)) as verify:
            self.assertEqual(rt.receiving_chain(groups,self.base,after,check), ([gate,after],{gate:fix}))
            verify.assert_called_once()
            verify.return_value = ({},after,'d'*40)
            with self.assertRaisesRegex(ValueError,'direct successor'):
                rt.receiving_chain(groups,self.base,after,check)
            verify.side_effect = ValueError('unapproved')
            with self.assertRaisesRegex(ValueError,'unapproved'):
                rt.receiving_chain(groups,self.base,after,check)

    def test_existing_index_replays_correction_without_rewriting_lineage(self):
        original, fixed = '1'*40, '2'*40
        saved = rt.bundle(self.group,self.base,self.all_prs | {self.gate:[pr()]})
        keys = [r['id'] for r in self.group]
        receipts = {k:{} for k in keys}
        def fresh(repo, main, numbers, *args, **kwargs):
            for key, number in zip(keys, numbers, strict=True):
                yield dict(title=f'[{key}] fixture',number=number,state='CLOSED'), {}
        def replay(*args, correction=None):
            return correction or original
        def control(*args):
            if args[0] == 'rev-parse':
                return directory + '/info/grafts' if args[-1]=='info/grafts' else directory
            return ''
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(rt, 'git', side_effect=control), \
                patch.object(rt, 'receiving_chain', return_value=([original],{})) as chain, \
                patch.object(rt, 'bundles', return_value=[saved]), patch.object(rt.index,'fresh',fresh), \
                patch.object(rt, 'verify_batch', side_effect=replay) as verify:
            def run(main, rebuild=False):
                return rt.indexed_history([self.group],self.base,main,receipts,Mock(),{},rebuild=rebuild)[1]
            self.assertEqual(run(original)['checked'],len(keys))
            chain.return_value = ([original],{original:fixed})
            self.assertEqual(run(fixed)['causes'],['correction'])
            self.assertEqual(verify.call_args.kwargs['correction'],fixed)
            self.assertEqual(run(fixed)['reused'],len(keys))
            self.assertEqual(run(fixed,True)['checked'],len(keys))
            chain.return_value = ([fixed],{})
            with self.assertRaisesRegex(ValueError, 'history rewritten'):
                run(fixed,True)

    def test_every_gate_from_68_to_599_and_no_successor(self):
        groups = list(annual.generate())
        self.assertEqual([g[-1]['id'] for g in groups], [f'{n}B.001' for n in range(68,600)])
        self.assertTrue(all(r['inputs'] == ['57B.001'] for r in groups[0][:-1]))
        chain = [f'{n:040x}' for n in range(68,600)]
        verified = []
        def replay(group, base, sha):
            self.assertEqual(base, verified[-1] if verified else self.base)
            self.assertEqual(sha, chain[len(verified)])
            verified.append(sha)
            return sha
        with patch.object(rt, 'git', return_value=''):
            self.assertIs(rt.history(groups, self.base, self.base, replay), groups[0])
        with patch.object(rt, 'git', return_value='\n'.join(chain)):
            self.assertIsNone(rt.history(groups, self.base, chain[-1], replay))
        self.assertEqual(verified, chain)
        self.assertEqual(rt.board(None, Namespace(launch=False))['eligible'], [])
        with self.assertRaises(ValueError):
            rt.board(None, Namespace(launch=True))
        with patch.object(rt, 'git', return_value='\n'.join(chain + ['f'*40])), self.assertRaises(ValueError):
            rt.history(groups, self.base, 'f'*40, replay)

    def test_progress_counts_only_received_batches(self):
        groups = list(annual.generate())
        self.assertEqual(rt.progress(groups,0)['core'],0)
        self.assertEqual(rt.progress(groups,41),dict(core=800,monthly=4,integrations=41,
                                                    target_core=10400,last_verified='108B.001'))
        self.assertEqual(rt.progress(groups,532),dict(core=10400,monthly=48,integrations=532,
                                                     target_core=10400,last_verified='599B.001'))

    def test_full_build_bound_to_main_and_separate_from_package(self):
        run = dict(name='Build Full App (Linux x86_64)', head_sha=self.base,
                   app=dict(slug='github-actions'), status='completed', conclusion='success', html_url='job')
        with patch.object(rt.subprocess,'check_output') as call:
            self.assertEqual(rt.build_observation(self.base,False)['full_build'],'unverified')
            call.assert_not_called()
            for rows, expected in [([run], 'success'), ([run,run], 'unverified'), ([], 'unverified'),
                                   ([run | dict(app=None)],'unverified'),
                                   ([run | dict(status='queued')],'queued')]:
                call.return_value = json.dumps(dict(total_count=len(rows), check_runs=rows))
                status = rt.build_observation(self.base,True)
                self.assertEqual(status['full_build'], expected)
                self.assertEqual(status['installed_package'], 'unverified')
            for data in (dict(total_count=1,check_runs=[run | dict(head_sha='other')]),
                         dict(total_count=2,check_runs=[run])):
                call.return_value = json.dumps(data)
                with self.assertRaisesRegex(ValueError,'inventory'):
                    rt.build_observation(self.base,True)

    def test_founder_milestones_exclude_monthly_and_unverified_work(self):
        groups = list(annual.generate())
        board = rt.legacy(transition.latest())
        self.assertFalse(board['ownership']['live_checked'])
        self.assertEqual(set(board['environment']),set(board['recovery']))
        self.assertEqual(board['milestones']['accepted_by_planned_week'],{})
        self.assertEqual(board['milestones']['next_monthly_gate'],'108B.001')
        self.assertEqual(rt.milestones(groups,41)['accepted_by_planned_week'],
                         {str(n):200 for n in range(1,5)})
        final = rt.milestones(groups,532)
        self.assertIsNone(final['next_monthly_gate'])
        self.assertEqual(final['accepted_by_planned_week'],{str(n):200 for n in range(1,53)})

    def test_migration_binds_owner_review_product_tree_and_ancestry(self):
        policy = dict(activation_pr=40,bridge='5'*40)
        sha, head = '1'*40, '2'*40
        pr = dict(mergeCommit={'oid':sha},headRefOid=head,commits={'nodes':[{'commit':{'oid':head}}]},
                  baseRefName='main',isDraft=False,state='MERGED',headRepository={'nameWithOwner':rt.REPO},
                  mergedBy={'login':rt.REPO.split('/')[0]})
        finish = Mock()
        finish.inspect.return_value=({},pr,'ops-migration','viewer')
        finish.ci.return_value = finish.approval.return_value = None
        def verify():
            return rt.activation(finish,policy)
        def reads():
            return [head,'tree','tree','policy','policy','']
        with patch.object(rt,'secure_checks') as security, patch.object(rt,'git') as git, \
                patch.object(plan,'git_ok',return_value=True) as ancestor:
            git.side_effect=reads()
            self.assertEqual(verify(),sha)
            self.assertEqual(security.call_count,2)
            for change in [dict(isDraft=True),dict(baseRefName='other'),dict(state='OPEN'),
                           dict(mergedBy={'login':'other'}),dict(headRepository=None)]:
                with self.assertRaises(ValueError),patch.dict(pr,change):
                    verify()
            finish.approval.return_value=('REVIEW','missing')
            with self.assertRaises(ValueError):
                verify()
            finish.approval.return_value=None
            for i in (0,2,4,5):
                rows=reads()
                rows[i]='different'
                git.side_effect=rows
                with self.assertRaises(ValueError):
                    verify()
            ancestor.return_value=False
            with self.assertRaises(ValueError):
                verify()

    def test_diagnostic_and_rebuild_modes_do_not_launch(self):
        for option in ('--index-audit','--rebuild-index'):
            with self.assertRaises(ValueError):
                rt.cli([option,'--launch','--task','68.001','--live','--holder','user','--branch','topic'])

    def test_bundle_and_failed_receiving_ci(self):
        pulls = self.all_prs | {self.gate:[pr()]}
        record = rt.bundle(self.group,self.base,pulls)
        self.assertEqual(len(record['workers']),20)
        for invalid in ([],[pr(),pr(90)]):
            with self.assertRaises(ValueError):
                rt.bundle(self.group,self.base,pulls|{'68.001':invalid})
        with patch.object(rt,'git',side_effect=[self.base+' '+'d'*40,'tree','tree']), \
                patch.object(rt,'combined'):
            with self.assertRaisesRegex(ValueError,'VERIFY_MAIN'):
                rt.receive(self.group,self.base,'e'*40,pulls,{},lambda *a,**k:('VERIFY_MAIN','pending'))

    def test_scope_and_recovery_from_git(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(plan,'ROOT',Path(temp)):
            def git(*args):
                return rt.git('-c','user.name=Fixture','-c','user.email=test@example.invalid',*args)
            def commit(path):
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text('fixture')
                git('add','.')
                git('commit','-qm','synthetic')
                return git('rev-parse','HEAD')
            git('init','-q')
            row = self.group[0]
            base = commit(plan.ROOT/'start')
            inside = commit(plan.ROOT/row['scope'][0]/'control.py')
            rt.check_scope(self.group,row,base,inside)
            bad = commit(plan.ROOT/(row['scope'][0]+'0')/'control.py')
            with self.assertRaisesRegex(ValueError,'scope violation'):
                rt.check_scope(self.group,row,base,bad)
            self.assertEqual(rt.history([self.group],base,base,None),self.group)
            with self.assertRaises(ValueError):
                rt.history([self.group],base,bad,None)
            with self.assertRaises(ValueError):
                rt.history([self.group],base,inside,lambda *args:base)
            self.assertIsNone(rt.history([self.group],base,inside,lambda *args:inside))

    def test_security_requires_named_workflow_event_and_success(self):
        finish = Mock(nodes=lambda data:data)
        def run(name):
            return dict(name=name,status='COMPLETED',conclusion='SUCCESS',
                        checkSuite=dict(branch=dict(name='main'),
                                        workflowRun=dict(event='pull_request',workflow=dict(name='Security gate'))))
        records = [run(name) for name in sorted(rt.SECURITY | {rt.DEPENDENCY_CHECK})]
        commit = dict(statusCheckRollup=dict(contexts=records))
        rt.secure_checks(finish,commit,False)
        for key, val in [('status','IN_PROGRESS'), ('conclusion','SKIPPED'), ('checkSuite',{})]:
            with patch.dict(records[0],{key:val}), self.assertRaises(ValueError):
                rt.secure_checks(finish,commit,False)
        with self.assertRaises(ValueError):
            rt.secure_checks(finish,commit,True)
        for row in records:
            row['checkSuite']['workflowRun']['event']='push'
        rt.secure_checks(finish,commit,True)
        records[-1]['checkSuite']['branch']['name']='other'
        with self.assertRaises(ValueError):
            rt.secure_checks(finish,commit,True)

    def test_protection_fails_closed_on_missing_review_or_checks(self):
        permissions = dict(enforce_admins=dict(enabled=True),
                           required_pull_request_reviews=dict(required_approving_review_count=1,
                                                              dismiss_stale_reviews=True),
                           required_status_checks=dict(strict=True,contexts=['tooling','required-return',*rt.SECURITY,rt.DEPENDENCY_CHECK]))
        owner = Mock(repository_of=lambda remote:rt.REPO.lower())
        finish = Mock(BASE_CHECKS={'tooling'})
        def git(*args):
            return {'status':'','remote':'origin'}.get(args[0],'false' if '--is-shallow-repository' in args else self.base)
        with patch.object(rt,'git',side_effect=git),patch.object(plan,'verify_checkout'), \
                patch.object(plan,'ownership',owner,create=True):
            finish.api.side_effect = [permissions,{'object':{'sha':self.base}}]
            self.assertEqual(rt.protection(finish),self.base)
            for part, field, value in [('enforce_admins','enabled',False),
                                       ('required_pull_request_reviews','required_approving_review_count',0),
                                       ('required_pull_request_reviews','dismiss_stale_reviews',False),
                                       ('required_status_checks','strict',False),
                                       ('required_status_checks','contexts',['tooling'])]:
                changed = deepcopy(permissions)
                changed[part][field] = value
                finish.api.side_effect=[changed]
                with self.assertRaises(ValueError):
                    rt.protection(finish)


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.group = next(annual.generate())
        cls.row = cls.group[0]
        cls.expected = rt.criteria(cls.group,cls.row)
        cls.task = cls.row['id']

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.read = lambda *args: returns.git(*args,cwd=self.root)
        self.read('init','-q','-b','main')
        self.read('config','user.name','Fixture')
        self.read('config','user.email','fixture@example.invalid')
        self.read('commit','--allow-empty','-qm','Base')
        base = self.read('rev-parse','HEAD')
        self.path = self.root/returns.path(self.task)
        self.path.parent.mkdir(parents=True)
        self.artifact = self.path.with_name('observed.txt')
        self.artifact.write_text('R7 remained read-only after a fork. A cycle was refused.\n')
        self.tested = self.commit()
        self.args = Namespace(mode='extend',technology='Fixture',version='2.1',entry='Project.fork',
                              alternative='New graph engine',before='One R7 project',after='Two distinct keys',
                              rejection='Cycle refused',artifact=self.artifact.name,command='run-fixture --fork',
                              source='Local fixture only',choice='Reuse tested ancestry check')
        result = annual_results.make_check(self.row,self.args,self.tested,self.read)
        self.data = returns.template(self.task,base,self.tested)
        self.data.update(dict.fromkeys(returns.TEXT,'Fixture report'))
        self.data.update(status='ready',sources_and_rights=result['sources_and_rights'],decisions=result['decisions'])
        self.data['checks'] = [c | dict(command='exercise fixture',observed='checked in fixture',result='pass')
                               for c in returns.rows_for(self.expected) if not c['expected'].startswith('[reuse] ')]
        self.data['checks'].append(result['check'])

    def commit(self):
        self.read('add','docs')
        self.read('commit','-qm','Disposable observation')
        return self.read('rev-parse','HEAD')

    def publish(self):
        self.path.write_text(json.dumps(self.data))
        rev = self.commit()
        self.read('update-ref','refs/remotes/origin/main',rev)
        with patch.object(plan,'ROOT',self.root):
            return annual_results.collect([self.group])

    def test_received_and_changed_evidence(self):
        self.data['decisions'] = 'Compared with </script><script>alert(1)</script>'
        snap = self.publish()
        self.assertEqual(snap['counts'],dict(reported=1,planned=20))
        self.assertEqual(snap['assignments'][0]['after'],'Two distinct keys')
        self.assertEqual(snap['probes'],[])
        self.assertNotIn('</script><script>',annual_results.dashboard(snap))
        self.artifact.write_text('Rewritten after testing')
        self.assertEqual(self.publish()['counts'],dict(invalid=1,planned=20))
        self.data['status']='blocked'
        self.assertEqual(self.publish()['counts'],dict(blocked=1,planned=20))

    def test_submission_rechecks_the_trusted_criterion_and_file(self):
        title = f'[{self.task}] fixture'
        branch = returns.PullRequest(1,self.tested,'','topic',rt.REPO,'main',False,title)
        with patch.object(plan,'ROOT',self.root), patch.object(returns,'inspect_pr',return_value=self.data):
            def submit():
                return rt.submission(self.group,self.row,self.data['base'],branch,{})
            self.assertEqual(submit(),self.data)
            check = self.data['checks'][-1]
            observed = json.loads(check['observed'])
            for bad in (dict(blob='0'*40),dict(mode='review'),dict(artifact='../evidence'),dict(version='TODO'),
                        dict(after='Cycle refused'),dict(alternative='Fixture'),dict(entry=''),dict(extra='x')):
                check['observed'] = json.dumps(observed | bad)
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    submit()
            check['observed'] = json.dumps(observed)
            self.data['checks'].append(check)
            with self.assertRaises(ValueError):
                submit()
            self.data['checks'] = self.data['checks'][:-2]
            with self.assertRaises(ValueError):
                submit()

    def test_cannot_credit_a_probe_or_untracked_result(self):
        for bad in (dict(artifact='return.json'),dict(mode='integration'),dict(command='python plan.py --annual probe all'),
                    dict(source='none'),dict(choice='tbd'),dict(artifact='missing.txt'),dict(artifact='../report.md')):
            params = Namespace(**(vars(self.args) | bad))
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                annual_results.make_check(self.row,params,self.tested,self.read)
        self.artifact.write_text('')
        with self.assertRaises(ValueError):
            annual_results.make_check(self.row,self.args,self.commit(),self.read)
        self.artifact.unlink()
        self.artifact.symlink_to('elsewhere')
        with self.assertRaises(ValueError):
            annual_results.make_check(self.row,self.args,self.commit(),self.read)

    def test_mapping_and_optional_dependencies(self):
        tools = annual.tools
        self.assertEqual(len(tools.routes()),1040)
        for row in self.group:
            self.assertIn(row['operation'],tools.TOOLS)
        self.assertEqual(tools.role(self.group[-1]),'integration')
        self.assertEqual(tools.role(self.row | dict(phase=10)),'review')
        self.assertTrue(tools.run('dag')['passed'])
        with patch.object(tools,'import_module',side_effect=ImportError('missing optional library')):
            self.assertFalse(tools.trials(['dag'])[0]['passed'])
        bad = self.root/'bad.csv'
        lines = tools.MAP.read_text(encoding='utf-8').splitlines()
        bad.write_text('\n'.join(lines[:-1]+[lines[1]]))
        with patch.object(tools,'MAP',bad), self.assertRaises(ValueError):
            tools.routes.__wrapped__()


if __name__=='__main__':
    unittest.main()
