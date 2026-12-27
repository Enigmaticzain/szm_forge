"""Offline refusal controls for the private annual replay journal."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts import annual_index as idx


def fixture(n):
    empty = dict(pageInfo=dict(hasNextPage=False),nodes=[])
    tip = dict(oid='a'*40,statusCheckRollup={'contexts':deepcopy(empty)})
    return dict(number=n,state='MERGED',headRef={'target':tip},headRefOid=tip['oid'],baseRefName='main',
                commits={'nodes':[{'commit':tip}]},mergeCommit=None,reviewThreads=deepcopy(empty),
                latestOpinionatedReviews=empty | {'nodes':[dict(state='APPROVED',author={'login':'bob'})]})


class Index(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'memo'
        self.calls = []
        self.rows = [dict(receiving=str(i), ownership='a',review='b',dependency='c') for i in range(3)]

    def refresh(self, **options):
        def observe(stats):
            for i,row in enumerate(self.rows):
                def check(i=i):
                    self.calls.append(i)
                    if self.rows[i]['review']=='revoked':
                        raise ValueError('Hold')
                yield idx.Batch(str(i),21,row,check)
        self.calls.clear()
        return idx.refresh(self.path,'test',observe,**options)

    def test_cold_warm_append_and_rebuild(self):
        self.assertEqual(self.refresh()['checked'],63)
        self.assertEqual(self.refresh()['reused'],63)
        self.assertEqual(self.calls,[])
        self.rows.append(self.rows[-1] | {'receiving':'4'})
        self.assertEqual(self.refresh()['checked'],21)
        self.assertEqual(self.calls,[3])
        self.assertEqual(self.refresh(rebuild=True)['checked'],84)

    def test_changed_dependency_ownership_and_review(self):
        self.refresh()
        for field in ['ownership','dependency','review']:
            self.rows[1][field]='modified'
            self.assertEqual(self.refresh()['causes'],[field])
            self.assertEqual(self.calls,[1,2])
            self.assertEqual(self.refresh()['checked'],0)

    def test_revocation_never_restores_automatically(self):
        self.refresh()
        self.rows[1]['review']='revoked'
        for _ in range(2):
            with self.assertRaisesRegex(ValueError,'Hold'):
                self.refresh()
        self.rows[1]['review']='b'
        self.assertEqual(self.refresh()['checked'],42)
        records = idx.audit(self.path)
        self.assertEqual(len(records),4)
        self.assertEqual(records[2]['stats']['invalidated'],2)
        self.assertEqual(records[1]['stats']['denied'],'ValueError')

    def test_rollback_or_rewritten_gate_persists_across_restarts(self):
        self.refresh()
        row = self.rows.pop()
        for mode in [False,True]:
            with self.assertRaisesRegex(ValueError,'shortened'):
                self.refresh(rebuild=mode)
        self.rows.append(row | {'receiving':'other'})
        with self.assertRaisesRegex(ValueError,'rewritten'):
            self.refresh()

    def test_damaged_proof_requires_replay(self):
        self.refresh()
        with sqlite3.connect(self.path/'history.sqlite') as db:
            db.execute("UPDATE verified SET proof=x'11' WHERE position=1")
        self.assertEqual(self.refresh()['causes'],['integrity'])
        self.assertEqual(self.calls,[1,2])

    def test_incomplete_observation_clears_unread_suffix(self):
        self.refresh()
        def partial(stats):
            yield idx.Batch('0',21,self.rows[0],lambda:None)
            raise TimeoutError('unavailable')
        with self.assertRaises(TimeoutError):
            idx.refresh(self.path,'test',partial)
        self.assertEqual(self.refresh()['checked'],42)

    def test_concurrent_clients_never_consume_partial_replay(self):
        def work(_):
            def observe(stats):
                yield idx.Batch('68B',21,self.rows[0],lambda:None)
            return idx.refresh(self.path,'same',observe)['checked']
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(sum(pool.map(work,range(12))),21)


class LiveReads(unittest.TestCase):
    def setUp(self):
        self.repo = {'ref':{'target':{'oid':'tip'}},'p1':fixture(1)}
        self.auth = 'write'
        self.calls = []
        self.stats = {}

    def api(self,*args):
        self.calls.append(args[0])
        if args[0]=='graphql':
            return dict(data=dict(repository=self.repo,rateLimit=dict(cost=2)))
        return dict(permission=self.auth)

    def fetch(self,numbers=(1,)):
        return list(idx.fresh('org/name','tip',numbers,self.api,self.stats))

    def test_roles_fresh_each_time(self):
        nums=list(range(1,idx.WIDTH+2))
        self.repo.update({f'p{i}':fixture(i) for i in nums})
        self.assertEqual(len(self.fetch(nums)),len(nums))
        self.assertEqual(self.stats,dict(pages=2,points=4,rights=1,observed=len(nums)))
        self.auth = 'read'
        self.assertEqual(self.fetch()[0][1],{'bob':'read'})
        self.assertEqual(len(self.calls),5)

    def test_partial_forked_stale_or_duplicate_reads(self):
        for change in [dict(headRefOid='d'*40),dict(baseRefName='fork'),dict(number=4),
                       dict(reviewThreads={'nodes':[],'pageInfo':{'hasNextPage':True}})]:
            self.repo['p1']=fixture(1) | change
            with self.assertRaises(ValueError):
                self.fetch()
        for seq in [(1,1),(2,),(True,),('1)',)]:
            with self.assertRaises(ValueError):
                self.fetch(seq)
        self.repo.update(p1=fixture(1),ref={'target':{'oid':'moved'}})
        with self.assertRaisesRegex(ValueError,'Main moved'):
            self.fetch()
        with self.assertRaisesRegex(ValueError,'Partial'):
            list(idx.fresh('org/name','tip',[1],lambda *args:{'errors':['quota']},{}))
