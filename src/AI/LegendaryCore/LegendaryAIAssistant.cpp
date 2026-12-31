#include "LegendaryCore/LegendaryAIAssistant.hpp"

#include <stdexcept>

namespace SZM::AI::Legendary {
namespace {

constexpr const char* kAssistantUnavailable =
    "AI assistant is unavailable: no validated reasoning provider is configured.";
constexpr const char* kTrainingUnavailable =
    "AI training is unavailable: no validated training provider or project-specific simulator is configured.";

ExecutionResult RefusedTask(const std::string& taskId) {
    ExecutionResult result;
    result.task_id = taskId;
    result.success = false;
    result.output = nullptr;
    result.error = kAssistantUnavailable;
    result.confidence = std::nullopt;
    return result;
}

json UnavailableCapabilities(EvolutionStage stage) {
    return json{
        {"status", "unavailable"},
        {"error", kAssistantUnavailable},
        {"stage", static_cast<int>(stage)},
        {"skills", json::object()},
        {"agents", json::array()}
    };
}

} // namespace

LegendaryAIAssistant& LegendaryAIAssistant::GetInstance() {
    static LegendaryAIAssistant instance;
    return instance;
}

void LegendaryAIAssistant::Initialize() {
    current_state = AIState{};
    current_state.overall_confidence = std::nullopt;
    current_state.capability_matrix = UnavailableCapabilities(current_state.current_stage);
}

void LegendaryAIAssistant::InitializeStage(EvolutionStage stage) {
    current_state.current_stage = stage;
    current_state.stage_progress = 0.0f;
    current_state.overall_confidence = std::nullopt;
    current_state.capability_matrix = UnavailableCapabilities(stage);
}

json LegendaryAIAssistant::ProcessRequest(const std::string& request, const json& context) {
    (void)context;
    return json{
        {"request", request},
        {"status", "unavailable"},
        {"error", kAssistantUnavailable},
        {"result", nullptr},
        {"confidence", nullptr}
    };
}

ExecutionResult LegendaryAIAssistant::ExecuteTask(const Task& task) {
    return RefusedTask(task.id);
}

std::vector<ExecutionResult> LegendaryAIAssistant::ExecuteWorkflow(const std::vector<Task>& tasks) {
    std::vector<ExecutionResult> results;
    results.reserve(tasks.size());
    for (const auto& task : tasks) results.push_back(RefusedTask(task.id));
    return results;
}

void LegendaryAIAssistant::LearnFromRepository(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void LegendaryAIAssistant::LearnFromDocument(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void LegendaryAIAssistant::LearnFromExperience(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void LegendaryAIAssistant::LearnFromFailure(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

ModificationProposal LegendaryAIAssistant::ProposeModification(
    ModificationType type,
    const std::string& description,
    const std::vector<CodeDiff>& diffs) {
    return modification_system.CreateProposal(type, description, diffs);
}

ModificationResult LegendaryAIAssistant::ApplyModification(const ModificationProposal& proposal) {
    return modification_system.ApplyModification(proposal);
}

AIState LegendaryAIAssistant::GetCurrentState() {
    return current_state;
}

json LegendaryAIAssistant::GetCapabilityMatrix() {
    return UnavailableCapabilities(current_state.current_stage);
}

json LegendaryAIAssistant::GetSkillGraph() {
    return json{{"status", "unavailable"}, {"error", kAssistantUnavailable}, {"skills", json::object()}};
}

json LegendaryAIAssistant::GetMemoryStatistics() {
    return memory_engine.GetMemoryStatistics();
}

void LegendaryAIAssistant::CheckForStageProgression() {
    // Stage progression is driven by validated learning, which is unavailable.
}

void LegendaryAIAssistant::ProgressToNextStage() {
    // Do not advance an AI evolution stage without a validated learning run.
}

json LegendaryAIAssistant::ReflectOnPerformance() {
    return json{
        {"status", "unavailable"},
        {"error", kAssistantUnavailable},
        {"total_tasks", 0},
        {"total_failures", 0},
        {"success_rate", nullptr},
        {"overall_confidence", nullptr}
    };
}

json LegendaryAIAssistant::IdentifyWeaknesses() {
    return json{{"status", "unavailable"}, {"error", kAssistantUnavailable}, {"weaknesses", json::object()}};
}

json LegendaryAIAssistant::SuggestImprovements() {
    return json{
        {"status", "unavailable"},
        {"error", kAssistantUnavailable},
        {"focus_areas", json::array()},
        {"recommended_training", json::array()},
        {"next_milestone", nullptr}
    };
}

json LegendaryAIAssistant::GetComprehensiveReport() {
    json report;
    report["status"] = "unavailable";
    report["error"] = kAssistantUnavailable;
    report["state"] = json{
        {"stage", static_cast<int>(current_state.current_stage)},
        {"progress", 0.0f},
        {"tasks", 0},
        {"failures", 0},
        {"confidence", nullptr}
    };
    report["capabilities"] = GetCapabilityMatrix();
    report["memory_stats"] = GetMemoryStatistics();
    report["performance"] = ReflectOnPerformance();
    report["weaknesses"] = IdentifyWeaknesses();
    report["suggestions"] = SuggestImprovements();
    return report;
}

json LegendaryAIAssistant::GetPerformanceMetrics() {
    return json{
        {"status", "unavailable"},
        {"error", kAssistantUnavailable},
        {"tasks_completed", 0},
        {"failures", 0},
        {"confidence", nullptr},
        {"stage", static_cast<int>(current_state.current_stage)}
    };
}

json LegendaryAIAssistant::GetLearningProgress() {
    return json{
        {"status", "unavailable"},
        {"error", kTrainingUnavailable},
        {"stage_progress", 0.0f},
        {"skill_statistics", json::object()},
        {"training_history", json::array()}
    };
}

void LegendaryAIAssistant::SaveState(const std::string& filepath) {
    memory_engine.SaveToFile(filepath);
}

void LegendaryAIAssistant::LoadState(const std::string& filepath) {
    memory_engine.LoadFromFile(filepath);
}

} // namespace SZM::AI::Legendary
