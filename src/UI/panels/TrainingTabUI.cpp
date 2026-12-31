#include "TrainingTabUI.hpp"

void TrainingTabUI::Draw() {
    if (!ImGui::Begin(GetTitle().c_str(), &IsVisible, ImGuiWindowFlags_NoMove)) {
        ImGui::End();
        return;
    }

    ImGui::TextUnformatted("REMOTE AI TRAINING UNAVAILABLE");
    ImGui::Separator();
    ImGui::TextWrapped(
        "No validated training provider or project-specific simulator is configured. "
        "No training run, metric, checkpoint, or learned history was generated. "
        "Imported datasets and deterministic engineering tools remain separate.");
    ImGui::End();
}
