#include "Scene.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <unordered_set>

namespace SZM::SceneGraph {

namespace {

    constexpr double kDegToRad = 3.14159265358979323846 / 180.0;
    constexpr uint32_t kMaxHierarchyDepth = 256;

    using Basis = WorldTransformComponent::Basis;

    Basis RotationXYZ(const Geometry::Vector3& angles) {
        const auto x = angles.x * kDegToRad, y = angles.y * kDegToRad, z = angles.z * kDegToRad;
        const auto cx = std::cos(x), sx = std::sin(x);
        const auto cy = std::cos(y), sy = std::sin(y);
        const auto cz = std::cos(z), sz = std::sin(z);
        // Local X, then Y, then Z for column vectors.
        return {{{cz*cy, sz*cy, -sy},
                 {cz*sy*sx - sz*cx, sz*sy*sx + cz*cx, cy*sx},
                 {cz*sy*cx + sz*sx, sz*sy*cx - cz*sx, cy*cx}}};
    }

    Basis Compose(const Basis& parent, Basis child) {
        for (auto& column : child)
            column = parent[0] * column.x + parent[1] * column.y + parent[2] * column.z;
        return child;
    }

    Geometry::Vector3 EulerXYZ(const Basis& r) {
        const auto cy = std::hypot(r[0].x, r[0].y);
        const auto y = std::atan2(-r[0].z, cy);
        // At a singularity choose z = 0. Descendants use the basis directly.
        if (cy < 1e-12) return {std::atan2(-r[2].y, r[1].y) / kDegToRad, y / kDegToRad, 0};
        return {std::atan2(r[1].z, r[2].z) / kDegToRad, y / kDegToRad,
                std::atan2(r[0].y, r[0].x) / kDegToRad};
    }

    Geometry::Vector3 MulComponentwise(const Geometry::Vector3& a,
                                       const Geometry::Vector3& b) {
        return {a.x * b.x, a.y * b.y, a.z * b.z};
    }

