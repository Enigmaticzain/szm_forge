#pragma once

#include "Entity.hpp"
#include "Components.hpp"
#include "ComponentCatalog.hpp"

#include <entt/entt.hpp>

#include <cstddef>
#include <cstdint>
#include <shared_mutex>
#include <string>
#include <string_view>
#include <type_traits>
#include <unordered_map>
#include <utility>
#include <vector>

namespace SZM::SceneGraph {

    /**
     * @brief Flat description of one entity, consumed by the inspector UI/API.
     *
     * Copies data out of the registry so callers never hold references into
     * component pools that a later mutation could invalidate.
     */
    struct EntityInfo {
        Entity entity = NullEntity;
        uint32_t handle = 0;     ///< EnTT handle (stable while alive, recycled after destroy)
        uint64_t id = 0;         ///< Stable IdComponent id
        std::string name;
        std::string usdPath;
        uint32_t parentHandle = 0; ///< 0 means root
        std::size_t childCount = 0;
        bool hasMesh = false;
        bool hasMaterial = false;
        bool hasPhysics = false;
        bool selected = false;
        bool visible = true;
        float stress = 0.0f;       ///< Pa
        float temperature = 293.15f; ///< K
        float stressRatio = 0.0f;
        float tempRatio = 0.0f;
        bool dangerous = false;
    };

    /**
     * @brief Aggregate counters for dashboards, telemetry and tests.
     */
    struct SceneStats {
        std::size_t entityCount = 0;
        std::size_t rootEntityCount = 0;
        std::size_t componentTypes = 0;
        std::size_t componentInstances = 0;
        std::size_t componentBytes = 0;
        uint64_t nextEntityId = 1;
        std::vector<ComponentStat> components;
    };

    /**
     * @class Scene
     * @brief Hierarchical ECS scene graph backed by EnTT.
     *
     * The scene owns the registry and adds the ergonomics the editor needs on
     * top of raw EnTT: automatic Tag/Transform/Id setup, name and id indices,
     * a cycle-safe parent/child API, cached world transforms and runtime
     * statistics. It maps 1:1 to a USD stage, so `usdPath` is maintained on
     * every entity for the Omniverse bridge.
     */
    class Scene {
    public:
        Scene();
        ~Scene() = default;

        Scene(const Scene&) = delete;
        Scene& operator=(const Scene&) = delete;

        // ------------------------------------------------------------
        //  Entity lifecycle
        // ------------------------------------------------------------

        /// Create an entity with Tag, Id, Transform, Hierarchy, WorldTransform,
        /// Visibility and Selection components. Optionally parent it.
        Entity CreateEntity(const std::string& name = "Entity",
                            Entity parent = NullEntity);

        /// Destroy an entity and its whole subtree. No-op for dead handles.
        void DestroyEntity(Entity entity);

        /// Destroy every entity but keep the Scene (and registered systems) alive.
        void Clear();

        /// True when the handle refers to a live entity in this registry.
        [[nodiscard]] bool IsValid(Entity entity) const;

        // ------------------------------------------------------------
        //  Lookups
        // ------------------------------------------------------------

        Entity FindByName(std::string_view name) const;
        Entity FindById(uint64_t id) const;
        Entity GetParent(Entity entity) const;
        std::vector<Entity> GetChildren(Entity entity) const;
        std::vector<Entity> GetRootEntities() const;
        std::vector<Entity> GetEntities() const;

        std::string GetName(Entity entity) const;
        void SetName(Entity entity, const std::string& name);

        // ------------------------------------------------------------
        //  Hierarchy
        // ------------------------------------------------------------

        /**
         * @brief Reparent an entity, maintaining both link directions.
         *
         * @return false when either handle is invalid, when `child == parent`,
         *         or when the move would create a cycle.
         */
        bool SetParent(Entity child, Entity parent);
        bool DetachFromParent(Entity child);
        bool IsAncestorOf(Entity ancestor, Entity descendant) const;
        std::size_t GetDepth(Entity entity) const;

        // ------------------------------------------------------------
        //  Components
        // ------------------------------------------------------------

        /**
         * @brief Add (or replace) a component.
         *
         * `emplace_or_replace` keeps the API forgiving: callers may re-add a
         * component that CreateEntity already attached (for example a
         * TransformComponent) without triggering an EnTT assertion.
         */
        template <typename T, typename... Args>
        T& AddComponent(Entity entity, Args&&... args) {
            T& component = m_Registry.emplace_or_replace<T>(entity, std::forward<Args>(args)...);
            if constexpr (std::is_same_v<T, TransformComponent>) {
                MarkTransformDirty(entity);
            }
            return component;
        }

        template <typename T>
        T& GetComponent(Entity entity) {
            return m_Registry.get<T>(entity);
        }

        template <typename T>
        const T& GetComponent(Entity entity) const {
            return m_Registry.get<T>(entity);
        }

        template <typename T>
        T* TryGetComponent(Entity entity) {
            return m_Registry.try_get<T>(entity);
        }

        template <typename T>
        const T* TryGetComponent(Entity entity) const {
            return m_Registry.try_get<T>(entity);
        }

        template <typename T>
        bool HasComponent(Entity entity) const {
            return m_Registry.any_of<T>(entity);
        }

        template <typename T>
        void RemoveComponent(Entity entity) {
            m_Registry.remove<T>(entity);
        }

        template <typename... Components>
        auto View() {
            return m_Registry.view<Components...>();
        }

        template <typename... Components, typename Func>
        void ForEach(Func&& func) {
            m_Registry.view<Components...>().each(std::forward<Func>(func));
        }

        // ------------------------------------------------------------
        //  Transforms
        // ------------------------------------------------------------

        /// Recompute cached world transforms for every entity.
        void UpdateWorldTransforms();

        /// Cached world transform (recomputed on demand if stale).
        const WorldTransformComponent& GetWorldTransform(Entity entity);

        /// Flag an entity (and optionally its subtree) for transform sorting.
        void MarkTransformDirty(Entity entity, bool recursive = true);

        // ------------------------------------------------------------
        //  Introspection
        // ------------------------------------------------------------

        SceneStats GetStats();
        std::vector<EntityInfo> GetEntityInfos() const;
        EntityInfo GetEntityInfo(Entity entity) const;

        /// USD-style path of an entity, e.g. `/Root/Beam_3`.
        std::string GetUsdPath(Entity entity) const;

        // ------------------------------------------------------------
        //  Raw access
        // ------------------------------------------------------------

        entt::registry& GetRegistry() { return m_Registry; }
        const entt::registry& GetRegistry() const { return m_Registry; }

        /// Shared mutex for parallel read access during multithreaded ticks.
        std::shared_mutex& GetMutex() { return m_Mutex; }

    private:
        entt::registry m_Registry;
        std::shared_mutex m_Mutex;

        std::unordered_map<uint64_t, Entity> m_IdIndex;
        std::unordered_multimap<std::string, Entity> m_NameIndex;
        uint64_t m_NextEntityId = 1;

        void IndexEntity(Entity entity, const std::string& name, uint64_t id);
        void UnindexEntity(Entity entity);

        const WorldTransformComponent& ComputeWorldTransform(Entity entity, uint32_t depth);
        void RefreshUsdPaths(Entity entity);
    };

} // namespace SZM::SceneGraph
