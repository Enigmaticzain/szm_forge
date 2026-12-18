import json
import math
from pathlib import Path

import pytest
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
        report = client.post('/cad/assembly-report', json={'spec': saved['spec']}).json()
        assert next(r for r in report['bom'] if r['spec_kind'] == 'fastener')['quantity'] == len(axes)
        plate, *bolts = report['items']
        assert [b['occurrence_id'] for b in bolts] == [f'mount#{i+1}' for i in range(len(axes))]
        for item, xy in zip(bolts, axes, strict=True):
            assert [r[3] for r in item['world_matrix'][:2]] == pytest.approx(xy, abs=1e-9)
        radius = (mount['diameter_mm'] + 1) / 2
        expected = 76800 - len(axes) * math.pi * radius**2 * 8
        assert plate['volume_mm3'] == pytest.approx(expected, abs=0.002*(76800-expected))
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
    mount['pitch_mm'] = 'Infinity'
    assert client.post('/cad/assembly-report', json={'spec': spec}).status_code == 422
