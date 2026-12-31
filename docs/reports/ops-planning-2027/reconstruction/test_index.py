"""Offline reconstruction controls. No product qualification or network access."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import index


class ReconstructionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = index.Index()

    def test_all_workers_reach_their_actual_integrator(self):
        expected = {worker['id']: group[-1]['id'] for group in self.library.groups
                    if group[-1]['phase'] != 11 for worker in group[:-1]}
        found = {}
        for name in self.library.cases:
            case = self.library.case(name)
            self.assertEqual(case["current_revision"],index.handoff.RESEARCH_HEAD)
            self.assertEqual([s['phase'] for s in case['stages']], list(range(1, 11)))
            for stage in case['stages']:
                self.assertEqual(self.library.workers[stage['worker']], name)
                found[stage['worker']] = stage['integration']
        self.assertEqual(len(found), 10400)
        self.assertEqual(found, expected)
        for bad in ('68B.001', 'W53-01', 'M01-01', '11.001'):
            with self.assertRaisesRegex(ValueError, 'Unknown case'):
                self.library.case(bad)

    def test_thread_control_and_rights(self):
        case = self.library.case('78.002')
        self.assertEqual(case, self.library.case('87.002'))
        self.assertIn('check_thread_compatibility', case['host'])
        self.assertIn('two-start 1.5 mm', case['inputs'])
        self.assertIn(f'Advance {2 * 1.5 * 3:g} mm', case['expected'])
        self.assertIn('fractional', case['reject'])
        self.assertIn('handedness', case['interaction'])
        self.assertEqual(case['stages'][-1]['scope'], ['docs/reports/87.002'])
        source = case['scoped_comparison']
        self.assertEqual(source['pin']['symbol'], 'IsoThread')
        self.assertIn('arbitrary starts', source['insufficient_for'])
        self.assertIn('W02-02', source['comparisons'])
        self.assertIn('commercial use', source['held_uses'])

    def test_upstream_quarantine_preserves_an_independent_pin(self):
        face = self.library.case('W07-01')
        self.assertIsNone(face['advisory'])
        self.assertIn('hole operation', face['upstream_hold'])
        self.assertEqual(face['scoped_comparison']['pin']['id'], 'U027')
        rotor = self.library.case('436.011')
        self.assertIsNone(rotor['advisory'])
        self.assertIsNone(rotor['scoped_comparison'])
        self.assertIn('12 rad/s and 18 rad', rotor['expected'])
        self.assertIn('zero inertia', rotor['reject'])
        for stage in rotor['stages']:
            self.assertIn('Thermal decay cannot verify rotation', stage['action'])
            self.assertIn('4 rad/s²', stage['action'])
        self.assertIn('background only', self.library.case('W24-01')['advisory'])

    def test_comparisons_are_disjoint_from_background(self):
        selected = {}
        for key, source in self.library.sources.items():
            self.assertTrue(set(source['background']).isdisjoint(source['comparisons']))
            for name in source['comparisons']:
                self.assertNotIn(name, selected)
                selected[name] = key
        self.assertEqual(len(selected), 258)
        self.assertEqual(selected, {name: row['comparison_pin']
                                    for name, row in index.semantics.decisions().items()
                                    if row['comparison_pin']})

    def test_discovery_retains_both_restrictions(self):
        leads = self.library.leads
        self.assertEqual(sum(r['commercial'] == 'hold' for r in leads.values()), 4)
        self.assertEqual(sum('error' in r['probe'] for r in leads.values()), 8)
        self.assertEqual(leads['github.com/facebookresearch/ijepa']['commercial'], 'hold')
        model = leads['huggingface.co/filapro/cad-recode-v1.5']
        self.assertEqual(model['commercial'], 'unreviewed')
        self.assertEqual(model['research_commercial'], 'incompatible')
        self.assertIn('error', model['probe'])
        self.assertIn('training', model['held_uses'])

    def test_downgraded_hold_or_stale_probe_fails(self):
        for field, value in [('commercial', 'unreviewed'), ('revision', '0' * 40)]:
            with self.subTest(field=field):
                raw, probes = [index.json.loads((index.RESEARCH / file).read_text())
                               for file in ('inventory.json', 'pins.json')]
                raw['github.com/facebookresearch/ijepa'][field] = value
                with patch.object(index.json, 'loads', side_effect=[raw, probes]):
                    with self.assertRaisesRegex(ValueError, 'Recheck discovery .*ijepa'):
                        index.discovery()

    def test_mismatched_notice_or_source_fails_before_join(self):
        pin = self.library.sources['U022']['pin']
        record = dict(source=pin['url'], version=pin['revision'], blob=pin['blob'],
                      terms=pin['evidence'][0], terms_blob=pin['notices'][0]['git_blob'])
        for field in record:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'U022'):
                index.join_record(pin, {**record, field: 'other'})

    def test_all_portable_guides_have_a_replay_and_recovery(self):
        existing = 0
        for name in self.library.guides:
            guide = self.library.skill(name)
            self.assertTrue((index.ROOT / guide['path']).is_file())
            self.assertTrue(guide['output'] and guide['step'] and guide['recovery'])
            if 'fixture' in guide:
                existing += 1
                case = self.library.case(guide['worker'])
                self.assertEqual(guide['fixture'], case['case'])
                self.assertTrue(guide['inputs'] and guide['expected'] and guide['reject'])
            else:
                self.assertTrue(guide['baseline'] and guide['comparison'] and guide['example'])
        self.assertEqual((existing, len(self.library.guides)), (10, 19))
        self.assertIn('DocumentStore', self.library.skill('explore-codebase')['output'])
        self.assertIn('class DocumentStore', (index.ROOT / 'cad_service/documents.py').read_text())
        self.assertIn('= DocumentStore(', (index.ROOT / 'cad_service/main.py').read_text())

    def test_missing_skill_step_fails(self):
        read = index.guide

        def without_step(name, folder):
            path, body = read(name, folder)
            return path, body.replace('Start with a user action', 'Removed')

        with patch.object(index, 'guide', side_effect=without_step):
            with self.assertRaisesRegex(ValueError, 'Stale portable control'):
                index.guides()


if __name__ == '__main__':
    unittest.main()
