#include "SimulationEngine.hpp"
#include "CouplingManager.hpp"
#if defined(SZM_HAS_FEA_MODULE)
#include "../FEA/FEADataTypes.hpp"
#include "../FEA/LinearSolver.hpp"
#endif
#include "../Input/EventBus.hpp"
#include "../Materials/MaterialDatabase.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>
#include <iostream>
#include <algorithm>
#include <execution>
#include <bit>
#include <cmath>
#include <map>
#include <limits>

namespace SZM {

static std::atomic<int64_t> s_LastBridgeFailureNs{0};

namespace {
bool ValidDimensions(float area, float thickness) {
    return std::isfinite(area) && std::isfinite(thickness) && area > 0 && thickness > 0;
}

bool AssignMaterial(SimulationComponent& comp, const std::string& materialId) {
    const auto material = Materials::MaterialDatabase::GetInstance().GetMaterial(materialId);
    auto positiveFloat = [](double x) {
        return x >= std::numeric_limits<float>::min() && x <= std::numeric_limits<float>::max();
    };
    if (materialId.empty() || !material || !positiveFloat(material->density) ||
        !positiveFloat(material->youngsModulus * 1.0e9) ||
        !positiveFloat(material->yieldStrength * 1.0e6) ||
        !(material->poissonsRatio > -1 && material->poissonsRatio < 0.5) ||
        !(material->thermalConductivity >= 0 &&
          material->thermalConductivity <= std::numeric_limits<float>::max())) return false;

    comp.materialId = material->id;
    comp.materialName = material->name;
    comp.density = static_cast<float>(material->density);
    comp.youngsModulus = static_cast<float>(material->youngsModulus * 1.0e9);
    comp.yieldStrength = static_cast<float>(material->yieldStrength * 1.0e6);
    comp.thermalConductivity = static_cast<float>(material->thermalConductivity);
    return true;
}

std::string CcxInputSignature(const SimulationComponent& component) {
    const auto bits = [](float value) {
        return std::to_string(std::bit_cast<uint32_t>(value));
    };
    return std::to_string(component.feaInputRevision) + ":" + bits(component.appliedForce) + ":" + bits(component.area) + ":" +
           bits(component.thickness) + ":" + bits(component.youngsModulus) + ":" +
           bits(component.yieldStrength) + ":" + bits(component.density) + ":" + component.materialId;
}

std::vector<std::array<uint32_t, 3>> ExtractBoundaryTriangles(
    const std::vector<std::array<uint32_t, 4>>& elements)
{
    struct Face { std::array<uint32_t, 3> oriented{}; unsigned count = 0; };
    std::map<std::array<uint32_t, 3>, Face> faces;
    constexpr std::array<std::array<unsigned, 3>, 4> localFaces{{
        {{0, 2, 1}}, {{0, 1, 3}}, {{1, 2, 3}}, {{2, 0, 3}}
    }};
    for (const auto& tetrahedron : elements) {
        for (const auto& local : localFaces) {
            std::array<uint32_t, 3> oriented{
                tetrahedron[local[0]], tetrahedron[local[1]], tetrahedron[local[2]]
            };
            auto key = oriented;
            std::sort(key.begin(), key.end());
            auto& face = faces[key];
            if (face.count++ == 0) face.oriented = oriented;
        }
    }
    std::vector<std::array<uint32_t, 3>> surface;
    surface.reserve(faces.size());
    for (const auto& [key, face] : faces) {
        (void)key;
        if (face.count == 1) surface.push_back(face.oriented);
    }
    return surface;
}
} // namespace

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
        auto& comp = *compPtr;
        const bool hasCurrentFeaResult = comp.feaResultAvailable &&
            m_CcxSuccessfulSignatures[comp.id] == CcxInputSignature(comp);
        // The ECS structural system recomputes stress = force / area. Seed it
        // only when no current CalculiX field supersedes the beam baseline.
        if (comp.area > 0.0f && !hasCurrentFeaResult) {
            comp.stress = comp.appliedForce / comp.area;
        }
        SyncComponentToEcs(comp);
    }

    // 2) Run the EnTT systems (transform hierarchy + structural/thermal).
    if (m_EcsScheduler && m_Scene) {
        m_EcsScheduler->Update(*m_Scene, static_cast<float>(effectiveDelta));
    }

    // 3) Copy the results back for the legacy component consumers (UI, API),
    //    but never let the beam baseline overwrite a current field solution.
    for (const auto& compPtr : m_Components) {
        auto& comp = *compPtr;
        const bool hasCurrentFeaResult = comp.feaResultAvailable &&
            m_CcxSuccessfulSignatures[comp.id] == CcxInputSignature(comp);
        const float feaStress = comp.stress;
        const float feaRatio = comp.stressRatio;
        const float feaDisplacement = comp.maxDisplacement;

        SyncEcsToComponent(comp);

        if (hasCurrentFeaResult) {
            comp.stress = feaStress;
            comp.stressRatio = feaRatio;
            comp.maxDisplacement = feaDisplacement;
        }
    }

    // Overlay marshaled CalculiX results only if they match current inputs.
    // A load edit while a solver job is in flight must not publish stale data.
    for (const auto& upd : resultUpdates) {
        if (auto* c = GetComponent(upd.componentId)) {
            if (c->generation != upd.generation || CcxInputSignature(*c) != upd.inputSignature) {
                continue;
            }
            c->stress = upd.stress;
            c->maxDisplacement = upd.maxDisplacement;
            // Utilization is reported as-is: values above 1.0 exceed nominal
            // yield and must stay visible to callers (Plan 04 contract).
            c->stressRatio = upd.stressRatio;
            c->isDangerous = upd.isDangerous;
            c->feaNodePositions = upd.nodePositions;
            c->feaTet4Elements = upd.elements;
            c->feaSurfaceTriangles = upd.surfaceTriangles;
            c->nodalStressField = upd.nodalStress;
            c->nodalDisplacementField = upd.nodalDisplacement;
            c->feaResultAvailable = true;
            c->feaSolver = upd.solver;
            c->feaMeshSource = upd.meshSource;
            m_CcxSuccessfulSignatures[upd.componentId] = upd.inputSignature;

            const auto entityIt = m_EntityByComponentId.find(upd.componentId);
            if (m_Scene && entityIt != m_EntityByComponentId.end() &&
                m_Scene->HasComponent<SceneGraph::PhysicsStateComponent>(entityIt->second)) {
                auto& physics = m_Scene->GetComponent<SceneGraph::PhysicsStateComponent>(entityIt->second);
                physics.stress = upd.stress;
                physics.stressRatio = upd.stressRatio;
                physics.isDangerous = upd.isDangerous;
            }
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

        const std::string inputSignature = CcxInputSignature(comp);
        const bool resultsAreCurrent = comp.feaResultAvailable &&
            m_CcxSuccessfulSignatures[comp.id] == inputSignature;
        if (comp.feaResultAvailable && !resultsAreCurrent) {
            InvalidateFea(comp);
            SyncComponentToEcs(comp);
        }
        // Failed or stale explicit meshes require resubmission. Never switch
        // silently to a bridge calculation with no matching mesh or BCs.
        if (comp.appliedForce != 0.0f && !comp.explicitTet4 && !bridgeInCooldown && !resultsAreCurrent) {
            std::lock_guard<std::mutex> lock(m_CcxMutex);
            if (m_CcxThreads.find(comp.id) == m_CcxThreads.end()) {
                jobsToDispatch.push_back(comp.id);
            }
        }

        // Utilization is never clamped: a component above nominal yield must
        // stay visibly > 1.0 (Plan 04 fail-visibly contract).
        comp.stressRatio = (comp.yieldStrength > 0.0f)
            ? comp.stress / comp.yieldStrength
            : 0.0f;
        comp.tempRatio = (MAX_TEMP_K > AMBIENT_TEMP_K)
            ? std::min(1.0f, (comp.temperature - AMBIENT_TEMP_K) / (MAX_TEMP_K - AMBIENT_TEMP_K))
            : 0.0f;
        comp.isDangerous = (comp.stressRatio > 0.8f) || (comp.tempRatio > 0.8f);
        // Preserve the same active mesh result in the ECS and legacy views.
        if (comp.feaResultAvailable) SyncComponentToEcs(comp);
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
    if (m_Scene) {
        for (const auto& [id, entity] : m_EntityByComponentId) {
            (void)id;
            m_Scene->DestroyEntity(entity);
        }
    }
    m_EntityByComponentId.clear();
    m_CcxSuccessfulSignatures.clear();
    m_Components.clear();
    m_NextComponentId = 1;
    m_IsInitialized = false;
    std::cout << "[SZM Simulation] Engine shutdown.\n";
}

uint32_t SimulationEngine::AddComponent(const std::string& name) {
    auto comp = std::make_unique<SimulationComponent>();
    comp->name = name;
    return RegisterComponent(std::move(comp));
}

uint32_t SimulationEngine::RegisterComponent(std::unique_ptr<SimulationComponent> comp) {
    comp->id = m_NextComponentId;
    comp->generation = m_NextComponentGeneration++;
    const auto& name = comp->name;
    if (m_Scheduler && m_Scheduler->GetCouplingManager()) {
        m_Scheduler->GetCouplingManager()->RegisterComponent(comp.get());
    }

    SimulationComponent* raw = comp.get();
    m_Components.push_back(std::move(comp));
    const uint32_t componentId = raw->id;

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
              << " (ID: " << componentId << ")\n";

    return m_NextComponentId++;
}

uint32_t SimulationEngine::AddComponent(const std::string& name,
                                        const std::string& materialId,
                                        float area,
                                        float thickness) {
    auto comp = std::make_unique<SimulationComponent>();
    if (!ValidDimensions(area, thickness) || !AssignMaterial(*comp, materialId)) {
        std::cerr << "[SZM Simulation] Rejected invalid dimensions or material\n";
        return 0;
    }
    comp->name = name;
    comp->area = area;
    comp->thickness = thickness;
    return RegisterComponent(std::move(comp));
}

bool SimulationEngine::CanUseMaterial(const std::string& materialId) {
    SimulationComponent candidate;
    return AssignMaterial(candidate, materialId);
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
        m_CcxSuccessfulSignatures.erase(id);
        std::cout << "[SZM Simulation] Removed component ID: " << id << "\n";
        m_Components.erase(it);
    }
}

