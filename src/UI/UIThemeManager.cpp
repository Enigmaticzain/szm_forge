#include "UIThemeManager.hpp"
#include <nlohmann/json.hpp>
#include <fstream>

namespace SZM {

UIThemeManager* UIThemeManager::s_Instance = nullptr;

UIThemeManager& UIThemeManager::GetInstance() {
    if (s_Instance != nullptr) {
        return *s_Instance;
    }
    static UIThemeManager instance;
    s_Instance = &instance;
    return instance;
}

void UIThemeManager::ApplyTheme(UITheme theme) {
    m_CurrentTheme = theme;
    
    switch (theme) {
        case UITheme::Dark:
            ApplyDarkTheme();
            break;
        case UITheme::Light:
            ApplyLightTheme();
            break;
        case UITheme::HighContrast:
            ApplyHighContrastTheme();
            break;
        case UITheme::Engineering:
            ApplyEngineeringTheme();
            break;
    }
}

void UIThemeManager::ApplyDarkTheme() {
    ImGui::StyleColorsDark();
    ImGuiStyle& style = ImGui::GetStyle();
    style.WindowRounding = 4.0f;
    style.FrameRounding = 3.0f;
    style.GrabRounding = 3.0f;
    style.FrameBorderSize = 1.0f;
    style.WindowBorderSize = 1.0f;

    // Calibrated Workstation Slate palette (#181B20 / #1F232B / #262B35 / #3B82F6)
    auto& colors = style.Colors;
    colors[ImGuiCol_WindowBg]       = ImVec4(0.122f, 0.137f, 0.169f, 1.0f); // #1F232B
    colors[ImGuiCol_ChildBg]        = ImVec4(0.094f, 0.106f, 0.125f, 1.0f); // #181B20
    colors[ImGuiCol_PopupBg]        = ImVec4(0.122f, 0.137f, 0.169f, 0.98f);
    colors[ImGuiCol_Border]         = ImVec4(0.196f, 0.220f, 0.267f, 1.0f); // #323844
    colors[ImGuiCol_FrameBg]        = ImVec4(0.149f, 0.169f, 0.208f, 1.0f); // #262B35
    colors[ImGuiCol_FrameBgHovered] = ImVec4(0.188f, 0.212f, 0.263f, 1.0f);
    colors[ImGuiCol_FrameBgActive]  = ImVec4(0.231f, 0.510f, 0.965f, 0.25f);
    colors[ImGuiCol_TitleBg]        = ImVec4(0.114f, 0.129f, 0.157f, 1.0f); // #1D2128
    colors[ImGuiCol_TitleBgActive]  = ImVec4(0.114f, 0.129f, 0.157f, 1.0f);
    colors[ImGuiCol_Text]           = ImVec4(0.902f, 0.918f, 0.941f, 1.0f); // #E6EAF0
    colors[ImGuiCol_TextDisabled]   = ImVec4(0.439f, 0.475f, 0.549f, 1.0f); // #70798C
    colors[ImGuiCol_Button]         = ImVec4(0.149f, 0.169f, 0.208f, 1.0f);
    colors[ImGuiCol_ButtonHovered]  = ImVec4(0.231f, 0.510f, 0.965f, 0.85f);
    colors[ImGuiCol_ButtonActive]   = ImVec4(0.145f, 0.388f, 0.922f, 1.0f);
    colors[ImGuiCol_Header]         = ImVec4(0.231f, 0.510f, 0.965f, 0.18f);
    colors[ImGuiCol_HeaderHovered]  = ImVec4(0.231f, 0.510f, 0.965f, 0.30f);
    colors[ImGuiCol_HeaderActive]   = ImVec4(0.231f, 0.510f, 0.965f, 0.42f);

    m_AccentColor  = IM_COL32(59, 130, 246, 255);   // Cobalt #3B82F6
    m_WarningColor = IM_COL32(245, 158, 11, 255);   // Amber #F59E0B
    m_ErrorColor   = IM_COL32(239, 68, 68, 255);    // Crimson #EF4444
    m_SuccessColor = IM_COL32(34, 197, 94, 255);    // Emerald #22C55E
}

void UIThemeManager::ApplyLightTheme() {
    ImGui::StyleColorsLight();
    ImGuiStyle& style = ImGui::GetStyle();
    style.WindowRounding = 4.0f;
    style.FrameRounding = 3.0f;
    style.GrabRounding = 3.0f;
    style.FrameBorderSize = 1.0f;
    style.WindowBorderSize = 1.0f;

    // Precision Daylight palette (#F3F5F8 / #FFFFFF / #D5DBE3 / #2563EB)
    auto& colors = style.Colors;
    colors[ImGuiCol_WindowBg]       = ImVec4(1.000f, 1.000f, 1.000f, 1.0f); // #FFFFFF
    colors[ImGuiCol_ChildBg]        = ImVec4(0.953f, 0.961f, 0.973f, 1.0f); // #F3F5F8
    colors[ImGuiCol_Border]         = ImVec4(0.835f, 0.859f, 0.890f, 1.0f); // #D5DBE3
    colors[ImGuiCol_FrameBg]        = ImVec4(0.945f, 0.957f, 0.976f, 1.0f); // #F1F4F9
    colors[ImGuiCol_TitleBg]        = ImVec4(0.922f, 0.933f, 0.953f, 1.0f); // #EBEEF3
    colors[ImGuiCol_TitleBgActive]  = ImVec4(0.922f, 0.933f, 0.953f, 1.0f);
    colors[ImGuiCol_Text]           = ImVec4(0.078f, 0.094f, 0.122f, 1.0f); // #14181F
    colors[ImGuiCol_TextDisabled]   = ImVec4(0.412f, 0.451f, 0.525f, 1.0f); // #697386

    m_AccentColor  = IM_COL32(37, 99, 235, 255);    // Cobalt #2563EB
    m_WarningColor = IM_COL32(217, 119, 6, 255);    // Amber #D97706
    m_ErrorColor   = IM_COL32(220, 38, 38, 255);    // Crimson #DC2626
    m_SuccessColor = IM_COL32(22, 163, 74, 255);    // Emerald #16A34A
}

void UIThemeManager::ApplyHighContrastTheme() {
    ImGui::StyleColorsDark();
    ImGuiStyle& style = ImGui::GetStyle();
    
    auto& colors = style.Colors;
    colors[ImGuiCol_WindowBg] = ImVec4(0.0f, 0.0f, 0.0f, 1.0f);
    colors[ImGuiCol_FrameBg] = ImVec4(0.2f, 0.2f, 0.2f, 1.0f);
    colors[ImGuiCol_Button] = ImVec4(0.3f, 0.3f, 0.3f, 1.0f);
    colors[ImGuiCol_ButtonHovered] = ImVec4(0.5f, 0.5f, 0.5f, 1.0f);
    
    m_AccentColor = IM_COL32(255, 255, 0, 255);
    m_WarningColor = IM_COL32(255, 128, 0, 255);
    m_ErrorColor = IM_COL32(255, 0, 0, 255);
    m_SuccessColor = IM_COL32(0, 255, 0, 255);
}

void UIThemeManager::ApplyEngineeringTheme() {
    ApplyDarkTheme();
    ImGuiStyle& style = ImGui::GetStyle();
    style.WindowRounding = 4.0f;
    style.FrameRounding = 3.0f;
    style.GrabRounding = 3.0f;

    m_AccentColor  = IM_COL32(59, 130, 246, 255);
    m_WarningColor = IM_COL32(245, 158, 11, 255);
    m_ErrorColor   = IM_COL32(239, 68, 68, 255);
    m_SuccessColor = IM_COL32(34, 197, 94, 255);
}

const char* UIThemeManager::GetThemeName(UITheme theme) const {
    switch (theme) {
        case UITheme::Dark:           return "Dark";
        case UITheme::Light:          return "Light";
        case UITheme::HighContrast:   return "High Contrast";
        case UITheme::Engineering:    return "Engineering";
        default:                      return "Unknown";
    }
}

void UIThemeManager::SaveThemePreference(const std::string& filepath) {
    using json = nlohmann::json;
    json data;
    data["theme"] = static_cast<int>(m_CurrentTheme);
    
    std::ofstream file(filepath);
    if (file.is_open()) {
        file << data.dump(2);
        file.close();
    }
}

void UIThemeManager::ApplyCustomTheme(const std::string& filepath) {
    if (filepath.empty()) {
        SetupColors();
        return;
    }

    std::ifstream file(filepath);
    if (!file.is_open()) {
        SetupColors();
        return;
    }

    try {
        nlohmann::json data;
        file >> data;
        if (data.contains("theme") && data["theme"].is_number_integer()) {
            const int themeIdx = data["theme"].get<int>();
            if (themeIdx >= 0 && themeIdx <= static_cast<int>(UITheme::Engineering)) {
                ApplyTheme(static_cast<UITheme>(themeIdx));
            }
        }
        SetupColors();
    } catch (const std::exception&) {
        SetupColors();
    }
}

void UIThemeManager::SetupColors() {
    if (ImGui::GetCurrentContext() == nullptr) {
        return;
    }
    ImGuiStyle& style = ImGui::GetStyle();
    style.AntiAliasedLines = true;
    style.AntiAliasedFill = true;
}

void UIThemeManager::LoadThemePreference(const std::string& filepath) {
    using json = nlohmann::json;
    std::ifstream file(filepath);
    
    if (!file.is_open()) return;
    
    try {
        json data;
        file >> data;
        if (data.contains("theme")) {
            ApplyTheme(static_cast<UITheme>(data["theme"].get<int>()));
        }
    } catch (const std::exception&) {
        // JSON parse error
    }
}

} // namespace SZM
