"""Negative controls for the planning evidence index. No command from JSON runs."""
from copy import deepcopy
import json
import unittest

import acceptance as a


class AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = a.read()
        cls.source = (a.HERE / 'DIRECTIVE.md').read_text(encoding='utf-8')
        cls.matrix = a.validate(cls.data, cls.source)

    def reject(self, key, reason, **changes):
        data = deepcopy(self.data)
        next(row for row in data['rows'] if row['id'] == key).update(changes)
        with self.assertRaisesRegex(ValueError, reason):
            a.validate(data, self.source)

    def test_directive_and_historical_checklist(self):
        original = json.loads((a.HERE / 'progress.json').read_text())['deliverables_to_sign_off']
        self.assertEqual([self.matrix[f'41.{n}']['original_requirement'] for n in range(1, 44)],
                         original)
        self.assertEqual(list(self.matrix)[43:], [f'42.{letter}' for letter in 'ABCDEFGHIJKLMNOPQRST'])
        self.assertEqual(a.GAPS, {'planning implementation', 'historical execution', 'external authorization',
                                  'hardware', 'engineering uncertainty', 'future product work'})
        self.assertEqual({r['gap_class'] for r in self.matrix.values()},
                         (a.GAPS - {'planning implementation'}) | {None})

    def test_published_decision_matches_rows(self):
        checkpoint = json.loads((a.HERE/'progress.json').read_text())['receiving_checkpoint']
        statuses = ('documented', 'partial', 'blocked')
        decision = {s:[key for key,row in self.matrix.items() if row['current_status']==s] for s in statuses}
        self.assertEqual(checkpoint['disposition'], decision)
        self.assertEqual([len(decision[s]) for s in statuses],[48,12,3])
        self.assertEqual(decision['blocked'], ['42.J','42.N','42.R'])

    def test_rehearsal_chain(self):
        for name in ['rehearsal.json','rehearsal-current.json']:
            report = json.loads((a.HERE / name).read_bytes(), object_pairs_hook=a.unique)
            self.check_trace(report)
            if name=='rehearsal-current.json':
                self.assertEqual(report['ownership'], json.loads((a.HERE/'legacy/dec27.json').read_bytes())['main'])
                for group in report['sets']:
                    self.assertIn('receiving CI failure and changes requested both refused',group['controls'])

    def check_trace(self, report):
        self.assertIn('No production credit', report['scope'])
        first, second = report['sets']
        self.assertEqual(first['received'], second['input'])
        combined = []
        for n, item in enumerate((first,second),68):
            self.assertEqual((item['batch'],item['next'],item['transport_rows']), (n,f'{n+1}.001',142))
            self.assertEqual(set(item['observations']), {f'{n}.003', f'{n}.017'})
            self.assertTrue({'duplicate owner refused','overlapping scope refused','duplicate PR held',
                             'failed CI routed and exact head rechecked','wrong receiving tree refused',
                             'old report rejected on new base','replacement acquired original branch'}
                            <= set(item['controls']))
            self.assertEqual(len({item['input'],item['gate_head'],item['received']}),3)
            self.assertGreater(item['total_s'],item['integration_s']+item['resume_s'])
            for lines in item['observations'].values():
                self.assertTrue(lines)
                combined.extend(lines)
            self.assertEqual(combined, item['combined'])
        self.assertIn('wrong revision failed, repaired on same ID', first['controls'])
        self.assertIn('0.000703125',combined[-1])

    def test_wrong_ids_even_at_full_count(self):
        for key in ['41.2', '42.A', '42.U']:
            with self.subTest(key=key):
                self.reject('41.1', 'directive order', id=key)
        data = deepcopy(self.data)
        data['rows'].pop()
        with self.assertRaisesRegex(ValueError, 'directive order'):
            a.validate(data, self.source)

    def test_original_text_and_directive_drift(self):
        line = self.matrix['42.T']['original_requirement']
        self.reject('42.T', 'altered original', original_requirement=line[:-1])
        with self.assertRaisesRegex(ValueError, 'altered original'):
            a.validate(self.data, self.source.replace(line, line + ' Another duty.'))
        with self.assertRaisesRegex(ValueError, 'numbering changed'):
            a.validate(self.data, self.source.replace(line, line + '\n\nU. New duty.'))

    def test_missing_and_placeholder_data(self):
        data = deepcopy(self.data)
        del data['rows'][0]['acceptance_test']
        with self.assertRaisesRegex(ValueError, 'missing fields'):
            a.validate(data, self.source)
        for field in ['current_implementation', 'reproduction_command', 'corrective_action',
                      'responsible_role', 'acceptance_test']:
            with self.subTest(field=field):
                self.reject('41.1', 'Invalid', **{field: ' TBD '})
        self.reject('41.1', 'malformed evidence', actual_evidence={})
        with self.assertRaisesRegex(ValueError, 'Duplicate JSON key'):
            json.loads('{"id":"41.1","id":"41.2"}', object_pairs_hook=a.unique)

    def test_citation_requires_real_local_witness(self):
        for change, reason in [
            (dict(path='../private'), 'invalid evidence path'),
            (dict(path='docs/reports/ops-planning-2027/acceptance.json'), 'invalid evidence path'),
            (dict(path='no-such-file'), 'invalid evidence path'),
            (dict(excerpt='this replacement text was never observed'), 'stale evidence'),
            (dict(observation='   '), 'observation'),
        ]:
            with self.subTest(change=change):
                self.reject('41.1', reason,
                            actual_evidence=self.matrix['41.1']['actual_evidence'] | change)

    def test_command_is_data_and_must_match_a_known_lookup(self):
        for cmd in ['true', 'python3 -B scripts/plan.py --annual generate',
                    'python3 -B scripts/plan.py --annual inspect 600.001',
                    'python3 -B scripts/plan.py --annual operate --launch',
                    'python3 -B -m unittest scripts.test_annual.AnnualTests.test_unavailable',
                    'grep -nF -- unrelated agent_plans/README.md']:
            with self.subTest(cmd=cmd):
                self.reject('41.1', 'invalid reproduction command', reproduction_command=cmd)

    def test_gap_and_status_cannot_confer_approval(self):
        self.reject('41.1', 'invalid status', current_status='approved')
        self.reject('42.N', 'unresolved gap', current_status='documented')
        self.reject('42.N', 'remaining gap', remaining_gap=None)
        self.reject('42.N', 'unclassified gap', gap_class='device pending')
        self.assertEqual(self.matrix['42.N']['gap_class'], 'hardware')
        self.assertEqual(self.matrix['42.N']['current_status'], 'blocked')
        self.assertNotEqual(self.matrix['42.R']['current_status'], 'documented')


if __name__ == '__main__':
    unittest.main()
