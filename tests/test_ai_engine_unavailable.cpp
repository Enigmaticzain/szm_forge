#include "AI/AIEngine.hpp"
#include "AI/Predictions/FailurePredictor.hpp"

#include <iostream>
#include <stdexcept>
#include <string>
#include <type_traits>

static_assert(std::is_same_v<
    decltype(SZM::AI::Predictions::ThermalPredictor::ThermalResult::maxTemperature),
    std::optional<float>>);
static_assert(std::is_same_v<
    decltype(SZM::AI::Predictions::DesignOptimizer::OptimizationSuggestion::expectedStressReduction),
    std::optional<float>>);
static_assert(std::is_same_v<
    decltype(SZM::AI::Predictions::DesignOptimizer::OptimizationSuggestion::expectedWeightReduction),
    std::optional<float>>);

namespace {

template <typename Operation>
bool IsUnavailable(Operation&& operation) {
    try {
        operation();
    } catch (const std::runtime_error& error) {
        return std::string(error.what()).find("unavailable") != std::string::npos;
    } catch (...) {
        return false;
    }
    return false;
}

} // namespace

int main() {
    using namespace SZM::AI;
    using namespace SZM::AI::Predictions;

    auto& engine = AIEngine::GetInstance();
    DesignMetrics metrics{};
    const bool engineRefuses =
        IsUnavailable([&] { engine.TrainOnHistoricalData({}); })
        && IsUnavailable([&] { engine.UpdateFailureDatabase({}); })
        && IsUnavailable([&] { (void)engine.AnalyzeDesign(metrics); })
        && IsUnavailable([&] { (void)engine.PredictFailure(1, metrics); })
        && IsUnavailable([&] { (void)engine.AnalyzeReliability(metrics); })
        && IsUnavailable([&] { (void)engine.OptimizeForCost(metrics); })
        && IsUnavailable([&] { (void)engine.OptimizeForReliability(metrics); })
        && IsUnavailable([&] { (void)engine.OptimizeForWeight(metrics); })
        && IsUnavailable([&] { (void)engine.OptimizeMultiObjective(metrics); })
        && IsUnavailable([&] { (void)engine.GetReliabilityScore(metrics); })
        && IsUnavailable([&] { (void)engine.GetFailureProbability(metrics); });

    DesignRecommendation recommendation{};
    FailurePrediction prediction{};
    ReliabilityAnalysis reliability{};
    const bool dtoDefaultsAreExplicit = !metrics.reliability
        && !recommendation.confidence && !recommendation.expectedImprovement
        && !prediction.probability && !prediction.timeToFailure
        && !reliability.stressMargin && !reliability.thermalMargin
        && !reliability.reliabilityScore && !reliability.failureProbability;

    const auto recommendationText = engine.ExplainRecommendation(recommendation);
    const auto predictionText = engine.ExplainFailurePrediction(prediction);
    const auto reliabilityText = engine.ExplainReliability(reliability);
    const bool explanationsDoNotInventZero =
        recommendationText.find("Confidence: 0%") == std::string::npos
        && recommendationText.find("Expected improvement: 0%") == std::string::npos
        && predictionText.find("Probability: 0%") == std::string::npos
        && predictionText.find("Time to Failure: 0 hours") == std::string::npos
        && reliabilityText.find("Reliability Score: 0%") == std::string::npos
        && reliabilityText.find("Failure Probability: 0%") == std::string::npos
        && reliabilityText.find("unavailable") != std::string::npos;

    StressPredictor::PredictionResult stress{};
    ThermalPredictor::ThermalResult thermal{};
    DesignOptimizer::OptimizationSuggestion suggestion{};
    const bool predictionDefaultsAreExplicit = !stress.maxStress
        && !stress.confidenceScore && !stress.inferenceTimeMs
        && !thermal.maxTemperature && !thermal.timeToFailureHours
        && !thermal.confidenceScore && !suggestion.expectedStressReduction
        && !suggestion.expectedWeightReduction && !suggestion.feasibilityScore;

    if (!engineRefuses || !dtoDefaultsAreExplicit || !explanationsDoNotInventZero
        || !predictionDefaultsAreExplicit) {
        std::cerr << "AI unavailable contract failed\n";
        return 1;
    }
    return 0;
}
