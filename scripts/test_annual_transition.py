"""Use disposable reports and local Git objects. No remote, claim or owner edits."""
from collections import Counter
from contextlib import chdir, ExitStack, nullcontext
import copy
import csv
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import annual_transition as transition, dispatch, plan, returns, set_cycle as cycle
from scripts.test_returns import sample


class TransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs, cls.record = plan.load()
        cls.batches = cycle.execution_batches(cls.jobs)
        cls.capture = transition.read(transition.HERE / 'current.json')
        with (transition.HERE / 'transition.csv').open(newline='', encoding='utf-8') as stream:
            cls.rows = list(csv.DictReader(stream))

    def test_no_lost_worker_or_reissued_acceptance(self):
        def check(snapshot, rows):
            return transition.verify_ledger(snapshot, self.jobs, self.record, rows)

        self.assertEqual(sum(check(self.capture, self.rows).values()), 300)
        for key, change in [('1.001', dict(decision='resume')), ('11.004', dict(snapshot_pr155='')),
                            ('67.001', dict(execution_batch='67')), ('57B.001', dict(inputs=''))]:
            rows = [r | change if r['id'] == key else r for r in self.rows]
            with self.subTest(key=key), self.assertRaises(ValueError):
                check(self.capture, rows)
        for change in [lambda x: x['assignments']['11.005'].pop(),
                       lambda x: x['assignments']['11.010'][1].update(pr155_dispatch='ready'),
                       lambda x: x['assignments'].pop('11.016'),
                       lambda x: x['alternate'].update(head='f'*40),
                       lambda x: x['additional_pulls']['160'].update(base='main'),
                       lambda x: x.update(issued_base=dispatch.ARCHIVE)]:
            modified = copy.deepcopy(self.capture)
            change(modified)
            with self.assertRaises(ValueError):
                check(modified, self.rows)

    def test_snapshot_routes_to_recovery_not_integration(self):
        # Replay the PR list and the remote read boundary. Keep the real scheduler.
        submissions = self.capture['assignments']
        prs = {key: [(p['number'], p['head'], 'https://example.invalid/pr') for p in items]
               for key, items in submissions.items()}

        def status(item, *args):
            key, head, base = item
            self.assertEqual((head, base), (submissions[key][0]['head'], dispatch.SOURCE))
            return submissions[key][0]['pr155_dispatch']

        with tempfile.TemporaryDirectory() as tmp, patch.object(returns, 'pull_requests', return_value=prs), \
                patch.object(dispatch, 'remote_status', side_effect=status):
            step, keys, rows = dispatch.next_work(Path(tmp), self.batches, {10: dispatch.SOURCE}, live=True)
        self.assertEqual((step, keys), ('11', self.batches[11]))
        self.assertEqual(Counter(row['state'] for row in rows.values()),
                         {'check-local': 3, 'reconcile': 4, 'refresh-evidence': 2, 'working': 2, 'blocked': 13})
        self.assertEqual([key for key, row in rows.items() if row['state'] == 'reconcile'],
                         ['11.004', '11.005', '11.006', '11.010'])
        self.assertIsNone(plan.context_packet('12.001', self.jobs, self.record,
                                              products={10: dispatch.SOURCE})['product_sha'])

    def test_no_annual_card_is_an_issued_brief(self):
        for task in ['68.001', '68B.001', '68.999']:
            with self.assertRaises(ValueError):
                plan.context_packet(task, self.jobs, self.record, base='a'*40, products={})
            with self.assertRaisesRegex(ValueError, "No trusted annual issue"):
                returns.checklist(task)

    def test_pr_cannot_supply_its_own_annual_authorization(self):
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            def git(*args):
                return subprocess.check_output(
                    ['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid', *args],
                    text=True).strip()

            git('init', '-q')
            git('commit', '--allow-empty', '-qm', 'trusted base')
            base = git('rev-parse', 'HEAD')
            task = '68.001'
            file = returns.path(task)
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps(sample(task, base, base) | {'status': 'working'}))
            brief = Path('agent_plans/sets/68/68.001.md')
            brief.parent.mkdir(parents=True)
            brief.write_text('# 68.001 · invented issue')
            git('add', str(brief), str(file))
            git('commit', '-qm', 'untrusted PR')
            with self.assertRaisesRegex(ValueError, '68.001.md'):
                returns.check_pr(base, git('rev-parse', 'HEAD'), '[68.001] invented issue', True)

    def test_published_bridge_and_refusals(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(plan, 'ROOT', Path(tmp)):
            root = Path(tmp)
            refs = root / plan.REFERENCES
            refs.parent.mkdir(parents=True)
            refs.write_bytes((transition.annual.ROOT / plan.REFERENCES).read_bytes())

            def git(*args):
                return subprocess.check_output(
                    ['git', '-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid', *args],
                    cwd=root, text=True).strip()

            def write(path, data):
                path = root / path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data))

            git('init', '-q')
            tree = git('write-tree')
            start = git('commit-tree', tree, '-m', 'Set 9 fixture')
            archive = git('commit-tree', tree, '-p', start, '-m', 'package')
            source = git('commit-tree', tree, '-p', archive, '-m', 'issued')
            link = 'https://example.invalid/fixture'
            previous = start
            for n, workers in self.batches.items():
                if n == 11:
                    previous = source
                tested = archive if n == 10 else git('commit-tree', tree, '-p', previous, '-m', f'{n}B')
                if n == 13:
                    issued_12 = previous
                receipt = cycle.template(n, self.jobs, self.batches)
                receipt.update(base=previous, product=tested, integrator='fixture', reviewer='other',
                               checks_passed=True, checks_url=link, review_url=link)
                for key in workers:
                    receipt['jobs'][key].update(source=tested, evidence=link, passed=True, observed='5 mm')
                    if n > 10:
                        write(returns.path(key), sample(key, previous, tested))
                if n >= 14:
                    git('add', 'docs/reports')
                    tested = git('commit-tree', git('write-tree'), '-p', tested, '-m', f'{n}B combined')
                    receipt['product'] = tested
                if n == 13:
                    # Model the actual two steps. Worker results precede a
                    # combined tested commit carrying their exact report bytes.
                    git('add', 'docs/reports')
                    combined = git('write-tree')
                    evidence_13 = {key: git('rev-parse', f'{combined}:{returns.path(key)}')
                                   for key in ('12B.001', '13.001')}
                    tested = git('commit-tree', combined, '-p', tested, '-m', '13B combined')
                    receipt['product'] = tested
                if 'package' in receipt:
                    receipt['package'].update(sha256='c'*64, url=link, replay_url=link,
                                              built_from=previous if n == 57 else tested)
                for key in receipt.get('device_tests', {}):
                    receipt['device_tests'][key] = link
                if n == 57:
                    receipt['owner_decision_url'] = link
                write(cycle.report_path(n), receipt)
                task = f'{n}B.001'
                write(returns.path(task), sample(task, previous, tested))
                previous = tested
            git('add', 'docs/reports')
            tip = git('commit-tree', git('write-tree'), '-p', previous, '-m', 'synthetic evidence')
            git('update-ref', 'refs/remotes/origin/main', tip)
            with patch.object(cycle, 'START', start), patch.object(dispatch, 'SOURCE', source), \
                    patch.object(dispatch, 'ARCHIVE', archive), ExitStack() as fixture:
                if hasattr(returns, 'SET13_INPUT'):
                    # The real validator must reject a fabricated 12B input.
                    # Bind the same strict policy to this fixture's objects
                    # only after witnessing that rejection. No pass stub.
                    gate = self.batches[13]
                    with self.assertRaisesRegex(ValueError, 'issued 12B product'):
                        returns.require_batch(root, 13, gate, issued_12, True)
                    fixture.enter_context(patch.object(returns, 'SET13_INPUT', issued_12))
                    fixture.enter_context(patch.object(returns, 'SET13_REPORTS', evidence_13))
                    with patch.dict(evidence_13, {'13.001':'f'*40}), self.assertRaisesRegex(
                            ValueError, 'published 13.001'):
                        returns.require_batch(root, 13, gate, issued_12, True)
                # Also replay the committed tree from a branch with a missing local worker.
                (root / returns.path('11.001')).unlink()
                with patch.object(transition, 'reviewed_control'), \
                        patch.object(transition, 'current_tools', return_value=nullcontext(dispatch)):
                    committed = transition.control_evidence(
                        self.jobs, tip, remote=dict(claims={}, receipts={}, pulls={}))
                self.assertEqual((committed['current'], committed['current_ids'], committed['dispatch']),
                                 (None, [], {}))
                completed = dict(committed, read_utc='fixture', receiving={})
                with patch.object(transition, 'verify_ledger', return_value=Counter()), \
                        patch.object(transition, 'latest', return_value=completed), \
                        patch.object(plan, 'load', return_value=(self.jobs, self.record)), \
                        patch('sys.argv', ['annual_transition.py']), patch('builtins.print') as output:
                    transition.main()
                    self.assertIsNone(json.loads(output.call_args.args[0])['development'])
                    completed['current'] = '57B'
                    with self.assertRaisesRegex(ValueError, 'changed development stage'):
                        transition.main()
                self.assertEqual(len(committed['handoffs']), 48)
                self.assertEqual(committed['working_products']['57'], previous)
                with self.assertRaisesRegex(ValueError, 'Refresh origin/main'):
                    transition.control_evidence(self.jobs, start)
                git('restore', '--staged', '--worktree', '--source', tip, str(returns.path('11.001')))
                products, qualified = transition.published(self.jobs)
                self.assertEqual(len(qualified), 48)
                self.assertEqual((products[10], qualified[10]), (source, archive))
                report = transition.boundary(self.jobs, products, qualified)
                self.assertTrue(report['dependency_verified'])
                self.assertEqual(report['annual'], 'preview only')
                for missing in [{}, qualified | {11: source}, dict(list(qualified.items())[:-1])]:
                    state = transition.boundary(self.jobs, products, missing)
                    self.assertEqual(state['development'], '57B')
                    self.assertFalse(state['dependency_verified'])
                write(cycle.report_path(57), receipt | {'owner_decision_url': ''})
                with self.assertRaisesRegex(ValueError, 'Unpublished 57B'):
                    plan.handoffs(self.jobs, published=True)
                with self.assertRaisesRegex(ValueError, 'HTTPS'):
                    plan.handoffs(self.jobs)
                receipt['package']['sha256'] = 'f'*64
                write(cycle.report_path(57), receipt)
                with self.assertRaisesRegex(ValueError, 'same bytes'):
                    plan.handoffs(self.jobs)
                (root / cycle.report_path(10)).unlink()
                with self.assertRaisesRegex(ValueError, 'Missing 10B'):
                    plan.handoffs(self.jobs)

    def test_current_recovery_preserves_each_kind_of_evidence(self):
        snapshot = transition.latest()
        self.assertEqual((snapshot['current'], snapshot['current_ids']), ('13B', []))
        self.assertEqual([snapshot['actions'][k] for k in self.batches[13]],
                         ['published', 'blocked', 'blocked'])
        self.assertEqual(snapshot['working_products']['12'], snapshot['published']['12B.001']['tested'])
        self.assertEqual(snapshot['handoffs'], {})
        self.assertEqual(snapshot['claims']['13B.001']['pr_number'], 216)
        self.assertEqual((snapshot['open_prs'], len(snapshot['pulls']), snapshot['branches']), (69, 233, 70))
        self.assertIsNone(snapshot['receiving'])
        self.assertEqual(snapshot['pulls']['216']['head'], transition.RECOVERY_13B)
        self.assertEqual(snapshot['prior']['13B.001'][-1]['head'], transition.FAILED_13B)
        self.assertTrue(snapshot['pulls']['234']['draft'])
        self.assertEqual(snapshot['actions']['13B.001'], 'claimed')
        self.assertEqual(snapshot['receipts']['24.001']['tested'], snapshot['reports']['231']['tested'])
        self.assertEqual(snapshot['actions']['24.001'], 'hold for issued base')
        self.assertEqual(snapshot['reports']['228']['status'], 'blocked')
        self.assertIn('invalid check result', snapshot['prior']['15B.001'][-1]['problem'])
        self.assertEqual(sum(bool(p['merged_at']) for p in snapshot['pulls'].values()), 81)
        self.assertEqual([sum(len(v) for k, v in snapshot[name].items() if k.startswith('11.'))
                          for name in ('assignments', 'prior', 'merged')], [0, 21, 24])
        self.assertFalse(snapshot['alternates']['11.008'][0]['still_remote'])
        self.assertEqual(snapshot['published']['11.001']['status'], 'ready')
        self.assertIn('problem', snapshot['reports']['180'])
        self.assertEqual(snapshot['reports']['218']['status'], 'blocked')
        self.assertIsNone(snapshot['prior']['14.001'][-1]['return_blob'])
        self.assertEqual(snapshot['assignments']['13B.001'][0]['status'], 'blocked')
        self.assertEqual(snapshot['published']['14.002']['status'], 'working')
        # #224 reached main before an input was issued for its execution batch.
        self.assertIn('17.001', self.batches[15])
        self.assertEqual(snapshot['published']['17.001'], snapshot['reports']['224'])
        self.assertEqual(snapshot['published']['17.001']['status'], 'working')
        self.assertEqual([pr['number'] for pr in snapshot['merged']['17.001']], [224])
        self.assertEqual(snapshot['assignments']['17.001'], [])
        self.assertEqual(snapshot['actions']['17.001'], 'hold for issued base')
        self.assertNotIn('problem', snapshot['published']['21.001'])
        self.assertEqual(snapshot['actions']['21.001'], 'hold for issued base')

    def test_missing_chain_member_duplicate_and_drift(self):
        earlier = transition.reconcile(self.capture, transition.read(transition.HERE / 'set11.json'))
        frozen = transition.read(transition.HERE / 'dec27.json')

        def replay(edit):
            data = copy.deepcopy(frozen)
            edit(data)
            return transition.progress(earlier, data, self.jobs)

        for edit in (lambda x: x['reports'].pop('190'),
                     lambda x: x['receipts']['24.001'].update(tested='b'*40),
                     lambda x: x.update(current='14'),
                     lambda x: x['dispatch'].update({'13B.001': 'ready'}),
                     lambda x: x['pulls']['160'].update(head=transition.annual.handoff.BOM_SNAPSHOT),
                     lambda x: x['pulls']['158'].update(head=transition.annual.handoff.PREVIOUS_RESEARCH), lambda x: x['published'].pop('12.003'),
                     lambda x: x['published']['11B.001'].update(tested=dispatch.SOURCE),
                     lambda x: x['published']['12.005'].update(base=dispatch.SOURCE),
                     lambda x: x['pulls']['155'].update(merged_at=None),
                     lambda x: x['claims'].update({'13.003': 'unreviewed'}),
                     lambda x: x['heads'].update({'unknown': 'd'*40})):
            with self.assertRaises(ValueError):
                replay(edit)

        def duplicate(data):
            data['pulls']['235'] = data['pulls']['190'] | dict(branch='other')
            data['heads']['other'] = data['pulls']['190']['head']
            data['reports']['235'] = data['reports']['190']

        with self.assertRaisesRegex(ValueError, 'Recheck open 13.002'):
            replay(duplicate)
        current = transition.latest()
        with patch.object(transition, 'remote_inventory', return_value={
                'heads': current['heads'].copy(), 'pulls': copy.deepcopy(current['pulls']),
                'ledger': 'f'*40}), self.assertRaisesRegex(ValueError, 'remote ledger'):
            transition.check_remote(transition.latest(), self.jobs)

        def missing_merge(*args):
            return args[-2] != frozen['pulls']['224']['head']

        with patch.object(transition, 'remote_inventory', return_value=copy.deepcopy(current)), \
                patch.object(plan, 'git_ok', side_effect=missing_merge), \
                self.assertRaisesRegex(ValueError, 'merge ancestry of #224'):
            transition.check_remote(transition.latest(), self.jobs)

    def test_no_receipt_by_pr_metadata_alone(self):
        snapshot = transition.latest()
        remote = copy.deepcopy(snapshot)
        pr = remote['pulls']['216']
        for change, why in [
                ({}, 'Require merged'),
                (dict(state='closed', merged_at='fixture'), 'Require merged'),
                (dict(draft=False), 'Blocked submission'),
                (dict(head=transition.FAILED_13B), 'Failed independent review'),
                (dict(head='a'*40, target='other'), 'Require merged')]:
            pr.update(change)
            with self.assertRaisesRegex(ValueError, why):
                transition.receiving_evidence(snapshot, remote, self.jobs, {})
        pr.update(target='main')
        with patch.object(transition, 'reviewed_control', return_value=False), \
                self.assertRaisesRegex(ValueError, 'worker input correction'):
            transition.receiving_evidence(snapshot, remote, self.jobs, {})
        remote['pulls']['158']['head'] = 'b'*40
        with self.assertRaisesRegex(ValueError, 'Reconcile PR #158'):
            transition.received(snapshot, remote, self.jobs, {})

    def test_live_reconciliation_and_race(self):
        snapshot = transition.latest()
        keys = ('main', 'heads', 'pulls', 'ledger', 'main_protected', 'status_enforcement',
                'rules', 'receipts', 'claims', 'expired')
        current = copy.deepcopy({name: snapshot[name] for name in keys})
        current['pulls']['156']['head'] = current['heads'][snapshot['pulls']['156']['branch']] = 'e'*40
        with patch.object(plan, 'git_ok', return_value=True), \
                patch.object(transition, 'remote_inventory', return_value=current), \
                patch.object(transition, 'control_evidence', return_value={'current':'13B'}):
            self.assertEqual(transition.check_remote(snapshot, self.jobs), snapshot)
        current['pulls']['216'].update(state='closed', draft=False, merged_at='fixture')
        with patch.object(plan, 'git_ok', return_value=True), \
                patch.object(transition, 'remote_inventory', side_effect=[current, current | {'ledger': 'a'*40}]), \
                patch.object(transition, 'received', return_value={'current':'14'}), \
                self.assertRaisesRegex(ValueError, 'Inventory moved'):
            transition.check_remote(snapshot, self.jobs)

    def test_control_proposal_refuses_unreviewed_source(self):
        with patch.object(transition, 'control_git', return_value=b'unknown'), \
                self.assertRaisesRegex(ValueError, 'changed main policy'):
            transition.control_patch()

    def test_live_renew_release_and_reject_mismatched_leases(self):
        snap = transition.latest()
        gate = '13B.001'
        remote = copy.deepcopy({k:snap[k] for k in (
            'main','heads','pulls','ledger','main_protected','status_enforcement',
            'rules','receipts','claims','expired')})
        remote['ledger'] = 'f'*40
        lease = remote['claims'][gate]
        lease['expires_at'] = 4102444800
        replay = dict(current='13B', current_ids=[], dispatch=snap['dispatch'].copy())
        with patch.object(plan,'git_ok',return_value=True), \
                patch.object(transition,'remote_inventory',return_value=remote), \
                patch.object(transition,'control_evidence',return_value=replay):
            updated = transition.check_remote(snap, self.jobs)
            self.assertEqual(updated['current_ids'], [])
            self.assertEqual(updated['claims'][gate], lease)
            for bad in (dict(base_sha='a'*40),dict(assignment='13.003'),dict(branch='other'),
                        dict(pr_number=190),dict(expires_at=1)):
                with patch.dict(lease,bad), self.assertRaisesRegex(ValueError, 'lease'):
                    transition.check_remote(snap, self.jobs)
            remote['claims'].clear()
            replay.update(current_ids=[gate])
            replay['dispatch'][gate] = 'blocked'
            released = transition.check_remote(snap, self.jobs)
            self.assertEqual(released['current_ids'], [gate])
            self.assertEqual(released['prior'], snap['prior'])
            with patch.dict(remote['pulls']['236'],head='a'*40), self.assertRaisesRegex(ValueError,'#236'):
                transition.check_remote(snap, self.jobs)
            with patch.dict(remote['pulls']['235'],state='closed', closed_at='fixture',
                            draft=False, merged_at='fixture'), patch.object(plan,'git_ok',return_value=False), \
                    self.assertRaisesRegex(ValueError, 'merge #235'):
                transition.check_remote(snap, self.jobs)


