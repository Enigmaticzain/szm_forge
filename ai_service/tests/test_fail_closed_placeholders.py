import math

import pytest

import neo4j_client
from benchmarking import AIBenchmarker
from batch_simulator import AutonomousBatchSimulator
from causal_reasoning import CausalReasoningEngine
from custom_ai_training import (
    ActionCaptureService,
    CustomAIModel,
    CustomAIUnavailableError,
)
from data_ingestion import DataIngestionPipeline
from knowledge_graph import EntityType, KnowledgeGraph, Node, NodeType, RelationType
from material_synthesis import MaterialSynthesisEngine
from sandbox import EvolutionSandbox, EvolutionUnavailableError
from training_loop import RewardCalculator, SimulationResult, TrainingObjective


def test_custom_model_does_not_fake_loading_inference_or_training(tmp_path):
    model_path = tmp_path / "model.pt"
    model_path.write_bytes(b"not a validated checkpoint")
    model = CustomAIModel(str(model_path))

    assert model.load_model() is False
    assert model.is_loaded is False
    prediction = model.predict(None, {})
    assert prediction["status"] == "unavailable"
    assert prediction["confidence"] is None
    assert model.train([])["status"] == "unavailable"
    assert model.save_model(str(tmp_path / "out.pt")) is False
    assert model.export_for_inference(str(tmp_path / "out.onnx")) is False

    with pytest.raises(CustomAIUnavailableError):
        ActionCaptureService().detect_action_patterns()


def test_knowledge_graph_defaults_do_not_invent_confidence_or_strength():
    graph = KnowledgeGraph()
    entity = graph.add_entity(
        name="Caller supplied",
        entity_type=EntityType.COMPONENT,
        description="Explicit input",
        source="caller",
    )
    node = Node(name="Caller supplied node", node_type=NodeType.COMPONENT)
    relationship = graph.add_relationship(entity.id, node.id, RelationType.SUPPORTS_FUNCTION)

    assert entity.confidence is None
    assert node.confidence is None
    assert relationship.strength is None


def test_causal_chain_confidence_is_unknown_unless_every_rule_supplies_it():
    engine = CausalReasoningEngine()
    engine.add_rule("a", "b")
    engine.add_rule("b", "c", confidence=0.5)
    assert engine.backward_chain("c").confidence is None

    validated_style_engine = CausalReasoningEngine()
    validated_style_engine.add_rule("a", "b", confidence=0.5)
    validated_style_engine.add_rule("b", "c", confidence=0.5)
    assert validated_style_engine.backward_chain("c").confidence == 0.25


def test_disconnected_graph_never_returns_canned_engineering_answer(monkeypatch):
    monkeypatch.setattr(neo4j_client, "NEO4J_AVAILABLE", False)
    monkeypatch.setattr(neo4j_client, "FALKORDB_AVAILABLE", False)
    client = neo4j_client.Neo4jKnowledgeGraph()

    result = client.graph_rag_lookup("critical joint stress")
    assert result["status"] == "unavailable"
    assert result["context"] == []
    assert "Leg-Top" not in str(result)


def test_document_processing_does_not_emit_placeholder_relations():
    pipeline = DataIngestionPipeline()
    document = pipeline.ingest_paper(
        title="Caller supplied paper",
        url="https://example.invalid/paper",
        content="design component material failure",
    )
    pipeline.process_document(document)

    assert document.confidence is None
    assert document.extracted_relations == []
    assert "relation_extraction" in document.metadata
    stats = pipeline.get_corpus_stats()
    assert stats["relevance_basis"].startswith("lexical")
    assert stats["avg_relevance"] is not None


def test_material_screening_has_no_numeric_assessment_or_default_material():
    result = MaterialSynthesisEngine.synthesize({
        "name": "Screening",
        "family": "alloy",
        "constituents": [{"symbol": "Al", "fraction": 0.86}, {"symbol": "Mg", "fraction": 0.14}],
    })
    assert result["status"] == "unavailable"
    assert result["material"] is None
    assert result["viable"] is None
    assert result["scores"] == {"manufacturing": None, "performance": None, "confidence": None}
    assert result["recommendations"] == []
    assert "unavailable" in result["viable_basis"]

    empty = MaterialSynthesisEngine.synthesize({"name": "Empty"})
    assert empty["input"]["constituents"] == []


def test_legacy_benchmark_and_batch_helpers_cannot_bypass_unavailable_contract():
    benchmark = AIBenchmarker.run_benchmark(None)
    assert benchmark["status"] == "unavailable"
    assert benchmark["runs"] is None
    assert benchmark["success_rate"] is None
    assert benchmark["benchmark_score"] is None

    simulator = AutonomousBatchSimulator(None, None)
    assert simulator.generate_parameter_space(3) == []
    feedback = simulator.process_feedback_loop(None, 100.0, 0.5)
    assert feedback["status"] == "unavailable"
    batch = simulator.run_headless_batch(3)
    assert batch["status"] == "unavailable"
    assert batch["completed"] is None
    assert batch["successes"] is None
    assert simulator.kg is None


def test_legacy_evolution_and_confidence_weighting_fail_closed():
    with pytest.raises(EvolutionUnavailableError):
        EvolutionSandbox(None).mutate_parameters()

    result = SimulationResult(
        design_id="recorded",
        simulation_type="structural",
        parameters={},
        outputs={},
        passed_checks=True,
    )
    assert result.confidence is None
    assert math.isfinite(RewardCalculator().calculate(result, TrainingObjective.SAFETY))
