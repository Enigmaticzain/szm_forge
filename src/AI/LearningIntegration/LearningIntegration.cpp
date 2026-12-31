#include "LearningIntegration.hpp"

#include <filesystem>
#include <stdexcept>

namespace SZM::AI::Learning {
namespace {

constexpr const char* kLearningUnavailable =
    "AI learning and suggestions are unavailable: no validated reasoning provider is configured.";
constexpr const char* kScreenUnavailable =
    "AI screen understanding is unavailable: no validated vision provider is configured.";

AssistantResponse ErrorResponse(const std::string& message) {
    AssistantResponse response{};
    response.type = ResponseType::ERROR;
    response.message = message;
    response.confidence = std::nullopt;
    response.context_data = json{{"status", "unavailable"}, {"error", message}};
    return response;
}

} // namespace

LearningIntegration& LearningIntegration::GetInstance() {
    static LearningIntegration instance;
    return instance;
}

void LearningIntegration::Initialize() {
    m_IsInitialized = true;
    m_IsActive = false;
    m_CurrentSuggestions.clear();
}

void LearningIntegration::Shutdown() {
    if (m_Config.auto_save && !m_Config.save_directory.empty()) AutoSave();
    m_IsInitialized = false;
    m_IsActive = false;
}

void LearningIntegration::SetConfig(const LearningConfig& config) { m_Config = config; }
void LearningIntegration::SetLearningMode(LearningMode mode) { m_Config.mode = mode; }

void LearningIntegration::StartObservation() {
    throw std::runtime_error(kLearningUnavailable);
}
void LearningIntegration::StopObservation() { m_IsActive = false; }
void LearningIntegration::Update() { /* No AI observation pipeline is running. */ }

ScreenUnderstanding LearningIntegration::AnalyzeCurrentScreen() {
    ScreenUnderstanding result{};
    result.screen_description = kScreenUnavailable;
    result.complexity_score = std::nullopt;
    result.visual_analysis = json{{"status", "unavailable"}, {"error", kScreenUnavailable}};
    return result;
}

std::string LearningIntegration::UnderstandScreenContext() {
    return std::string("Unavailable: ") + kScreenUnavailable;
}

std::vector<std::string> LearningIntegration::DetectActiveApplications() {
    throw std::runtime_error(kScreenUnavailable);
}

void LearningIntegration::LearnFromAction(const Observation::UserAction&) {
    throw std::runtime_error(kLearningUnavailable);
}
void LearningIntegration::LearnFromDemonstration() { throw std::runtime_error(kLearningUnavailable); }
void LearningIntegration::LearnFromSuccess(const std::string&) { throw std::runtime_error(kLearningUnavailable); }
void LearningIntegration::LearnFromFailure(const std::string&, const std::string&) {
    throw std::runtime_error(kLearningUnavailable);
}

std::vector<AssistantResponse> LearningIntegration::GetSuggestions() { return {}; }

AssistantResponse LearningIntegration::GetBestSuggestion() {
    return ErrorResponse(kLearningUnavailable);
}

bool LearningIntegration::ApplySuggestion(const std::string&) {
    throw std::runtime_error(kLearningUnavailable);
}

void LearningIntegration::UpdateContext() { /* No AI context generation. */ }

json LearningIntegration::GetCurrentContext() {
    return json{{"status", "unavailable"}, {"error", kLearningUnavailable}};
}

std::vector<std::string> LearningIntegration::GetRecentLearnedPatterns() { return {}; }

void LearningIntegration::StoreInMemory(const std::string& key, const json& value) {
    m_MemoryEngine.StoreSessionMemory(key, value);
}

json LearningIntegration::RetrieveFromMemory(const std::string& key) {
    return m_MemoryEngine.RetrieveSessionMemory(key);
}

void LearningIntegration::SyncWithMemoryEngine() {
    // There are no learned patterns to synchronize while AI learning is unavailable.
}

void LearningIntegration::UpdateSkillLevels() { throw std::runtime_error(kLearningUnavailable); }
std::vector<Observation::LearningPattern> LearningIntegration::GetLearnedSkills() { return {}; }

void LearningIntegration::SaveState(const std::string& filepath) {
    m_MemoryEngine.SaveToFile(filepath);
}

void LearningIntegration::LoadState(const std::string& filepath) {
    m_MemoryEngine.LoadFromFile(filepath);
}

void LearningIntegration::AutoSave() {
    if (!m_Config.auto_save || m_Config.save_directory.empty()) return;
    std::error_code ec;
    std::filesystem::create_directories(m_Config.save_directory, ec);
    if (!ec) SaveState((std::filesystem::path(m_Config.save_directory) / "memory.json").string());
}

json LearningIntegration::GetStatistics() {
    return json{
        {"status", "unavailable"},
        {"error", kLearningUnavailable},
        {"total_patterns", 0},
        {"overall_confidence", nullptr},
        {"memory", m_MemoryEngine.GetMemoryStatistics()}
    };
}

int LearningIntegration::GetTotalLearnedPatterns() { return 0; }
std::optional<float> LearningIntegration::GetOverallConfidence() { return std::nullopt; }

void LearningIntegration::SetSuggestionCallback(std::function<void(const AssistantResponse&)> callback) {
    m_SuggestionCallback = std::move(callback);
}

void LearningIntegration::SetScreenAnalysisCallback(std::function<void(const ScreenUnderstanding&)> callback) {
    m_ScreenAnalysisCallback = std::move(callback);
}

AssistantResponse ResponseBuilder::CreateSuggestion(
    const std::string&, const std::string&, std::optional<float>) {
    return ErrorResponse(kLearningUnavailable);
}

AssistantResponse ResponseBuilder::CreateExplanation(const std::string& message) {
    AssistantResponse response{};
    response.type = ResponseType::EXPLANATION;
    response.message = message;
    response.confidence = std::nullopt;
    return response;
}

AssistantResponse ResponseBuilder::CreateWarning(const std::string& message) {
    AssistantResponse response{};
    response.type = ResponseType::WARNING;
    response.message = message;
    response.confidence = std::nullopt;
    return response;
}

AssistantResponse ResponseBuilder::CreateObservation(const std::string& message, const json& context) {
    AssistantResponse response{};
    response.type = ResponseType::OBSERVATION;
    response.message = message;
    response.confidence = std::nullopt;
    response.context_data = context;
    return response;
}

AssistantResponse ResponseBuilder::CreateTip(const std::string& tip) {
    AssistantResponse response{};
    response.type = ResponseType::TIP;
    response.message = tip;
    response.confidence = std::nullopt;
    return response;
}

AssistantResponse ResponseBuilder::CreateConfirmation(const std::string& question) {
    AssistantResponse response{};
    response.type = ResponseType::CONFIRMATION;
    response.message = question;
    response.confidence = std::nullopt;
    return response;
}

} // namespace SZM::AI::Learning
