#include "AIOperatingSystem.hpp"

#include <exception>
#include <iostream>

namespace SZM::AI {

AIOperatingSystem& AIOperatingSystem::GetInstance() {
    static AIOperatingSystem instance;
    return instance;
}

void AIOperatingSystem::Initialize() {
    SZM::AI::Legendary::LegendaryAIAssistant::GetInstance().Initialize();
    m_IsInitialized = true;
    std::cout << "[SYSTEM] AI reasoning and training are unavailable; no AI result will be synthesized.\n";
}

void AIOperatingSystem::Shutdown() {
    m_IsInitialized = false;
}

bool AIOperatingSystem::EnterCreatorMode(const std::string& password, const std::string& deviceId) {
    return CreatorModeManager::GetInstance().AuthenticateCreator(password, deviceId);
}

bool AIOperatingSystem::IsInCreatorMode() const {
    return CreatorModeManager::GetInstance().IsAuthenticated();
}

CreatorModeManager& AIOperatingSystem::GetCreatorMode() {
    return CreatorModeManager::GetInstance();
}

SZM::AI::Legendary::LegendaryAIAssistant& AIOperatingSystem::GetAI() {
    return SZM::AI::Legendary::LegendaryAIAssistant::GetInstance();
}

std::string AIOperatingSystem::ExecuteCommand(const std::string& command) {
    if (!IsInCreatorMode()) return "[ERROR] Creator mode required to execute commands";

    try {
        auto& ai = GetAI();
        if (command == "status") return GetStatus();
        if (command.find("analyze") == 0 || command.find("optimize") == 0 ||
            command.find("train") == 0 || command.find("reflect") == 0) {
            if (command.find("train") == 0) {
                auto& pipeline = SZM::AI::Legendary::TrainingPipeline::GetInstance();
                pipeline.StartTrainingSession(SZM::AI::Legendary::TrainingMode::SUPERVISED);
            }
            return "[ERROR] AI command unavailable: no validated reasoning provider is configured.";
        }
        if (command.find("modify") == 0) {
            auto& modSys = SZM::AI::Legendary::ModificationSystem::GetInstance();
            nlohmann::json summary = {
                {"status", "preview_only"},
                {"proposals", modSys.GetProposalHistory().size()},
                {"applied_modifications", modSys.GetModificationHistory().size()},
                {"snapshots", modSys.GetSnapshotHistory().size()}
            };
            return summary.dump(2);
        }
    } catch (const std::exception& error) {
        return std::string("[ERROR] ") + error.what();
    }

    return "[ERROR] Unknown command: " + command;
}

std::string AIOperatingSystem::GetStatus() {
    return std::string(
        "AI Status: UNAVAILABLE\n"
        "Reasoning Provider: NOT CONFIGURED\n"
        "Agent System: UNAVAILABLE\n"
        "Training Studio: UNAVAILABLE\n"
        "Project Awareness: NOT INDEXED\n"
        "Modification System: REVIEW PREVIEW ONLY\n"
        "Creator Mode: " + std::string(IsInCreatorMode() ? "ACTIVE" : "LOCKED") + "\n");
}

void AIOperatingSystem::EmergencyStop() {
    CreatorModeManager::GetInstance().EmergencyStop();
    Shutdown();
}

} // namespace SZM::AI
