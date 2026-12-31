#include "ObservationSystem.hpp"

#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <random>
#include <sstream>
#include <stdexcept>

namespace SZM::AI::Observation {
namespace {

constexpr const char* kLearningUnavailable =
    "AI pattern learning is unavailable: no validated reasoning provider is configured.";
constexpr const char* kVisionUnavailable =
    "AI screen analysis is unavailable: no validated vision provider is configured.";

[[noreturn]] void ThrowLearningUnavailable() {
    throw std::runtime_error(kLearningUnavailable);
}

json ActionToJson(const UserAction& action) {
    return json{
        {"id", action.id},
        {"type", static_cast<int>(action.type)},
        {"description", action.description},
        {"timestamp", action.timestamp},
        {"duration_ms", action.duration_ms},
        {"click_count", action.click_count},
        {"text_typed", action.text_typed},
        {"position", json{
            {"x", action.position.x}, {"y", action.position.y},
            {"screen_width", action.position.screen_width},
            {"screen_height", action.position.screen_height}
        }},
        {"result", json{
            {"outcome", static_cast<int>(action.result.outcome)},
            {"message", action.result.message},
            {"error_type", action.result.error_type}
        }}
    };
}

UserAction ActionFromJson(const json& value) {
    if (!value.is_object()) throw std::runtime_error("action must be an object");
    UserAction action{};
    action.id = value.at("id").get<std::string>();
    action.type = static_cast<ActionType>(value.at("type").get<int>());
    action.description = value.at("description").get<std::string>();
    action.timestamp = value.at("timestamp").get<uint64_t>();
    action.duration_ms = value.value("duration_ms", uint64_t{0});
    action.click_count = value.value("click_count", 1);
    action.text_typed = value.value("text_typed", std::string{});
    const auto& position = value.at("position");
    action.position = MousePosition{
        position.at("x").get<int>(), position.at("y").get<int>(),
        position.at("screen_width").get<int>(), position.at("screen_height").get<int>()
    };
    const auto& result = value.at("result");
    action.result.outcome = static_cast<ActionOutcome>(result.at("outcome").get<int>());
    action.result.message = result.value("message", std::string{});
    action.result.error_type = result.value("error_type", std::string{});
    action.confidence = std::nullopt;
    action.is_demonstrated = false;
    action.is_learned = false;
    return action;
}

} // namespace

ObservationSystem& ObservationSystem::GetInstance() {
    static ObservationSystem instance;
    return instance;
}

void ObservationSystem::Initialize() {
    m_IsInitialized = true;
    m_IsObserving = false;
    m_IsPaused = false;
    std::cout << "[ObservationSystem] Recording only; AI pattern learning is unavailable\n";
}

void ObservationSystem::Shutdown() {
    StopObserving();
    m_IsInitialized = false;
}

void ObservationSystem::StartObserving() {
    if (!m_IsInitialized) throw std::runtime_error("Observation system is not initialized");
    m_IsObserving = true;
    m_IsPaused = false;
}

void ObservationSystem::StopObserving() {
    if (m_IsObserving && !m_CurrentSessionId.empty()) EndSession(m_CurrentSessionId);
    m_IsObserving = false;
    m_IsPaused = false;
}

void ObservationSystem::PauseObserving() { if (m_IsObserving) m_IsPaused = true; }
void ObservationSystem::ResumeObserving() { if (m_IsObserving) m_IsPaused = false; }

void ObservationSystem::RecordAction(const UserAction& action) {
    if (!m_IsObserving || m_IsPaused) return;
    UserAction recorded = action;
    recorded.id = GenerateActionId();
    recorded.timestamp = std::chrono::system_clock::now().time_since_epoch().count();
    recorded.confidence = std::nullopt;
    recorded.is_learned = false;
    m_RecordedActions.push_back(recorded);
    for (auto& session : m_Sessions) {
        if (session.id == m_CurrentSessionId) {
            session.actions.push_back(recorded);
            break;
        }
    }
}

void ObservationSystem::RecordMouseClick(int x, int y, int, int click_count, const ActionContext& context) {
    UserAction action{};
    action.type = click_count == 2 ? ActionType::MOUSE_DOUBLE_CLICK : ActionType::MOUSE_CLICK;
    action.position = MousePosition{x, y, 0, 0};
    action.click_count = click_count;
    action.context = context;
    action.description = "Mouse click at (" + std::to_string(x) + ", " + std::to_string(y) + ")";
    RecordAction(action);
}

void ObservationSystem::RecordMouseDrag(int start_x, int start_y, int end_x, int end_y,
                                        const ActionContext& context) {
    UserAction action{};
    action.type = ActionType::MOUSE_DRAG;
    action.start_position = MousePosition{start_x, start_y, 0, 0};
    action.position = MousePosition{end_x, end_y, 0, 0};
    action.context = context;
    action.description = "Dragged from (" + std::to_string(start_x) + ", " + std::to_string(start_y) +
                         ") to (" + std::to_string(end_x) + ", " + std::to_string(end_y) + ")";
    RecordAction(action);
}

void ObservationSystem::RecordKeyboardInput(const std::string& text, const ActionContext& context) {
    UserAction action{};
    action.type = ActionType::KEYBOARD_TYPING;
    action.text_typed = text;
    action.context = context;
    action.description = "Typed: \"" + text + "\"";
    RecordAction(action);
}

void ObservationSystem::RecordKeyboardShortcut(const KeyCombination& keys, const ActionContext& context) {
    UserAction action{};
    action.type = ActionType::KEYBOARD_SHORTCUT;
    action.key_combination = keys;
    action.context = context;
    action.description = "Pressed: " + keys.to_string();
    RecordAction(action);
}

void ObservationSystem::RecordActionOutcome(const std::string& action_id, const ActionResult& result) {
    for (auto& action : m_RecordedActions) {
        if (action.id == action_id) {
            action.result = result;
            for (auto& session : m_Sessions) {
                for (auto& sessionAction : session.actions) {
                    if (sessionAction.id == action_id) sessionAction.result = result;
                }
            }
            return;
        }
    }
}

ObservationSession ObservationSystem::StartSession(const std::string& goal) {
    ObservationSession session{};
    session.id = GenerateSessionId();
    session.start_time = std::chrono::system_clock::now().time_since_epoch().count();
    session.end_time = 0;
    session.goal = goal;
    m_CurrentSessionId = session.id;
    m_SessionStartTime = session.start_time;
    m_CurrentGoal = goal;
    m_Sessions.push_back(session);
    return session;
}

void ObservationSystem::EndSession(const std::string& session_id) {
    for (auto& session : m_Sessions) {
        if (session.id != session_id) continue;
        session.end_time = std::chrono::system_clock::now().time_since_epoch().count();
        int successful = 0;
        for (const auto& action : session.actions) {
            if (action.result.outcome == ActionOutcome::SUCCESS) ++successful;
        }
        session.completion_rate = session.actions.empty()
            ? 0.0f : static_cast<float>(successful) / session.actions.size();
        break;
    }
    if (m_CurrentSessionId == session_id) {
        m_CurrentSessionId.clear();
        m_CurrentGoal.clear();
    }
}

ObservationSession ObservationSystem::GetSession(const std::string& session_id) {
    for (const auto& session : m_Sessions) if (session.id == session_id) return session;
    return ObservationSession{};
}

std::vector<ObservationSession> ObservationSystem::GetRecentSessions(int count) {
    std::vector<ObservationSession> recent;
    const int start = std::max(0, static_cast<int>(m_Sessions.size()) - count);
    for (int i = start; i < static_cast<int>(m_Sessions.size()); ++i) recent.push_back(m_Sessions[i]);
    return recent;
}

void ObservationSystem::AnalyzePatterns() { ThrowLearningUnavailable(); }
std::vector<LearningPattern> ObservationSystem::DetectActionSequences() { ThrowLearningUnavailable(); }
std::vector<LearningPattern> ObservationSystem::DetectShortcuts() { ThrowLearningUnavailable(); }
std::vector<LearningPattern> ObservationSystem::DetectWorkflows() { ThrowLearningUnavailable(); }
LearningPattern ObservationSystem::MergePatterns(const std::vector<LearningPattern>&) { ThrowLearningUnavailable(); }

void ObservationSystem::AddLearnedPattern(const LearningPattern&) { ThrowLearningUnavailable(); }
void ObservationSystem::UpdatePattern(const LearningPattern&) { ThrowLearningUnavailable(); }
void ObservationSystem::RemovePattern(const std::string&) { ThrowLearningUnavailable(); }
LearningPattern ObservationSystem::GetPattern(const std::string&) { ThrowLearningUnavailable(); }
std::vector<LearningPattern> ObservationSystem::GetAllPatterns() { return {}; }
std::vector<LearningPattern> ObservationSystem::GetPatternsByType(const std::string&) { return {}; }

std::vector<LearningPattern> ObservationSystem::FindMatchingPatterns(const std::vector<UserAction>&) {
    ThrowLearningUnavailable();
}
LearningPattern* ObservationSystem::FindBestMatchingPattern(const std::vector<UserAction>&) {
    ThrowLearningUnavailable();
}
float ObservationSystem::CalculatePatternMatch(const LearningPattern&, const std::vector<UserAction>&) {
    ThrowLearningUnavailable();
}

ActionContext ObservationSystem::CaptureCurrentContext() {
    ActionContext context{};
    context.ui_state = json{{"status", "unavailable"}, {"error", kVisionUnavailable}};
    context.application_state = context.ui_state;
    m_LastContext = context;
    return context;
}

void ObservationSystem::UpdateContextSnapshot() {
    m_LastContext = CaptureCurrentContext();
}

void ObservationSystem::LearnFromSuccess(const std::string&) { ThrowLearningUnavailable(); }
void ObservationSystem::LearnFromFailure(const std::string&, const std::string&) { ThrowLearningUnavailable(); }
void ObservationSystem::ProcessDemonstration(const std::vector<UserAction>&) { ThrowLearningUnavailable(); }

std::vector<UserAction> ObservationSystem::QueryActions(ActionType type, uint64_t start_time, uint64_t end_time) {
    std::vector<UserAction> results;
    for (const auto& action : m_RecordedActions) {
        if (action.type == type && (start_time == 0 || action.timestamp >= start_time) &&
            (end_time == 0 || action.timestamp <= end_time)) results.push_back(action);
    }
    return results;
}

std::vector<UserAction> ObservationSystem::GetActionsInRegion(const cv::Rect& region) {
    std::vector<UserAction> results;
    for (const auto& action : m_RecordedActions) {
        if (region.contains(cv::Point(action.position.x, action.position.y))) results.push_back(action);
    }
    return results;
}

std::map<ActionType, int> ObservationSystem::GetActionStatistics() {
    std::map<ActionType, int> stats;
    for (const auto& action : m_RecordedActions) ++stats[action.type];
    return stats;
}

void ObservationSystem::SaveObservations(const std::string& filepath) {
    json data;
    data["status"] = "recorded_observations";
    data["patterns"] = json::array();
    json actions = json::array();
    for (const auto& action : m_RecordedActions) actions.push_back(ActionToJson(action));
    data["actions"] = std::move(actions);
    json sessions = json::array();
    for (const auto& session : m_Sessions) {
        json actionIds = json::array();
        for (const auto& action : session.actions) actionIds.push_back(action.id);
        sessions.push_back(json{
            {"id", session.id}, {"start_time", session.start_time}, {"end_time", session.end_time},
            {"goal", session.goal}, {"completion_rate", session.completion_rate},
            {"action_ids", actionIds}
        });
    }
    data["sessions"] = std::move(sessions);
    std::ofstream file(filepath);
    if (!file.is_open()) throw std::runtime_error("Could not save observations to: " + filepath);
    file << data.dump(2);
}

void ObservationSystem::LoadObservations(const std::string& filepath) {
    std::ifstream file(filepath);
    if (!file.is_open()) throw std::runtime_error("Could not load observations from: " + filepath);
    try {
        json data;
        file >> data;
        if (!data.is_object()) throw std::runtime_error("observation root must be an object");
        if (data.contains("patterns")) {
            if (!data["patterns"].is_array()) throw std::runtime_error("patterns must be an array");
            if (!data["patterns"].empty()) {
                throw std::runtime_error("unvalidated learned patterns are not importable");
            }
        }
        std::vector<UserAction> actions;
        if (data.contains("actions")) {
            if (!data["actions"].is_array()) throw std::runtime_error("actions must be an array");
            for (const auto& item : data["actions"]) actions.push_back(ActionFromJson(item));
        }
        std::vector<ObservationSession> sessions;
        if (data.contains("sessions")) {
            if (!data["sessions"].is_array()) throw std::runtime_error("sessions must be an array");
            for (const auto& item : data["sessions"]) {
                if (!item.is_object()) throw std::runtime_error("session must be an object");
                ObservationSession session{};
                session.id = item.at("id").get<std::string>();
                session.start_time = item.at("start_time").get<uint64_t>();
                session.end_time = item.value("end_time", uint64_t{0});
                session.goal = item.at("goal").get<std::string>();
                session.completion_rate = item.value("completion_rate", 0.0f);
                if (item.contains("action_ids")) {
                    for (const auto& id : item["action_ids"]) {
                        const auto actionId = id.get<std::string>();
                        const auto it = std::find_if(actions.begin(), actions.end(), [&](const UserAction& a) {
                            return a.id == actionId;
                        });
                        if (it == actions.end()) throw std::runtime_error("session references an unknown action");
                        session.actions.push_back(*it);
                    }
                }
                sessions.push_back(std::move(session));
            }
        }
        m_RecordedActions = std::move(actions);
        m_Sessions = std::move(sessions);
        m_CurrentSessionId.clear();
        m_CurrentGoal.clear();
    } catch (const std::exception& error) {
        throw std::runtime_error("Observation load failed: " + std::string(error.what()));
    }
}

void ObservationSystem::ExportPatterns(const std::string&) { ThrowLearningUnavailable(); }
void ObservationSystem::ImportPatterns(const std::string&) { ThrowLearningUnavailable(); }

json ObservationSystem::GetStatistics() {
    json actionBreakdown = json::object();
    for (const auto& [type, count] : GetActionStatistics()) {
        actionBreakdown[std::to_string(static_cast<int>(type))] = count;
    }
    return json{
        {"status", "recording_only"},
        {"error", kLearningUnavailable},
        {"total_actions", m_RecordedActions.size()},
        {"total_sessions", m_Sessions.size()},
        {"total_patterns", 0},
        {"is_observing", m_IsObserving},
        {"is_paused", m_IsPaused},
        {"action_breakdown", actionBreakdown},
        {"pattern_successes", 0},
        {"pattern_failures", 0},
        {"average_confidence", nullptr}
    };
}

int ObservationSystem::GetTotalActionsObserved() { return static_cast<int>(m_RecordedActions.size()); }
int ObservationSystem::GetTotalPatternsLearned() { return 0; }
std::optional<float> ObservationSystem::GetAverageSuccessRate() { return std::nullopt; }

std::string ObservationSystem::GenerateActionId() {
    static std::random_device rd;
    static std::mt19937 gen(rd());
    static std::uniform_int_distribution<> dis(100000, 999999);
    std::ostringstream oss;
    oss << "action_" << dis(gen) << "_" << std::chrono::system_clock::now().time_since_epoch().count();
    return oss.str();
}

std::string ObservationSystem::GenerateSessionId() {
    static std::random_device rd;
    static std::mt19937 gen(rd());
    static std::uniform_int_distribution<> dis(1000, 9999);
    std::ostringstream oss;
    oss << "session_" << dis(gen) << "_" << std::chrono::system_clock::now().time_since_epoch().count();
    return oss.str();
}

} // namespace SZM::AI::Observation
