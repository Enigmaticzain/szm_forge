#include "LegendaryCore/AgentFramework.hpp"

namespace SZM::AI::Legendary {
namespace {

constexpr const char* kAgentUnavailable =
    "AI agent execution is unavailable: no validated reasoning provider is configured.";

ExecutionPlan UnavailablePlan(const std::string& taskId) {
    ExecutionPlan plan;
    plan.task_id = taskId;
    plan.estimated_success_rate = std::nullopt;
    plan.reasoning = json{{"status", "unavailable"}, {"error", kAgentUnavailable}};
    return plan;
}

ExecutionResult UnavailableResult(const std::string& taskId) {
    ExecutionResult result;
    result.task_id = taskId;
    result.success = false;
    result.output = nullptr;
    result.error = kAgentUnavailable;
    result.confidence = std::nullopt;
    return result;
}

json UnavailableReflection(const ExecutionResult& result) {
    return json{
        {"success", false},
        {"confidence", nullptr},
        {"error", result.error},
        {"improvements", json::array()}
    };
}

} // namespace

ExecutionPlan PlannerAgent::CreatePlan(const Task& task) { return UnavailablePlan(task.id); }
ExecutionResult PlannerAgent::Execute(const ExecutionPlan& plan) { return UnavailableResult(plan.task_id); }
json PlannerAgent::Reflect(const ExecutionResult& result) { return UnavailableReflection(result); }

ExecutionPlan ExecutionAgent::CreatePlan(const Task& task) { return UnavailablePlan(task.id); }
ExecutionResult ExecutionAgent::Execute(const ExecutionPlan& plan) { return UnavailableResult(plan.task_id); }
json ExecutionAgent::Reflect(const ExecutionResult& result) { return UnavailableReflection(result); }

ExecutionPlan ResearchAgent::CreatePlan(const Task& task) { return UnavailablePlan(task.id); }
ExecutionResult ResearchAgent::Execute(const ExecutionPlan& plan) { return UnavailableResult(plan.task_id); }
json ResearchAgent::Reflect(const ExecutionResult& result) { return UnavailableReflection(result); }

ExecutionPlan ReviewAgent::CreatePlan(const Task& task) { return UnavailablePlan(task.id); }
ExecutionResult ReviewAgent::Execute(const ExecutionPlan& plan) { return UnavailableResult(plan.task_id); }
json ReviewAgent::Reflect(const ExecutionResult& result) { return UnavailableReflection(result); }

ExecutionPlan ReflectionAgent::CreatePlan(const Task& task) { return UnavailablePlan(task.id); }
ExecutionResult ReflectionAgent::Execute(const ExecutionPlan& plan) { return UnavailableResult(plan.task_id); }
json ReflectionAgent::Reflect(const ExecutionResult& result) { return UnavailableReflection(result); }

AgentOrchestrator& AgentOrchestrator::GetInstance() {
    static AgentOrchestrator instance;
    return instance;
}

void AgentOrchestrator::RegisterAgent(std::shared_ptr<IAgent> agent) {
    (void)agent;
    // Registration is not evidence of a validated provider.
}

ExecutionResult AgentOrchestrator::ExecuteTask(const Task& task) {
    return UnavailableResult(task.id);
}

std::vector<ExecutionResult> AgentOrchestrator::ExecuteTaskSequence(const std::vector<Task>& tasks) {
    std::vector<ExecutionResult> results;
    results.reserve(tasks.size());
    for (const auto& task : tasks) results.push_back(UnavailableResult(task.id));
    return results;
}

std::shared_ptr<IAgent> AgentOrchestrator::GetAgent(const std::string&) {
    return nullptr;
}

std::vector<std::shared_ptr<IAgent>> AgentOrchestrator::GetAllAgents() {
    return {};
}

std::vector<ExecutionResult> AgentOrchestrator::GetExecutionHistory() {
    return {};
}

json AgentOrchestrator::GetExecutionStatistics() {
    return json{
        {"status", "unavailable"},
        {"error", kAgentUnavailable},
        {"total_executions", 0},
        {"successful", 0},
        {"failed", 0},
        {"average_confidence", nullptr}
    };
}

} // namespace SZM::AI::Legendary
