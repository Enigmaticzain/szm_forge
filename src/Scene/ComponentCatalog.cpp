#include "ComponentCatalog.hpp"

#include <algorithm>

namespace SZM::SceneGraph {

void ComponentCatalog::RegisterBuiltins() {
    Register<IdComponent>("Id");
    Register<TagComponent>("Tag");
    Register<TransformComponent>("Transform");
    Register<WorldTransformComponent>("WorldTransform");
    Register<HierarchyComponent>("Hierarchy");
    Register<MeshComponent>("Mesh");
    Register<MaterialComponent>("Material");
    Register<PhysicsStateComponent>("PhysicsState");
    Register<VisibilityComponent>("Visibility");
    Register<SelectionComponent>("Selection");
    Register<SimulationLinkComponent>("SimulationLink");
}

std::vector<std::string> ComponentCatalog::Names() const {
    std::vector<std::string> names;
    names.reserve(m_Descriptors.size());
    for (const auto& descriptor : m_Descriptors) {
        names.push_back(descriptor.name);
    }
    return names;
}

std::vector<ComponentStat> ComponentCatalog::Collect(entt::registry& registry) const {
    std::vector<ComponentStat> stats;
    stats.reserve(m_Descriptors.size());

    for (const auto& descriptor : m_Descriptors) {
        ComponentStat stat;
        stat.name = descriptor.name;
        stat.bytesPerInstance = descriptor.bytesPerInstance;
        stat.count = descriptor.countIn ? descriptor.countIn(registry) : 0;
        stat.totalBytes = stat.count * stat.bytesPerInstance;
        stats.push_back(std::move(stat));
    }

    std::sort(stats.begin(), stats.end(),
              [](const ComponentStat& a, const ComponentStat& b) { return a.name < b.name; });

    return stats;
}

std::size_t ComponentCatalog::TotalInstances(entt::registry& registry) const {
    std::size_t total = 0;
    for (const auto& descriptor : m_Descriptors) {
        total += descriptor.countIn ? descriptor.countIn(registry) : 0;
    }
    return total;
}

std::size_t ComponentCatalog::TotalBytes(entt::registry& registry) const {
    std::size_t total = 0;
    for (const auto& descriptor : m_Descriptors) {
        const std::size_t count = descriptor.countIn ? descriptor.countIn(registry) : 0;
        total += count * descriptor.bytesPerInstance;
    }
    return total;
}

} // namespace SZM::SceneGraph
