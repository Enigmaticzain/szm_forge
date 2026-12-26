"""Independent arithmetic and refusal cases for the read-only operating scenarios."""
from dataclasses import replace
import unittest

from operating import (BRIDGE, TEAMS, Service, chain, demand, elapsed, forecast, inventory,
                       needs, pipeline, prefix, reviewer_sweep, schedule, variants)


class OperatingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = list(chain())
        cls.stretch = dict(variants(50))['stretch']

    def test_registry_reference(self):
        self.assertEqual(forecast(self.groups, 'expected')[:2], ('254B.001', 3660))
        stats = inventory(self.groups)
        self.assertEqual(stats['worker_path_h'], 52 * 52 + 12 * 8)
        self.assertEqual(stats['worker_effort_h'], 52 * 52 * 20 + 12 * (5 + 8 + 6 + 8))
        self.assertEqual(stats['gate_path_h'], 520 * 4 + 12 * 8)
        self.assertEqual(stats['shared_reservations'], 463)

    def test_refuse_in_set_dependency_and_write_collision(self):
        rows, gate = self.groups[0]
        for change in (dict(inputs=[BRIDGE, rows[1]['id']]),
                       dict(scope=[rows[1]['scope'][0] + '/conflict.py'])):
            with self.assertRaises(ValueError):
                inventory([([dict(rows[0], **change), *rows[1:]], gate)])

    def test_parallel_work_and_review(self):
        self.assertEqual(schedule([0] * 3, 2, [1, 5, 3]), [5, 3, 4])
        s = Service(24)
        rows, _ = self.groups[0]
        # 20 writers. Four runners and four reviewers. The first four enter
        # review after 45 minutes. The last four exit after five review waves.
        self.assertEqual(pipeline(rows, s), 360 + 45 + 5 * 90)
        self.assertEqual(pipeline(rows, replace(s, streamed=False)), 360 + 5 * (45 + 90))

    def test_full_retries_cost_time_without_new_credit(self):
        service = Service(24, retry_gate=1)
        _, row = next(demand(self.groups, service))
        self.assertEqual(row['core'], 20)
        self.assertEqual(row['repair'], 360 + 45 + 90)
        self.assertEqual(row['runner'], (22 + 2 + 1) * 45)
        self.assertEqual(row['reviewer'], (22 + 2) * 90)
        self.assertEqual(row['failed'], 240 + 45 + 90 + 15)
        self.assertEqual(row['combined'], row['failed'] + 15 + 45)
        self.assertEqual(elapsed(row), 855 + 495 + 390 + 450)

    def test_holds(self):
        self.assertIsNone(prefix(self.groups, self.stretch, bridge=False)['last'])
        self.assertEqual(prefix(self.groups, self.stretch, hold='70B.001')['last'], '69B.001')
        stopped = prefix(self.groups, self.stretch, laptop=False)
        self.assertEqual((stopped['last'], stopped['core'], stopped['releases']),
                         ('107B.001', 800, 0))
        for key in ('runner_budget', 'calls', 'scratch'):
            self.assertEqual(prefix(self.groups, replace(self.stretch, **{key: 0}))['core'], 0)

    def test_weekly_budget_reservations(self):
        # Exactly one first-pass 20-worker group fits 550 calls each week.
        s = replace(self.stretch, calls=550, retry_workers=0, retry_gate=0)
        out = prefix(self.groups, s)
        self.assertEqual((out['last'], out['core'], out['releases']), ('119B.001', 1020, 1))

    def test_release_credit_and_year_end(self):
        done = prefix(self.groups, self.stretch)
        self.assertEqual((done['last'], done['core'], done['cases'], done['releases']),
                         ('599B.001', 10400, 1040, 12))
        needs_50 = needs(self.groups, self.stretch)
        self.assertEqual(needs_50['dec31_service_hours'], round((480 + 45 * 2 + 90 + 60 + 5) / 60, 3))
        self.assertLess(needs_50['peak_staffed_hours'], 168)
        self.assertGreater(needs(self.groups, replace(self.stretch, minutes_per_hour=31))
                           ['peak_staffed_hours'], 168)
        # A repair and both attempts still need to fit the isolated final day.
        late = replace(self.stretch, retry_gate=532)
        self.assertEqual(prefix(self.groups, late)['last'], '599B.001')
        rows, gate = self.groups[-1]
        delayed = self.groups[:-1] + [(rows, dict(gate, hours=9))]
        self.assertEqual(prefix(delayed, late)['last'], '598B.001')

    def test_staffing_sensitivity(self):
        for n, expected in zip(TEAMS, (1560, 1560, 1840, 1940), strict=True):
            models = dict(variants(n))
            self.assertEqual(prefix(self.groups, models['combined'])['core'], expected)
            self.assertLess(prefix(self.groups, models['barriers'])['core'], expected)
            self.assertLessEqual(models['combined'].writers + models['combined'].reviewers, n)
        result = reviewer_sweep(self.groups, dict(variants(20))['combined'])
        self.assertEqual(result, dict(core=1680, reviewers=[7, 8]))

    def test_invalid_assumptions(self):
        for options in (dict(reviewers=0), dict(reviewers=20), dict(staffed=169),
                        dict(reserve=100), dict(retry_gate=-1), dict(runners=0)):
            with self.assertRaises(ValueError):
                Service(20, **options)


if __name__ == '__main__':
    unittest.main()
