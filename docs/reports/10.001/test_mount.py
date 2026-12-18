import io
import json
import math
from pathlib import Path

import numpy as np
import pytest
import trimesh
from fastapi.testclient import TestClient
from cad_service import main


def test_mount(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DOCUMENT_STORE', main.DocumentStore(tmp_path))
    client = TestClient(main.app)
    spec = json.loads(Path(__file__).with_name('plate.json').read_text())
    mount = spec['mounting']
    doc = client.post('/cad/documents', json={'name': 'Mount', 'spec': spec}).json()
    assert doc['schema_version'] == 3
    url = '/cad/documents/' + doc['id']

    def check(rev, axes):
        if rev > 1:
            response = client.put(url, json={'expected_revision': rev - 1, 'spec': spec})
            assert response.is_success, response.text
        saved = client.get(url).json()
        assert saved['revision'] == rev
        source = {'document_id': saved['id'], 'expected_revision': rev}
        report = client.post('/cad/assembly-report', json=source).json()
        assert report['revision'] == rev
        if rev > 1:
            stale = dict(source, expected_revision=rev - 1)
            assert client.post('/cad/assembly-report', json=stale).status_code == 409
        assert next(r for r in report['bom'] if r['spec_kind'] == 'fastener')['quantity'] == len(axes)
        plate, *bolts = report['items']
        assert [b['occurrence_id'] for b in bolts] == [f'mount#{i+1}' for i in range(len(axes))]
        for item, xy in zip(bolts, axes, strict=True):
            assert [r[3] for r in item['world_matrix'][:2]] == pytest.approx(xy, abs=1e-9)
        radius = (mount['diameter_mm'] + 1) / 2
        expected = 76800 - len(axes) * math.pi * radius**2 * 8
        assert plate['volume_mm3'] == pytest.approx(expected, abs=0.002*(76800-expected))
        # Read back the saved STL independently of report matrices. The largest
        # connected shell is the plate. Both faces must have every bore rim.
        response = client.post(f'{url}/mesh?expected_revision={rev}')
        mesh = trimesh.load_mesh(io.BytesIO(response.content), file_type='stl')
        body = max(mesh.split(), key=lambda shell: shell.volume)
        for z in (-4, 4):
            face = body.vertices[np.isclose(body.vertices[:, 2], z), :2]
            for center in axes:
                distances = np.linalg.norm(face - center, axis=1)
                rim = face[np.isclose(distances, radius, atol=1e-5, rtol=0)]
                assert len(rim) >= 32
                assert (rim.min(axis=0) + rim.max(axis=0)) / 2 == pytest.approx(center, abs=1e-5)
        return report['bom']

    check(1, [(-20, 0), (20, 0)])
    assert client.post(url + '/derived/recompute', json={'kind': 'envelope', 'result_id': 'bbox'}).is_success
    mount['pitch_mm'] = 45
    check(2, [(-20, 0), (25, 0)])
    assert client.get(url + '/derived').json()['recompute_required']
    mount['suppressed'] = [2]
    check(3, [(-20, 0)])
    mount.update(mode='polar', x=5, y=4, count=4, suppressed=[], diameter_mm=8)
    axes = [(25, 4), (5, 24), (-15, 4), (5, -16)]
    before = check(4, axes)
    mount['count'] = 2
    check(5, axes[::2])
    mount['count'] = 4
    assert check(6, axes) == before
    assert client.post(url + '/mesh?expected_revision=6').is_success
    mount['diameter_mm'] = 10
    after = check(7, axes)
    assert next(r['label'] for r in after if r['spec_kind'] == 'fastener') == 'M10'
    mount['pitch_mm'] = 'Infinity'
    assert client.post('/cad/assembly-report', json={'spec': spec}).status_code == 422


def test_suppress_seed_and_reject_invalid_edits(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DOCUMENT_STORE', main.DocumentStore(tmp_path))
    client = TestClient(main.app)
    spec = json.loads(Path(__file__).with_name('plate.json').read_text())
    spec['mounting']['suppressed'] = [1]
    doc = client.post('/cad/documents', json={'name': 'Seed', 'spec': spec}).json()
    url = '/cad/documents/' + doc['id']
    source = {'document_id': doc['id'], 'expected_revision': 1}
    report = client.post('/cad/assembly-report', json=source).json()
    assert [item['occurrence_id'] for item in report['items']] == ['plate', 'mount#2']
    assert report['items'][1]['world_matrix'][0][3] == 20
    for changes in ({'pitch_mm': 90}, {'suppressed': [1, 1]}, {'suppressed': [3]}, {'pitch_mm': 2, 'suppressed': []}):
        invalid = dict(spec, mounting={**spec['mounting'], **changes})
        assert client.put(url, json={'expected_revision': 1, 'spec': invalid}).status_code == 422
        assert client.get(url).json() == doc


def test_world_bounds_and_finite_placement():
    client = TestClient(main.app)
    item = {'spec': {'kind': 'box', 'length': 10, 'width': 4, 'height': 2},
            'x': 20, 'y': -1, 'z': 3, 'rz': 90}
    payload = {'spec': {'kind': 'assembly', 'items': [item]}}
    bounds = client.post('/cad/assembly-report', json=payload).json()['system']
    assert bounds['bbox_min_mm'] == [18, -6, 2]
    assert bounds['bbox_max_mm'] == [22, 4, 4]
    for field in ('x', 'y', 'z', 'rx', 'ry', 'rz'):
        payload['spec']['items'] = [{**item, field: 'Infinity'}]
        assert client.post('/cad/assembly-report', json=payload).status_code == 422
