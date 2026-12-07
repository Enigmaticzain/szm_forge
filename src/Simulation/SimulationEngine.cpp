#include "SimulationEngine.hpp"
#include "CouplingManager.hpp"
#include "../Input/EventBus.hpp"
#include "../Materials/MaterialDatabase.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>
#include <iostream>
#include <algorithm>
#include <execution>

namespace SZM {

static std::atomic<int64_t> s_LastBridgeFailureNs{0};

SimulationEngine::SimulationEngine()
    : m_Scheduler(std::make_unique<Scheduler>()),
      m_Scene(std::make_unique<SceneGraph::Scene>()),
      m_EcsScheduler(std::make_unique<SceneGraph::SystemScheduler>()) {
    // Priority order: hierarchy first, then the structural/thermal solver.
    m_EcsScheduler->AddSystem<SceneGraph::TransformHierarchySystem>();
    m_EcsScheduler->AddSystem<SceneGraph::StructuralThermalSystem>();
}

SimulationEngine::~SimulationEngine() {
    Shutdown();
}

void SimulationEngine::Init() {
    if (m_IsInitialized) {
        return;
    }

    m_ShuttingDown = false;
    Materials::MaterialDatabase::GetInstance().LoadStandardLibraries();
    
    m_Scheduler->Initialize();

    m_IsInitialized = true;
    std::cout << "[SZM Simulation] Engine initialized.\n";
}

void SimulationEngine::Tick(double deltaTime) {
    if (m_IsPaused || m_ShuttingDown) {
        return;
    }

    const double effectiveDelta = deltaTime * m_TimeScale;

    if (m_Scheduler) {
        m_Scheduler->Tick(effectiveDelta);
    }

    // Reap completed CalculiX worker threads and apply marshaled stress updates safely
    std::vector<std::thread> finishedThreads;
    std::vector<CcxResultUpdate> resultUpdates;
    {
        std::lock_guard<std::mutex> lock(m_CcxMutex);
        for (uint32_t cid : m_FinishedCcxIds) {
            auto it = m_CcxThreads.find(cid);
            if (it != m_CcxThreads.end()) {
                finishedThreads.push_back(std::move(it->second));
                m_CcxThreads.erase(it);
            }
        }
        m_FinishedCcxIds.clear();
        resultUpdates.swap(m_PendingCcxResults);
    }
    for (auto& t : finishedThreads) {
        if (t.joinable()) {
            t.join();
        }
    }

    // Mechanics and thermal step — executed by the ECS system pipeline.
    // 1) Publish the latest user/UI inputs into the ECS components.
    for (const auto& compPtr : m_Components) {
        SyncComponentToEcs(*compPtr);
    }

    // 2) Run the EnTT systems (transform hierarchy + structural/thermal).
    if (m_EcsScheduler && m_Scene) {
        m_EcsScheduler->Update(*m_Scene, static_cast<float>(effectiveDelta));
    }

    // 3) Copy the results back for the legacy component consumers (UI, API).
    for (const auto& compPtr : m_Components) {
        SyncEcsToComponent(*compPtr);
    }

    // Overlay marshaled CalculiX results after local baseline step
    for (const auto& upd : resultUpdates) {
        if (auto* c = GetComponent(upd.componentId)) {
            c->stress      = upd.stress;
            c->stressRatio = upd.stressRatio;
            c->isDangerous = upd.isDangerous;
        }
    }

    // Check if CalculiX jobs should be dispatched (with 10s cooldown if bridge failed)
    const int64_t lastFailureNs = s_LastBridgeFailureNs.load(std::memory_order_relaxed);
    const auto now = std::chrono::steady_clock::now();
    const bool bridgeInCooldown = (lastFailureNs != 0) &&
        (std::chrono::duration_cast<std::chrono::seconds>(
             now - std::chrono::steady_clock::time_point(
                 std::chrono::steady_clock::duration(lastFailureNs)))
             .count() < 10);

    std::vector<uint32_t> jobsToDispatch;
    for (const auto& compPtr : m_Components) {
        auto& comp = *compPtr;

        if (comp.appliedForce > 0.0f && !bridgeInCooldown) {
            std::lock_guard<std::mutex> lock(m_CcxMutex);
            if (m_CcxThreads.find(comp.id) == m_CcxThreads.end()) {
                jobsToDispatch.push_back(comp.id);
            }
        }

        comp.stressRatio = (comp.yieldStrength > 0.0f)
            ? std::min(1.0f, comp.stress / comp.yieldStrength)
            : 0.0f;
        comp.tempRatio = (MAX_TEMP_K > AMBIENT_TEMP_K)
            ? std::min(1.0f, (comp.temperature - AMBIENT_TEMP_K) / (MAX_TEMP_K - AMBIENT_TEMP_K))
            : 0.0f;
        comp.isDangerous = (comp.stressRatio > 0.8f) || (comp.tempRatio > 0.8f);
    }

    for (uint32_t cid : jobsToDispatch) {
        DispatchCalculiXJob(cid);
    }

    // Publish event for UI/visualization
    EventBus::GetInstance().Publish("SimulationTick", std::any());
}

void SimulationEngine::Shutdown() {
    m_ShuttingDown = true;

    std::vector<std::thread> activeThreads;
    {
        std::lock_guard<std::mutex> lock(m_CcxMutex);
        for (auto& [cid, t] : m_CcxThreads) {
            (void)cid;
            if (t.joinable()) {
                activeThreads.push_back(std::move(t));
            }
        }
        m_CcxThreads.clear();
        m_FinishedCcxIds.clear();
        m_PendingCcxResults.clear();
    }
    for (auto& t : activeThreads) {
        if (t.joinable()) {
            t.join();
        }
    }

    if (m_Scheduler) {
        if (auto* coupling = m_Scheduler->GetCouplingManager()) {
            coupling->ClearComponents();
        }
        m_Scheduler->Shutdown();
    }
    m_Components.clear();
    m_NextComponentId = 1;
    m_IsInitialized = false;
    std::cout << "[SZM Simulation] Engine shutdown.\n";
}

uint32_t SimulationEngine::AddComponent(const std::string& name) {
    auto comp = std::make_unique<SimulationComponent>();
    comp->id = m_NextComponentId;
    comp->name = name;
    if (m_Scheduler && m_Scheduler->GetCouplingManager()) {
        m_Scheduler->GetCouplingManager()->RegisterComponent(comp.get());
    }

    SimulationComponent* raw = comp.get();
    m_Components.push_back(std::move(comp));

    // Mirror the component into the ECS scene graph and keep the link.
    if (m_Scene) {
        const SceneGraph::Entity entity = m_Scene->CreateEntity(name);

        SceneGraph::MeshComponent mesh;
        mesh.meshId = name;
        mesh.area = raw->area;
        mesh.thickness = raw->thickness;
        m_Scene->AddComponent<SceneGraph::MeshComponent>(entity, mesh);

        SceneGraph::MaterialComponent material;
        material.materialId = raw->materialId;
        material.density = raw->density;
        material.yieldStrength = raw->yieldStrength;
        material.thermalConductivity = raw->thermalConductivity;
        m_Scene->AddComponent<SceneGraph::MaterialComponent>(entity, material);

        m_Scene->AddComponent<SceneGraph::PhysicsStateComponent>(
            entity, SceneGraph::PhysicsStateComponent{});
        m_Scene->AddComponent<SceneGraph::SimulationLinkComponent>(
            entity, SceneGraph::SimulationLinkComponent{raw->id});

        m_EntityByComponentId[raw->id] = entity;
        SyncComponentToEcs(*raw);
    }
    
    std::cout << "[SZM Simulation] Added component: " << name 
              << " (ID: " << m_NextComponentId << ")\n";
    
    return m_NextComponentId++;
}

uint32_t SimulationEngine::AddComponent(const std::string& name,
                                        const std::string& materialId,
                                        float area,
                                        float thickness) {
    const uint32_t id = AddComponent(name);
    SetComponentGeometry(id, area, thickness);
    SetComponentMaterial(id, materialId);
    return id;
}

void SimulationEngine::RemoveComponent(uint32_t id) {
    auto it = std::find_if(m_Components.begin(), m_Components.end(),
        [id](const auto& comp) { return comp->id == id; });
    
    if (it != m_Components.end()) {
        if (m_Scheduler && m_Scheduler->GetCouplingManager()) {
            m_Scheduler->GetCouplingManager()->UnregisterComponent(it->get());
        }

        // Keep the ECS scene in lockstep with the legacy component list.
        const auto linked = m_EntityByComponentId.find(id);
        if (linked != m_EntityByComponentId.end()) {
            if (m_Scene) {
                m_Scene->DestroyEntity(linked->second);
            }
            m_EntityByComponentId.erase(linked);
        }

        std::cout << "[SZM Simulation] Removed component ID: " << id << "\n";
        m_Components.erase(it);
    }
}

void SimulationEngine::ClearAllComponents() {
    if (m_Scheduler && m_Scheduler->GetCouplingManager()) {
        m_Scheduler->GetCouplingManager()->ClearComponents();
    }
    m_Components.clear();
    m_EntityByComponentId.clear();
    if (m_Scene) {
        m_Scene->Clear();
    }
    m_NextComponentId = 1;
    std::cout << "[SZM Simulation] Cleared all components.\n";
}

SimulationComponent* SimulationEngine::GetComponent(uint32_t id) {
    auto it = std::find_if(m_Components.begin(), m_Components.end(),
        [id](const auto& comp) { return comp->id == id; });
    
    return (it != m_Components.end()) ? it->get() : nullptr;
}

const SimulationComponent* SimulationEngine::GetComponent(uint32_t id) const {
    auto it = std::find_if(m_Components.begin(), m_Components.end(),
        [id](const auto& comp) { return comp->id == id; });
    
    return (it != m_Components.end()) ? it->get() : nullptr;
}

bool SimulationEngine::SetComponentMaterial(uint32_t id, const std::string& materialId) {
    auto* comp = GetComponent(id);
    if (!comp) {
        return false;
    }

    const auto material = Materials::MaterialDatabase::GetInstance().GetMaterial(materialId);
    if (!material.has_value()) {
        return false;
    }

    comp->materialId = material->id;
    comp->materialName = material->name;
    comp->density = static_cast<float>(material->density);
    comp->yieldStrength = static_cast<float>(material->yieldStrength * 1.0e6);
    comp->thermalConductivity = static_cast<float>(material->thermalConductivity);
    SyncComponentToEcs(*comp);
    return true;
}

bool SimulationEngine::SetComponentGeometry(uint32_t id, float area, float thickness) {
    auto* comp = GetComponent(id);
    if (!comp) {
        return false;
    }

    comp->area = std::max(area, 1.0e-6f);
    comp->thickness = std::max(thickness, 1.0e-4f);
    SyncComponentToEcs(*comp);
    return true;
}

void SimulationEngine::SetForce(uint32_t id, float force) {
    if (auto* comp = GetComponent(id)) {
        comp->appliedForce = force;
        SyncComponentToEcs(*comp);
    }
}

void SimulationEngine::SetHeatInput(uint32_t id, float heat) {
    if (auto* comp = GetComponent(id)) {
        comp->heatInput = heat;
        SyncComponentToEcs(*comp);
    }
}

void SimulationEngine::DispatchCalculiXJob(uint32_t componentId) {
    if (m_ShuttingDown) {
        return;
    }

    auto* comp = GetComponent(componentId);
    if (!comp) return;

    const float force    = comp->appliedForce;
    const float area     = comp->area;
    const float thick    = comp->thickness;
    const float E        = 210e9f; // default; override from material if available
    const float yld      = comp->yieldStrength;
    const float rho      = comp->density;
    const uint32_t cid   = componentId;
    const float fallbackStress = comp->stress;
    const float fallbackRatio  = comp->stressRatio;
    const bool  fallbackDanger = comp->isDangerous;

    std::lock_guard<std::mutex> lock(m_CcxMutex);
    if (m_ShuttingDown || m_CcxThreads.find(cid) != m_CcxThreads.end()) {
        return;
    }

    m_CcxThreads[cid] = std::thread([this, cid, force, area, thick, E, yld, rho, fallbackStress, fallbackRatio, fallbackDanger]() {
        try {
            httplib::Client cli("127.0.0.1", 8003);
            cli.set_connection_timeout(2);
            cli.set_read_timeout(15);

            nlohmann::json body = {
                {"component_id",      cid},
                {"force_n",           force},
                {"area_m2",           area},
                {"thickness_m",       thick},
                {"youngs_modulus_pa", E},
                {"yield_strength_pa", yld},
                {"density_kg_m3",     rho}
            };

            if (!m_ShuttingDown) {
                auto res = cli.Post("/simulation/fea/run", body.dump(), "application/json");
                if (res && res->status == 200) {
                    auto j = nlohmann::json::parse(res->body);
                    if (j.value("status", "") == "success") {
                        CcxResultUpdate update;
                        update.componentId = cid;
                        update.stress      = j.value("max_stress_pa", fallbackStress);
                        update.stressRatio = j.value("stress_ratio",  fallbackRatio);
                        update.isDangerous = j.value("is_dangerous",  fallbackDanger);

                        std::cout << "[CalculiX] Component " << cid
                                  << " stress=" << update.stress << " Pa"
                                  << " engine=" << j.value("engine_used", "?")
                                  << "\n";

                        std::lock_guard<std::mutex> lock(m_CcxMutex);
                        if (!m_ShuttingDown) {
                            m_PendingCcxResults.push_back(update);
                        }
                    }
                } else {
                    s_LastBridgeFailureNs.store(
                        std::chrono::steady_clock::now().time_since_epoch().count(),
                        std::memory_order_relaxed);
                    std::cerr << "[CalculiX] Bridge unreachable for component " << cid << "\n";
                }
            }
        } catch (const std::exception& e) {
            s_LastBridgeFailureNs.store(
                std::chrono::steady_clock::now().time_since_epoch().count(),
                std::memory_order_relaxed);
            std::cerr << "[CalculiX] Exception: " << e.what() << "\n";
        }

        std::lock_guard<std::mutex> lock(m_CcxMutex);
        if (!m_ShuttingDown) {
            m_FinishedCcxIds.push_back(cid);
        }
    });
}

// Removed simple UpdateStress, UpdateTemperature, and UpdateDangerState 
// because the physics Solvers and CouplingManager handle this now.

// ============================================================================
//  ECS bridge (Plan 06)
// ============================================================================

SceneGraph::Entity SimulationEngine::GetEntityForComponent(uint32_t id) const {
    const auto it = m_EntityByComponentId.find(id);
    return (it != m_EntityByComponentId.end()) ? it->second : SceneGraph::NullEntity;
}

void SimulationEngine::SyncComponentToEcs(const SimulationComponent& comp) {
    if (!m_Scene) {
        return;
    }

    const auto linked = m_EntityByComponentId.find(comp.id);
    if (linked == m_EntityByComponentId.end() || !m_Scene->IsValid(linked->second)) {
        return;
    }

    const SceneGraph::Entity entity = linked->second;

    if (auto* tag = m_Scene->TryGetComponent<SceneGraph::TagComponent>(entity)) {
        if (tag->name != comp.name) {
            m_Scene->SetName(entity, comp.name);
        }
    }

    if (auto* transform = m_Scene->TryGetComponent<SceneGraph::TransformComponent>(entity)) {
        transform->position = comp.position;
    }

    if (auto* mesh = m_Scene->TryGetComponent<SceneGraph::MeshComponent>(entity)) {
        mesh->meshId = comp.name;
        mesh->area = comp.area;
        mesh->thickness = comp.thickness;
    }

    if (auto* material = m_Scene->TryGetComponent<SceneGraph::MaterialComponent>(entity)) {
        material->materialId = comp.materialId;
        material->density = comp.density;
        material->yieldStrength = comp.yieldStrength;
        material->thermalConductivity = comp.thermalConductivity;
    }

    if (auto* physics = m_Scene->TryGetComponent<SceneGraph::PhysicsStateComponent>(entity)) {
        physics->appliedForce = comp.appliedForce;
        physics->heatInput = comp.heatInput;
        physics->temperature = comp.temperature;
        physics->yieldStrength = comp.yieldStrength;
        physics->stress = comp.stress;
        physics->stressRatio = comp.stressRatio;
        physics->tempRatio = comp.tempRatio;
        physics->isDangerous = comp.isDangerous;
    }
}

void SimulationEngine::SyncEcsToComponent(SimulationComponent& comp) {
    if (!m_Scene) {
        return;
    }

    const auto linked = m_EntityByComponentId.find(comp.id);
    if (linked == m_EntityByComponentId.end() || !m_Scene->IsValid(linked->second)) {
        return;
    }

    const SceneGraph::Entity entity = linked->second;

    if (const auto* physics =
            m_Scene->TryGetComponent<SceneGraph::PhysicsStateComponent>(entity)) {
        comp.stress = physics->stress;
        comp.temperature = physics->temperature;
        comp.stressRatio = physics->stressRatio;
        comp.tempRatio = physics->tempRatio;
        comp.isDangerous = physics->isDangerous;
    }

    if (const auto* transform =
            m_Scene->TryGetComponent<SceneGraph::WorldTransformComponent>(entity)) {
        comp.position = transform->position;
    }
}

} // namespace SZM
