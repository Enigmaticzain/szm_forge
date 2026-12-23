"""Offline negative controls for the annual plan's architecture intake."""
import unittest
from scripts import annual, annual_handoff as handoff


class Coordination(unittest.TestCase):
    def test_scope_is_exclusive(self):
        observed = {}
        for group in annual.generate():
            for row in group:
                for n, (owner, file, _) in handoff.RESERVED.items():
                    if file in row['scope']:
                        self.assertEqual(row['id'], f'{n}B.001')
                        self.assertNotIn(owner, observed)
                        self.assertIn(owner, annual.integrate(group))
                        observed[owner] = file
        self.assertEqual(len(observed), 4)

    def test_remote_drift(self):
        left = f'{handoff.ARCH} refs/pull/157/head'
        right = f'{handoff.STUDY} refs/pull/158/head'
        handoff.verify_heads(left+'\n'+right)
        for sample in (left, right, '', left+'\n'+right.replace(handoff.STUDY, 'f'*40)):
            with self.assertRaises(ValueError):
                handoff.verify_heads(sample)

    def test_owner_drift(self):
        owner = {o:p for o,p,_ in handoff.RESERVED.values()}
        arch = dict(version=1, status='EXECUTABLE PROTOTYPE', baseline=handoff.BASELINE, owners=owner)
        plan = dict(version=1, dependsOn=['ARC-COMPONENT-001','ARC-RESULTS-001'])
        requests = dict(version=1,requests=['measurement'])
        review = dict(baseline=handoff.BASELINE, version=1, owners=dict(owner), responses={'measurement':['EIL-STEP-001']},
                      manifest='https://github.com/Enigmaticzain/szm_forge/blob/'+handoff.ARCH+'/'+handoff.MANIFEST)
        records = {k:{} for ids in handoff.EVIDENCE.values() for k in ids}
        study = dict(architecture_review=review, records=records)
        handoff.verify_inputs(arch, requests, plan, study)
        for patch in (dict(baseline='a'*40), dict(version=2), dict(status='ready'),
                      dict(owners=owner|{'ARC-SOLVER-001':'foreign.py'})):
            with self.assertRaises(ValueError):
                handoff.verify_inputs(arch|patch, requests, plan, study)
        with self.assertRaises(ValueError):
            handoff.verify_inputs(arch, requests, plan, study|{'records':{}})


if __name__ == '__main__':
    unittest.main()
