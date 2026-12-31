#include "LegendaryCore/TrainingPipeline.hpp"

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <stdexcept>

namespace SZM::AI::Legendary {
namespace {

constexpr const char* kTrainingUnavailable =
    "AI training is unavailable: no validated training provider or project-specific simulator is configured.";

std::string ReadFileBounded(const std::filesystem::path& path, size_t maxBytes) {
    std::ifstream in(path, std::ios::binary);
    if (!in.is_open()) {
        throw std::runtime_error("Training data import failed: cannot read " + path.string());
    }
    std::string buffer(maxBytes, '\0');
    in.read(buffer.data(), static_cast<std::streamsize>(maxBytes));
    buffer.resize(static_cast<size_t>(in.gcount()));
    return buffer;
}

bool IsTextTrainingExtension(const std::filesystem::path& ext) {
    std::string e = ext.string();
    std::transform(e.begin(), e.end(), e.begin(),
                   [](unsigned char ch) { return static_cast<char>(std::tolower(ch)); });
    return e == ".hpp" || e == ".h" || e == ".cpp" || e == ".cc" ||
           e == ".py" || e == ".md" || e == ".txt" || e == ".json";
}

TrainingData LoadTrainingSource(const std::string& prefix,
                                DataSourceType type,
                                const std::string& sourcePath,
                                size_t index) {
    TrainingData data;
    data.id = prefix + "_" + std::to_string(index);
    data.source_type = type;
    data.source_path = sourcePath;

    std::error_code ec;
    const std::filesystem::path fsPath(sourcePath);
    if (std::filesystem::is_regular_file(fsPath, ec)) {
        data.content = ReadFileBounded(fsPath, 131072);
    } else if (std::filesystem::is_directory(fsPath, ec)) {
        std::ostringstream combined;
        size_t totalBytes = 0;
        size_t fileCount = 0;
        constexpr size_t kMaxTotalBytes = 262144;
        constexpr size_t kMaxFiles = 24;
        std::filesystem::recursive_directory_iterator it(
            fsPath, std::filesystem::directory_options::skip_permission_denied, ec);
        const std::filesystem::recursive_directory_iterator end;
        if (ec) throw std::runtime_error("Training data import failed: cannot traverse " + sourcePath);
        for (; it != end; it.increment(ec)) {
            if (ec) throw std::runtime_error("Training data import failed while traversing " + sourcePath);
            if (fileCount >= kMaxFiles || totalBytes >= kMaxTotalBytes) break;
            if (!it->is_regular_file(ec) || ec || !IsTextTrainingExtension(it->path().extension())) {
                ec.clear();
                continue;
            }
            std::string chunk = ReadFileBounded(it->path(), 16384);
            if (!chunk.empty()) {
                combined << "// FILE: " << it->path().filename().string() << "\n" << chunk << "\n";
                totalBytes += chunk.size();
                ++fileCount;
            }
        }
        data.content = combined.str();
    } else {
        throw std::runtime_error("Training data import failed: source does not exist: " + sourcePath);
    }

    if (data.content.empty()) {
        throw std::runtime_error("Training data import failed: no readable source content: " + sourcePath);
    }
    return data;
}

} // namespace

TrainingPipeline& TrainingPipeline::GetInstance() {
    static TrainingPipeline instance;
    return instance;
}

void TrainingPipeline::ImportRepository(const std::string& repo_path) {
    imported_data.push_back(LoadTrainingSource("repo", DataSourceType::GITHUB_REPO, repo_path, imported_data.size()));
}

void TrainingPipeline::ImportDocument(const std::string& doc_path, DataSourceType type) {
    imported_data.push_back(LoadTrainingSource("doc", type, doc_path, imported_data.size()));
}

void TrainingPipeline::ImportZipProject(const std::string& zip_path) {
    imported_data.push_back(LoadTrainingSource("zip", DataSourceType::ZIP_PROJECT, zip_path, imported_data.size()));
}

TrainingSession TrainingPipeline::StartTrainingSession(TrainingMode) {
    throw std::runtime_error(kTrainingUnavailable);
}

void TrainingPipeline::ProcessTrainingData(TrainingSession&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void TrainingPipeline::CompleteTrainingSession(TrainingSession&) {
    throw std::runtime_error(kTrainingUnavailable);
}

std::vector<ConceptExtraction> TrainingPipeline::ExtractConcepts(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

std::vector<std::string> TrainingPipeline::ExtractPatterns(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

std::vector<std::string> TrainingPipeline::ExtractArchitectureInsights(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void TrainingPipeline::IntegrateKnowledge(const TrainingData&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void TrainingPipeline::UpdateSkillsFromTraining(const std::vector<std::string>&) {
    throw std::runtime_error(kTrainingUnavailable);
}

std::vector<TrainingSession> TrainingPipeline::GetTrainingHistory() {
    return {};
}

json TrainingPipeline::GetTrainingStatistics() {
    return json{
        {"status", "unavailable"},
        {"error", kTrainingUnavailable},
        {"total_sessions", 0},
        {"completed_sessions", 0},
        {"total_data_imported", imported_data.size()}
    };
}

void TrainingPipeline::ObserveAction(const std::string&, const json&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void TrainingPipeline::ObserveFailure(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

void TrainingPipeline::ObserveSuccess(const std::string&) {
    throw std::runtime_error(kTrainingUnavailable);
}

} // namespace SZM::AI::Legendary
