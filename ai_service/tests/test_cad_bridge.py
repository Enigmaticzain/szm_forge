"""Integration tests use real OpenCascade STEP/IGES files and booleans."""
import math

import pytest
from fastapi.testclient import TestClient

cq = pytest.importorskip("cadquery", reason="Optional cadquery/OCP CAD kernel not installed")
IGESControl_Writer = pytest.importorskip("OCP.IGESControl", reason="Optional OCP IGESControl not installed").IGESControl_Writer

from ai_service.external_engine_bridge import app


@pytest.fixture
def solids(tmp_path):
    a = cq.Workplane('XY').box(10, 10, 10).val()
    b = cq.Workplane('XY').box(10, 10, 10).translate((5, 0, 0)).val()
    first, second, iges = (tmp_path / 'a.step', tmp_path / 'b.step', tmp_path / 'a.igs')
    cq.exporters.export(a, str(first))
    cq.exporters.export(b, str(second))
    writer = IGESControl_Writer('MM', 0)
    assert writer.AddShape(a.wrapped)
    assert writer.Write(str(iges))
    return first, second, iges


def check_mesh(mesh):
    vertices, normals, indices = mesh['vertices'], mesh['normals'], mesh['indices']
    assert mesh['units'] == 'mm'
    assert len(vertices) == len(normals) and len(vertices) > 0
    assert len(indices) % 3 == 0 and max(indices) < len(vertices) // 3
    assert all(math.isfinite(x) for x in vertices + normals)
    for i in range(0, len(normals), 3):
        assert sum(x*x for x in normals[i:i+3]) == pytest.approx(1.0)


def signed_volume(mesh):
    v = mesh['vertices']
    total = 0
    for i in range(0, len(mesh['indices']), 3):
        a, b, c = [v[j*3:j*3+3] for j in mesh['indices'][i:i+3]]
        total += (a[0]*(b[1]*c[2]-b[2]*c[1]) + a[1]*(b[2]*c[0]-b[0]*c[2]) + a[2]*(b[0]*c[1]-b[1]*c[0])) / 6
    return total


def test_import_step_and_iges(solids):
    client = TestClient(app)
    for path in (solids[0], solids[2]):
        response = client.post('/cad/import', json={'file_path': str(path)})
        assert response.status_code == 200, response.text
        mesh = response.json()['mesh']
        check_mesh(mesh)
        assert signed_volume(mesh) == pytest.approx(1000, rel=1e-5)


def test_boolean(solids):
    client = TestClient(app)
    for operation, volume in [('union', 1500), ('difference', 500)]:
        response = client.post('/cad/boolean', json={'a_path': str(solids[0]), 'b_path': str(solids[1]), 'operation': operation})
        assert response.status_code == 200, response.text
        mesh = response.json()['mesh']
        check_mesh(mesh)
        assert signed_volume(mesh) == pytest.approx(volume, rel=1e-5)



def test_curved_geometry_and_empty_difference(tmp_path):
    sphere = cq.Workplane('XY').sphere(8).val()
    sphere_path = tmp_path / 'sphere.step'
    cq.exporters.export(sphere, str(sphere_path))
    client = TestClient(app)
    imported = client.post('/cad/import', json={'file_path': str(sphere_path), 'tolerance': 0.01})
    assert imported.status_code == 200, imported.text
    mesh = imported.json()['mesh']
    check_mesh(mesh)
    assert len(mesh['indices']) > 36  # Not a twelve-triangle proxy box.
    assert signed_volume(mesh) == pytest.approx(4 * math.pi * 8**3 / 3, rel=0.03)
    empty = client.post('/cad/boolean', json={'a_path': str(sphere_path), 'b_path': str(sphere_path), 'operation': 'difference'})
    assert empty.status_code == 422

def test_errors(tmp_path):
    client = TestClient(app)
    assert client.post('/cad/import', json={'file_path': str(tmp_path / 'missing.step')}).status_code == 404
    invalid = tmp_path / 'invalid.step'
    invalid.write_text('not a step')
    assert client.post('/cad/import', json={'file_path': str(invalid)}).status_code == 422
    assert client.post('/cad/import', json={'file_path': 'a.txt'}).status_code == 422
    assert client.post('/cad/import', json={'file_path': 'a.step', 'tolerance': 0}).status_code == 422
    assert client.post('/cad/boolean', json={'a_path': 'a.step', 'b_path': 'b.step', 'operation': 'intersect'}).status_code == 422
