#include "EcsInspectorPanel.hpp"

#include "../../Simulation/SimulationEngine.hpp"

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <cstring>

#include <imgui.h>

namespace SZM::UI {

namespace {

bool ContainsCaseInsensitive(const std::string& haystack, const std::string& needle) {
    if (needle.empty()) {
        return true;
    }
    auto it = std::search(haystack.begin(), haystack.end(), needle.begin(), needle.end(),
                          [](char a, char b) {
                              return std::tolower(static_cast<unsigned char>(a)) ==
                                     std::tolower(static_cast<unsigned char>(b));
                          });
    return it != haystack.end();
}

std::string FormatBytes(std::size_t bytes) {
    char buffer[64];
    if (bytes >= 1024u * 1024u) {
        std::snprintf(buffer, sizeof(buffer), "%.2f MB",
                      static_cast<double>(bytes) / (1024.0 * 1024.0));
    } else if (bytes >= 1024u) {
        std::snprintf(buffer, sizeof(buffer), "%.1f KB", static_cast<double>(bytes) / 1024.0);
    } else {
        std::snprintf(buffer, sizeof(buffer), "%zu B", bytes);
    }
    return buffer;
}

} // namespace

EcsInspectorPanel::EcsInspectorPanel() = default;

void EcsInspectorPanel::RefreshScene() {
    auto& engine = SimulationEngine::GetInstance();
    m_Scene = engine.GetScene();
    m_Scheduler = engine.GetEcsScheduler();

    m_Entities.clear();
    if (m_Scene) {
        m_Entities = m_Scene->GetEntityInfos();
    }
}

void EcsInspectorPanel::Draw() {
    if (!ImGui::Begin(GetTitle().c_str(), &m_IsOpen)) {
        ImGui::End();
        return;
    }

    RefreshScene();

    if (!m_Scene) {
        ImGui::TextDisabled("No ECS scene is attached to the simulation engine.");
        ImGui::End();
        return;
    }

    const SceneGraph::SceneStats stats = m_Scene->GetStats();
    DrawOverview(stats);

    if (ImGui::BeginTabBar("##EcsTabs")) {
        if (ImGui::BeginTabItem("Entities")) {
            DrawEntities();
            ImGui::EndTabItem();
        }
        if (ImGui::BeginTabItem("Components")) {
            DrawComponents(stats);
            ImGui::EndTabItem();
        }
        if (ImGui::BeginTabItem("Systems")) {
            DrawSystems();
            ImGui::EndTabItem();
        }
        ImGui::EndTabBar();
    }

    ImGui::End();
}

void EcsInspectorPanel::DrawOverview(const SceneGraph::SceneStats& stats) {
    ImGui::Text("EnTT registry");
    ImGui::SameLine();
    ImGui::TextDisabled("(header-only ECS, C++20)");
    ImGui::Separator();

    ImGui::Columns(4, "##EcsOverview", false);
    ImGui::TextColored(ImVec4(0.4f, 0.8f, 1.0f, 1.0f), "%zu", stats.entityCount);
    ImGui::TextDisabled("Entities");
    ImGui::NextColumn();

    ImGui::TextColored(ImVec4(0.5f, 0.9f, 0.6f, 1.0f), "%zu", stats.componentInstances);
    ImGui::TextDisabled("Component instances");
    ImGui::NextColumn();

    ImGui::TextColored(ImVec4(0.9f, 0.8f, 0.4f, 1.0f), "%zu", stats.componentTypes);
    ImGui::TextDisabled("Component types");
    ImGui::NextColumn();

    ImGui::TextColored(ImVec4(0.8f, 0.6f, 1.0f, 1.0f), "%s",
                       FormatBytes(stats.componentBytes).c_str());
    ImGui::TextDisabled("Estimated pool memory");
    ImGui::Columns(1);

    ImGui::Spacing();
}

void EcsInspectorPanel::DrawEntities() {
    ImGui::SetNextItemWidth(220.0f);
    ImGui::InputTextWithHint("##EcsFilter", "Filter by name or USD path", m_Filter,
                             sizeof(m_Filter));
    ImGui::SameLine();
    ImGui::Checkbox("Dangerous only", &m_OnlyDangerous);
    ImGui::SameLine();
    ImGui::TextDisabled("%zu entities", m_Entities.size());

    if (!ImGui::BeginTable("##EcsEntityTable", 7,
                           ImGuiTableFlags_Borders | ImGuiTableFlags_RowBg |
                               ImGuiTableFlags_Resizable | ImGuiTableFlags_ScrollY |
                               ImGuiTableFlags_SizingStretchProp,
                           ImVec2(0.0f, 280.0f))) {
        return;
    }

    ImGui::TableSetupScrollFreeze(0, 1);
    ImGui::TableSetupColumn("ID", ImGuiTableColumnFlags_WidthFixed, 48.0f);
    ImGui::TableSetupColumn("Name");
    ImGui::TableSetupColumn("Parent", ImGuiTableColumnFlags_WidthFixed, 60.0f);
    ImGui::TableSetupColumn("Children", ImGuiTableColumnFlags_WidthFixed, 66.0f);
    ImGui::TableSetupColumn("Stress (MPa)", ImGuiTableColumnFlags_WidthFixed, 96.0f);
    ImGui::TableSetupColumn("Temp (C)", ImGuiTableColumnFlags_WidthFixed, 72.0f);
    ImGui::TableSetupColumn("Status", ImGuiTableColumnFlags_WidthFixed, 64.0f);
    ImGui::TableHeadersRow();

    const std::string filter = m_Filter;
    for (const auto& info : m_Entities) {
        if (!ContainsCaseInsensitive(info.name, filter) &&
            !ContainsCaseInsensitive(info.usdPath, filter)) {
            continue;
        }
        if (m_OnlyDangerous && !info.dangerous) {
            continue;
        }

        ImGui::TableNextRow();
        ImGui::PushID(static_cast<int>(info.handle));

        ImGui::TableSetColumnIndex(0);
        if (ImGui::Selectable(std::to_string(info.id).c_str(), m_Selected == info.entity,
                              ImGuiSelectableFlags_SpanAllColumns)) {
            m_Selected = info.entity;
        }

        if (m_Scene->HasComponent<SceneGraph::SelectionComponent>(info.entity)) {
            auto& selection = m_Scene->GetComponent<SceneGraph::SelectionComponent>(info.entity);
            selection.selected = (m_Selected == info.entity);
        }

        ImGui::TableSetColumnIndex(1);
        ImGui::TextUnformatted(info.name.c_str());
        if (ImGui::IsItemHovered()) {
            ImGui::SetTooltip("%s", info.usdPath.c_str());
        }

        ImGui::TableSetColumnIndex(2);
        ImGui::Text("%u", info.parentHandle);

        ImGui::TableSetColumnIndex(3);
        ImGui::Text("%zu", info.childCount);

        ImGui::TableSetColumnIndex(4);
        ImGui::Text("%.3f", info.stress / 1.0e6f);

        ImGui::TableSetColumnIndex(5);
        ImGui::Text("%.1f", info.temperature - 273.15f);

        ImGui::TableSetColumnIndex(6);
        ImGui::TextColored(info.dangerous ? ImVec4(1.0f, 0.3f, 0.3f, 1.0f)
                                          : ImVec4(0.4f, 0.9f, 0.5f, 1.0f),
                           "%s", info.dangerous ? "DANGER" : "OK");

        ImGui::PopID();
    }

    ImGui::EndTable();

    if (m_Scene->IsValid(m_Selected)) {
        const auto& world = m_Scene->GetWorldTransform(m_Selected);
        ImGui::Separator();
        ImGui::Text("Selected: %s", m_Scene->GetName(m_Selected).c_str());
        ImGui::SameLine();
        ImGui::TextDisabled("%s", m_Scene->GetUsdPath(m_Selected).c_str());
        ImGui::Text("World position: (%.3f, %.3f, %.3f)", world.position.x, world.position.y,
                    world.position.z);
    }
}

void EcsInspectorPanel::DrawComponents(const SceneGraph::SceneStats& stats) {
    if (!ImGui::BeginTable("##EcsComponentTable", 3,
                           ImGuiTableFlags_Borders | ImGuiTableFlags_RowBg |
                               ImGuiTableFlags_SizingStretchProp)) {
        return;
    }

    ImGui::TableSetupColumn("Component");
    ImGui::TableSetupColumn("Instances");
    ImGui::TableSetupColumn("Pool bytes");
    ImGui::TableHeadersRow();

    for (const auto& component : stats.components) {
        ImGui::TableNextRow();
        ImGui::TableSetColumnIndex(0);
        ImGui::TextUnformatted(component.name.c_str());
        ImGui::TableSetColumnIndex(1);
        ImGui::Text("%zu", component.count);
        ImGui::TableSetColumnIndex(2);
        ImGui::Text("%s", FormatBytes(component.totalBytes).c_str());
    }

    ImGui::EndTable();
}

void EcsInspectorPanel::DrawSystems() {
    if (!m_Scheduler) {
        ImGui::TextDisabled("No system scheduler attached.");
        return;
    }

    if (ImGui::Button("Reset timing counters")) {
        m_Scheduler->ResetTimings();
    }
    ImGui::SameLine();
    ImGui::TextDisabled("Frame %llu",
                        static_cast<unsigned long long>(m_Scheduler->GetFrameIndex()));

    if (!ImGui::BeginTable("##EcsSystemTable", 5,
                           ImGuiTableFlags_Borders | ImGuiTableFlags_RowBg |
                               ImGuiTableFlags_SizingStretchProp)) {
        return;
    }

    ImGui::TableSetupColumn("System");
    ImGui::TableSetupColumn("Enabled", ImGuiTableColumnFlags_WidthFixed, 64.0f);
    ImGui::TableSetupColumn("Last (ms)", ImGuiTableColumnFlags_WidthFixed, 84.0f);
    ImGui::TableSetupColumn("Avg (ms)", ImGuiTableColumnFlags_WidthFixed, 84.0f);
    ImGui::TableSetupColumn("Runs", ImGuiTableColumnFlags_WidthFixed, 64.0f);
    ImGui::TableHeadersRow();

    for (const auto& timing : m_Scheduler->GetTimings()) {
        ImGui::TableNextRow();
        ImGui::TableSetColumnIndex(0);
        ImGui::TextUnformatted(timing.name.c_str());

        ImGui::TableSetColumnIndex(1);
        bool enabled = timing.enabled;
        ImGui::PushID(timing.name.c_str());
        if (ImGui::Checkbox("##enabled", &enabled)) {
            m_Scheduler->SetSystemEnabled(timing.name, enabled);
        }
        ImGui::PopID();

        ImGui::TableSetColumnIndex(2);
        ImGui::Text("%.3f", timing.lastDurationMs);
        ImGui::TableSetColumnIndex(3);
        ImGui::Text("%.3f", timing.averageDurationMs);
        ImGui::TableSetColumnIndex(4);
        ImGui::Text("%llu", static_cast<unsigned long long>(timing.runs));
    }

    ImGui::EndTable();
}

} // namespace SZM::UI
