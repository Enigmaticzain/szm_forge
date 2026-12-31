#include "AIEngine.hpp"

#include <sstream>
#include <stdexcept>

namespace SZM::AI {
namespace {

constexpr const char* kTrainingUnavailable =
    "AI training is unavailable: no validated training provider or project-specific simulator is configured.";
constexpr const char* kAnalysisUnavailable =
    "AI design recommendations are unavailable: no validated reasoning provider is configured.";
constexpr const char* kPredictionUnavailable =
    "AI failure prediction is unavailable: no validated model or project-specific simulator is configured.";
constexpr const char* kReliabilityUnavailable =
    "AI reliability and failure-probability analysis is unavailable: no validated model or project-specific simulator is configured.";
constexpr const char* kOptimizationUnavailable =
    "AI design optimization is unavailable: no validated optimizer or project-specific simulator is configured.";

[[noreturn]] void ThrowUnavailable(const char* message) {
    throw std::runtime_error(message);
}

void AppendPercent(std::stringstream& out, const std::optional<float>& value) {
    if (value) out << (*value * 100.0f) << "%";
    else out << "unavailable";
}

} // namespace

void AIEngine::Init() {
    m_HistoricalData.clear();
    m_FailureDatabase.clear();
}

void AIEngine::Shutdown() {
    m_HistoricalData.clear();
    m_FailureDatabase.clear();
}

void AIEngine::TrainOnHistoricalData(const std::vector<DesignMetrics>&) {
    ThrowUnavailable(kTrainingUnavailable);
}

void AIEngine::UpdateFailureDatabase(const std::vector<FailurePrediction>&) {
    ThrowUnavailable(kTrainingUnavailable);
}

std::vector<DesignRecommendation> AIEngine::AnalyzeDesign(const DesignMetrics&) {
    ThrowUnavailable(kAnalysisUnavailable);
}

FailurePrediction AIEngine::PredictFailure(uint32_t, const DesignMetrics&) {
    ThrowUnavailable(kPredictionUnavailable);
}

ReliabilityAnalysis AIEngine::AnalyzeReliability(const DesignMetrics&) {
    ThrowUnavailable(kReliabilityUnavailable);
}

OptimizationResult AIEngine::OptimizeForCost(const DesignMetrics&) {
    ThrowUnavailable(kOptimizationUnavailable);
}

OptimizationResult AIEngine::OptimizeForReliability(const DesignMetrics&) {
    ThrowUnavailable(kOptimizationUnavailable);
}

OptimizationResult AIEngine::OptimizeForWeight(const DesignMetrics&) {
    ThrowUnavailable(kOptimizationUnavailable);
}

OptimizationResult AIEngine::OptimizeMultiObjective(const DesignMetrics&) {
    ThrowUnavailable(kOptimizationUnavailable);
}

std::string AIEngine::ExplainRecommendation(const DesignRecommendation& rec) {
    std::stringstream ss;
    ss << rec.title << "\n";
    ss << "Confidence: ";
    if (rec.confidence) ss << (*rec.confidence * 100.0f) << "%\n";
    else ss << "unavailable\n";
    ss << rec.description << "\n";
    ss << "Expected improvement: ";
    if (rec.expectedImprovement) ss << *rec.expectedImprovement << "%\n";
    else ss << "unavailable\n";
    ss << "Actions:\n";
    for (const auto& action : rec.actions) ss << "  - " << action << "\n";
    return ss.str();
}

std::string AIEngine::ExplainFailurePrediction(const FailurePrediction& pred) {
    std::stringstream ss;
    ss << "Failure Mode: " << (pred.failureMode.empty() ? "unavailable" : pred.failureMode) << "\n";
    ss << "Probability: ";
    AppendPercent(ss, pred.probability);
    ss << "\n";
    ss << "Time to Failure: ";
    if (pred.timeToFailure) ss << *pred.timeToFailure << " hours\n";
    else ss << "unavailable\n";
    ss << "Preventive Measures:\n";
    for (const auto& measure : pred.preventiveMeasures) ss << "  - " << measure << "\n";
    return ss.str();
}

std::string AIEngine::ExplainReliability(const ReliabilityAnalysis& analysis) {
    std::stringstream ss;
    ss << "Reliability Score: ";
    AppendPercent(ss, analysis.reliabilityScore);
    ss << "\n";
    ss << "Risk Level: " << (analysis.riskLevel.empty() ? "Unavailable" : analysis.riskLevel) << "\n";
    ss << "Stress Margin: ";
    if (analysis.stressMargin) ss << *analysis.stressMargin << "%\n";
    else ss << "unavailable\n";
    ss << "Thermal Margin: ";
    if (analysis.thermalMargin) ss << *analysis.thermalMargin << "%\n";
    else ss << "unavailable\n";
    ss << "Failure Probability: ";
    AppendPercent(ss, analysis.failureProbability);
    ss << "\n";
    return ss.str();
}

float AIEngine::GetReliabilityScore(const DesignMetrics&) const {
    ThrowUnavailable(kReliabilityUnavailable);
}

float AIEngine::GetFailureProbability(const DesignMetrics&) const {
    ThrowUnavailable(kReliabilityUnavailable);
}

} // namespace SZM::AI
