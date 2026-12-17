"""016 / F15. An open drawing cannot supply a solid measurement."""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from cad_service import main
from cad_service.documents import DocumentStore

TRIANGLE = dict(kind="sketch", points=[[0, 0], [100, 0], [100, 60]], height=6, closed=False)


@pytest.fixture
def client(tmp_path):
    with patch.object(main, "DOCUMENT_STORE", DocumentStore(tmp_path)):
        with TestClient(main.app) as active:
            yield active


def assert_refused(result):
    assert result.status_code == 422, result.text
    assert "open sketch perimeter" in str(result.json()["detail"])
    assert "volume_mm3" not in result.text
    assert "mass_kg" not in result.text


@pytest.mark.parametrize("spec", [
    TRIANGLE,
    dict(kind="translate", spec=TRIANGLE, z=3),
    dict(kind="assembly", items=[dict(spec=TRIANGLE)]),
    dict(kind="assembly", items=[dict(spec=TRIANGLE), dict(spec=TRIANGLE, x=120)]),
])
def test_explicit_open_flag_survives_placement(client, spec):
    assert_refused(client.post("/cad/mass-properties", json={"spec": spec}))


def test_closed_triangle_still_has_analytic_volume(client):
    reply = client.post("/cad/mass-properties", json={"spec": dict(TRIANGLE, closed=True)})
    assert reply.status_code == 200, reply.text
    assert reply.json()["volume_mm3"] == pytest.approx(100 * 60 * 6 / 2, abs=1e-5)
    assert reply.json()["exact"] is bool(main.STEP_CAPABLE)


def test_measurement_cannot_stamp_an_open_saved_drawing(client, tmp_path):
    # Simulate a drawing stored before this validation was introduced.
    doc = main.DOCUMENT_STORE.create("Open drawing", TRIANGLE, None, None)
    url = f"/cad/documents/{doc['id']}"
    rev = {"expected_revision": doc["revision"]}

    def snapshot():
        return {p: p.read_bytes() for p in tmp_path.rglob("*.json")}

    before = snapshot()
    assert before
    assert_refused(client.post(url + "/extrusion", json={**rev, "thickness": 6}))
    assert snapshot() == before
    assert_refused(client.post(url + "/mass-properties", params=rev))
    assert snapshot() == before
