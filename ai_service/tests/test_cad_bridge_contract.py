from fastapi.testclient import TestClient
from ai_service import cad_kernel
from ai_service.external_engine_bridge import app


def test_mesh_winding_and_flat_normals():
    class V:
        def __init__(self, p): self.p = p
        def toTuple(self): return self.p
    class Shape:
        def tessellate(self, tolerance, angle):
            assert tolerance == 0.1 and angle == 0.1
            return [V((0, 0, 0)), V((1, 0, 0)), V((0, 1, 0))], [(0, 1, 2)]
    assert cad_kernel.mesh_shape(Shape(), 0.1) == {
        'vertices': [0, 0, 0, 1, 0, 0, 0, 1, 0],
        'normals': [0, 0, 1] * 3, 'indices': [0, 1, 2], 'units': 'mm'}


def test_api_validation_and_kernel_unavailable(tmp_path, monkeypatch):
    client = TestClient(app)
    assert client.post('/cad/import', json={'file_path': 'invalid.txt'}).status_code == 422
    assert client.post('/cad/import', json={'file_path': str(tmp_path / 'missing.step')}).status_code == 404
    assert client.post('/cad/import', json={'file_path': 'test.step', 'tolerance': 0}).status_code == 422
    assert client.post('/cad/boolean', json={'a_path': 'a', 'b_path': 'b', 'operation': 'invalid'}).status_code == 422
    path = tmp_path / 'exists.step'
    path.touch()
    def missing(): raise cad_kernel.KernelUnavailable('OpenCascade unavailable')
    monkeypatch.setattr(cad_kernel, '_load_kernel', missing)
    response = client.post('/cad/import', json={'file_path': str(path)})
    assert response.status_code == 503
    assert 'OpenCascade unavailable' in response.json()['detail']


def test_top_level_uvicorn_entry_resolves_the_bridge_kernel(monkeypatch):
    from ai_service import external_engine_bridge as bridge
    monkeypatch.setattr(bridge, "__package__", "")
    assert bridge._cad_kernel() is cad_kernel
    assert callable(bridge._cad_kernel().import_mesh)
