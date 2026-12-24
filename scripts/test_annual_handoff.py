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
        right = f'{handoff.LIBRARY} refs/pull/158/head'
        handoff.verify_heads(left+'\n'+right)
        for sample in (left, right, '', left+'\n'+right.replace(handoff.LIBRARY, 'f'*40)):
            with self.assertRaises(ValueError):
                handoff.verify_heads(sample)

    def test_catalog_drift(self):
        catalog = dict(production=False, version=1, reviewedCheckpoint=handoff.REVIEWED,
                       researchReview=handoff.STUDY, researchResponses={'measurement':['test']},
                       capabilities={'arc':dict(boundary='original')})
        study = dict(architecture_review=dict(responses=catalog['researchResponses']))
        arch = dict(owners={'arc':'original'})
        handoff.check_catalog(catalog,study,arch)
        for patch in (dict(production=True),dict(reviewedCheckpoint=handoff.ARCH),
                      dict(researchResponses={}),dict(capabilities={'arc':dict(boundary='other')})):
            with self.assertRaises(ValueError):
                handoff.check_catalog(catalog|patch,study,arch)
        for n, week, finding in [(72,1,'NAT-05'),(73,1,'NAT-02'),(334,27,'NAT-06'),
                                 (426,36,'NAT-04'),(467,40,'UI-02')]:
            self.assertIn(finding, handoff.notes(n,week,True))

    def test_research_attachments(self):
        from unittest.mock import patch
        rows = {r['id']:r for group in annual.generate() for r in group[:-1]}
        self.assertEqual(len(handoff.PACKETS),21)
        for key, (cap, evidence, trial) in handoff.PACKETS.items():
            for value in (cap, evidence, trial, handoff.LIBRARY):
                self.assertIn(value, rows[key]['action'])
        self.assertNotIn('CAP-0012', rows['436.011']['action'])
        original = dict(records={'EIL':{}})
        url = 'https://github.com/Enigmaticzain/szm_forge/blob/'+handoff.ARCH+'/'+handoff.MANIFEST
        updated = dict(original, architecture_review=dict(manifest=url))
        master = dict(format='szm-capabilities-v1', baseline=handoff.BASELINE, aliases={'EIL':'source'},
                      architecture=url, annual_preview=handoff.PLANNING_SNAPSHOT,
                      assignments={'384.019':['CAP-0015']},
                      capabilities={'CAP-0015':dict(experiment_ids=['EXP-0011'],skill_ids=[])})
        with patch.object(handoff, 'PACKETS', {'384.019':handoff.PACKETS['384.019']}):
            handoff.verify_packets(master, original, updated)
            for delta in (dict(assignments={}),dict(annual_preview='0'*40),dict(aliases={}),
                          dict(capabilities={'CAP-0015':dict(experiment_ids=[],skill_ids=[])})):
                with self.assertRaises(ValueError):
                    handoff.verify_packets(master|delta,original,updated)

    def test_owner_drift(self):
        owner = {o:p for o,p,_ in handoff.RESERVED.values()}
        arch = dict(version=1, status='EXECUTABLE PROTOTYPE', baseline=handoff.BASELINE, owners=owner)
        plan = dict(version=1, dependsOn=['ARC-COMPONENT-001','ARC-RESULTS-001'])
        requests = dict(version=1,requests=['measurement'])
        review = dict(baseline=handoff.BASELINE, version=1, owners=dict(owner), responses={'measurement':['EIL-STEP-001']},
                      manifest='https://github.com/Enigmaticzain/szm_forge/blob/'+handoff.REVIEWED+'/'+handoff.MANIFEST)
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
