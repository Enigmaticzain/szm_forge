#pragma once

#include <nlohmann/json.hpp>

namespace SZM::WebAPI {

/**
 * @brief Structural kit solver — mirrors codes/ workshop beam/rod physics using MaterialDatabase.
 */
class StructuralSolveService {
public:
    enum class Telemetry { Publish, Isolated };
    static nlohmann::json Solve(const nlohmann::json& body, Telemetry telemetry = Telemetry::Publish);
};

} // namespace SZM::WebAPI
