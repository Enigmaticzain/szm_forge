#include "AI/LegendaryCore/ModificationSystem.hpp"
#include <iostream>
#include <filesystem>
#include <fstream>
#include <string>

int main() {
    using namespace SZM::AI::Legendary;
    auto& system = ModificationSystem::GetInstance();
    // CTest executes in the build directory. Use a new temporary file, not source.
    const auto path = std::filesystem::current_path() / "forge-preview-regression.tmp";
    if (std::filesystem::exists(path)) {
        std::cerr << "Refusing to overwrite existing test file\n";
        return 1;
    }
    { std::ofstream out(path); out << "original"; }
    CodeDiff diff{};
    diff.file_path = path.string();
    diff.old_content = "original";
    diff.new_content = "unreviewed change";
    auto proposal = system.CreateProposal(ModificationType::ARCHITECTURE_CHANGE, "Source preview", {diff});
    proposal.approval_status = ApprovalStatus::APPROVED;
    const auto sandbox = system.GetSandboxResults(proposal.id);
    const bool preview = system.GetGitDiff(proposal).find(diff.new_content) != std::string::npos;
    const bool refused = !system.TestInSandbox(proposal)
        && sandbox.at("status") == "unavailable"
        && !sandbox.at("test_passed").get<bool>()
        && !system.ApplyModification(proposal).success;
    auto snapshot = system.CreateSnapshot("Preview metadata");
    system.RollbackToSnapshot(snapshot.id);
    std::ifstream in(path);
    std::string contents;
    std::getline(in, contents);
    in.close();
    std::filesystem::remove(path);
    if (!preview || !refused || !snapshot.file_contents.empty() || contents != "original") {
        std::cerr << "Preview-only modification contract failed\n";
        return 1;
    }
    return 0;
}
