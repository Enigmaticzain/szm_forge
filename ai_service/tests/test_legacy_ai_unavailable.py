import asyncio

import pytest
from fastapi import BackgroundTasks, HTTPException

from main import (
    DesignOptimizationRequest,
    FailurePredictionRequest,
    MaterialEstimationRequest,
    estimate_materials,
    list_models,
    optimize_design,
    predict_failure,
)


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
