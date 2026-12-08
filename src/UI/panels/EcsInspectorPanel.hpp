#pragma once

#include "../IPanel.hpp"

#include "../../Scene/Entity.hpp"
#include "../../Scene/Scene.hpp"
#include "../../Scene/SceneSystems.hpp"

#include <cstddef>
#include <string>
#include <vector>

namespace SZM::UI {

/**
 * @class EcsInspectorPanel
 * @brief Live view of the EnTT registry: entities, component pools and systems.
 *
 * Reads straight from `SimulationEngine::GetScene()` and its system scheduler,
 * so it always reflects the state the tick just produced — no cached copies.
 */
class EcsInspectorPanel : public IPanel {
public:
    EcsInspectorPanel();
    ~EcsInspectorPanel() override = default;

    void Draw() override;
    const char* GetName() const override { return "ECS Inspector"; }
    std::string GetTitle() const override { return GetName(); }

private:
    void DrawOverview(const SceneGraph::SceneStats& stats);
    void DrawEntities();
    void DrawComponents(const SceneGraph::SceneStats& stats);
    void DrawSystems();

    void RefreshScene();

    SceneGraph::Scene* m_Scene = nullptr;
    SceneGraph::SystemScheduler* m_Scheduler = nullptr;

    SceneGraph::Entity m_Selected = SceneGraph::NullEntity;
    std::vector<SceneGraph::EntityInfo> m_Entities;

    char m_Filter[64] = {};
    bool m_OnlyDangerous = false;
    double m_LastRefreshMs = 0.0;
};

} // namespace SZM::UI
