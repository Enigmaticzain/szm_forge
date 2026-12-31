#pragma once

#include "AIDataTypes.hpp"
#include <vector>
#include <memory>

namespace SZM::AI {

/**
 * @class AIEngine
 * @brief Boundary for AI design analysis, prediction, and optimization.
 *
 * No validated reasoning/provider runtime is configured in this checkout.
 * AI operations therefore fail closed instead of returning heuristic scores,
 * recommendations, or failure probabilities as though they were measurements.
 */
class AIEngine {
public:
    static AIEngine& GetInstance() {
        static AIEngine instance;
        return instance;
    }

    AIEngine(const AIEngine&) = delete;
    AIEngine& operator=(const AIEngine&) = delete;

    // Lifecycle
    void Init();
    void Shutdown();

    // Training
    void TrainOnHistoricalData(const std::vector<DesignMetrics>& data);
    void UpdateFailureDatabase(const std::vector<FailurePrediction>& failures);

    // Analysis
    std::vector<DesignRecommendation> AnalyzeDesign(const DesignMetrics& metrics);
    FailurePrediction PredictFailure(uint32_t componentId, const DesignMetrics& metrics);
    ReliabilityAnalysis AnalyzeReliability(const DesignMetrics& metrics);

    // Optimization
    OptimizationResult OptimizeForCost(const DesignMetrics& current);
    OptimizationResult OptimizeForReliability(const DesignMetrics& current);
    OptimizationResult OptimizeForWeight(const DesignMetrics& current);
    OptimizationResult OptimizeMultiObjective(const DesignMetrics& current);

    // Explanations render only values present on a validated result DTO.
    std::string ExplainRecommendation(const DesignRecommendation& rec);
    std::string ExplainFailurePrediction(const FailurePrediction& pred);
    std::string ExplainReliability(const ReliabilityAnalysis& analysis);

    // These accessors fail closed until a validated reliability provider exists.
    float GetReliabilityScore(const DesignMetrics& metrics) const;
    float GetFailureProbability(const DesignMetrics& metrics) const;

private:
    AIEngine() = default;
    ~AIEngine() = default;

private:
    std::vector<DesignMetrics> m_HistoricalData;
    std::vector<FailurePrediction> m_FailureDatabase;
};

} // namespace SZM::AI
