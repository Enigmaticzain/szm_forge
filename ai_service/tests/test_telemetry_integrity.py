"""Production HTTP telemetry has the same time and binding rules as native history."""
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest

from ai_service import external_engine_bridge as bridge


@pytest.fixture
def client():
    with patch.object(bridge, "telemetry_streams", {}), patch.object(bridge, "telemetry_history", {}), \
            TestClient(bridge.app) as session:
        result = session.post("/telemetry/stream/create", json={"stream_id": "s", "asset_uuid": "machine"})
        assert result.json()["status"] == "success"
        yield session


def ingest(client, timestamp, value, **extra):
    return client.post("/telemetry/ingest", json={
        "stream_id": "s", "timestamp": timestamp, "value": value, "sensor_type": "T", **extra})


def query(client, **extra):
    return client.post("/telemetry/query", json={"stream_id": "s", "sensor_type": "T", **extra})


def test_stream_binding(client):
    assert ingest(client, 1, 300, asset_uuid="wrong").status_code == 409
    assert query(client).json()["data_points"] == []


def test_zero_and_out_of_order_times(client):
    for t, v in ((0, 275), (20, 300), (10, 290), (20, 302)):
        assert ingest(client, t, v).json()["status"] == "success"
    assert query(client, start_time=0, end_time=0).json()["data_point_count"] == 1
    assert [p["timestamp"] for p in query(client).json()["data_points"]] == [0, 10, 20, 20]
    assert client.get("/telemetry/stream/s").json()["stream"]["latest_update"] == 20
    assert query(client, start_time=20).json()["data_point_count"] == 2
    assert query(client, end_time=10).json()["data_point_count"] == 2
    assert query(client, start_time=20, end_time=10).status_code == 422


def test_actual_window_and_uncertainty(client):
    for t, v in ((20, 300), (21, 302), (10, 290)):
        assert ingest(client, t, v, unit="K", uncertainty=0.2).is_success
    result = query(client, time_window_seconds=5).json()
    assert result["statistics"]["count"] == 2 and result["statistics"]["avg"] == 301
    assert result["data_points"][0]["uncertainty"] == .2
    assert result["asset_uuid"] == "machine" and result["time_unit"] == "s"
    assert ingest(client, 30, 50, unit="degC").status_code == 409
    assert ingest(client, 30, 50).status_code == 409
    assert ingest(client, 30, 50, unit="K", uncertainty=-1).status_code == 422
    assert ingest(client, 30, -1, unit="K").status_code == 422
    assert query(client, time_window_seconds=-1).status_code == 422
    assert client.get("/telemetry/stream/s").json()["stream"]["latest_update"] == 21


@pytest.mark.parametrize("value", [True, "NaN", "Infinity", "5"])
def test_invalid_numbers(client, value):
    assert ingest(client, 10, value).status_code == 422
    assert query(client).json()["data_point_count"] == 0


def test_unlabelled_samples_not_silently_reinterpreted(client):
    assert ingest(client, 8, 0).status_code == 200
    result = query(client, time_window_seconds=1).json()
    assert result["data_points"][0]["unit"] is None
    assert result["data_points"][0]["uncertainty"] is None
    assert result["statistics"]["stdev"] is None
    assert ingest(client, 9, 0, unit="K").status_code == 409
    assert query(client, end_time=20, time_window_seconds=2).json()["statistics"] is None
    assert client.post("/telemetry/alert/set", json={
        "stream_id": "s", "sensor_type": "T", "warning_low": 300, "critical_low": 310
    }).status_code == 422
