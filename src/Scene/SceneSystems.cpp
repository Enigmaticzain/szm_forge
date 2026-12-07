#include "SceneSystems.hpp"

#include <algorithm>
#include <chrono>

namespace SZM::SceneGraph {

// ============================================================================
//  SystemScheduler
// ============================================================================

void SystemScheduler::SortByPriority() {
    std::stable_sort(m_Systems.begin(), m_Systems.end(),
                     [](const std::unique_ptr<ISystem>& a, const std::unique_ptr<ISystem>& b) {
                         return a->GetPriority() < b->GetPriority();
                     });
}

bool SystemScheduler::RemoveSystem(std::string_view name) {
    const auto it = std::find_if(m_Systems.begin(), m_Systems.end(),
                                 [name](const std::unique_ptr<ISystem>& system) {
                                     return name == system->GetName();
                                 });
    if (it == m_Systems.end()) {
        return false;
    }
    m_Systems.erase(it);
    return true;
}

void SystemScheduler::Clear() {
    m_Systems.clear();
    m_FrameIndex = 0;
}

void SystemScheduler::Update(Scene& scene, float deltaTime) {
    SystemContext context{scene, deltaTime, m_FrameIndex};

    for (auto& system : m_Systems) {
        if (!system->IsEnabled()) {
            continue;
        }

        const auto start = std::chrono::steady_clock::now();
        system->OnUpdate(context);
        const auto end = std::chrono::steady_clock::now();

        const double milliseconds =
            std::chrono::duration<double, std::milli>(end - start).count();
        system->RecordDuration(milliseconds);
    }

    ++m_FrameIndex;
}

std::vector<SystemTiming> SystemScheduler::GetTimings() const {
    std::vector<SystemTiming> timings;
    timings.reserve(m_Systems.size());

    for (const auto& system : m_Systems) {
        SystemTiming timing;
        timing.name = system->GetName();
        timing.enabled = system->IsEnabled();
        timing.priority = system->GetPriority();
        timing.lastDurationMs = system->GetLastDurationMs();
        timing.averageDurationMs = system->GetAverageDurationMs();
        timing.runs = system->GetRunCount();
        timings.push_back(std::move(timing));
    }

    return timings;
}

ISystem* SystemScheduler::FindSystem(std::string_view name) {
    const auto it = std::find_if(m_Systems.begin(), m_Systems.end(),
                                 [name](const std::unique_ptr<ISystem>& system) {
                                     return name == system->GetName();
                                 });
    return (it != m_Systems.end()) ? it->get() : nullptr;
}

bool SystemScheduler::SetSystemEnabled(std::string_view name, bool enabled) {
    if (ISystem* system = FindSystem(name)) {
        system->SetEnabled(enabled);
        return true;
    }
    return false;
}

void SystemScheduler::ResetTimings() {
    for (auto& system : m_Systems) {
        system->ResetTiming();
    }
}

void TransformHierarchySystem::OnUpdate(SystemContext& context) {
    context.scene.UpdateWorldTransforms();
    m_LastEntityCount = context.scene.GetRegistry().view<TransformComponent>().size();
}

void StructuralThermalSystem::OnUpdate(SystemContext& context) {
    auto& registry = context.scene.GetRegistry();
    const float dt = context.deltaTime;

    std::size_t steps = 0;
    std::size_t danger = 0;

    for (auto [entity, physics] : registry.view<PhysicsStateComponent>().each()) {
        (void)entity;
        ++steps;

        const auto* mesh = registry.try_get<MeshComponent>(entity);
        const auto* material = registry.try_get<MaterialComponent>(entity);

        const float area = mesh ? mesh->area : 0.0f;
        const float thickness = mesh ? mesh->thickness : 0.0f;
        const float density = material ? material->density : m_Config.fallbackDensity;

        if (area > 0.0f) {
            physics.stress = physics.appliedForce / area;
        }

        if (area > 0.0f && thickness > 0.0f && density > 0.0f) {
            const float mass = area * thickness * density;
            if (mass > 0.0f) {
                physics.temperature +=
                    (physics.heatInput * dt) / (mass * m_Config.specificHeat);
            }
        }

        if (physics.heatInput == 0.0f &&
            physics.temperature > m_Config.ambientTemperatureK) {
            const float cooling =
                (physics.temperature - m_Config.ambientTemperatureK) *
                m_Config.heatDissipationRate * dt;
            physics.temperature -= cooling;
        }

        const float yieldStrength =
            (material && material->yieldStrength > 0.0f) ? material->yieldStrength
                                                         : physics.yieldStrength;

        // Unclamped so yielding (ratio > 1) remains observable to the UI.
        physics.stressRatio =
            (yieldStrength > 0.0f) ? physics.stress / yieldStrength : 0.0f;

        const float span = m_Config.maxTemperatureK - m_Config.ambientTemperatureK;
        physics.tempRatio =
            (span > 0.0f)
                ? std::min(1.0f, std::max(0.0f,
                                          (physics.temperature - m_Config.ambientTemperatureK) / span))
                : 0.0f;

        physics.isDangerous = (physics.stressRatio > m_Config.dangerThreshold) ||
                              (physics.tempRatio > m_Config.dangerThreshold);

        if (physics.isDangerous) {
            ++danger;
        }
    }

    m_LastStepCount = steps;
    m_DangerCount = danger;
}

} // namespace SZM::SceneGraph