class OwnerCheckpointTests(unittest.TestCase):
    """No live credentials, approvals or real reservations in these checks."""

    @classmethod
    def setUpClass(cls):
        cls.jobs, _ = plan.load()
        cls.snapshot = transition.latest()
        cls.previous = transition.reconcile(transition.read(transition.HERE / 'current.json'),
                                            transition.read(transition.HERE / 'set11.json'))

    def recovery(self):
        snap = copy.deepcopy(self.snapshot)
        snap['pulls']['216']['head'] = snap['heads'][snap['pulls']['216']['branch']] = transition.REPAIRED
        for num, state in [('190', 'ready'), ('193', 'ready'), ('216', 'working')]:
            snap['reports'][num]['status'] = state
            snap['pulls'][num]['draft'] = state == 'working'
        snap['dispatch'].update({'13.002': 'ready', '13.003': 'ready', '13B.001': 'claimed'})
        return snap

    def test_reconciled_dispatch_is_read_only_and_preserves_earlier_reports(self):
        snap = self.recovery()
        initial = copy.deepcopy(self.snapshot)
        updated = transition.progress(self.previous, snap, self.jobs, verified_recovery=True)
        self.assertEqual(updated['current'], '13B')
        self.assertEqual(updated['current_ids'], [])
        self.assertIsNone(updated['receiving'])
        self.assertEqual(self.snapshot, initial)
        snap['claims'].clear()
        snap['current_ids'] = ['13B.001']
        snap['dispatch']['13B.001'] = 'working'
        transition.progress(self.previous, snap, self.jobs, verified_recovery=True)
        snap['reports']['216']['status'] = 'ready'
        snap['dispatch']['13B.001'] = 'draft'
        transition.progress(self.previous, snap, self.jobs, verified_recovery=True)
        snap['pulls']['216']['draft'] = False
        snap['dispatch']['13B.001'] = 'ready'
        transition.progress(self.previous, snap, self.jobs, verified_recovery=True)
        for invalid in (['13.003'], ['14.001'], ['68.001'], []):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                transition.progress(self.previous, snap | {'current_ids': invalid}, self.jobs, verified_recovery=True)
        with self.assertRaises(ValueError):
            transition.progress(self.previous, snap, self.jobs)

    def test_invalid_inventory_stops_before_dispatch(self):
        snap = self.snapshot
        for key, bad in [('main_protected', not snap['main_protected']), ('rules', ['changed']),
                         ('status_enforcement', 'changed'), ('pulls', {})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                transition.check_inventory(snap, snap | {key:bad})

    def test_current_audit_rejects_a_race(self):
        changed = dict(pulls={'247':{}}, ledger='old')
        with patch.object(transition, 'owner_checkpoint', return_value={}), \
             patch.object(transition, 'remote_inventory', side_effect=[changed, changed | {'ledger':'new'}]), \
             self.assertRaisesRegex(ValueError, 'Inventory moved'):
            transition.check_remote(self.snapshot, self.jobs)

    def test_current_policy_must_still_match_exact_reviewed_tree(self):
        with patch.object(transition, 'control_git', return_value=b'edited policy'):
            with self.assertRaisesRegex(ValueError, 'changed main policy'):
                transition.profile(transition.OWNER_CONTROL)
            with self.assertRaisesRegex(ValueError, 'changed main policy'):
                transition.profile(transition.PLANNING)

    def test_receipt_retirement_requires_the_actual_archive_and_inventory(self):
        # Synthetic history only. Keep the audited source immutable.
        from hashlib import sha256
        rows = {str(i): dict(branch=f'fixture/{i}', head=f'{i:040x}', merged_at='fixture')
                for i in range(5, 254)}
        rows['231'].update(merged_at=None, task='24.001')
        snapshot = {'pulls': {k:v for k,v in rows.items() if k != '231'}}
        main = 'a'*40
        new = dict(branch='fixture/maintenance', head='b'*40, state='open', target='main',
                   task='ops-fixture', merged_at=None)
        fresh = dict(pulls=rows | {'254':new}, heads={'main':main, new['branch']:new['head']}, main=main)
        digest = sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
        tag = b'\trefs/tags/archive/2026-12-31/fixture/231\n'
        with patch.object(transition,'JAN_PULLS',digest), patch.object(plan,'git_ok',return_value=True), \
                patch.object(transition,'control_git',return_value=rows['231']['head'].encode()+tag) as git:
            transition.continued_inventory(snapshot, fresh)
            bot = new | dict(task=None, branch='dependabot/pip/upgrade', dependabot=True)
            future = fresh | dict(pulls=rows | {'255':bot}, heads={'main':main, bot['branch']:bot['head']})
            transition.continued_inventory(snapshot, future)
            with patch.dict(bot, dependabot=False), self.assertRaisesRegex(ValueError, 'new PR #255'):
                transition.continued_inventory(snapshot, future)
            with patch.dict(bot, head='c'*40), self.assertRaisesRegex(ValueError, 'branch tips'):
                transition.continued_inventory(snapshot, future)
            with patch.dict(bot, state='closed', merged_at='fixture'):
                transition.continued_inventory(snapshot, future | dict(heads={'main':main}))
            for wrong in ('231', '232'):
                changed = copy.deepcopy(fresh)
                changed['pulls'][wrong]['head'] = 'c'*40
                with self.assertRaisesRegex(ValueError,'historical'):
                    transition.continued_inventory(snapshot, changed)
            with self.assertRaisesRegex(ValueError,'branch tips'):
                transition.continued_inventory(snapshot, fresh | {'heads':{'main':main}})
            git.return_value = b'd'*40 + tag
            with self.assertRaisesRegex(ValueError,'archived tip #231'):
                transition.continued_inventory(snapshot, fresh)

    def test_unassigned_refresh_is_only_an_inventory_entry(self):
        pr = dict(head='b28ce1578163cd89cdf601f87626339147411d80', branch='arena/5da39437-szm-forge',
                  target='main', draft=False, state='open', task=None, closed_at=None, merged_at=None)
        common = b'a5ceb21bc8f129fc6babf76ae26fc02c1d1bbd31'
        with patch.object(returns, 'obtain'), patch.object(transition, 'control_git', return_value=common) as git:
            transition.check_unassigned_refresh(pr, 'a'*40)
            git.assert_called_once_with('merge-base', '--all', pr['head'], 'a'*40)
            for change in [dict(head='b'*40), dict(branch='arena/other'), dict(state='closed'),
                           dict(task='14.001'), dict(merged_at='fixture'), dict(draft=True)]:
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'unassigned PR'):
                    transition.check_unassigned_refresh(pr | change, 'a'*40)
            for result in [b'', pr['head'].encode(), common+b'\n'+pr['head'].encode()]:
                git.return_value = result
                with self.assertRaisesRegex(ValueError, 'main history'):
                    transition.check_unassigned_refresh(pr, 'a'*40)

    def test_adapter_repair_requires_exact_tree_and_independent_checks(self):
        from scripts import annual_runtime, finish
        received, revision, head = 'c'*40, 'd'*40, transition.ADAPTER_TESTS
        owner = dict(login=finish.REPO.split('/')[0])
        pr = dict(task='ops-rea-adapter-tests', head=head, state='closed', merged_at='fixture',
                  draft=False, target='main', branch='test/rea-adapter-portability')
        repo = dict(ref=dict(target=dict(oid=revision)))
        candidate = dict(oid=head)
        commit = dict(oid=revision, messageBody=finish.PREFIX+'fixture')
        merged = dict(author=owner, mergedBy=owner, headRepository=dict(nameWithOwner=finish.REPO),
                      state='MERGED', isDraft=False, headRefName=pr['branch'], headRefOid=head,
                      mergeCommit=commit, commits=dict(nodes=[dict(commit=candidate)]))
        parents = (received+' '+head).encode()
        paths = (b'ai_service/evidence/tests/test_adapter.py\0'
                 b'docs/reports/ops-rea-adapter-tests/return.json\0')

        def verify(*, change=None, pull=None, history=parents, scope=paths, valid=True, ci=None, state='DONE'):
            remote = dict(pulls={'251':pr | (pull or {})}, main=revision)
            response = (repo, merged | (change or {}), pr['task'], None)
            with patch.object(finish, 'inspect', return_value=response), \
                 patch.object(transition, 'control_git', side_effect=[history, scope]), \
                 patch.object(plan, 'git_ok', return_value=valid), \
                 patch.object(finish, 'ci', return_value=ci) as checks, \
                 patch.object(annual_runtime, 'secure_checks') as security, \
                 patch.object(finish, 'follow', return_value=(state, 'fixture')) as follow:
                result = transition.adapter_successor(finish, remote, received)
                self.assertEqual(result, revision)
                checks.assert_called_once_with(candidate, False, maintenance=True)
                self.assertEqual(security.call_count, 2)
                security.assert_any_call(finish, candidate, False)
                security.assert_any_call(finish, commit, True)
                follow.assert_called_once_with(251, expected=head)

        verify()
        for change in [dict(pull=dict(head='f'*40)), dict(pull=dict(task='ops-other')),
                       dict(change=dict(mergedBy=None)), dict(change=dict(headRefOid=received)),
                       dict(change=dict(mergeCommit=commit | dict(messageBody='no replay'))),
                       dict(history=(revision+' '+head).encode()), dict(valid=False),
                       dict(scope=paths+b'ai_service/evidence/adapter.py\0'), dict(scope=b''),
                       dict(ci=('REPAIR','failed')), dict(state='VERIFY_MAIN')]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(**change)

    def test_planning_successor_holds_on_missing_evidence_or_changed_product(self):
        from scripts import finish
        head, received = 'a'*40, 'c'*40
        pr = dict(head=head, state='closed', merged_at='fixture', draft=False)
        remote = dict(pulls={'156':pr}, main='b'*40)
        parents = (received+' '+head).encode()
        for why, inputs, product in [
                ('product boundary', [b'wrong parents'], True),
                ('product boundary', [parents], False),
                ('planning scope', [parents, b'src/unrelated.cpp', b'README.md'], True),
                ('planning scope', [parents, b'README.md', b'README.md', b'no review'], True)]:
            with self.subTest(why=why), patch.object(transition, 'control_git', side_effect=inputs), \
                 patch.object(plan, 'git_ok', return_value=product), patch.object(finish,'follow') as follow, \
                 self.assertRaisesRegex(ValueError, why):
                transition.planning_successor(finish, remote, received)
            follow.assert_not_called()

    def test_planning_successor_pins_technology_and_still_freezes_all_cards(self):
        from scripts import finish
        head, received, main = 'a'*40, 'c'*40, 'b'*40
        pr = dict(head=head, state='closed', merged_at='fixture', draft=False)
        remote = dict(pulls={'156':pr}, main=main)
        path = 'docs/engineering/annual/technology.csv'
        parents = (received+' '+head).encode()
        def check(*args):
            return not (args[0]=='diff' and args[-1]==path)
        with patch.object(transition, 'control_git', side_effect=[parents,path.encode(),path.encode()]) as git, \
             patch.object(plan, 'git_ok', side_effect=check) as ok, self.assertRaisesRegex(ValueError,'planning scope'):
            transition.planning_successor(finish, remote, received)
        git.assert_any_call('diff','--no-renames','--name-only','-z',transition.OWNER_CONTROL,transition.REUSE_CANDIDATE)
        ok.assert_any_call('merge-base','--is-ancestor',transition.REUSE_CANDIDATE,head)
        ok.assert_any_call('diff','--quiet',transition.PLANNING,main,'--','agent_plans/annual')
        ok.assert_any_call('diff','--quiet',transition.REUSE_CANDIDATE,main,'--',path)

    def test_gate_needs_the_worker_criterion_not_just_its_tag(self):
        expected = returns.rows_for(returns.checklist('13.003'))
        self.assertEqual(returns.review_tags(dict(task='13.003', checks=expected)), ['C2'])
        row = next(row for row in expected if row['expected'].startswith('[C2]'))
        complete = row | dict(result='pass')
        transition.verify_combined_rows(returns, expected, dict(checks=[complete]))
        for rows in ([], [row], [complete, complete], [complete | dict(expected='[C2] A different reviewer skips it')]):
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, 'exact worker replay'):
                transition.verify_combined_rows(returns, expected, dict(checks=rows))

    def test_merge_body_requires_verified_owner_and_repository(self):
        from scripts import finish
        owner = dict(login=finish.REPO.split('/')[0])
        internal = dict(author=owner, mergedBy=owner, headRepository=dict(nameWithOwner=finish.REPO))
        transition.require_owner_merge(finish, internal)
        for key in ('author', 'mergedBy', 'headRepository'):
            for bad in (None, {'login':'another-account', 'nameWithOwner':'other/fork'}):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError,'owner-authenticated'):
                    transition.require_owner_merge(finish, internal | {key:bad})

    def test_planning_runtime_cannot_change_under_the_same_path(self):
        from scripts import finish
        head, received = 'a'*40, 'c'*40
        remote = dict(pulls={'156':dict(head=head, state='closed', merged_at='fixture', draft=False)},
                      main='b'*40)
        paths = b'scripts/annual_runtime.py\x00scripts/annual_transition.py\x00'
        calls = [(received+' '+head).encode(), paths, paths]
        with patch.object(transition, 'control_git', side_effect=calls), \
             patch.object(plan, 'git_ok', side_effect=lambda *args: 'scripts/annual_runtime.py' not in args), \
             patch.object(finish, 'inspect') as inspect, self.assertRaisesRegex(ValueError, 'planning scope'):
            transition.planning_successor(finish, remote, received)
        inspect.assert_not_called()
