"""Assignment 014: real API, on-disk reopen and independent rectangular oracle.

SZM_REQUIRE_EXACT=1 makes missing OCCT a failure rather than a skipped gate.
"""
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore


@pytest.fixture
def client(tmp_path):
    with patch.object(main, 'DOCUMENT_STORE', DocumentStore(tmp_path)):
        yield TestClient(main.app)


def sketch(client, **changes):
    spec = dict(kind='sketch', points=[[0, 0], [100, 0], [100, 60], [0, 60]], height=6, closed=True)
    spec.update(changes)
    response = client.post('/cad/documents', json={'name': 'Plate sketch', 'spec': spec})
    assert response.status_code == 201, response.text
    return response.json()


def command(client, doc, **changes):
    body = dict(expected_revision=doc['revision'])
    body.update(changes)
    return client.post(f"/cad/documents/{doc['id']}/extrusion", json=body)


def exact():
    if not main.STEP_CAPABLE:
        if os.getenv('SZM_REQUIRE_EXACT') == '1':
            pytest.fail('exact OCCT runtime is required by this acceptance gate')
        pytest.skip('OCCT unavailable; exact acceptance NOT verified')


def test_unavailable_kernel_never_falls_back(client):
    doc = sketch(client)
    with patch.object(main, 'STEP_CAPABLE', False):
        response = command(client, doc, thickness=6)
    assert response.status_code == 501
    assert 'exact' in response.json()['detail']
    assert main.DOCUMENT_STORE.get(doc['id']) == doc


@pytest.mark.parametrize('changes,word', [({'closed': False}, 'open'),
    ({'points': [[0, 0], [100, 60], [0, 60], [100, 0]]}, 'self-intersecting')])
def test_bad_saved_profiles_survive(client, changes, word):
    last_good = sketch(client)
    invalid_spec = dict(kind='sketch', points=[[0, 0], [100, 0], [100, 60], [0, 60]], height=6, closed=True)
    invalid_spec.update(changes)
    saved = client.post('/cad/documents', json={'name': 'Invalid profile', 'spec': invalid_spec})
    if saved.status_code == 422:
        # Current validation rejects a self-intersecting profile before it is
        # persisted. The previous good document must remain unchanged.
        assert main.DOCUMENT_STORE.get(last_good['id']) == last_good
        return
    assert saved.status_code == 201, saved.text
    doc = saved.json()
    response = command(client, doc, thickness=6)
    assert response.status_code == 422, response.text
    assert word in response.json()['detail']
    assert main.DOCUMENT_STORE.get(doc['id']) == doc
    assert main.DOCUMENT_STORE.get(last_good['id']) == last_good


@pytest.mark.parametrize('changes', [{'thickness': 0}, {'thickness': -1},
    {'direction': 'sideways'}, {'thickness': 'nan'}])
def test_typed_inputs_reject_without_mutation(client, changes):
    doc = sketch(client)
    response = command(client, doc, **dict({'thickness': 6}, **changes))
    assert response.status_code == 422, response.text
    assert main.DOCUMENT_STORE.get(doc['id']) == doc


