#include "WorkshopSceneSync.hpp"
#include <mutex>

namespace SZM::Workshop3D {

void WorkshopSceneSync::Clear(SceneGraph::Scene& scene) {
    std::unique_lock lock(scene.GetMutex());
    for (const auto& [id, entry] : m_Entries) {
        (void)id;
        if (scene.GetRegistry().valid(entry.entity)) scene.DestroyEntity(entry.entity);
    }
    m_Entries.clear();
    m_AssemblyId = UUID::Null();
}

void WorkshopSceneSync::Sync(SceneGraph::Scene& scene, const std::shared_ptr<Assembly>& assembly) {
    if (!assembly || m_AssemblyId != assembly->GetID()) Clear(scene);
    if (!assembly) return;
    std::unique_lock lock(scene.GetMutex());
    m_AssemblyId = assembly->GetID();
    const auto& instances = assembly->GetAllInstances();
    for (auto it = m_Entries.begin(); it != m_Entries.end();) {
        const auto found = instances.find(it->first);
        if (found == instances.end() || found->second->GetPart() != it->second.part ||
            !scene.GetRegistry().valid(it->second.entity)) {
            if (scene.GetRegistry().valid(it->second.entity)) scene.DestroyEntity(it->second.entity);
            it = m_Entries.erase(it);
        } else ++it;
    }
    for (const auto& [id, instance] : instances) {
        auto part = instance->GetPart();
        if (!part) continue;
        auto it = m_Entries.find(id);
        if (it == m_Entries.end()) {
            const auto entity = scene.CreateEntity(instance->GetInstanceName());
            SceneGraph::MeshComponent mesh;
            mesh.meshId = part->GetProperties().sourcePath;
            mesh.vertices = part->GetVertices();
            mesh.normals = part->GetNormals();
            mesh.indices = part->GetIndices();
            scene.AddComponent<SceneGraph::MeshComponent>(entity, std::move(mesh));
            it = m_Entries.emplace(id, Entry{entity, part}).first;
        }
        auto& transform = scene.GetComponent<SceneGraph::TransformComponent>(it->second.entity);
        transform.position = instance->GetPosition();
        transform.rotation = instance->GetRotation();
        transform.scale = instance->GetScale();
        scene.GetComponent<SceneGraph::TagComponent>(it->second.entity).name = instance->GetInstanceName();
    }
}

SceneGraph::Entity WorkshopSceneSync::EntityFor(uint32_t instanceId) const {
    const auto it = m_Entries.find(instanceId);
    return it == m_Entries.end() ? SceneGraph::NullEntity : it->second.entity;
}
}
