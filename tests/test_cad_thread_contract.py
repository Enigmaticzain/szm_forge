"""Black-box Assignment 017 fixtures; dimensions below are independent anchors."""
import io
import math
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import trimesh
from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore


class ThreadContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(main.app)

    def build(self, part, **params):
        response = self.client.post('/cad/standard-part', json={'part': part, 'params': params})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertTrue(result['mesh_stats']['watertight'])
        return result

    def compare(self, a, b):
        response = self.client.post('/cad/thread-compatibility', json={'a': a, 'b': b})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def export(self, spec, fmt='stl'):
        return self.client.post('/cad/export', json={'spec': spec, 'format': fmt})

    def test_m8_nominal_and_revision_bound_records(self):
        bolt = self.build('hex_bolt', size='M8 × 1.25', length=40, tolerance_class='6g')
        nut = self.build('hex_nut', size='M8', tolerance_class='6H')
        record = bolt['part_record']
        self.assertEqual(record['schema'], 'szm.threaded-part/1')
        self.assertEqual(record['unitSystem'], 'SI')
        self.assertEqual(record['material']['propertyClass']['value'], '8.8')
        self.assertIsNone(record['material']['density']['value'])
        self.assertAlmostEqual(record['head']['acrossFlats']['value'], 0.013, delta=1e-12)
        self.assertAlmostEqual(record['shank']['plainLength']['value'], 0.018, delta=1e-12)
        self.assertEqual(record['drive']['kind'], 'external_hex')
        port, = record['ports']
        thread = port['thread']
        self.assertEqual(thread['designation'], 'M8 × 1.25')
        self.assertEqual(thread['family'], 'iso_metric')
        self.assertFalse(port['size']['declared'])
        self.assertIsNone(thread['tolerance']['diameterLimits'])
        self.assertEqual(thread['starts'], 1)
        self.assertEqual(thread['hand'], 'right')
        for key, value in {'lead': 0.00125, 'pitch': 0.00125, 'majorDiameter': 0.008,
                           'pitchDiameter': 0.007188101184, 'minorDiameter': 0.006646835307,
                           'length': 0.022}.items():
            self.assertAlmostEqual(thread[key]['value'], value, delta=1e-12, msg=key)
        self.assertAlmostEqual(math.degrees(thread['flankAngle']['value']), 60, delta=1e-10)
        mate = self.compare(bolt['spec'], nut['spec'])
        self.assertEqual(mate['verdict'], 'compatible')
        self.assertTrue(mate['nominalMatch'])
        self.assertFalse(mate['verifiedFit'])
        self.assertEqual(mate['issues'], [])
        self.assertEqual(mate['parts'][0]['revision'], record['revision'])
        self.assertAlmostEqual(mate['maxNominalOverlapM'], 0.0065, delta=1e-12)
        self.assertEqual(self.compare(nut['spec'], bolt['spec'])['verdict'], 'compatible')

    def test_mismatch_and_unsupported_class_fixtures(self):
        bolt = {'kind': 'fastener', 'part': 'hex_bolt', 'size': 'M8', 'tolerance_class': '6g'}
        for changes, verdict, code in (
            ({'size': 'M8x1'}, 'incompatible', 'E_THREAD_PITCH_MISMATCH'),
            ({'left_hand': True}, 'incompatible', 'E_THREAD_HAND_MISMATCH'),
            ({'size': 'M10'}, 'incompatible', 'E_THREAD_SIZE_MISMATCH'),
            ({'tolerance_class': 'unknown'}, 'undetermined', 'E_THREAD_CLASS_UNVERIFIED'),
            ({'tolerance_class': None}, 'undetermined', 'E_THREAD_CLASS_UNVERIFIED'),
        ):
            with self.subTest(changes=changes):
                nut = self.build('hex_nut', **{'size': 'M8', 'tolerance_class': '6H', **changes})
                result = self.compare(bolt, nut['spec'])
                self.assertEqual(result['verdict'], verdict)
                self.assertIn(code, {i['code'] for i in result['issues']})
                self.assertFalse(result['verifiedFit'])
        nut = {'kind': 'fastener', 'part': 'hex_nut', 'size': 'M8', 'tolerance_class': '6H'}
        self.assertEqual(self.compare({**bolt, 'thread': 'none'}, nut)['issues'][0]['code'], 'E_THREAD_PORT_MISSING')
        self.assertEqual(self.compare(nut, nut)['issues'][0]['code'], 'E_UNSUPPORTED_PAIR')
        both = self.compare(bolt, {**nut, 'size': 'M8x1', 'left_hand': True})
        self.assertEqual({i['parameter'] for i in both['issues']}, {'pitch', 'hand'})

    def test_mesh_hand_pitch_and_simplified_display(self):
        for left, sign in [(False, 1), (True, -1)]:
            rod = self.build('threaded_rod', size='M8', length=10, left_hand=left)
            response = self.export(rod['spec'])
            self.assertEqual(response.status_code, 200)
            mesh = trimesh.load(io.BytesIO(response.content), file_type='stl')
            self.assertTrue(mesh.is_volume)
            self.assertEqual(mesh.body_count, 1)
            np.testing.assert_allclose(mesh.extents, [8, 8, 10], atol=5e-4)
            # A true M8×1.25 single-start crest moves 90° in 0.3125 mm.
            angles = []
            for z in (2.5, 2.8125):
                pts = mesh.section(plane_normal=[0, 0, 1], plane_origin=[0, 0, z]).vertices[:, :2]
                crest = pts[np.linalg.norm(pts, axis=1) > 3.94].mean(axis=0)
                angles.append(np.arctan2(crest[1], crest[0]))
            phase = np.angle(np.exp(1j * (angles[1] - angles[0])))
            self.assertAlmostEqual(phase, sign * math.pi / 2, delta=0.06)
        simple = self.build('threaded_rod', size='M8', length=10, display='simplified')
        self.assertLess(simple['mesh_stats']['triangles'], 300)
        self.assertEqual(simple['part_record']['ports'][0]['thread']['display']['mode'], 'simplified')
        self.assertEqual(self.export(simple['spec'], 'step').status_code, 501)
        # A simplified mesh doesn't change a mating decision.
        bolt = self.build('hex_bolt', tolerance_class='6g', display='simplified')
        nut = self.build('hex_nut', tolerance_class='6H', display='simplified')
        self.assertEqual(self.compare(bolt['spec'], nut['spec'])['verdict'], 'compatible')

    def test_document_reopen_reconstructs_the_display_and_revision(self):
        part = self.build('hex_nut', size='M8x1', left_hand=True, display='simplified', tolerance_class='6H')
        with tempfile.TemporaryDirectory() as directory, patch.object(main, 'DOCUMENT_STORE', DocumentStore(directory)):
            created = self.client.post('/cad/documents', json={'name': 'LH nut', 'spec': part['spec']})
            self.assertEqual(created.status_code, 201, created.text)
            doc_id = created.json()['id']
            main.DOCUMENT_STORE = DocumentStore(directory)
            reopened = self.client.get(f'/cad/documents/{doc_id}').json()
            self.assertEqual(reopened['spec'], part['spec'])
            response = self.client.post(f'/cad/documents/{doc_id}/mesh?expected_revision=1')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers['x-szm-source-revision'], '1')
            self.assertEqual(response.content, self.export(part['spec']).content)
            measured = self.client.post('/cad/mass-properties', json={'spec': reopened['spec']}).json()
            self.assertEqual(measured['part_record'], part['part_record'])
            self.assertEqual(measured['measurement_method'], 'mesh_integration')
            self.assertEqual(measured['bounding_box_mm']['size'][2], 6.5)
            newer = self.build('hex_nut', size='M8x1', left_hand=False, display='simplified', tolerance_class='6H')
            self.assertNotEqual(part['part_record']['revision'], newer['part_record']['revision'])

    def test_two_start_http_fixture_has_independent_pitch_and_lead(self):
        response = self.client.post('/cad/standard-part', json={
            'part': 'threaded_rod', 'params': {'size': 'M8', 'length': 10, 'starts': 2},
        })
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        section = result['computed']['thread_section']
        self.assertEqual(section['nominal']['pitch_mm'], 1.25)
        self.assertEqual(section['nominal']['lead_mm'], 2.5)
        self.assertEqual(section['nominal']['starts'], 2)
        self.assertEqual(section['measured']['pitch_mm'], 1.25)
        self.assertEqual(result['part_record']['ports'][0]['thread']['lead']['value'], 0.0025)
        self.assertTrue(result['mesh_stats']['watertight'])

    def test_invalid_or_unsupported_requests(self):
        for part, params in [('hex_bolt', {'size': 'M8x1.001'}), ('hex_nut', {'size': 'M8x1.001'}),
                             ('hex_nut', {'size': 'Bogus'}), ('threaded_rod', {'starts': 0}),
                             ('threaded_rod', {'size': 'M8x0'}), ('threaded_rod', {'size': 'M8x0.00001'})]:
            with self.subTest(part=part, params=params):
                response = self.client.post('/cad/standard-part', json={'part': part, 'params': params})
                self.assertEqual(response.status_code, 422, response.text)
        imperial = self.build('threaded_rod', size='1/4-20')
        self.assertAlmostEqual(imperial['part_record']['ports'][0]['thread']['pitch']['value'], 0.00127)

    def test_all_advertised_fastener_sizes_build_at_catalogue_defaults(self):
        for entry in self.client.get('/cad/standard-parts').json()['catalog']['Fasteners']:
            defaults = {p['key']: p['default'] for p in entry['params']}
            sizes = next(p['options'] for p in entry['params'] if p['key'] == 'size')
            for option in sizes:
                with self.subTest(part=entry['part'], size=option['value']):
                    self.build(entry['part'], **{**defaults, 'size': option['value']})


if __name__ == '__main__':
    unittest.main()
