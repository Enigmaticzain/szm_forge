"""Synthetic transitions only. Run python3 -B -m unittest scripts.test_simulate_annual."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
import unittest

if __package__:
    from .simulate_annual import Handoff, Hold, Report, Simulation, annual, replay
else:
    from simulate_annual import Handoff, Hold, Report, Simulation, annual, replay


class SimulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = list(annual.generate())

    def start(self):
        run = Simulation(self.groups)
        old = Handoff('57B.001', 'prior', 'product')
        self.assertRaises(Hold, run.bootstrap, 'worker', old, old)
        self.assertRaises(Hold, run.bootstrap, 'owner', old, None)
        run.bootstrap('owner', old, old)
        return run

    def test_full_graph(self):
        run = replay()
        self.assertTrue(run.released)
        self.assertEqual(len(run.accepted), 10980)
        self.assertEqual(len(run.handoffs), 533)
        self.assertEqual(len(run.claims)+len(run.pending)+len(run.branches), 0)
        self.assertEqual(run.base, run.handoffs['599B.001'].product)
        self.assertRaises(Hold, run.reserve, '68.001', 'worker', 'late', run.base)

    def test_parallel_claim_and_transfer(self):
        run = self.start()
        key = '68.001'
        def attempt(i):
            try:
                return run.reserve(key, 'worker', str(i), run.base)
            except Hold:
                return None
        with ThreadPoolExecutor(4) as pool:
            claim, = filter(None, pool.map(attempt, range(8)))
        self.assertRaises(Hold, run.reserve, '68.002', 'worker', claim.branch, run.base)
        self.assertRaises(Hold, run.reserve, '68.002', 'worker', 'new', 'old')
        self.assertRaises(Hold, run.reserve, '68.002', 'worker', 'new', run.base, 1)
        self.assertRaises(Hold, run.reserve, '68B.001', 'integrator', 'early', run.base)
        self.assertRaises(Hold, run.transfer, 'worker', claim, 'replacement', 'snapshot')
        self.assertRaises(Hold, run.transfer, 'owner', claim, 'replacement', '')
        new = run.transfer('owner', claim, 'replacement', 'snapshot')
        self.assertEqual(run.transfers, [(claim, new, 'snapshot')])
        old = Report(claim, 'h', 'p', 'p', True, 'ready')
        self.assertRaises(Hold, run.submit, 'worker', old, claim, 'h', 'p', 1)
        run.online = None
        current = replace(old, receipt=new)
        self.assertRaises(Hold, run.submit, 'replacement', current, new, 'h', 'p', 1)
        run.online = True
        run.submit('replacement', current, new, 'h', 'p', 1)

    def test_submission_and_review(self):
        run = self.start()
        c = run.reserve('68.001', 'worker', 'feature', run.base)
        r = Report(c, 'return', 'tree', 'tree', True, 'ready')
        for report in (None, {}, replace(r, passing=False), replace(r, outcome='blocked'),
                       replace(r, tested='earlier'), replace(r, inputs=('unrelated',))):
            self.assertRaises(Hold, run.submit, c.owner, report, c, r.head, r.product, 1)
        for pr in (None, replace(c, target='dev'), replace(c, branch='foreign'),
                   replace(c, repository='fork')):
            self.assertRaises(Hold, run.submit, c.owner, r, pr, r.head, r.product, 1)
        self.assertRaises(Hold, run.submit, c.owner, r, c, r.head, r.product, 2)
        run.submit(c.owner, r, c, r.head, r.product, 1)
        self.assertRaises(Hold, run.review, c.owner, r, c, r.head, r.product, True)
        self.assertRaises(Hold, run.review, 'reviewer', r, c, r.head, 'changed', True)
        self.assertRaises(Hold, run.review, 'reviewer', r, c, r.head, r.product, False)
        self.assertRaises(Hold, run.submit, c.owner, r, c, r.head, r.product, 1)
        repaired = replace(r, head='return-only')
        run.submit(c.owner, repaired, c, repaired.head, r.product, 1)
        run.review('reviewer', repaired, c, repaired.head, r.product, True)
        with self.assertRaises(TypeError):
            run.accepted[c.task] = None
        with self.assertRaises(FrozenInstanceError):
            run.accepted[c.task].report.head = 'rewrite'

    def test_verified_main(self):
        run = self.start()
        workers = []
        for row in self.groups[0]:
            key = row['id']
            actor = 'integrator' if key == run.gate else 'worker'
            c = run.reserve(key, actor, key, run.base)
            result = Report(c, key, key, key, True, 'ready')
            if actor == 'integrator':
                self.assertRaises(Hold, run.submit, actor, result, c, key, key, 1)
                result = replace(result, inputs=tuple(workers))
            run.submit(actor, result, c, key, key, 1)
            run.review('reviewer', result, c, key, key, True)
            workers.append((key, key))
        self.assertRaises(Hold, run.reserve, '69.001', 'worker', 'premature', run.base)
        merged = Handoff(key, 'merged', key)
        parents = ('prior', key)
        for seen, ancestry, passed in [(None, parents, True), (merged, parents, False),
                                       (replace(merged, product='other'), parents, True),
                                       (merged, ('wrong', key), True)]:
            self.assertRaises(Hold, run.merge, 'owner', key, 'merged', seen, ancestry, passed)
        run.merge('owner', key, 'merged', merged, parents, True)
        self.assertRaises(Hold, run.reserve, '69.001', 'worker', 'stale', 'product')
        run.reserve('69.001', 'worker', 'next', key)
        self.assertFalse(run.released)


if __name__ == '__main__':
    unittest.main()
