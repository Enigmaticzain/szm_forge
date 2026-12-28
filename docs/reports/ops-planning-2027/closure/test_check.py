"""Offline controls. All generated traces are disposable test data."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import check as c

HEAD = '1' * 40
OLD = '2' * 40
DIGEST = '3' * 64


class ClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.keys, cls.gates, cls.cases = c.audit()

    def test_open_rows_and_exact_subject_counts(self):
        expected = [10400, 48, 307, 20, 2, 1, 10980, 1, 1040, 1, 1, 21, 4, 1041, 532]
        self.assertEqual([len(self.keys[k]) for k in self.rows], expected)
        self.assertEqual(set(self.rows), set(c.CONTROLS))
        self.assertEqual(c.BLOCKED, {'42.J', '42.N', '42.R'})
        for status in ['partial', 'documented']:
            with self.assertRaises(ValueError):
                c.validate_open(self.rows | {'42.J': {'current_status': status}})

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'export.json'
        self.data = dict(requirement='42.I', candidate=HEAD, items={})
        self.item = self.data['items']['68.017'] = dict(
            producer='fixture', reviewer='test-reader', trace=None,
            citations={k: 'test-only ' + k for k in c.CONTROLS['42.I'].split()},
            metrics=dict(coarse_relative=0.166, fine_relative=0.00065))
        lines = dict(requirement='42.I', candidate=HEAD, subject='68.017', producer='fixture',
                     reviewer='test-reader', metrics=json.dumps(self.item['metrics'], sort_keys=True),
                     **self.item['citations'])
        content = '\n'.join(f'{k}={v}' for k, v in lines.items()).encode()
        self.item['trace'] = sha256(content).hexdigest()
        self.trace = self.path.parent / self.item['trace']
        self.trace.write_bytes(content)

    def verify(self, candidate=HEAD, digest=None):
        raw = json.dumps(self.data).encode()
        self.path.write_bytes(raw)
        c.verify('42.I', self.keys['42.I'], self.gates, self.cases, self.path,
                 digest or sha256(raw).hexdigest(), candidate)

    def test_export_is_read_only_and_leaves_open(self):
        self.verify()
        self.assertEqual(self.rows['42.I']['current_status'], 'partial')
        self.assertEqual(set(self.path.parent.iterdir()), {self.path, self.trace})

    def test_pins_and_coverage(self):
        with self.assertRaisesRegex(ValueError, 'candidate'):
            self.verify(candidate=OLD)
        with self.assertRaisesRegex(ValueError, 'index bytes'):
            self.verify(digest=DIGEST)
        self.data['items'] = {'68.018': self.item}
        with self.assertRaisesRegex(ValueError, 'Coverage'):
            self.verify()
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            c.parse('{"x":1,"x":1}')

    def test_trace_changes_or_symlinks(self):
        self.trace.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'changed trace'):
            self.verify()
        self.trace.unlink()
        self.trace.symlink_to(self.path)
        with self.assertRaisesRegex(ValueError, 'linked trace'):
            self.verify()

    def test_contradictory_trace_even_with_matching_digest(self):
        data = self.trace.read_bytes() + b'\nreviewer=other'
        digest = self.item['trace'] = sha256(data).hexdigest()
        (self.path.parent / digest).write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'ambiguous trace'):
            self.verify()

    def test_review_and_observation_drift(self):
        self.item['reviewer'] = self.item['producer']
        with self.assertRaisesRegex(ValueError, 'self-review'):
            self.verify()
        self.item['reviewer'] = 'test-reader'
        self.item['metrics']['fine_relative'] = .0001
        with self.assertRaisesRegex(ValueError, 'metrics differ'):
            self.verify()
        self.item['citations']['inputs'] = 'other observations'
        with self.assertRaisesRegex(ValueError, 'uncited'):
            self.verify()

    def observe(self, row, key, values):
        c.measurements(row, key, values, HEAD, self.gates, self.cases)

    def test_rotor_and_mesh(self):
        rotor = dict(rad_s=12, rad=18, zero_inertia='refused')
        self.observe('42.F', 'W37-11', rotor)
        for bad in [dict(rad=12), dict(zero_inertia='accepted')]:
            with self.assertRaises(ValueError):
                self.observe('42.F', 'W37-11', rotor | bad)
        for bad in [dict(fine_relative=.001), dict(coarse_relative=.001),
                    dict(fine_relative=False), dict(fine_relative=float('nan'))]:
            with self.assertRaises(ValueError):
                self.observe('42.I', '68.017', self.item['metrics'] | bad)

    def test_wrong_totals_and_incomplete_stage_lineage(self):
        refusal = 'refused_mass_and_volume_separately'
        bom = dict(quantity=2, kg=.5616, mm3=72000, publication=refusal,
                   legacy_restart=refusal, unknown_density='incomplete')
        self.observe('42.Q', '71B.001', bom)
        for bad in [dict(kg=.2808), dict(mm3=1), dict(unknown_density='zero'),
                    dict(legacy_restart='accepted'), dict(publication='unchecked')]:
            with self.assertRaises(ValueError):
                self.observe('42.Q', '71B.001', bom | bad)
        with self.assertRaises(ValueError):
            self.observe('42.Q', 'W01-01', dict(workers=self.cases['W01-01'][:-1], received=HEAD))

    def test_hardware_and_stale_install(self):
        trial = dict(startup_s=2, peak_mib=20, frame_ms=5, cancel_s=1)
        self.observe('41.28', 'standard', dict(cold=[trial]*5, warm=[trial]*5))
        with self.assertRaises(ValueError):
            self.observe('41.28', 'standard', dict(cold=[trial]*5, warm=[trial]*4))
        build = dict(source=HEAD, package=DIGEST, executable=DIGEST, ui=DIGEST,
                     loaded_ui=DIGEST, displayed_source=HEAD)
        self.observe('41.30', 'build', build)
        for key, bad in [('rollback', {}), ('clean', dict(loaded_ui='4'*64)),
                         ('upgrade', dict(displayed_source=OLD))]:
            with self.assertRaises(ValueError):
                self.observe('42.N', key, build | bad)

    def test_stale_ci_and_wrong_receiving_tree(self):
        for row in ('41.40', '42.H'):
            with self.assertRaises(ValueError):
                self.observe(row, self.keys[row][0], dict(tested=HEAD, reviewed=HEAD, ci=OLD))
        gate = dict(head=HEAD, reviewed=HEAD, ci=HEAD, combined=HEAD,
                    received=OLD, tree=HEAD, received_tree=HEAD)
        self.observe('42.J', '68B.001', gate)
        for bad in [dict(reviewed=OLD), dict(received_tree=OLD), dict(combined=OLD)]:
            with self.assertRaises(ValueError):
                self.observe('42.J', '68B.001', gate | bad)

    def test_actual_weeks_not_cohorts(self):
        items = {}
        core = 0
        for n, (gate, workers) in enumerate(self.gates.items(), 1):
            if len(workers) == 20:
                core += 1
            obs = dict(elapsed_week=(core+9)//10, workers=workers, received=f'{n:040x}')
            self.observe('42.R', gate, obs)
            items[gate] = dict(metrics=obs)
        actual = obs['received']
        self.assertTrue(c.throughput(items, self.gates, actual)['sustained_200'])
        items['77B.001']['metrics']['elapsed_week'] = 2
        measured = c.throughput(items, self.gates, actual)
        self.assertEqual(measured['core_per_elapsed_week'][:2], [180, 220])
        self.assertEqual(measured['below_target'], [1])
        self.assertFalse(measured['sustained_200'])
        with self.assertRaisesRegex(ValueError, 'out-of-order'):
            items['77B.001']['metrics']['elapsed_week'] = 3
            c.throughput(items, self.gates, actual)
        with self.assertRaisesRegex(ValueError, 'bundle'):
            self.observe('42.R', '68B.001', obs)


if __name__ == '__main__':
    unittest.main()
