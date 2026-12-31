#pragma once

#include "../IPanel.hpp"
#include <imgui.h>
#include <string>

/** Training is unavailable until a validated provider is configured. */
class TrainingTabUI : public IPanel {
public:
    TrainingTabUI() = default;
    ~TrainingTabUI() override = default;

    void Draw() override;
    std::string GetTitle() const override { return "Training Studio"; }
};
