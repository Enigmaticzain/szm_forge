"""Independent checks of density units, unknowns and revision snapshots."""
import pytest
from fastapi.testclient import TestClient
from cad_service.main import app
from cad_service.documents import DocumentStore
from cad_service.standard_parts import m8_trace_records

client = TestClient(app)
BOX = {"kind": "box", "length": 10, "width": 10, "height": 10}

@pytest.mark.parametrize("density,expected", [(1000, .001), (9000, .009)])
def test_independent_mass_reference(density, expected):
    response = client.post('/cad/mass-properties', json={'spec': BOX, 'density_kg_m3': density})
    assert response.status_code == 200, response.text
    assert response.json()['volume_mm3'] == pytest.approx(1000)
    assert response.json()['mass_kg'] == pytest.approx(expected)


def test_unknown_and_explicit_assumption_snapshot(tmp_path):
    store = DocumentStore(tmp_path)
    doc = store.create('body', BOX, 'not-in-register')
    assert doc['material_snapshot']['density']['value'] is None
    assert doc['material_snapshot']['density']['status'] == 'unknown'
    updated = store.update(doc['id'], 1, density_kg_m3=1000)
    assert updated['revision'] == 2
    assert store.get(doc['id'])['material_snapshot']['density']['status'] == 'assumption'
    assert store.get(doc['id'])['material_snapshot']['density']['value'] == 1000
    with pytest.raises(Exception):
        store.update(doc['id'], 1, density_kg_m3=9000)


def test_m8_records_are_nominal_and_point_to_existing_tables():
    records = m8_trace_records()
    assert records['hex_bolt']['parameters']['head_across_flats']['nominal'] == 13
    assert records['washer']['parameters']['bore']['nominal'] == 8.4
    assert records['hex_nut']['parameters']['height']['nominal'] == 6.5
    for part in records.values():
        for dimension in part['parameters'].values():
            assert dimension['unit'] == 'mm'
            assert dimension['limits'] is None and dimension['measured'] is None
            assert dimension['source']['revision'] in ('01ec4673050d1b47bb5f8c9ba3a04b2523cbda41', '348d560d3f4a54a01407f6afa309eeafca1a8ba9')


def test_invalid_density_rejected():
    assert client.post('/cad/mass-properties', json={'spec': BOX, 'density_kg_m3': -1}).status_code == 422


def test_bom_unknown_and_separate_density_groups():
    items = [{'label': 'light', 'spec': BOX}, {'label': 'dense', 'spec': BOX}]
    assembly = {'kind': 'assembly', 'items': items}
    response = client.post('/cad/assembly-report', json={'spec': assembly})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['bom'][0]['density_status'] == 'unknown'
    assert data['bom'][0]['unit_mass_kg'] is None
    assert data['total']['mass_kg'] is None and not data['total']['mass_complete']

    density_by_label = [
        {'label': 'light', 'density_kg_m3': 1000},
        {'label': 'dense', 'density_kg_m3': 9000},
    ]
    # Order must not change per-part density assignment or the total BOM mass.
    for ordered_items in (items, list(reversed(items))):
        response = client.post('/cad/assembly-report', json={
            'spec': {'kind': 'assembly', 'items': ordered_items},
            'item_densities': density_by_label,
        })
        assert response.status_code == 200, response.text
        data = response.json()
        assert sorted(row['unit_mass_kg'] for row in data['bom']) == pytest.approx([.001, .009])
        assert data['total']['mass_kg'] == pytest.approx(.01)
