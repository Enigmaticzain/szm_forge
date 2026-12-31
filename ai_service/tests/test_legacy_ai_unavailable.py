import asyncio

import pytest
from fastapi import BackgroundTasks, HTTPException

from main import (
    AIGenerateRequest,
    AITrainRequest,
    BatchSimulationRequest,
    DesignOptimizationRequest,
    DesignProblemRequest,
    FailurePredictionRequest,
    GraphRAGRequest,
    MLGenerateRequest,
    MaterialEstimationRequest,
    MaterialSynthesisRequest,
    ReasoningRequest,
    ai_generate,
    ai_train,
    batch_simulate,
    estimate_materials,
    export_training,
    graphrag_query,
    list_models,
    ml_generate,
    ml_ingest,
    ml_learn,
    optimize_design,
    predict_failure,
    reason as reason_endpoint,
    run_benchmark,
    run_mutation,
    solve_design_problem as solve_design_problem_endpoint,
    szm_ai,
    synthesize_material,
    training_report,
)
from training_loop import TrainingUnavailableError


def test_empty_material_synthesis_request_retains_empty_metadata_without_a_default_alloy():
    result = asyncio.run(synthesize_material(MaterialSynthesisRequest()))

    assert result["status"] == "unavailable"
    assert result["input"] == {"name": "", "family": "", "constituents": []}
    assert result["target_application"] == ""
    assert result["manufacturing_process"] == ""
    assert result["material"] is None
    assert result["viable"] is None
    assert result["confidence"] is None


def test_zero_total_composition_is_not_replaced_with_equal_fractions():
    result = asyncio.run(synthesize_material(MaterialSynthesisRequest(
        constituents=[{"symbol": "Al", "fraction": 0}, {"symbol": "Mg", "percent": -2}],
    )))

    assert result["status"] == "unavailable"
    assert result["input"]["constituents"] == []
    assert result["material"] is None


@pytest.mark.parametrize(
    ("endpoint", "payload", "capability"),
    [
        (
            estimate_materials,
            MaterialEstimationRequest(
                unknown_properties=["yield_strength"],
                known_properties={"density": 2700.0},
                material_category="metal",
            ),
            "Material-property estimation",
        ),
        (
            predict_failure,
            FailurePredictionRequest(
                component_id=1,
                load_cases=[{"force_n": 100.0}],
                environment={"temperature_c": 20.0},
                material_id=1,
            ),
            "Failure prediction",
        ),
    ],
)
def test_unavailable_prediction_endpoints_do_not_return_placeholder_success(
    endpoint, payload, capability
):
    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(endpoint(payload))

    assert exc_info.value.status_code == 503
    assert capability in exc_info.value.detail


def test_unavailable_optimization_endpoint_does_not_return_placeholder_success():
    request = DesignOptimizationRequest(
        component_id=1,
        optimization_type="weight",
        constraints={"min_strength": 1.0},
        bounds={"thickness": (1.0, 10.0)},
    )

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(optimize_design(request, BackgroundTasks()))

    assert exc_info.value.status_code == 503
    assert "no validated optimizer" in exc_info.value.detail


def test_model_catalog_does_not_claim_legacy_models_are_available():
    response = asyncio.run(list_models())

    assert "Unavailable" in response["models"]["material_estimator"]
    assert "Unavailable" in response["models"]["failure_predictor"]
    assert "Unavailable" in response["models"]["design_optimizer"]


def test_unavailable_reasoning_returns_explicit_error_without_placeholder_facts():
    result = szm_ai.reason_about_problem("Review the current design")
    assert result["status"] == "unavailable"
    assert result["confidence"] is None
    assert "derived_facts" not in result

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(reason_endpoint(ReasoningRequest(problem="Review the current design")))

    assert exc_info.value.status_code == 503
    assert "no validated project facts" in exc_info.value.detail


def test_design_problem_solving_does_not_run_placeholder_training(monkeypatch):
    def unexpected_training(*args, **kwargs):
        raise AssertionError("the placeholder training loop must not run")

    monkeypatch.setattr(szm_ai.training_loop, "run_episode", unexpected_training)
    request = DesignProblemRequest(problem_description="Design a bracket")

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(solve_design_problem_endpoint(request, BackgroundTasks()))

    assert exc_info.value.status_code == 503
    assert "no validated reasoning provider" in exc_info.value.detail
    result = szm_ai.solve_design_problem("Design a bracket", ["design_validity"])
    assert result["status"] == "unavailable"
    assert result["confidence"] is None
    assert "reasoning" not in result


def test_evolution_routes_do_not_run_placeholder_training(monkeypatch):
    def unexpected_training(*args, **kwargs):
        raise AssertionError("placeholder training/evolution must not run")

    monkeypatch.setattr(szm_ai.training_loop, "run_episode", unexpected_training)
    monkeypatch.setattr(szm_ai.evolution_sandbox, "mutate_parameters", unexpected_training)

    for endpoint in (run_benchmark, run_mutation):
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(endpoint())
        assert exc_info.value.status_code == 503
        assert "unavailable" in exc_info.value.detail


def test_training_batch_and_generation_routes_fail_closed(monkeypatch):
    def unexpected_training(*args, **kwargs):
        raise AssertionError("unavailable training/batch/ML routes must not execute")

    monkeypatch.setattr(szm_ai.batch_simulator, "run_headless_batch", unexpected_training)
    tasks = BackgroundTasks()
    calls = [
        (batch_simulate, (BatchSimulationRequest(num_variations=2), tasks)),
        (ml_ingest, ()),
        (ml_learn, ()),
        (training_report, ()),
        (export_training, ()),
        (ai_train, (AITrainRequest(),)),
        (ml_generate, (MLGenerateRequest(),)),
        (ai_generate, (AIGenerateRequest(),)),
    ]
    for endpoint, args in calls:
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(endpoint(*args))
        assert exc_info.value.status_code == 503
        assert "unavailable" in exc_info.value.detail
    assert not tasks.tasks

    with pytest.raises(TrainingUnavailableError):
        szm_ai.training_loop.run_episode("Design a bracket")


def test_graphrag_does_not_expose_offline_mock_findings(monkeypatch):
    monkeypatch.setattr(
        szm_ai.knowledge_graph,
        "search_entities",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(szm_ai.neo4j_graph, "connected", False)

    def unexpected_mock_lookup(_query):
        raise AssertionError("the offline mock must not be queried")

    monkeypatch.setattr(szm_ai.neo4j_graph, "graph_rag_lookup", unexpected_mock_lookup)

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(graphrag_query(GraphRAGRequest(query="stress joint")))

    assert exc_info.value.status_code == 503
    assert "no AI answer was generated" in exc_info.value.detail