    uint32_t ToHandle(Entity entity) {
        return static_cast<uint32_t>(entity);
    }

} // namespace

// ============================================================================
//  Lifecycle
// ============================================================================

Scene::Scene() {
    ComponentCatalog::Instance().RegisterBuiltins();
}

Entity Scene::CreateEntity(const std::string& name, Entity parent) {
    const Entity entity = m_Registry.create();

    const uint64_t id = m_NextEntityId++;

    IdComponent identity;
    identity.id = id;

    TagComponent tag;
    tag.name = name;
    tag.usdPath = "/Root/" + name + "_" + std::to_string(id);

    m_Registry.emplace<IdComponent>(entity, identity);
    m_Registry.emplace<TagComponent>(entity, tag);
    m_Registry.emplace<TransformComponent>(entity, TransformComponent{});
    m_Registry.emplace<HierarchyComponent>(entity, HierarchyComponent{});
    m_Registry.emplace<WorldTransformComponent>(entity, WorldTransformComponent{});
    m_Registry.emplace<VisibilityComponent>(entity, VisibilityComponent{});
    m_Registry.emplace<SelectionComponent>(entity, SelectionComponent{});

    IndexEntity(entity, name, id);

    if (parent != NullEntity && IsValid(parent)) {
        SetParent(entity, parent);
    }

    return entity;
}

void Scene::DestroyEntity(Entity entity) {
    if (!IsValid(entity)) {
        return;
    }

    // Collect the subtree first: destroying while iterating a storage would
    // invalidate the very iterators we depend on.
    std::vector<Entity> victims;
    std::vector<Entity> frontier{entity};
    std::unordered_set<uint32_t> visited;

    while (!frontier.empty()) {
        const Entity current = frontier.back();
        frontier.pop_back();

        if (!IsValid(current) || !visited.insert(ToHandle(current)).second) {
            continue;
        }

        victims.push_back(current);

        if (const auto* hierarchy = TryGetComponent<HierarchyComponent>(current)) {
            for (const Entity child : hierarchy->children) {
                frontier.push_back(child);
            }
        }
    }

    // Detach the subtree root from a parent that survives the destruction.
    const Entity parent = GetParent(entity);
    if (parent != NullEntity && IsValid(parent) &&
        visited.find(ToHandle(parent)) == visited.end()) {
        if (auto* parentHierarchy = TryGetComponent<HierarchyComponent>(parent)) {
            parentHierarchy->children.erase(
                std::remove(parentHierarchy->children.begin(),
                            parentHierarchy->children.end(), entity),
                parentHierarchy->children.end());
        }
        MarkTransformDirty(parent, false);
    }

    for (const Entity victim : victims) {
        UnindexEntity(victim);
    }

    for (const Entity victim : victims) {
        if (IsValid(victim)) {
            m_Registry.destroy(victim);
        }
    }
}

void Scene::Clear() {
    m_Registry.clear();
    m_IdIndex.clear();
    m_NameIndex.clear();
    m_NextEntityId = 1;
}

bool Scene::IsValid(Entity entity) const {
    return entity != NullEntity && m_Registry.valid(entity);
}

// ============================================================================
//  Indices
// ============================================================================

void Scene::IndexEntity(Entity entity, const std::string& name, uint64_t id) {
    m_IdIndex[id] = entity;
    m_NameIndex.emplace(name, entity);
}

void Scene::UnindexEntity(Entity entity) {
    if (const auto* identity = TryGetComponent<IdComponent>(entity)) {
        m_IdIndex.erase(identity->id);
    }

    if (const auto* tag = TryGetComponent<TagComponent>(entity)) {
        const auto range = m_NameIndex.equal_range(tag->name);
        for (auto it = range.first; it != range.second; ++it) {
            if (it->second == entity) {
                m_NameIndex.erase(it);
                break;
            }
        }
    }
}

// ============================================================================
//  Lookups
// ============================================================================

Entity Scene::FindByName(std::string_view name) const {
    const auto range = m_NameIndex.equal_range(std::string(name));
    for (auto it = range.first; it != range.second; ++it) {
        if (m_Registry.valid(it->second)) {
            return it->second;
        }
    }
    return NullEntity;
}

Entity Scene::FindById(uint64_t id) const {
    const auto it = m_IdIndex.find(id);
    if (it != m_IdIndex.end() && m_Registry.valid(it->second)) {
        return it->second;
    }
    return NullEntity;
}

Entity Scene::GetParent(Entity entity) const {
    if (const auto* transform = TryGetComponent<TransformComponent>(entity)) {
        return IsValid(transform->parentEntity) ? transform->parentEntity : NullEntity;
    }
    return NullEntity;
}

std::vector<Entity> Scene::GetChildren(Entity entity) const {
    std::vector<Entity> children;
    if (const auto* hierarchy = TryGetComponent<HierarchyComponent>(entity)) {
        children.reserve(hierarchy->children.size());
        for (const Entity child : hierarchy->children) {
            if (IsValid(child)) {
                children.push_back(child);
            }
        }
    }
    return children;
}

std::vector<Entity> Scene::GetRootEntities() const {
    std::vector<Entity> roots;
    for (const Entity entity : m_Registry.view<TagComponent>()) {
        if (GetParent(entity) == NullEntity) {
            roots.push_back(entity);
        }
    }
    return roots;
}

std::vector<Entity> Scene::GetEntities() const {
    std::vector<Entity> entities;
    entities.reserve(m_Registry.view<TagComponent>().size());
    for (const Entity entity : m_Registry.view<TagComponent>()) {
        entities.push_back(entity);
    }
    return entities;
}

std::string Scene::GetName(Entity entity) const {
    if (const auto* tag = TryGetComponent<TagComponent>(entity)) {
        return tag->name;
    }
    return {};
}

void Scene::SetName(Entity entity, const std::string& name) {
    auto* tag = TryGetComponent<TagComponent>(entity);
    if (!tag || tag->name == name) {
        return;
    }

    // Refresh the name index.
    const auto range = m_NameIndex.equal_range(tag->name);
    for (auto it = range.first; it != range.second; ++it) {
        if (it->second == entity) {
            m_NameIndex.erase(it);
            break;
        }
    }

    tag->name = name;
    if (const auto* identity = TryGetComponent<IdComponent>(entity)) {
        tag->usdPath = "/Root/" + name + "_" + std::to_string(identity->id);
    }
    m_NameIndex.emplace(name, entity);
}

// ============================================================================
//  Hierarchy
// ============================================================================

bool Scene::SetParent(Entity child, Entity parent) {
    if (!IsValid(child) || !IsValid(parent) || child == parent) {
        return false;
    }

    // Moving `child` under one of its own descendants would create a cycle.
    if (IsAncestorOf(child, parent)) {
        return false;
    }

    auto* transform = TryGetComponent<TransformComponent>(child);
    if (!transform) {
        return false;
    }

    if (transform->parentEntity == parent) {
        return true;
    }

    DetachFromParent(child);

    auto* parentHierarchy = TryGetComponent<HierarchyComponent>(parent);
    if (!parentHierarchy) {
        parentHierarchy = &AddComponent<HierarchyComponent>(parent, HierarchyComponent{});
    }

    if (std::find(parentHierarchy->children.begin(),
                  parentHierarchy->children.end(), child) ==
        parentHierarchy->children.end()) {
        parentHierarchy->children.push_back(child);
    }

    transform->parentEntity = parent;

    // Keep USD paths in sync with the hierarchy (Omniverse bridge contract).
    RefreshUsdPaths(child);

    MarkTransformDirty(child, true);
    return true;
}

bool Scene::DetachFromParent(Entity child) {
    auto* transform = TryGetComponent<TransformComponent>(child);
    if (!transform) {
        return false;
    }

    const Entity parent = transform->parentEntity;
    if (IsValid(parent)) {
        if (auto* parentHierarchy = TryGetComponent<HierarchyComponent>(parent)) {
            parentHierarchy->children.erase(
                std::remove(parentHierarchy->children.begin(),
                            parentHierarchy->children.end(), child),
                parentHierarchy->children.end());
        }
    }

    transform->parentEntity = NullEntity;
    RefreshUsdPaths(child);
    MarkTransformDirty(child, true);
    return true;
}

bool Scene::IsAncestorOf(Entity ancestor, Entity descendant) const {
    if (ancestor == NullEntity || descendant == NullEntity) {
        return false;
    }

    Entity current = GetParent(descendant);
    uint32_t guard = 0;
    while (current != NullEntity && guard++ < kMaxHierarchyDepth) {
        if (current == ancestor) {
            return true;
        }
        current = GetParent(current);
    }
    return false;
}

std::size_t Scene::GetDepth(Entity entity) const {
    std::size_t depth = 0;
    Entity current = GetParent(entity);
    while (current != NullEntity && depth < kMaxHierarchyDepth) {
        ++depth;
        current = GetParent(current);
    }
    return depth;
}

// ============================================================================
//  Transforms
// ============================================================================

void Scene::UpdateWorldTransforms() {
    // Local transforms are edited directly through component references, so we
    // cannot rely on dirty bits alone. Mark everything dirty and recompute with
    // ancestor memoisation: O(n) for a forest of any shape.
    for (const Entity entity : m_Registry.view<WorldTransformComponent>()) {
        m_Registry.get<WorldTransformComponent>(entity).dirty = true;
    }

    for (const Entity entity : m_Registry.view<TransformComponent>()) {
        ComputeWorldTransform(entity, 0);
    }
}

const WorldTransformComponent& Scene::GetWorldTransform(Entity entity) {
    return ComputeWorldTransform(entity, 0);
}

const WorldTransformComponent& Scene::ComputeWorldTransform(Entity entity,
                                                            uint32_t depth) {
    WorldTransformComponent& world = m_Registry.get_or_emplace<WorldTransformComponent>(entity);

    if (!world.dirty) {
        return world;
    }

    const auto* transform = TryGetComponent<TransformComponent>(entity);
    if (!transform) {
        world = WorldTransformComponent{};
        world.dirty = false;
        return world;
    }

    const auto rotation = RotationXYZ(transform->rotation);
    Basis linear{rotation[0] * transform->scale.x, rotation[1] * transform->scale.y,
                 rotation[2] * transform->scale.z};
    const Entity parent = transform->parentEntity;
    if (parent != NullEntity && parent != entity && IsValid(parent) &&
        depth < kMaxHierarchyDepth) {
        const auto& parentWorld = ComputeWorldTransform(parent, depth + 1);

        world.position = parentWorld.TransformPoint(transform->position);
        world.orientation = Compose(parentWorld.orientation, rotation);
        world.linear = Compose(parentWorld.linear, linear);
        world.rotation = EulerXYZ(world.orientation);
        world.scale = MulComponentwise(parentWorld.scale, transform->scale);
    } else {
        world.position = transform->position;
        world.orientation = rotation;
        world.linear = linear;
        world.rotation = transform->rotation;
        world.scale = transform->scale;
    }

    world.dirty = false;
    return world;
}

void Scene::MarkTransformDirty(Entity entity, bool recursive) {
    if (!IsValid(entity)) {
        return;
    }

    if (auto* world = TryGetComponent<WorldTransformComponent>(entity)) {
        world->dirty = true;
    }

    if (!recursive) {
        return;
    }

    std::vector<Entity> frontier{entity};
    std::unordered_set<uint32_t> visited;
    while (!frontier.empty()) {
        const Entity current = frontier.back();
        frontier.pop_back();

        if (!visited.insert(ToHandle(current)).second) {
            continue;
        }

        if (auto* hierarchy = TryGetComponent<HierarchyComponent>(current)) {
            for (const Entity child : hierarchy->children) {
                if (auto* childWorld = TryGetComponent<WorldTransformComponent>(child)) {
                    childWorld->dirty = true;
                }
                frontier.push_back(child);
            }
        }
    }
}

// ============================================================================
//  Introspection
// ============================================================================

SceneStats Scene::GetStats() {
    SceneStats stats;
    stats.entityCount = m_Registry.view<TagComponent>().size();
    stats.nextEntityId = m_NextEntityId;

    for (const Entity entity : m_Registry.view<TagComponent>()) {
        if (GetParent(entity) == NullEntity) {
            ++stats.rootEntityCount;
        }
    }

    auto& catalog = ComponentCatalog::Instance();
    stats.componentTypes = catalog.Names().size();
    stats.components = catalog.Collect(m_Registry);

    for (const auto& component : stats.components) {
        stats.componentInstances += component.count;
        stats.componentBytes += component.totalBytes;
    }

    return stats;
}

EntityInfo Scene::GetEntityInfo(Entity entity) const {
    EntityInfo info;
    info.entity = entity;
    info.handle = ToHandle(entity);
    info.id = 0;

    if (!IsValid(entity)) {
        return info;
    }

    if (const auto* identity = TryGetComponent<IdComponent>(entity)) {
        info.id = identity->id;
    }

    if (const auto* tag = TryGetComponent<TagComponent>(entity)) {
        info.name = tag->name;
        info.usdPath = tag->usdPath;
    }

    if (const Entity parent = GetParent(entity); parent != NullEntity) {
        info.parentHandle = ToHandle(parent);
    }

    if (const auto* hierarchy = TryGetComponent<HierarchyComponent>(entity)) {
        info.childCount = hierarchy->children.size();
    }

    info.hasMesh = HasComponent<MeshComponent>(entity);
    info.hasMaterial = HasComponent<MaterialComponent>(entity);
    info.hasPhysics = HasComponent<PhysicsStateComponent>(entity);

    if (const auto* selection = TryGetComponent<SelectionComponent>(entity)) {
        info.selected = selection->selected;
    }

    if (const auto* visibility = TryGetComponent<VisibilityComponent>(entity)) {
        info.visible = visibility->visible;
    }

    if (const auto* physics = TryGetComponent<PhysicsStateComponent>(entity)) {
        info.stress = physics->stress;
        info.temperature = physics->temperature;
        info.stressRatio = physics->stressRatio;
        info.tempRatio = physics->tempRatio;
        info.dangerous = physics->isDangerous;
    }

    return info;
}

std::vector<EntityInfo> Scene::GetEntityInfos() const {
    std::vector<EntityInfo> infos;
    infos.reserve(m_Registry.view<TagComponent>().size());

    for (const Entity entity : m_Registry.view<TagComponent>()) {
        infos.push_back(GetEntityInfo(entity));
    }

    std::sort(infos.begin(), infos.end(),
              [](const EntityInfo& a, const EntityInfo& b) { return a.id < b.id; });

    return infos;
}

std::string Scene::GetUsdPath(Entity entity) const {
    if (const auto* tag = TryGetComponent<TagComponent>(entity)) {
        return tag->usdPath;
    }
    return {};
}

void Scene::RefreshUsdPaths(Entity entity) {
    if (!IsValid(entity)) {
        return;
    }

    const Entity parent = GetParent(entity);
    const std::string parentPath =
        (parent != NullEntity) ? GetUsdPath(parent) : std::string("/Root");

    auto* tag = TryGetComponent<TagComponent>(entity);
    if (tag) {
        const uint64_t id = TryGetComponent<IdComponent>(entity)
                                ? TryGetComponent<IdComponent>(entity)->id
                                : static_cast<uint64_t>(ToHandle(entity));
        tag->usdPath = parentPath + "/" + tag->name + "_" + std::to_string(id);
    }

    if (const auto* hierarchy = TryGetComponent<HierarchyComponent>(entity)) {
        for (const Entity child : hierarchy->children) {
            RefreshUsdPaths(child);
        }
    }
}

} // namespace SZM::SceneGraph
