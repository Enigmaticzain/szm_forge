import json
from pathlib import Path

import pytest

from scripts import prepare_grounded_ai


TASKS = Path("evaluation/grounded_ai/tasks.json")


def test_synthetic_tasks_have_group_disjoint_splits_and_independent_oracles(tmp_path):
    tasks = prepare_grounded_ai.read_tasks(TASKS)
    assert len(tasks) == 6

    output = tmp_path / "prepared"
    prepare_grounded_ai.prepare(tasks, output)
    assert {path.name for path in output.iterdir()} == {
        "train.jsonl",
        "validation.jsonl",
        "test.jsonl",
    }
    test_rows = [
        json.loads(line)
        for line in (output / "test.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(test_rows) == 4
    assert all(row["origin"] == "synthetic" and row["evidence"] for row in test_rows)
    with pytest.raises(FileExistsError):
        prepare_grounded_ai.prepare(tasks, output)


def test_read_tasks_rejects_split_leakage_and_duplicate_prompts(tmp_path):
    tasks = json.loads(TASKS.read_text(encoding="utf-8"))
    tasks[1]["group"] = tasks[0]["group"]
    path = tmp_path / "leaked.json"
    path.write_text(json.dumps(tasks), encoding="utf-8")
    with pytest.raises(ValueError, match="crosses splits"):
        prepare_grounded_ai.read_tasks(path)

    tasks = json.loads(TASKS.read_text(encoding="utf-8"))
    tasks[1]["intent"] = tasks[0]["intent"].upper()
    path.write_text(json.dumps(tasks), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        prepare_grounded_ai.read_tasks(path)


def test_evaluate_rejects_non_loopback_endpoint_before_provider_call(monkeypatch):
    monkeypatch.setattr(
        "ai_service.ai.llm_provider.generate",
        lambda **kwargs: pytest.fail("provider must not be called for a remote endpoint"),
    )
    with pytest.raises(ValueError, match="loopback"):
        prepare_grounded_ai.evaluate(
            prepare_grounded_ai.read_tasks(TASKS),
            "https://api.example.com/v1",
            "test-model",
        )


def test_evaluate_fails_closed_when_local_provider_is_unavailable(monkeypatch):
    from ai_service.ai.llm_provider import LLMResult

    monkeypatch.setattr(
        "ai_service.ai.llm_provider.generate",
        lambda **kwargs: LLMResult(
            text="",
            provider="local",
            model="test-model",
            generated=False,
            error="offline",
        ),
    )
    result = prepare_grounded_ai.evaluate(
        prepare_grounded_ai.read_tasks(TASKS),
        "http://127.0.0.1:11434/v1",
        "test-model",
    )
    assert result["status"] == "provider_unavailable"
    assert result["exact_match"] is None
    assert len(result["tasks"]) == 1
