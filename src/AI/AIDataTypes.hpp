#pragma once

#include <string>
#include <vector>
#include <cstdint>
#include <optional>

namespace SZM::AI {

/**
 * @struct DesignMetrics
 * @brief Project-provided metrics for design evaluation.
 *
 * These are inputs, not model outputs. Reliability is optional because an
 * unmeasured value must not be represented as a 95% (or any other) claim.
 */
struct DesignMetrics {
    float stress = 0.0f;            ///< Stress ratio supplied by the project
    float temperature = 293.15f;    ///< K
    float power = 0.0f;             ///< W
    float cost = 0.0f;              ///< $ (relative)
    float weight = 0.0f;            ///< kg
    std::optional<float> reliability; ///< Observed/project-supplied value; null when unknown
};

/**
 * @struct DesignRecommendation
 * @brief Recommendation supplied by a validated provider.
 */
struct DesignRecommendation {
    std::string title;
    std::string description;
    std::optional<float> expectedImprovement; ///< Validated outcome estimate; null when unavailable
    std::vector<std::string> actions;
    std::optional<float> confidence;          ///< Null unless supplied by a validated provider
};

/**
 * @struct FailurePrediction
 * @brief Prediction of component failure from a validated model.
 */
struct FailurePrediction {
    uint32_t componentId = 0;
    std::string failureMode;
    std::optional<float> probability;   ///< 0-1; null when no validated prediction exists
    std::optional<float> timeToFailure; ///< hours; null when unavailable
    std::vector<std::string> preventiveMeasures;
};

/**
 * @struct OptimizationResult
 * @brief Result of design optimization from a validated optimizer.
 */
struct OptimizationResult {
    DesignMetrics optimizedMetrics;
    std::optional<float> improvementRatio; ///< Validated outcome estimate; null when unavailable
    std::vector<std::string> changes;
    bool isValid = false;
};

/**
 * @struct ReliabilityAnalysis
 * @brief Reliability analysis results.
 *
 * Optional fields prevent an unavailable analysis from looking like a measured
 * zero score or zero failure probability.
 */
struct ReliabilityAnalysis {
    std::optional<float> stressMargin;       ///< % margin when actually calculated
    std::optional<float> thermalMargin;      ///< % margin when actually calculated
    std::optional<float> reliabilityScore;   ///< 0-1; null when unavailable
    std::optional<float> failureProbability; ///< 0-1; null when unavailable
    std::string riskLevel = "Unavailable";   ///< Low/Medium/High only for a validated analysis
};

} // namespace SZM::AI
