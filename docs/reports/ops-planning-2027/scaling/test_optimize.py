"""Boundary cases for the advisory queue and local regression evidence."""
from dataclasses import replace
import json
import unittest

import optimize as o


class Costs(unittest.TestCase):
    def test_parallel_pages_preserve_calls(self):
        serial = o.Policy(inflight=1, page_seconds=1, permission_seconds=.5)
        slow = o.reads(61, 2, 3, serial)
        fast = o.reads(61, 2, 3, replace(serial, inflight=3))
        self.assertEqual((fast['calls'], fast['pages'], fast['rights']), (14, 8, 6))
        self.assertEqual((fast['history_s'], slow['history_s']), (7, 11))
        for field in ('calls', 'pages', 'rights', 'observations'):
            self.assertEqual(slow[field], fast[field])
        self.assertEqual(o.reads(0, 20, 5, serial)['calls'], 0)
        with self.assertRaises(ValueError):
            o.Policy(inflight=4)

    def test_budget_rollover_retains_one_set_and_all_charges(self):
        groups = [next(o.old.chain())]
        # 20 first attempts and two retries at 25 calls each, plus B and receiving.
        service = o.old.Service(30, reviewers=10, runners=8, calls=550)
        split = o.Policy(gate_separate=True)
        self.assertEqual(o.forecast(groups, service, o.Policy())['core'], 0)
        self.assertEqual(o.forecast(groups, service, split, weeks=1)['core'], 0)
        result = o.forecast(groups, service, split, weeks=2)
        self.assertEqual(result['completions'], [0, 20])
        self.assertEqual((result['calls'], result['worker_retries']), (600, 2))
        self.assertEqual(result['hours']['runner'], 18)
        self.assertEqual(result['hours']['reviewer'], 34.5)
        self.assertEqual(o.forecast(groups, replace(service, calls=549), split)['core'], 0)

    def test_interruption_and_contested_claims_never_issue_credit(self):
        groups = list(o.old.chain())[:2]
        s = o.old.Service(20, reviewers=7)
        base = o.forecast(groups, s, o.Policy())
        recovered = o.forecast(groups, s, o.Policy(interruption_interval=2))
        contested = o.forecast(groups, s, o.Policy(duplicate_boards=True))
        self.assertEqual((recovered['rebuilt'], recovered['recoveries']), (21, 1))
        self.assertEqual(recovered['calls'] - base['calls'], 2 * (2 + 7))
        self.assertEqual(contested['calls'] - base['calls'], (2 * 21 - 20) * (2 + 7))
        for scenario in (base, recovered, contested):
            self.assertEqual((scenario['core'], scenario['last']), (40, '69B.001'))

    def test_release_check_and_last_day(self):
        final = [list(o.old.chain())[-1]]
        service = o.old.Service(20)
        result = o.forecast(final, service, o.Policy(gate_separate=True))
        self.assertEqual((result['core'], result['releases'], result['pages']), (0, 1, 1))
        self.assertEqual(o.forecast(final, replace(service, gate_ci=600), o.Policy())['releases'], 0)

    def test_projection_and_recorded_checks(self):
        report = o.calculate()
        self.assertEqual(report, json.loads((o.HERE / 'operating.json').read_text()))
        for row in report['teams'].values():
            split = row['split']
            self.assertEqual(len(split['completions']), 52)
            self.assertEqual(sum(split['completions']), split['core'])
            self.assertEqual(split['core'], row['retained_approvers']['core'])
            self.assertGreater(split['core'], row['core']['serial'])
            self.assertLess(split['core'], 10400)

    def test_recorded_failure_controls(self):
        data = json.loads((o.HERE / 'preflight_controls.json').read_text())
        source = json.loads((o.HERE.parent / 'scheduling/preflight.json').read_text())
        self.assertEqual(data['revision'], source['previous']['revision'])
        self.assertEqual(len(data['trials']), 3)
        for trial in data['trials']:
            for key in ('serial', 'parallel', 'warm', 'restored'):
                self.assertTrue(trial[key]['complete'])
                self.assertEqual([t[3] for t in trial[key]['tests']],
                                 [t['output'] for t in source['previous']['results']])
                self.assertEqual([t[1:3] for t in trial[key]['tests']],
                                 [[key in ('warm', 'restored'), 0]] * 2)
            for key in ('lost', 'unknown', 'wrong', 'affected'):
                self.assertFalse(trial[key]['complete'])
                tests = {t[0]: t[1:3] for t in trial[key]['tests']}
                self.assertEqual(tests['assembly'], [False, 1])
                self.assertEqual('raster' in tests, key != 'affected')


if __name__ == '__main__':
    unittest.main()