void SimulationEngine::ClearAllComponents() {
    if (m_Scheduler && m_Scheduler->GetCouplingManager()) {
        m_Scheduler->GetCouplingManager()->ClearComponents();
    }
    m_CcxSuccessfulSignatures.clear();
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

void SimulationEngine::InvalidateFea(SimulationComponent& comp) {
    ++comp.feaInputRevision;
    m_CcxSuccessfulSignatures.erase(comp.id);
    comp.feaResultAvailable = false;
    comp.feaNodePositions.clear();
    comp.feaTet4Elements.clear();
    comp.feaSurfaceTriangles.clear();
    comp.nodalStressField.clear();
    comp.nodalDisplacementField.clear();
    comp.feaSolver.clear();
    comp.feaMeshSource.clear();
    comp.maxDisplacement = 0;
    comp.stress = comp.area > 0 ? comp.appliedForce / comp.area : 0;
    comp.stressRatio = comp.yieldStrength > 0 ? comp.stress / comp.yieldStrength : 0;
    comp.isDangerous = comp.stressRatio > 0.8f || comp.tempRatio > 0.8f;
}

bool SimulationEngine::SetComponentMaterial(uint32_t id, const std::string& materialId) {
    auto* comp = GetComponent(id);
    if (!comp) {
        return false;
    }

    const auto previous = CcxInputSignature(*comp);
    if (!AssignMaterial(*comp, materialId)) return false;
    if (previous != CcxInputSignature(*comp)) InvalidateFea(*comp);
    SyncComponentToEcs(*comp);
    return true;
}

bool SimulationEngine::SetComponentGeometry(uint32_t id, float area, float thickness) {
    auto* comp = GetComponent(id);
    if (!comp) {
        return false;
    }

    if (!ValidDimensions(area, thickness)) {
        return false;
    }
    if (comp->area != area || comp->thickness != thickness) {
        comp->area = area;
        comp->thickness = thickness;
        InvalidateFea(*comp);
    }
    SyncComponentToEcs(*comp);
    return true;
}

void SimulationEngine::SetForce(uint32_t id, float force) {
    if (std::isfinite(force)) {
        if (auto* comp = GetComponent(id)) {
            if (comp->appliedForce != force) {
                comp->appliedForce = force;
                InvalidateFea(*comp);
            }
            SyncComponentToEcs(*comp);
        }
    }
}

void SimulationEngine::SetHeatInput(uint32_t id, float heat) {
    if (std::isfinite(heat)) {
        if (auto* comp = GetComponent(id)) {
            comp->heatInput = heat;
            SyncComponentToEcs(*comp);
        }
    }
}

void SimulationEngine::DispatchCalculiXJob(uint32_t componentId) {
    if (m_ShuttingDown) {
        return;
    }

    auto* comp = GetComponent(componentId);
    if (!comp || comp->explicitTet4) return;

    const float force    = comp->appliedForce;
    const float area     = comp->area;
    const float thick    = comp->thickness;
    const float E        = comp->youngsModulus;
    const float yld      = comp->yieldStrength;
    const float rho      = comp->density;
    const uint32_t cid   = componentId;
    const uint64_t generation = comp->generation;
    const float fallbackStress = comp->stress;
    const float fallbackRatio  = comp->stressRatio;
    const bool  fallbackDanger = comp->isDangerous;
    const std::string inputSignature = CcxInputSignature(*comp);

    std::lock_guard<std::mutex> lock(m_CcxMutex);
    if (m_ShuttingDown || m_CcxThreads.find(cid) != m_CcxThreads.end()) {
        return;
    }

    m_CcxThreads[cid] = std::thread([this, cid, generation, force, area, thick, E, yld, rho, fallbackStress, fallbackRatio, fallbackDanger, inputSignature]() {
        try {
            httplib::Client cli("127.0.0.1", 8003);
            cli.set_connection_timeout(2);
            // CalculiX jobs are bounded at 120s on the bridge; allow headroom
            // so the client does not abandon a valid solve before that timeout.
            cli.set_read_timeout(180);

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
                        update.generation = generation;
                        update.stress = j.value("max_stress_pa", fallbackStress);
                        update.maxDisplacement = j.value("max_displacement_m", 0.0f);
                        update.stressRatio = j.value("stress_ratio", fallbackRatio);
                        update.isDangerous = j.value("is_dangerous", fallbackDanger);
                        update.inputSignature = inputSignature;
                        update.solver = j.value("engine_used", "CalculiX");
                        update.meshSource = j.value("mesh_source", "client_mesh");

                        const auto positionsIt = j.find("node_positions_m");
                        if (positionsIt != j.end() && positionsIt->is_array()) {
                            for (const auto& row : *positionsIt) {
                                if (!row.is_array() || row.size() != 3 ||
                                    !row[0].is_number() || !row[1].is_number() || !row[2].is_number()) {
                                    continue;
                                }
                                const double x = row[0].get<double>();
                                const double y = row[1].get<double>();
                                const double z = row[2].get<double>();
                                if (std::isfinite(x) && std::isfinite(y) && std::isfinite(z)) {
                                    update.nodePositions.emplace_back(x, y, z);
                                }
                            }
                        }
                        const auto elementsIt = j.find("elements");
                        if (elementsIt != j.end() && elementsIt->is_array()) {
                            for (const auto& row : *elementsIt) {
                                if (!row.is_array() || row.size() != 4) continue;
                                std::array<uint32_t, 4> element{};
                                bool indicesValid = true;
                                for (size_t i = 0; i < 4; ++i) {
                                    if (!row[i].is_number_integer()) {
                                        indicesValid = false;
                                        break;
                                    }
                                    const auto index = row[i].get<int64_t>();
                                    if (index < 0 || static_cast<uint64_t>(index) >= update.nodePositions.size()) {
                                        indicesValid = false;
                                        break;
                                    }
                                    element[i] = static_cast<uint32_t>(index);
                                }
                                if (indicesValid) update.elements.push_back(element);
                            }
                        }

                        const auto stressIt = j.find("node_stresses_pa");
                        if (stressIt != j.end() && stressIt->is_array()) {
                            for (const auto& value : *stressIt) {
                                if (!value.is_number()) continue;
                                const double stressValue = value.get<double>();
                                if (std::isfinite(stressValue)) {
                                    update.nodalStress.push_back(static_cast<float>(stressValue));
                                }
                            }
                        }
                        const auto displacementIt = j.find("nodal_displacements_m");
                        if (displacementIt != j.end() && displacementIt->is_array()) {
                            for (const auto& row : *displacementIt) {
                                if (!row.is_array() || row.size() != 3 ||
                                    !row[0].is_number() || !row[1].is_number() || !row[2].is_number()) {
                                    continue;
                                }
                                const double dx = row[0].get<double>();
                                const double dy = row[1].get<double>();
                                const double dz = row[2].get<double>();
                                if (std::isfinite(dx) && std::isfinite(dy) && std::isfinite(dz)) {
                                    update.nodalDisplacement.emplace_back(dx, dy, dz);
                                }
                            }
                        }

                        if (update.nodePositions.empty() ||
                            update.nodalStress.size() != update.nodePositions.size() ||
                            update.nodalDisplacement.size() != update.nodePositions.size()) {
                            update.nodePositions.clear();
                            update.elements.clear();
                            update.nodalStress.clear();
                            update.nodalDisplacement.clear();
                        } else {
                            update.surfaceTriangles = ExtractBoundaryTriangles(update.elements);
                        }

                        std::cout << "[CalculiX] Component " << cid
                                  << " stress=" << update.stress << " Pa"
                                  << " engine=" << j.value("engine_used", "?")
                                  << "\n";

                        std::lock_guard<std::mutex> lock(m_CcxMutex);
                        if (!m_ShuttingDown) {
                            m_PendingCcxResults.push_back(update);
                        }
                    }
                } else if (res && (res->status == 422 || res->status == 503)) {
                    // The bridge is reachable but (correctly) refuses a payload
                    // without a verified mesh/idealization. Not a transport
                    // failure: no cooldown, and the reason is surfaced verbatim.
                    std::cerr << "[FEA] Bridge rejected component " << cid
                              << " (HTTP " << res->status << "): "
                              << res->body.substr(0, 240) << "\n";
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

bool SimulationEngine::SubmitTet4Mesh(uint32_t componentId, const Tet4MeshPayload& mesh) {
    auto* component = GetComponent(componentId);
    if (!component) {
        std::cerr << "[FEA] Unknown component " << componentId << "\n";
        return false;
    }
    if (!CanUseMaterial(component->materialId) || !std::isfinite(component->yieldStrength) ||
        component->yieldStrength <= 0) return false;
    if (mesh.nodes.size() < 4 || mesh.elements.empty()) {
        std::cerr << "[FEA] Rejected mesh for component " << componentId
                  << ": need at least one tetrahedron\n";
        return false;
    }
    if (mesh.nodes.size() > 400000 || mesh.elements.size() > 400000) {
        std::cerr << "[FEA] Rejected mesh for component " << componentId
                  << ": exceeds the 400k node/element safety limit\n";
        return false;
    }
    for (const auto& node : mesh.nodes) {
        if (!std::isfinite(node.x) || !std::isfinite(node.y) || !std::isfinite(node.z)) {
            std::cerr << "[FEA] Rejected mesh for component " << componentId
                      << ": non-finite node coordinate\n";
            return false;
        }
    }
    for (const auto& element : mesh.elements) {
        for (uint32_t index : element) {
            if (index >= mesh.nodes.size()) {
                std::cerr << "[FEA] Rejected mesh for component " << componentId
                          << ": element references node " << index << " outside the mesh\n";
                return false;
            }
        }
    }
    for (uint32_t node : mesh.fixedNodeIds) {
        if (node >= mesh.nodes.size()) {
            std::cerr << "[FEA] Rejected mesh for component " << componentId
                      << ": boundary condition references node " << node << "\n";
            return false;
        }
    }
    if (mesh.fixedNodeIds.empty()) {
        std::cerr << "[FEA] Rejected mesh for component " << componentId
                  << ": no constrained nodes (rigid-body modes are unconstrained)\n";
        return false;
    }
    for (const auto& load : mesh.loads) {
        if (load.first >= mesh.nodes.size() || !std::isfinite(load.second.x) ||
            !std::isfinite(load.second.y) || !std::isfinite(load.second.z)) {
            std::cerr << "[FEA] Rejected mesh for component " << componentId
                      << ": invalid nodal load\n";
            return false;
        }
    }
#if !defined(SZM_HAS_FEA_MODULE)
    std::cerr << "[FEA] This build has no FEA module (SZM_HAS_FEA_MODULE)\n";
    return false;
#else
    // Changes to geometry, connectivity, constraints, loads or provenance
    // all require a new payload. Give even identical submissions a new
    // revision and copy the entire payload into that revision's worker.
    std::lock_guard<std::mutex> submissionLock(m_CcxMutex);
    if (m_ShuttingDown || m_CcxThreads.count(componentId) != 0) return false;
    component->explicitTet4 = true;
    InvalidateFea(*component);
    SyncComponentToEcs(*component);
    const uint64_t generation = component->generation;
    const std::string signature = CcxInputSignature(*component);
    const std::string materialId = component->materialId;
    const float yieldStrength = component->yieldStrength;
    m_CcxThreads.try_emplace(componentId, [this, componentId, generation, signature, materialId,
                                          yieldStrength, mesh]() {
        // Every exit path (success or failure) must let Tick() reap the thread,
        // otherwise the component stays permanently "in flight".
        struct FinishGuard {
            SimulationEngine* engine;
            uint32_t id;
            bool queued = false;
            ~FinishGuard() {
                if (queued) return;
                std::lock_guard<std::mutex> lock(engine->m_CcxMutex);
                if (!engine->m_ShuttingDown) {
                    engine->m_FinishedCcxIds.push_back(id);
                }
            }
        } finishGuard{this, componentId};

        FEA::FEAMesh feaMesh;
        feaMesh.Nodes.reserve(mesh.nodes.size());
        for (size_t i = 0; i < mesh.nodes.size(); ++i) {
            FEA::FEANode node;
            node.ID = i;
            node.Position = FEA::Vec3d(mesh.nodes[i].x, mesh.nodes[i].y, mesh.nodes[i].z);
            feaMesh.Nodes.push_back(node);
        }
        feaMesh.Elements.reserve(mesh.elements.size());
        for (size_t i = 0; i < mesh.elements.size(); ++i) {
            FEA::FEAElement element;
            element.ID = i;
            element.NodeIDs = {mesh.elements[i][0], mesh.elements[i][1],
                               mesh.elements[i][2], mesh.elements[i][3]};
            element.MaterialID = materialId;
            feaMesh.Elements.push_back(element);
        }
        for (uint32_t node : mesh.fixedNodeIds) {
            feaMesh.BCs.push_back({node, true, true, true});
        }
        for (const auto& load : mesh.loads) {
            feaMesh.Loads.push_back(
                {load.first, FEA::Vec3d(load.second.x, load.second.y, load.second.z)});
        }

        FEA::LinearStaticSolver solver(feaMesh);
        solver.AssembleSystem();
        if (!solver.IsMeshValid()) {
            std::cerr << "[FEA] Mesh rejected: " << solver.GetValidationError() << "\n";
            return;
        }
        solver.ApplyBoundaryConditions();
        const bool solved = solver.Solve();
        const auto& diagnostics = solver.GetDiagnostics();
        if (!solved || !diagnostics.converged) {
            std::cerr << "[FEA] Solver did not converge: " << diagnostics.errorCode
                      << " " << diagnostics.message << "\n";
            return;
        }
        solver.CalculateStresses();

        CcxResultUpdate update;
        update.componentId = componentId;
        update.generation = generation;
        update.inputSignature = signature;
        update.solver = "SZM.Tet4.LinearStatic";
        update.meshSource = mesh.source;

        double maxDisplacement = 0.0;
        double maxNodalStress = 0.0;
        update.nodePositions.reserve(feaMesh.Nodes.size());
        update.nodalStress.reserve(feaMesh.Nodes.size());
        update.nodalDisplacement.reserve(feaMesh.Nodes.size());
        for (const auto& node : feaMesh.Nodes) {
            const double displacement = node.Displacement.norm();
            if (!std::isfinite(displacement) || !std::isfinite(node.VonMisesStress) ||
                displacement > std::numeric_limits<float>::max() ||
                std::abs(node.VonMisesStress) > std::numeric_limits<float>::max()) {
                std::cerr << "[FEA] Unrepresentable field at node " << node.ID << "; discarding\n";
                return;
            }
            maxDisplacement = std::max(maxDisplacement, displacement);
            maxNodalStress = std::max(maxNodalStress, node.VonMisesStress);
            update.nodePositions.emplace_back(node.Position.x(), node.Position.y(),
                                              node.Position.z());
            update.nodalStress.push_back(static_cast<float>(node.VonMisesStress));
            update.nodalDisplacement.emplace_back(node.Displacement.x(),
                                                  node.Displacement.y(),
                                                  node.Displacement.z());
        }
        update.elements = mesh.elements;
        update.surfaceTriangles = ExtractBoundaryTriangles(update.elements);

        const double peakStress = diagnostics.maxElementVonMisesPa > 0.0
            ? diagnostics.maxElementVonMisesPa : maxNodalStress;
        if (!std::isfinite(peakStress) || peakStress > std::numeric_limits<float>::max() ||
            peakStress / yieldStrength > std::numeric_limits<float>::max()) return;
        update.stress = static_cast<float>(peakStress);
        update.maxDisplacement = static_cast<float>(maxDisplacement);
        update.stressRatio = yieldStrength > 0.0f
            ? static_cast<float>(peakStress / yieldStrength) : 0.0f;
        update.isDangerous = update.stressRatio > 0.8f;

        std::cout << "[FEA] component=" << componentId
                  << " solver=SZM.Tet4.LinearStatic"
                  << " nodes=" << feaMesh.Nodes.size()
                  << " elements=" << feaMesh.Elements.size()
                  << " peak_stress=" << update.stress << " Pa"
                  << " max_displacement=" << update.maxDisplacement << " m"
                  << " residual=" << diagnostics.relativeResidual
                  << " iterations=" << diagnostics.iterations
                  << " source=" << mesh.source << "\n";

        {
            std::lock_guard<std::mutex> lock(m_CcxMutex);
            if (m_ShuttingDown) {
                return;
            }
            // Publish completion together with the result so a caller can
            // immediately submit the next mesh after observing success.
            m_PendingCcxResults.push_back(std::move(update));
            m_FinishedCcxIds.push_back(componentId);
            finishGuard.queued = true;
        }
    });

    return true;
#endif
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
