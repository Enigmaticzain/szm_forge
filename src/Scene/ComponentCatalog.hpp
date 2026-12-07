#pragma once

#include "Components.hpp"

#include <entt/entt.hpp>

#include <cstddef>
#include <functional>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

namespace SZM::SceneGraph {

    /**
     * @brief Runtime description of one Arity of component storage.
     *
     * EnTT storages are compile-time types, but the editor, the REST API and
     * the telemetry stream all need a runtime list. The catalog keeps one
     * type-erased accessor per registered component type so those consumers
     * can report the real pool sizes without knowing the types.
     */
    struct ComponentStat {
        std::string name;
        std::size_t count = 0;            ///< Live instances in the pool.
        std::size_t bytesPerInstance = 0; ///< sizeof(T) including alignment slack.
        std::size_t totalBytes = 0;       ///< count * bytesPerInstance.
    };

    /**
     * @class ComponentCatalog
     * @brief Registry of component types known to the scene inspector.
     *
     * Registration is idempotent and safe to call from any thread before the
     * scene is queried. The built-in scene components are registered by
     * `Scene`'s constructor, so application code only needs to register
     * custom component types it wants surfaced in the UI/API.
     */
    class ComponentCatalog {
    public:
        static ComponentCatalog& Instance() {
            static ComponentCatalog instance;
            return instance;
        }

        ComponentCatalog(const ComponentCatalog&) = delete;
        ComponentCatalog& operator=(const ComponentCatalog&) = delete;

        /**
         * @brief Register a component type under a human readable name.
         *
         * Registering the same name twice keeps the first registration, which
         * makes repeated `Scene` construction cheap and predictable.
         */
        template <typename T>
        void Register(std::string name) {
            if (!m_Names.insert(name).second) {
                return;
            }

            Descriptor descriptor;
            descriptor.name = std::move(name);
            descriptor.bytesPerInstance = sizeof(T);
            descriptor.countIn = [](entt::registry& registry) {
                return static_cast<std::size_t>(registry.storage<T>().size());
            };
            m_Descriptors.push_back(std::move(descriptor));
        }

        /// Register every component declared in `Components.hpp`.
        void RegisterBuiltins();

        /// True when at least one type has been registered.
        bool Empty() const { return m_Descriptors.empty(); }

        /// Registered component names, in registration order.
        std::vector<std::string> Names() const;

        /// Live pool sizes for every registered type, sorted by name.
        std::vector<ComponentStat> Collect(entt::registry& registry) const;

        /// Sum of all live component instances.
        std::size_t TotalInstances(entt::registry& registry) const;

        /// Estimated heap footprint of all live component instances.
        std::size_t TotalBytes(entt::registry& registry) const;

    private:
        ComponentCatalog() = default;

        struct Descriptor {
            std::string name;
            std::size_t bytesPerInstance = 0;
            std::function<std::size_t(entt::registry&)> countIn;
        };

        std::vector<Descriptor> m_Descriptors;
        std::unordered_set<std::string> m_Names;
    };

} // namespace SZM::SceneGraph
