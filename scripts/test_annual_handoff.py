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

    def test_bom_acceptance(self):
        gate = annual.integrate(next(g for g in annual.generate() if g[-1]['set']==71))
        for phrase in ('72000 mm³', '0.5616 kg', '0.2808 kg', '7800 kg/m³', 'wrong finite mass',
                       'legacy read after restart', handoff.CURRENT, handoff.REPAIR):
            self.assertIn(phrase, gate)

    def test_remote_drift(self):
        left = f'{handoff.ARCH} refs/pull/157/head'
        right = f'{handoff.RESEARCH_MERGE} refs/pull/158/head'
        both = left+'\n'+right
        right += f'\n{handoff.REPAIR_HEAD} refs/pull/160/head'
        handoff.verify_heads(left+'\n'+right)
        older = [left+'\n'+right.replace(handoff.RESEARCH_MERGE, sha)
                 for sha in ('f'*40, handoff.RESEARCH_HEAD, handoff.RESEARCH_SYNC)]
        for sample in (left, right, both, '', *older):
            with self.assertRaises(ValueError):
                handoff.verify_heads(sample)

    def test_research_advisory_stays_unqualified(self):
        from math import exp, hypot
        from unittest.mock import patch
        from hashlib import sha256
        old, refs = handoff.current_inputs()
        # Check the six value controls independently of the source reports.
        controls = {'W03-01':2, 'W03-10':10, 'W03-16':hypot(8*2,100*.1),
                    'W21-03':(1-exp(-2))/2, 'W21-04':2*.75/(1-.75),
                    'W21-05':2*(1-exp(-.5*(1-exp(-1))))}
        self.assertEqual(controls.keys(),handoff.ADVISORY.keys())
        for case,value in controls.items():
            self.assertEqual(old[case]['status'],'gap')
            self.assertNotIn(case,refs['candidates'])
            _,code,_,_,unit = handoff.ADVISORY[case]
            source = dict(commercial='review',maturity='R2',license='review separately')
            trial = dict(observed=value,unit=unit)
            review = dict(trial,case=case,version='v1',decision='accept',negative='rejected',rights='hold',
                          limits='advisory',independent_replay=True,negative_passed=True)
            method = code if case.startswith('W21-') else source
            evidence = dict(case=case, benchmark=trial, source=method)
            row = dict(scope='advisory research only',case=case,version='v1',worker='a',reviewer='b',
                       report=review,submission=dict(evidence=evidence))
            handoff.advisory_return(case,row,source)
            bad = dict(observed=value+1,unit=unit)
            for delta in (dict(reviewer='a'),dict(scope='production'),dict(case='other'),dict(version='v2'),
                          dict(report=review | {'negative':''}),dict(report=review | {'rights':''}),
                          dict(report=review | {'unit':'other'}),
                          dict(report=review | bad,submission=dict(evidence=evidence | {'benchmark':bad})),
                          dict(submission=dict(evidence=evidence | {'source':'other' if method==code else {**source,'license':'other'}}))):
                with self.subTest(case=case, fields=delta.keys()), self.assertRaises(ValueError):
                    handoff.advisory_return(case,row | delta,source)
            with self.assertRaises(ValueError):
                handoff.advisory_return(case,row,dict(source,commercial='approved'))
            if case.startswith('W21-'):
                with self.assertRaises(ValueError):
                    handoff.advisory_return(case,dict(row,report=dict(review,negative_passed=False)),source)
        raw = b'case,title\nW03-01,A\nW03-01,B\n'
        with patch.object(handoff.subprocess,'check_output',return_value=raw), self.assertRaisesRegex(ValueError,'Duplicate'):
            handoff.research_table(handoff.RESEARCH_MERGE,'coverage.csv',sha256(raw).hexdigest())

    def test_repair_coordination(self):
        rows = [dict(slot=n,owner=owner,path=path,references=['control'])
                for n,(owner,path,_) in handoff.RESERVED.items()]
        source = dict(planner='38058b2bacb742c168c82451e27aac60804d7cbd',
                      research=handoff.LIBRARY, activated=False, reservations=rows)
        handoff.verify_reservations(source, {'control':{}})
        for change in [dict(activated=True),dict(research=handoff.STUDY),dict(reservations=rows[:-1]),
                       dict(reservations=rows+[rows[0]]),
                       dict(reservations=[dict(rows[0],path='new.py')]+rows[1:])]:
            with self.assertRaises(ValueError):
                handoff.verify_reservations(source|change, {'control':{}})
        with self.assertRaises(ValueError):
            handoff.verify_reservations(source, {})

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

    def test_expanded_crosswalk(self):
        rows = {r['id']:r for g in annual.generate() for r in g[:-1] if r['phase']<=10}
        self.assertEqual(len(rows),10400)
        self.assertEqual(sum('partial in research' in r['coverage'] for r in rows.values()),5310)
        for n in range(436,446):
            body = annual.worker(rows[f'{n}.011'])
            self.assertIn('rejected thermal analogy',body)
            self.assertNotIn('CAP-0012',body)
        self.assertIn('EXP-0242',rows['242.004']['coverage'])
        self.assertIn('16.67%',rows['211.005']['research'])
        transient = [r for r in rows.values() if r['week']==24 and 'EXP-0211' in r['coverage']]
        self.assertEqual(len(transient),110)
        self.assertTrue(all('spatial discretization background only' in r['research'] for r in transient))
        cases, refs = handoff.coverage()
        for patch in (dict(title='Moved'),dict(pins=[]),dict(set=69)):
            with self.assertRaises(ValueError):
                handoff.attach(rows['68.001']|patch,cases,refs)

    def test_updated_research_uses_case_specific_module(self):
        rows = {r['id']:r for g in annual.generate() for r in g if 'selection' in r}
        self.assertEqual(sum(r['selection']['status']=='partial' for r in rows.values()),3950)
        for n in range(436,446):
            text = annual.worker(rows[f'{n}.011'])
            for term in ('Inertia.mo','EXP-0251','CAP-0022','36 J',handoff.LATEST_RESEARCH):
                self.assertIn(term,text)
            for term in ('IdealGear.mo','CAP-0012','EXP-0117'):
                self.assertNotIn(term,text)
        self.assertIn('correlate',rows['436.007']['selection']['text'])
        self.assertEqual(rows['436.011']['selection']['status'],'partial')
        current, links = handoff.current_inputs()
        previous, refs = handoff.coverage()
        for case in handoff.HELD:
            self.assertEqual(rows[current[case]['first_worker']]['selection']['status'],'held')
        for case in ('W01-10','W04-08'):
            first = rows[current[case]['first_worker']]
            self.assertEqual(first['selection']['status'], 'partial')
            self.assertIn('Recheck EXP-0273', annual.worker(first))
            self.assertIn('mate_references', annual.worker(first))
        current['W37-11']['experiments']='EXP-0117'
        with self.assertRaises(ValueError):
            handoff.current_review(rows['436.011'],current,links,previous,refs)

    def test_candidate_requires_unchanged_controls(self):
        g = next(annual.generate())
        current, links = handoff.current_inputs()
        previous, refs = handoff.coverage()
        self.assertEqual(len(links['candidates']),12)
        self.assertEqual(g[0]['selection']['status'],'candidate')
        self.assertIn('EXP-0311',annual.worker(g[0]))
        self.assertIn('SRC-1235',annual.integrate(g))
        self.assertIn('No registered experiment',annual.worker(g[4]))
        for field in ('method','target','negative'):
            with self.assertRaises(ValueError):
                handoff.current_review(g[0] | {field:'changed'},current,links,previous,refs)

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
