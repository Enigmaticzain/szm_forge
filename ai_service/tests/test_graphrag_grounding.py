import asyncio

import pytest
from fastapi import HTTPException

import main
from ai.llm_provider import LLMResult


def test_graphrag_returns_no_evidence_without_legacy_fallback(monkeypatch):
    monkeypatch.setattr(
        main.szm_ai.knowledge_graph,
        "search_entities",
        lambda query, limit: [],
    )
    monkeypatch.setattr(
        main.szm_ai.neo4j_graph,
        "graph_rag_lookup",
        lambda query: pytest.fail("legacy lookup must not be used"),
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.graphrag_query(main.GraphRAGRequest(query="unknown topic")))

    assert exc_info.value.status_code == 404
    assert "No grounded" in exc_info.value.detail


def test_graphrag_reports_knowledge_graph_outage(monkeypatch):
    def fail_search(query, limit):
        raise RuntimeError("offline")

    monkeypatch.setattr(main.szm_ai.knowledge_graph, "search_entities", fail_search)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(main.graphrag_query(main.GraphRAGRequest(query="steel")))

    assert exc_info.value.status_code == 503
    assert "knowledge graph is unavailable" in exc_info.value.detail


def test_graphrag_returns_retrieved_evidence_without_fabricated_confidence(monkeypatch):
    hit = {
        "id": "material-1",
        "name": "Steel",
        "type": "Material",
        "description": "A seeded ontology material.",
        "properties": {"density_kg_m3": 7850},
        "relations": [],
        "score": 0.8,
    }
    monkeypatch.setattr(
        main.szm_ai.knowledge_graph,
        "search_entities",
        lambda query, limit: [hit],
    )
    monkeypatch.setattr(
        main,
        "llm_generate",
        lambda query, graphrag_context: LLMResult(
            text="",
            provider="none",
            model="",
            generated=False,
            error="provider unavailable",
        ),
    )

    response = asyncio.run(
        main.graphrag_query(main.GraphRAGRequest(query="steel density"))
    )

    assert "Steel" in response["answer"]
    assert response["matchedTerms"] == ["Steel"]
    assert response["grounding"] == "seeded-ontology"
    assert response["synthesis_status"] == "unavailable"
    assert "confidence" not in response


def test_graphrag_labels_llm_synthesis_and_keeps_entity_evidence(monkeypatch):
    hit = {
        "id": "material-1",
        "name": "Steel",
        "type": "Material",
        "description": "A seeded ontology material.",
        "properties": {},
        "relations": [],
        "score": 0.8,
    }
    monkeypatch.setattr(
        main.szm_ai.knowledge_graph,
        "search_entities",
        lambda query, limit: [hit],
    )
    monkeypatch.setattr(
        main,
        "llm_generate",
        lambda query, graphrag_context: LLMResult(
            text="Grounded synthesis.",
            provider="test-provider",
            model="test-model",
            generated=True,
        ),
    )

    response = asyncio.run(
        main.graphrag_query(main.GraphRAGRequest(query="steel"))
    )

    assert response["answer"] == "Grounded synthesis."
    assert response["matchedTerms"] == ["Steel"]
    assert response["grounding"] == "seeded-ontology+llm"
    assert response["synthesis_status"] == "generated"
    assert "confidence" not in response


def test_graphrag_labels_provider_exception_and_returns_only_retrieved_evidence(monkeypatch):
    hit = {
        "id": "material-1",
        "name": "Steel",
        "type": "Material",
        "description": "A seeded ontology material.",
        "properties": {},
        "relations": [],
        "score": 0.8,
    }
    monkeypatch.setattr(
        main.szm_ai.knowledge_graph,
        "search_entities",
        lambda query, limit: [hit],
    )

    def fail_synthesis(**kwargs):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(main, "llm_generate", fail_synthesis)
    response = asyncio.run(
        main.graphrag_query(main.GraphRAGRequest(query="steel"))
    )

    assert response["answer"].startswith("SZM ontology")
    assert response["synthesis_status"] == "unavailable"
    assert response["grounding"] == "seeded-ontology"
    assert response["matchedTerms"] == ["Steel"]
