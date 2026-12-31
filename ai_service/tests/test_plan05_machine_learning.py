"""Plan 5 machine-data ingestion and fail-closed AI/ML entry points.

Real JSON ingestion remains available for inspection. Heuristic pattern
learning, generated machines, generated source, and synthetic sample datasets
are not validated AI results and must not be returned by direct callers.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MACHINE_DATA = os.path.join(REPO_ROOT, "machine_data")


@pytest.fixture(scope="module")
def ingested_pipeline():
    from machine_learning_training import MachineLearningPipeline

    pipeline = MachineLearningPipeline(MACHINE_DATA)
    assert pipeline.ingest_data() >= 3  # 2x cnc_mill + robot_arm samples
    return pipeline


def test_sample_datasets_exist():
    files = os.listdir(MACHINE_DATA)
    assert any("cnc_mill" in f for f in files)
    assert any("robot_arm" in f for f in files)


def test_pipeline_learning_fails_closed(ingested_pipeline):
    from machine_learning_training import AIProviderUnavailable, ML_LEARN_UNAVAILABLE_DETAIL

    with pytest.raises(AIProviderUnavailable) as exc:
        ingested_pipeline.learn_patterns()
    assert str(exc.value) == ML_LEARN_UNAVAILABLE_DETAIL
    assert ingested_pipeline.patterns == []


def test_pipeline_generation_fails_closed_without_auto_training(ingested_pipeline):
    from machine_learning_training import AIProviderUnavailable

    with pytest.raises(AIProviderUnavailable, match="Machine generation is unavailable"):
        ingested_pipeline.generate_machines("cnc_mill", 1, {"max_speed": 6000})
    assert ingested_pipeline.generator is None


def test_direct_learning_and_generation_helpers_fail_closed():
    from machine_learning_training import (
        AIProviderUnavailable,
        CodeGenerator,
        MachineGenerator,
        PatternLearningEngine,
    )

    with pytest.raises(AIProviderUnavailable):
        PatternLearningEngine().learn_from_machines([])
    with pytest.raises(AIProviderUnavailable):
        MachineGenerator([]).generate_machine("cnc_mill", {"max_speed": 6000})
    with pytest.raises(AIProviderUnavailable):
        CodeGenerator().generate_machine_code(None)


def test_reingest_replaces_instead_of_duplicating(ingested_pipeline):
    before = len(ingested_pipeline.machines)
    ingested_pipeline.ingest_data()
    assert len(ingested_pipeline.machines) == before


def test_cli_does_not_create_sample_data(tmp_path, monkeypatch):
    from machine_learning_training import main

    monkeypatch.setattr(sys, "argv", [
        "machine_learning_training.py", "--ingest", "--data_dir", str(tmp_path),
    ])
    assert main() == 2
    assert list(tmp_path.iterdir()) == []


def test_cli_generation_fails_without_output(tmp_path, monkeypatch):
    from machine_learning_training import main

    output = tmp_path / "generated"
    monkeypatch.setattr(sys, "argv", [
        "machine_learning_training.py", "--generate", "--data_dir", MACHINE_DATA,
        "--output_dir", str(output),
    ])
    assert main() == 2
    assert not output.exists()


def test_sample_data_helper_cannot_create_fabricated_data(tmp_path):
    from machine_learning_training import AIProviderUnavailable, create_sample_data

    with pytest.raises(AIProviderUnavailable):
        create_sample_data(str(tmp_path))
    assert list(tmp_path.iterdir()) == []


def test_cad_parser_does_not_invent_geometry(tmp_path):
    from machine_learning_training import MachineDataParser

    cad_file = tmp_path / "part.step"
    cad_file.write_text("ISO-10303-21;")
    assert MachineDataParser.parse_cad_file(str(cad_file)) is None


@pytest.mark.skipif(
    pytest.importorskip("fastapi", reason="fastapi not installed") is None,
    reason="fastapi not installed",
)
def test_ai_train_and_generate_endpoints_fail_closed():
    pytest.importorskip("httpx", reason="httpx not installed")
    from fastapi.testclient import TestClient

    import external_engine_bridge as bridge

    client = TestClient(bridge.app)

    for path, payload in (
        ("/ai/train", {}),
        ("/ai/generate", {"type": "cnc_mill", "parameters": {"max_speed": 6000}}),
    ):
        resp = client.post(path, json=payload)
        assert resp.status_code == 503
        body = resp.json()
        assert "detail" in body
        assert "unavailable" in body["detail"]
        assert "confidence" not in body
        assert "generated" not in body
