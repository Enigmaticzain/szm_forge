import asyncio
from pathlib import Path

import pytest
from fastapi import HTTPException

import main
from ai_service.ai.llm_provider import LLMResult
from scripts.prepare_grounded_ai import prepare, read_tasks


def test_graph_query_without_evidence_refuses_instead_of_using_mock(monkeypatch):
    monkeypatch.setattr(main.szm_ai.knowledge_graph, "search_entities", lambda *a, **k: [])
    with pytest.raises(HTTPException) as error:
        asyncio.run(main.graphrag_query(main.GraphRAGRequest(query="unknown")))
    assert error.value.status_code == 404


def test_graph_provider_outage_returns_labelled_evidence(monkeypatch):
    monkeypatch.setattr(main.szm_ai.knowledge_graph, "search_entities", lambda *a, **k: [
        {"id": "e1", "name": "Beam", "type": "formula", "properties": {}},
    ])
    monkeypatch.setattr(main, "llm_generate", lambda **kwargs: LLMResult(
        text="", provider="ollama", model="baseline", generated=False, error="unavailable",
    ))
    result = asyncio.run(main.graphrag_query(main.GraphRAGRequest(query="beam")))
    assert result["evidence_kind"] == "ontology_retrieval"
    assert result["provider_status"] == "unavailable"
    assert result["context"][0]["id"] == "e1"
    assert "confidence" not in result


def test_split_preparation_uses_disjoint_declared_groups(tmp_path):
    tasks = read_tasks(Path("evaluation/grounded_ai/tasks.json"))
    prepare(tasks, tmp_path / "splits")
    names = {file.name for file in (tmp_path / "splits").iterdir()}
    assert names == {"train.jsonl", "validation.jsonl", "test.jsonl"}
    with pytest.raises(FileExistsError):
        prepare(tasks, tmp_path / "splits")
