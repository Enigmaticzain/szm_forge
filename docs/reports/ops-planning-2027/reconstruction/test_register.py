"""Exercise actual pinned source and rights joins without network or supplier access."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import register


class IntakeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = register.build()
        cls.records = cls.data['records']
        cls.cases = cls.data['cases']

    def test_all_consumers_and_holds(self):
        workers = [w for c in self.cases.values() for w in c['workers']]
        self.assertEqual(len(workers), len(set(workers)))
        self.assertEqual(len(workers), 10400)
        self.assertEqual(register.snapshot(self.data), json.loads(register.SNAPSHOT.read_text()))
        self.assertEqual({k for k, c in self.cases.items() if c['planning_status'] == 'held'},
                         register.index.handoff.HELD)
        self.assertFalse(self.cases['W09-14']['matrix']['implementations'])
        self.assertTrue(self.cases['W07-01']['earlier_hold'])

    def test_revision_scope(self):
        old = self.records['U070']['evidence']
        scipy = self.records['SRC-0202']['evidence']
        self.assertTrue(old['pin']['revision'].startswith('4b9e8594'))
        self.assertTrue(scipy['version'].startswith('8c75ae75'))
        self.assertEqual(self.cases['W14-01']['receipt']['version'], scipy['version'])
        self.assertEqual(self.cases['W14-01']['receipt']['observed']['residual'], 0)
        self.assertIn('/Inertia.mo#', self.cases['W37-11']['module']['source'])
        self.assertEqual(self.cases['W37-11']['matrix']['experiments'], 'EXP-0251')
        with self.assertRaisesRegex(ValueError, 'Unbound file'):
            register.require_pin(dict(scipy, tests=old['historical_assessment']['tests']))

    def test_distinct_evidence_and_incomplete_reviews(self):
        self.assertFalse(self.records['lead/SRC-1002']['evidence']['annual_inventory']['same_notice'])
        self.assertEqual(self.records['lead/SRC-1009']['cases'], [])
        self.assertTrue(self.records['SRC-1009']['cases'])
        self.assertIn('tests', self.records['SRC-0004']['missing_review_fields'])
        self.assertIn('license', self.records['DAT-0009']['missing_review_fields'])
        self.assertFalse(self.records['DAT-0009']['evidence']['eligibility']['simulation_ready'])

    def test_no_permission_from_code_registry_or_weight_metadata(self):
        for row in self.records.values():
            self.assertEqual(set(row['actions']), set(register.ACTIONS))
            self.assertLessEqual(set(row['actions'].values()), {'hold', 'incompatible'})
        self.assertEqual(self.records['SRC-0003']['evidence']['license'], 'Apache-2.0')
        self.assertEqual(self.records['DAT-0009']['actions']['redistribute'], 'hold')
        self.assertEqual(self.records['lead/MOD-0008']['actions']['commercial use'], 'incompatible')
        self.assertEqual(self.records['lead/SRC-1064']['actions']['train'], 'hold')

    def test_missing_or_relaxed_action_refused(self):
        item = deepcopy(self.records['DAT-0015'])
        data = dict(self.data, records={'DAT-0015': item})
        del item['actions']['convert']
        with self.assertRaisesRegex(ValueError, 'Unreviewed permission'):
            register.snapshot(data)
        item['actions']['convert'] = 'allow'
        with self.assertRaisesRegex(ValueError, 'Unreviewed permission'):
            register.snapshot(data)


if __name__ == '__main__':
    unittest.main()
