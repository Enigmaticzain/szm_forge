#include "FailurePredictor.hpp"

#include <iostream>
#include <stdexcept>

namespace SZM::AI::Predictions {
namespace {

constexpr const char* kInferenceUnavailable =
    "Native AI inference is unavailable: no validated model runtime is configured.";

bool ModelUnavailable(const std::string& kind, const std::string& modelPath) {
    (void)modelPath;
    std::cerr << "[" << kind << "] " << kInferenceUnavailable << "\n";
    return false;
}

} // namespace

bool StressPredictor::LoadModel(const std::string& modelPath) {
    m_ModelLoaded = false;
    m_TorchModel = nullptr;
    return ModelUnavailable("StressPredictor", modelPath);
}

StressPredictor::PredictionResult StressPredictor::PredictStress(uint32_t, const float*) {
    PredictionResult result;
    result.success = false;
    result.confidenceScore = std::nullopt;
    result.errorMessage = kInferenceUnavailable;
    return result;
}

std::vector<StressPredictor::PredictionResult> StressPredictor::PredictBatch(
    uint32_t componentId,
    const std::vector<std::vector<float>>& loadCases) {
    std::vector<PredictionResult> results;
    results.reserve(loadCases.size());
    for (size_t i = 0; i < loadCases.size(); ++i) {
        results.push_back(PredictStress(componentId, loadCases[i].empty() ? nullptr : loadCases[i].data()));
    }
    return results;
}

bool ThermalPredictor::LoadModel(const std::string& modelPath) {
    m_ModelLoaded = false;
    m_TorchModel = nullptr;
    return ModelUnavailable("ThermalPredictor", modelPath);
}

ThermalPredictor::ThermalResult ThermalPredictor::PredictThermal(
    uint32_t, float, float) {
    ThermalResult result;
    result.success = false;
    result.confidenceScore = std::nullopt;
    result.errorMessage = kInferenceUnavailable;
    return result;
}

bool DesignOptimizer::LoadModel(const std::string& modelPath) {
    m_ModelLoaded = false;
    m_TorchModel = nullptr;
    return ModelUnavailable("DesignOptimizer", modelPath);
}

std::vector<DesignOptimizer::OptimizationSuggestion> DesignOptimizer::SuggestOptimizations(
    uint32_t, uint32_t) {
    throw std::runtime_error(
        "AI design optimization is unavailable: no validated optimizer or project-specific simulator is configured.");
}

PredictionManager& PredictionManager::GetInstance() {
    static PredictionManager instance;
    return instance;
}

bool PredictionManager::Initialize(const std::string& modelDirectory) {
    const bool stressOk = m_StressPredictor.LoadModel(modelDirectory + "/stress_model.pt");
    const bool thermalOk = m_ThermalPredictor.LoadModel(modelDirectory + "/thermal_model.pt");
    const bool optimizerOk = m_Optimizer.LoadModel(modelDirectory + "/optimizer_model.pt");
    m_IsReady = stressOk && thermalOk && optimizerOk;
    return m_IsReady;
}

void PredictionManager::Shutdown() {
    m_IsReady = false;
}

} // namespace SZM::AI::Predictions
