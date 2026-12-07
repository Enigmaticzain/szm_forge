#pragma once

#include "AssemblyManager.hpp"
#include "Scene/Scene.hpp"
#include <unordered_map>

namespace SZM::Workshop3D {
// Owns only the ECS entities created for the active workshop assembly.
class WorkshopSceneSync {
public:
    void Sync(SceneGraph::Scene& scene, const std::shared_ptr<Assembly>& assembly);
    void Clear(SceneGraph::Scene& scene);
    SceneGraph::Entity EntityFor(uint32_t instanceId) const;
private:
    struct Entry {
        SceneGraph::Entity entity = SceneGraph::NullEntity;
        std::shared_ptr<Part> part;
    };
    UUID m_AssemblyId = UUID::Null();
    std::unordered_map<uint32_t, Entry> m_Entries;
};
}
