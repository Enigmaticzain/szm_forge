#include "TrainingStudio.hpp"

#include <chrono>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <utility>

namespace SZM::AI {
namespace {

constexpr const char* kTrainingUnavailable =
    "AI training is unavailable: no validated training provider or project-specific simulator is configured.";

[[noreturn]] void ThrowTrainingUnavailable() {
    throw std::runtime_error(kTrainingUnavailable);
}

} // namespace

TrainingStudio& TrainingStudio::GetInstance() {
    static TrainingStudio instance;
    return instance;
}

void TrainingStudio::Initialize() {
    m_IsTraining = false;
    m_TrainingProgress = 0.0f;
    std::cout << "[TrainingStudio] " << kTrainingUnavailable << "\n";
}

void TrainingStudio::Shutdown() {
    m_IsTraining = false;
    m_TrainingProgress = 0.0f;
}

uint64_t TrainingStudio::ImportTrainingData(const std::string& sourcePath, TrainingDataType type) {
    TrainingData data;
    data.id = m_NextDataId++;
    data.type = type;
    data.sourcePath = sourcePath;
    data.name = std::filesystem::path(sourcePath).filename().string();
    std::error_code ec;
    data.sizeBytes = std::filesystem::is_regular_file(sourcePath, ec)
        ? std::filesystem::file_size(sourcePath, ec)
        : 0;
    if (ec) data.sizeBytes = 0;
    data.importedAt = std::chrono::system_clock::now().time_since_epoch().count();
    data.processingProgress = 0.0f;
    data.isProcessed = false;
    m_ImportedData[data.id] = std::move(data);
    return m_NextDataId - 1;
}

TrainingData* TrainingStudio::GetTrainingData(uint64_t dataId) {
    auto it = m_ImportedData.find(dataId);
    return it == m_ImportedData.end() ? nullptr : &it->second;
}

std::vector<TrainingData> TrainingStudio::ListImportedData() {
    std::vector<TrainingData> result;
    result.reserve(m_ImportedData.size());
    for (const auto& [id, data] : m_ImportedData) result.push_back(data);
    return result;
}

bool TrainingStudio::RemoveTrainingData(uint64_t dataId) {
    return m_ImportedData.erase(dataId) != 0;
}

float TrainingStudio::GetImportProgress(uint64_t dataId) {
    const auto* data = GetTrainingData(dataId);
    return data ? data->processingProgress : 0.0f;
}

void TrainingStudio::StartTraining(TrainingMode) { ThrowTrainingUnavailable(); }
void TrainingStudio::PauseTraining() { ThrowTrainingUnavailable(); }
void TrainingStudio::ResumeTraining() { ThrowTrainingUnavailable(); }
void TrainingStudio::StopTraining() { ThrowTrainingUnavailable(); }

float TrainingStudio::GetTrainingProgress() { return 0.0f; }

std::string TrainingStudio::GetTrainingStatus() {
    return std::string("UNAVAILABLE: ") + kTrainingUnavailable;
}

TrainingMode TrainingStudio::GetCurrentTrainingMode() { return m_CurrentMode; }

void TrainingStudio::SetTrainingConfig(const TrainingConfig& config) { m_Config = config; }
TrainingConfig TrainingStudio::GetTrainingConfig() const { return m_Config; }

void TrainingStudio::UpdateConfigParameter(const std::string& param, const std::string& value) {
    (void)param;
    (void)value;
    ThrowTrainingUnavailable();
}

uint64_t TrainingStudio::SaveCheckpoint(const std::string&) { ThrowTrainingUnavailable(); }
bool TrainingStudio::LoadCheckpoint(uint64_t) { ThrowTrainingUnavailable(); }
std::vector<TrainingCheckpoint> TrainingStudio::ListCheckpoints() { return {}; }
bool TrainingStudio::DeleteCheckpoint(uint64_t) { ThrowTrainingUnavailable(); }
bool TrainingStudio::ExportModel(const std::string&) { ThrowTrainingUnavailable(); }
bool TrainingStudio::ImportModel(const std::string&) { ThrowTrainingUnavailable(); }

std::map<std::string, float> TrainingStudio::GetTrainingMetrics() { return {}; }
std::map<std::string, float> TrainingStudio::GetResourceUsage() { return {}; }
std::vector<std::string> TrainingStudio::GetTrainingHistory() { return {}; }

std::vector<std::string> TrainingStudio::QueryKnowledgeBase(const std::string&) {
    throw std::runtime_error(
        "AI knowledge-base retrieval is unavailable: no validated reasoning provider is configured.");
}

std::map<std::string, uint64_t> TrainingStudio::GetKnowledgeStatistics() {
    std::map<std::string, uint64_t> stats;
    stats["total_documents"] = m_ImportedData.size();
    return stats;
}

void TrainingStudio::RebuildKnowledgeIndex() {
    throw std::runtime_error(
        "AI knowledge indexing is unavailable: no validated embedding provider is configured.");
}

} // namespace SZM::AI