def test_exact_edit_persistence_suppress_recompute_and_mesh(client):
    exact()
    source = sketch(client)
    response = command(client, source, thickness=6)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['properties']['volume_mm3'] == pytest.approx(100 * 60 * 6, abs=1e-6)
    assert data['properties']['brep_valid']
    assert data['properties']['solid_count'] == 1
    first = data['document']
    assert first['spec']['sketch_ref'] == {'document_id': source['id'], 'revision': 1}
    assert first['spec']['profile'] == source['spec']
    edited = command(client, first, thickness=8).json()
    assert edited['properties']['volume_mm3'] == pytest.approx(48000, abs=1e-6)
    doc = edited['document']
    assert doc['spec']['feature_id'] == first['spec']['feature_id']
    assert command(client, first, thickness=10).status_code == 409
    for changes in ({'thickness': 0}, {'direction': 'invalid'}):
        assert command(client, doc, **changes).status_code == 422
        assert main.DOCUMENT_STORE.get(doc['id']) == doc
    # Generic save cannot bypass validation of an open profile.
    invalid = dict(doc['spec'], profile=dict(doc['spec']['profile'], closed=False))
    response = client.put(f"/cad/documents/{doc['id']}", json={'expected_revision': doc['revision'], 'spec': invalid})
    assert response.status_code == 422, response.text
    assert main.DOCUMENT_STORE.get(doc['id']) == doc
    # Fresh store instance proves no in-memory shape/mesh is required.
    main.DOCUMENT_STORE = DocumentStore(main.DOCUMENT_STORE.root)
    assert command(client, doc).json()['properties']['volume_mm3'] == pytest.approx(48000, abs=1e-6)
    mesh = client.post(f"/cad/documents/{doc['id']}/mesh?expected_revision={doc['revision']}")
    assert mesh.status_code == 200, mesh.text
    assert mesh.headers['x-szm-source-revision'] == str(doc['revision'])
    assert mesh.headers['x-szm-volume-fea-mesh'] == 'false'
    assert len(mesh.content) > 84
    suppressed = command(client, doc, suppressed=True).json()
    assert suppressed['properties'] == {'state': 'suppressed', 'solid_count': 0}
    doc = suppressed['document']
    assert doc['derived_mesh']['source_revision'] is None
    assert client.post(f"/cad/documents/{doc['id']}/mesh?expected_revision={doc['revision']}").status_code == 409
    restored = command(client, doc, suppressed=False).json()
    assert restored['properties']['volume_mm3'] == pytest.approx(48000, abs=1e-6)
    assert restored['document']['spec']['profile'] == source['spec']


@pytest.mark.parametrize('direction,zmin,zmax', [('positive', 0, 6), ('negative', -6, 0), ('symmetric', -3, 3)])
def test_exact_direction_and_step(client, direction, zmin, zmax):
    exact()
    response = command(client, sketch(client), thickness=6, direction=direction)
    assert response.status_code == 200, response.text
    data = response.json()
    props = data['properties']
    assert props['volume_mm3'] == pytest.approx(36000, abs=1e-6)
    assert props['bounding_box_mm']['min'][2] == pytest.approx(zmin, abs=1e-6)
    assert props['bounding_box_mm']['max'][2] == pytest.approx(zmax, abs=1e-6)
    result = client.post('/cad/export', json={'spec': data['document']['spec'], 'format': 'step'})
    assert result.status_code == 200, result.text
    assert b'ISO-10303-21' in result.content


@pytest.mark.parametrize('holes', [
    [{'center': [1, 1], 'radius': 2}],
    [{'center': [30, 30], 'radius': 5}, {'center': [40, 30], 'radius': 5}],
    [{'center': [50, 30], 'radius': 30}],
])
def test_invalid_holes_do_not_change_saved_sketch(client, holes):
    last_good = sketch(client)
    invalid_spec = dict(kind='sketch', points=[[0, 0], [100, 0], [100, 60], [0, 60]], height=6, closed=True, holes=holes)
    saved = client.post('/cad/documents', json={'name': 'Invalid hole profile', 'spec': invalid_spec})
    if saved.status_code == 422:
        # A backend may reject an invalid hole while saving the source sketch;
        # this must not affect the earlier valid document.
        assert main.DOCUMENT_STORE.get(last_good['id']) == last_good
        return
    assert saved.status_code == 201, saved.text
    doc = saved.json()
    response = command(client, doc, thickness=6)
    assert response.status_code == 422, response.text
    assert 'hole' in response.json()['detail']
    assert main.DOCUMENT_STORE.get(doc['id']) == doc
    assert main.DOCUMENT_STORE.get(last_good['id']) == last_good
