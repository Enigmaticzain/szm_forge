#include "WorkshopSceneSync.hpp"
#include <algorithm>
#include <mutex>

namespace SZM::Workshop3D {

namespace {
bool SamePoint(const Geometry::Vector3& a, const Geometry::Vector3& b) {
    return a.x == b.x && a.y == b.y && a.z == b.z;
}

bool SamePoints(const std::vector<Geometry::Vector3>& a, const std::vector<Geometry::Vector3>& b) {
    return std::equal(a.begin(), a.end(), b.begin(), b.end(), SamePoint);
}
} // namespace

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
            scene.AddComponent<SceneGraph::MeshComponent>(entity);
            it = m_Entries.emplace(id, Entry{entity, part}).first;
        }
        // Importers and editors can keep mutable vector references. Comparing
        // addresses, sizes or getter calls would miss same-length in-place edits.
        auto& mesh = scene.GetComponent<SceneGraph::MeshComponent>(it->second.entity);
        if (mesh.meshId != part->GetProperties().sourcePath ||
            mesh.indices != part->GetIndices() || !SamePoints(mesh.vertices, part->GetVertices()) ||
            !SamePoints(mesh.normals, part->GetNormals())) {
            mesh.meshId = part->GetProperties().sourcePath;
            if (!SamePoints(mesh.vertices, part->GetVertices())) {
                mesh.vertices = part->GetVertices();
                part->CalculateBounds();
            }
            mesh.indices = part->GetIndices();
            mesh.normals = part->GetNormals();
        }
        auto& transform = scene.GetComponent<SceneGraph::TransformComponent>(it->second.entity);
        if (!SamePoint(transform.position, instance->GetPosition()) ||
            !SamePoint(transform.rotation, instance->GetRotation()) ||
            !SamePoint(transform.scale, instance->GetScale())) {
            transform.position = instance->GetPosition();
            transform.rotation = instance->GetRotation();
            transform.scale = instance->GetScale();
            scene.MarkTransformDirty(it->second.entity);
        }
        scene.GetComponent<SceneGraph::VisibilityComponent>(it->second.entity).visible = instance->IsVisible();
        scene.GetComponent<SceneGraph::TagComponent>(it->second.entity).name = instance->GetInstanceName();
    }
}

SceneGraph::Entity WorkshopSceneSync::EntityFor(uint32_t instanceId) const {
    const auto it = m_Entries.find(instanceId);
    return it == m_Entries.end() ? SceneGraph::NullEntity : it->second.entity;
}
}
