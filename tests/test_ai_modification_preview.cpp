#include "AI/LegendaryCore/ModificationSystem.hpp"

#include <cassert>

int main() {
    using namespace SZM::AI::Legendary;
    auto& system = ModificationSystem::GetInstance();
    CodeDiff diff{};
    diff.file_path = "preview-reference.cpp";
    diff.new_content = "int example() { return 42; }";
    auto proposal = system.CreateProposal(ModificationType::ARCHITECTURE_CHANGE, "Source preview", {diff});
    proposal.approval_status = ApprovalStatus::APPROVED;
    assert(system.GetGitDiff(proposal).find(diff.new_content) != std::string::npos);
    assert(!system.TestInSandbox(proposal));
    assert(system.GetSandboxResults(proposal.id).at("status") == "unavailable");
    assert(!system.ApplyModification(proposal).success);
    assert(system.CreateSnapshot("Preview metadata").file_contents.empty());
}
