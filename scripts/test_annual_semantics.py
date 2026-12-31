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

    def test_expanded_applicability_and_evidence(self):
        result = s.qualify(self.groups)
        self.assertEqual(result, dict(
            expanded=10980, implementation_or_test=9360, independent_replay=1040,
            milestone=48, integration=532, procedures=23, additional_reuse_controls=73,
            quarantined=810, source_gap=5090, advisory=4500, selected_weekly_pins=258,
            regression_files=27))
        # The complete worker and receiving brief both carry the corrections.
        for group in self.groups:
            combined = a.integrate(group)
            self.assertIn(s.review(group[-1]), combined)
            for row in group[:-1]:
                text = a.worker(row)
                self.assertIn(s.reuse(row), text)
                self.assertIn(s.review(row), text)
                self.assertIn(s.instruction(row), text)
                self.assertIn(s.instruction(row), combined)
                if row.get('track_action'):
                    self.assertNotIn(row['track_action'], text)

    def test_reuse_decisions_fall_outside_word_overlap(self):
        near = set(s.similarities(a.read_cases()))
        for key, decision in s.decisions().items():
            previous = decision['prior_control']
            if previous:
                self.assertNotIn((previous, key), near)
                self.assertLess(self.orders[previous, 10]['set'], self.orders[key, 1]['set'])
                for phase in range(1, 11):
                    action = s.instruction(self.orders[key, phase])
                    self.assertIn(previous, action)
                    self.assertIn(decision['additional_proof'], action)
        # Independent controls for the changes beyond re-running the earlier example.
        self.assertAlmostEqual(4 * 9.81 - 4 * 10000 * .0008, 7.24)
        self.assertIn('7.24 N', s.instruction(self.orders['W47-08', 1]))
        self.assertIn('200 running hours', s.instruction(self.orders['W38-09', 1]))
        self.assertEqual(sum(4e6 / (60*rpm) for rpm in (500, 1000)), 200)
        self.assertLess(.6745*4.8,3.5)
        self.assertGreater(4.8,3/.6745)

    def test_rotor_speed_and_fusion_are_dimensionally_distinct(self):
        self.assertIn('4 rad/s²', s.instruction(self.orders['W37-11', 1]))
        for key in ('W37-11','W37-12'):
            for p in range(3, 11):
                text = s.instruction(self.orders[key,p])
                for variance in (1,9):
                    mean = 12 + 3 / (3+variance) * (14-12)
                    self.assertIn(f'{mean}',text)
                self.assertIn('(rad/s)²', text)
        self.assertIn('m/s', self.orders['W37-12',1]['method'])
        self.assertNotIn('detection delay', s.instruction(self.orders['W37-11',2]))

    def test_unsafe_comparisons_and_lost_overrides(self):
        for key in ('W01-17', 'W37-11', 'W41-13', 'W50-14'):
            self.assertIn('Quarantine', s.instruction(self.orders[key, 2]))
        for key, phase, control in (
            ('W18-01', 5, 'eight direction'), ('W28-07', 7, 'revision-blind'),
            ('W31-14', 7, 'accumulated gradients'), ('W34-12', 2, 'nonuniform mesh'),
            ('W45-12', 3, 'grip poses'), ('W46-17', 6, 'reversal gap')):
            self.assertIn(control, s.instruction(self.orders[key, phase]))
        for task, (_, _, proof) in a.handoff.PACKETS.items():
            row = next(r for r in self.orders.values() if r['id'] == task)
            self.assertIn(proof, s.instruction(row))

    def test_unreviewed_changes_fail_even_when_fluent(self):
        from unittest.mock import patch
        changed = self.groups.copy()
        changed[0] = self.groups[0].copy()
        first = changed[0][0]
        for field, value in [('coverage','advisory available'), ('inputs',[]),
                             ('title','Renamed project lineage'), ('hours',0),
                             ('method', 'Duplicate an existing project without preserving lineage')]:
            changed[0][0] = first | {field:value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                s.qualify(changed)
        with patch.dict(s.decisions()['W02-01'], comparison_pin='U109'):
            with self.assertRaisesRegex(ValueError,'Unpinned'):
                s.decision(self.orders['W02-01',1])
        with patch.dict(s.decisions()['W20-19'],additional_proof=''):
            with self.assertRaisesRegex(ValueError,'Missing distinction'):
                s.qualify(self.groups)
