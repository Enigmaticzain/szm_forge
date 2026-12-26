"""The joint trials must change the engineering evidence without changing issued identities."""
import json
import math
from unittest import TestCase

from scripts import annual as a, annual_semantics as s


class SemanticTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = list(a.generate())
        cls.orders = {(r['requirement'], r['phase']):r for g in cls.groups for r in g[:-1]}
        cls.text = (a.BASE / 'interactions.txt').read_text()

    def test_reviewed_projection_is_immutable(self):
        baseline = json.loads((a.REPORT/'quality-baseline.json').read_text())
        registry = [json.loads(x) for x in (a.BASE/'registry.jsonl').read_text().splitlines()]
        s.identity(registry, baseline)
        for field in baseline['identity_fields']:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'identity'):
                s.identity([{**registry[0], field: None}] + registry[1:], baseline)

    def test_pair_partition_and_number_only_clones(self):
        lines = self.text.splitlines()
        clone = lines[2].split('|')[0]+'|'+lines[1].split('|')[1].replace('R7','R9')
        for text in (self.text.replace(lines[2], clone), self.text.replace('1 11|','1 1|',1),
                     self.text.replace(lines[6]+'\n',''), self.text.replace('@02','@04',1),
                     self.text.replace(lines[5], '4 13|Check the result.')):
            with self.assertRaises(ValueError):
                s.interactions(text)

    def test_ten_outcomes_per_case(self):
        for (key,p), r in self.orders.items():
            if p==1:
                stages = [self.orders[key, i] for i in range(1,11)]
                self.assertEqual(10,len({x['witness'] for x in stages}),key)
                self.assertIn(r['method'], r['action'])
                self.assertIn(r['negative'], stages[1]['action'])
                self.assertEqual(stages[-1]['scope'], [f"docs/reports/{stages[-1]['id']}"])
            if 3<=p<=10:
                other = self.groups[r['set']-68][r['peer']-1]
                self.assertNotEqual(other['witness'], r['witness'])
                self.assertEqual(set(r['inputs']), set(other['inputs']))
                self.assertIn(r['trial_case'], r['action'])
                self.assertIn(other['title'], r['action'])
                self.assertIn(r['inputs'][-1], r['action'])
                self.assertIn(s.SAFETY[r['track']], a.worker(r))

    def test_stale_peer_and_missing_reuse_fail(self):
        for key,p,peer in [('W01-01',3,'68.011'), ('W01-01',3,'70.011'),
                           ('W01-01',3,'69.001'), ('W38-10',1,None)]:
            r = self.orders[key,p]
            alt = {**r,'inputs':r['inputs'][:-1]+([peer] if peer else [])}
            changed = self.groups.copy()
            changed[r['set']-68] = [alt if x is r else x for x in changed[r['set']-68]]
            with self.subTest(peer=peer), self.assertRaises(ValueError):
                a.check_graph(changed)

    def test_overlap_decisions_and_extra_controls(self):
        self.assertEqual(set(s.similarities(a.read_cases())), set(s.OVERLAP))
        for (left,right),(reuse,control) in s.OVERLAP.items():
            row = self.orders[right,1]
            self.assertEqual(reuse, self.orders[left,10]['id'] in row['inputs'])
            self.assertIn(control, row['action'])
        self.assertEqual(10, sum(reuse for reuse,_ in s.OVERLAP.values()))

    def test_distinct_evidence_reaches_the_return(self):
        sample = self.groups[2]
        for i, role in [(0,'Input transformation'),(10,'Boundary validation')]:
            r = sample[i]
            self.assertEqual(r['role'],role)
            checks = a.returns.requirements(r['id'], a.worker(r))
            self.assertEqual(checks['[C2]'], r['witness'])
            self.assertIn(r['negative'],checks['[C4]'])
            self.assertIn(s.SAFETY[r['track']],checks['[C5]'])
            self.assertIn(r['witness'],a.integrate(sample))
            self.assertIn(r['trial_case'],a.integrate(sample))

    def test_corrupted_witness_and_duplicate_action(self):
        for n,field in [(2,'witness'),(0,'action')]:
            changed = self.groups.copy()
            changed[n] = self.groups[n].copy()
            changed[n][0] = {**changed[n][0], field:changed[n][10][field]}
            with self.assertRaises(ValueError):
                s.audit(changed, a.read_cases())

    def test_boundary_values(self):
        def check(key, token):
            self.assertIn(token, self.orders[key,7]['trial_case'])
        # H=0.8² H0(Q/0.8), fixed system 3+Q².
        q = math.sqrt((.8**2*30-3)/3)
        self.assertAlmostEqual(.8**2*(30-2*(q/.8)**2), 3+q*q)
        check('W18-07',f'√{q*q:.1f}')
        check('W48-09',f'{math.sqrt((30-3)/4):.5f} L/s')
        risk = lambda p: 10 + 10*p + 20*math.sqrt(p*(1-p))
        self.assertLess(risk(.1),risk(.2))
        self.assertGreater(risk(.3),risk(.2))
        check('W33-16',f'flat cost {risk(.2):.0f}')
        # Independent force derivative, including preload from compression.
        force = lambda z: 50*(.8*z+.001*z*z)*(.8+.002*z)
        k = (force(20.001)-force(19.999))/.002
        self.assertAlmostEqual(k,36.92)
        check('W35-08',f'{k:.2f} N/mm')
