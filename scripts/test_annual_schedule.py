"""Adverse controls for annual routing, graph coverage and cost accounting."""
from copy import deepcopy
import csv
import importlib.util
from io import StringIO
import sys
import unittest
from unittest.mock import patch

from scripts import annual, annual_schedule as schedule


def load_model():
    spec = importlib.util.spec_from_file_location('scenario', schedule.HERE / 'model.py')
    module = importlib.util.module_from_spec(spec)
    with patch.object(sys, 'path', sys.path.copy()):
        spec.loader.exec_module(module)
    return module


class ScheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups = list(annual.generate())
        cls.group = cls.groups[0]
        cls.keys = [r['id'] for r in cls.group[:-1]]
        cls.model = load_model()

    def test_map_edges_and_identity(self):
        rows = list(csv.DictReader(StringIO(schedule.trace(self.groups))))
        self.assertEqual(len(rows), 10980)
        self.assertEqual(len({r['id'] for r in rows}), 10980)
        self.assertEqual(sum(len(r['inputs'].split()) for r in rows), 38586)
        self.assertEqual(sum(bool(r['owner_only']) for r in rows), 459)
        self.assertEqual({r['level'] for r in rows}, {str(i) for i in range(1, 1065)})
        for row in rows:
            self.assertEqual(row['execution_set'], row['old_set'])
        bad = deepcopy(self.groups[1])
        bad[0]['inputs'].append('50.999')
        with self.assertRaisesRegex(ValueError, 'dangling'):
            schedule.trace([self.group, bad])

    def test_no_admission_from_empty_state_or_early_B(self):
        self.assertEqual(schedule.routes(self.group, {})['write'], [])
        for states in ({'69.001': 'ready'}, {'68.001': 'passed'}, {'68B.001': 'ready'},
                       {'68B.001': 'accepted'}):
            with self.assertRaises(ValueError):
                schedule.routes(self.group, states)
        for n in (1, 0, -1, 20.5):
            with self.assertRaises(ValueError):
                schedule.routes(self.group, {}, n)

    def test_cache_never_carries_authority(self):
        schedule.reservations.cache_clear()
        stages = dict.fromkeys(self.keys, 'ready')
        first = schedule.routes(self.group, stages)
        self.assertEqual(first['write'], self.keys[:13])
        self.assertIn('cad_service/documents.py', first['shared_paths'])
        stages['68.001'] = 'writing'
        stages['68.020'] = 'repair'
        second = schedule.routes(self.group, stages)
        self.assertEqual(second['write'], ['68.020', *self.keys[1:12]])
        self.assertEqual(second['repair'], ['68.020'])
        self.assertEqual(schedule.reservations.cache_info().hits, 1)
        self.assertEqual(len(second['queued']), 7)

    def test_conflict_and_dependency_invalidation(self):
        schedule.routes(self.group, {})
        root = self.group[0]['scope'][0]
        for path in (root, root.upper() + '/new', 'cad_service', '../escape',
                     'cad_service/documents.py', 'new ui//other'):
            group = deepcopy(self.group)
            group[1]['scope'].append(path)
            with self.assertRaises(ValueError, msg=path):
                schedule.routes(group, {})
        for dependency in ('68.002', '68B.001', '69.002'):
            group = deepcopy(self.group)
            group[0]['inputs'].append(dependency)
            with self.assertRaises(ValueError):
                schedule.routes(group, {})
        for group in (self.group[1:], self.group[::-1], self.group + self.groups[1], []):
            with self.assertRaises(ValueError):
                schedule.routes(group, {})

    def test_stream_and_gate(self):
        for agents, lanes in ((20, (13, 7)), (24, (16, 8)), (30, (20, 10)), (50, (20, 20))):
            self.assertEqual(schedule.pools(agents), lanes)
            stages = dict.fromkeys(self.keys, 'review')
            stages.update(dict.fromkeys(self.keys[:9], 'testing'))
            stages['68.010'] = 'writing'
            stages['68.011'] = 'ready'
            queue = schedule.routes(self.group, stages, agents)
            self.assertEqual(len(queue['verify']), 8)
            self.assertEqual(len(queue['review']), min(9, lanes[1]))
            self.assertEqual(queue['write'], ['68.011'])
            self.assertIn('68.009', queue['queued'])
        gate = dict.fromkeys(self.keys, 'accepted')
        self.assertEqual(schedule.routes(self.group, gate)['write'], [])
        for stage in ('ready', 'repair', 'writing', 'accepted'):
            gate['68B.001'] = stage
            queue = schedule.routes(self.group, gate)
            self.assertEqual(queue['set'], '68B')
            self.assertEqual(queue['write'], ['68B.001'] if stage in ('ready', 'repair') else [])
        last = self.groups[-1]
        self.assertEqual(schedule.routes(last, dict.fromkeys(last[-1]['inputs'], 'ready'))['write'],
                         ['599.002', '599.004', '599.003', '599.001'])

    def test_independent_repair_arithmetic(self):
        # Two 10-minute writes start together. Sequential 2-minute tests feed
        # a single 3-minute reviewer. Task zero fails at 15 and repeats by 30.
        s = self.model.old.Service(agents=3, reviewers=1, runners=1, worker_ci=2, review=3)
        t, wait = self.model.pipeline((10, 10), (0,), s)
        self.assertEqual(t, 30)
        self.assertEqual(wait, {'write': 0, 'test': 2, 'review': 1})
        self.assertEqual(self.model.pipeline((10, 10), (1,), s)[0], 33)

    def test_history_inspections_are_additional_to_ci(self):
        model = self.model
        groups = [(g[:-1],g[-1]) for g in self.groups[:2]]
        s = model.old.Service(24)
        ordinary = model.forecast(groups, s)
        repeat = model.forecast(groups, s, history=True)
        self.assertEqual(repeat['calls'] - ordinary['calls'], 21 * (20 + 2))
        limited = model.replace(s, calls=ordinary['calls']//2 + 461)
        self.assertEqual(model.forecast(groups,limited,history=True)['core'], 20)
        self.assertEqual(model.forecast(groups,limited)['core'], 40)

    def test_whole_group_quota_and_failed_gate(self):
        model = self.model
        s = model.old.Service(24, retry_gate=1)
        g = [(self.group[:-1], self.group[-1])]
        # 22 workers including retries and two gate attempts, two sessions each.
        self.assertEqual(model.forecast(g, s, provider=47)['core'], 0)
        out = model.forecast(g, s, provider=48)
        self.assertEqual((out['core'], out['worker_retries'], out['gate_retries']), (20, 2, 1))
        self.assertEqual(out['hours']['integration'], 8)
        self.assertEqual(out['hours']['reviewer'], 36)
        self.assertEqual(out['hours']['runner'], 25 * .75)
        self.assertEqual(out['calls'], 625)


if __name__ == '__main__':
    unittest.main()
