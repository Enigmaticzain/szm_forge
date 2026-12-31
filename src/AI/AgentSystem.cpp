#include "AgentSystem.hpp"

namespace SZM::AI {
namespace {

constexpr const char* kAgentUnavailable =
    "AI agent execution is unavailable: no validated reasoning provider is configured.";

AgentResult UnavailableResult(uint64_t agentId, AgentType type) {
    AgentResult result{};
    result.agentId = agentId;
    result.type = type;
    result.state = AgentState::FAILED;
    result.confidence = std::nullopt;
    result.executionTimeMs = 0;
    result.errorMessage = kAgentUnavailable;
    return result;
}

} // namespace

AgentResult PlannerAgent::Execute(const std::string&) {
    m_State = AgentState::FAILED;
    return UnavailableResult(m_Id, GetType());
}
std::vector<AgentCapability> PlannerAgent::GetCapabilities() const { return {}; }

AgentResult EngineeringAgent::Execute(const std::string&) {
    m_State = AgentState::FAILED;
    return UnavailableResult(m_Id, GetType());
}
std::vector<AgentCapability> EngineeringAgent::GetCapabilities() const { return {}; }

AgentResult ReviewAgent::Execute(const std::string&) {
    m_State = AgentState::FAILED;
    return UnavailableResult(m_Id, GetType());
}
std::vector<AgentCapability> ReviewAgent::GetCapabilities() const { return {}; }

AgentResult ResearchAgent::Execute(const std::string&) {
    m_State = AgentState::FAILED;
    return UnavailableResult(m_Id, GetType());
}
std::vector<AgentCapability> ResearchAgent::GetCapabilities() const { return {}; }

AgentResult MemoryAgent::Execute(const std::string&) {
    m_State = AgentState::FAILED;
    return UnavailableResult(m_Id, GetType());
}
std::vector<AgentCapability> MemoryAgent::GetCapabilities() const { return {}; }

AgentResult SimulationAgent::Execute(const std::string&) {
    m_State = AgentState::FAILED;
    return UnavailableResult(m_Id, GetType());
}
std::vector<AgentCapability> SimulationAgent::GetCapabilities() const { return {}; }

AgentResult OptimizationAgent::Execute(const std::string&) {
    m_State = AgentState::FAILED;
    return UnavailableResult(m_Id, GetType());
}
std::vector<AgentCapability> OptimizationAgent::GetCapabilities() const { return {}; }

AgentOrchestrator& AgentOrchestrator::GetInstance() {
    static AgentOrchestrator instance;
    return instance;
}

void AgentOrchestrator::Initialize() {
    m_Agents.clear();
    m_IsInitialized = false;
}

void AgentOrchestrator::Shutdown() {
    m_Agents.clear();
    m_IsInitialized = false;
}

std::shared_ptr<Agent> AgentOrchestrator::CreateAgent(AgentType) {
    return nullptr;
}

AgentResult AgentOrchestrator::ExecuteAgent(std::shared_ptr<Agent> agent, const std::string& task) {
    if (!agent) return UnavailableResult(0, AgentType::PLANNER);
    return agent->Execute(task);
}

std::vector<AgentResult> AgentOrchestrator::ExecuteAgentSequence(
    const std::vector<std::pair<AgentType, std::string>>& tasks) {
    std::vector<AgentResult> results;
    results.reserve(tasks.size());
    for (const auto& [type, task] : tasks) {
        auto agent = CreateAgent(type);
        results.push_back(agent ? ExecuteAgent(agent, task) : UnavailableResult(0, type));
    }
    return results;
}

std::vector<AgentResult> AgentOrchestrator::ExecuteAgentsParallel(
    const std::vector<std::pair<AgentType, std::string>>& tasks) {
    // No provider is available, so parallel execution would only fabricate latency.
    return ExecuteAgentSequence(tasks);
}

std::shared_ptr<Agent> AgentOrchestrator::GetAgent(AgentType type) {
    return CreateAgent(type);
}

std::vector<std::shared_ptr<Agent>> AgentOrchestrator::ListAgents() {
    return {};
}

std::string AgentOrchestrator::GetStatus() {
    return std::string("UNAVAILABLE: ") + kAgentUnavailable;
}

} // namespace SZM::AI
