"""Plan 5: Machine Learning System Setup (AI Generation).

Covers:
- machine_data/ contains valid CNC mill + robot arm datasets
- pipeline ingest -> learn -> generate produces non-empty specifications
  with requested parameters reflected (e.g. max_speed=6000)
- FastAPI /ai/train and /ai/generate endpoints (external_engine_bridge, :8003)
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MACHINE_DATA = os.path.join(REPO_ROOT, "machine_data")


@pytest.fixture(scope="module")
def trained_pipeline():
    from machine_learning_training import MachineLearningPipeline

    pipeline = MachineLearningPipeline(MACHINE_DATA)
    assert pipeline.ingest_data() >= 3  # 2x cnc_mill + robot_arm samples
    assert pipeline.learn_patterns() > 0
    return pipeline


def test_sample_datasets_exist():
    files = os.listdir(MACHINE_DATA)
    assert any("cnc_mill" in f for f in files)
    assert any("robot_arm" in f for f in files)


def test_generate_cnc_mill_with_max_speed(trained_pipeline):
    machines = trained_pipeline.generate_machines("cnc_mill", 1, {"max_speed": 6000})
    assert len(machines) == 1
    spec = machines[0].specification
    assert spec["machine_type"] == "cnc_mill"
    assert len(spec["components"]) >= 3
    names = {c["name"] for c in spec["components"]}
    assert "Main Spindle" in names
    assert "Work Table" in names
    # Requested parameter must reach the generated specification
    speeds = [
        p["current"]
        for c in spec["components"]
        for p in c["parameters"]
        if p["name"] == "max_speed"
    ]
    assert speeds and all(v == 6000 for v in speeds)


def test_generate_robot_arm(trained_pipeline):
    machines = trained_pipeline.generate_machines(
        "robot_arm", 1, {"payload": 15, "reach": 1800}
    )
    assert len(machines) == 1
    spec = machines[0].specification
    assert spec["machine_type"] == "robot_arm"
    assert len(spec["components"]) >= 3
    assert any(c["name"] == "Base" for c in spec["components"])


def test_generate_unknown_type_never_empty(trained_pipeline):
    machines = trained_pipeline.generate_machines("printer_3d", 1, None)
    assert len(machines) == 1
    assert len(machines[0].specification["components"]) >= 1


def test_freeform_type_is_normalized(trained_pipeline):
    machines = trained_pipeline.generate_machines("CNC Mill", 1, {"power": 7.5})
    assert machines[0].machine_type == "cnc_mill"
    assert machines[0].specification["components"]


def test_reingest_replaces_instead_of_duplicating(trained_pipeline):
    before = len(trained_pipeline.machines)
    trained_pipeline.ingest_data()
    assert len(trained_pipeline.machines) == before


@pytest.mark.skipif(
    pytest.importorskip("fastapi", reason="fastapi not installed") is None,
    reason="fastapi not installed",
)
def test_ai_train_and_generate_endpoints():
    pytest.importorskip("httpx", reason="httpx not installed")
    from fastapi.testclient import TestClient

    import external_engine_bridge as bridge

    client = TestClient(bridge.app)

    resp = client.post("/ai/train", json={})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "success"
    assert body["machines_ingested"] >= 3
    assert body["patterns_learned"] > 0

    # Plan 5 request shape: {"type": ..., "parameters": {...}}
    resp = client.post(
        "/ai/generate", json={"type": "cnc_mill", "parameters": {"max_speed": 6000}}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "success"
    assert body["specification"]["machine_type"] == "cnc_mill"
    assert len(body["specification"]["components"]) >= 3
    assert body["generated"], "generated list must be present for ECS conversion"
