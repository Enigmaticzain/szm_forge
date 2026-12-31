#include "TableProjectService.hpp"
#include "FastAPIBridge.hpp"
#include "../Simulation/SimulationEngine.hpp"
#include "../Simulation/SimulationComponent.hpp"
#include "../Materials/MaterialDatabase.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>

namespace SZM::WebAPI {

namespace {

constexpr float kG = 9.81f;

std::string materialLabel(const std::string& materialId) {
    const auto mat = Materials::MaterialDatabase::GetInstance().GetMaterial(materialId);
    return mat.has_value() ? mat->name : materialId;
}

} // namespace

TableProjectService& TableProjectService::GetInstance() {
    static TableProjectService instance;
    return instance;
}

namespace {

nlohmann::json finiteNumber(float value) {
    if (std::isfinite(value)) return nlohmann::json(value);
    return nullptr;
}

nlohmann::json componentRow(SZM::SceneGraph::Entity e, const std::string& name, const SZM::SceneGraph::PhysicsStateComponent& physics) {
    const bool validRatio = std::isfinite(physics.stressRatio) && physics.stressRatio >= 0.0f;
    const std::string status = !validRatio
        ? "UNAVAILABLE"
        : (physics.stressRatio >= 1.0f
            ? "ABOVE_YIELD"
            : ((physics.stressRatio >= 0.8f || physics.isDangerous) ? "REVIEW_REQUIRED" : "CALCULATED"));
    return {
        {"name", name},
        {"stress_MPa", finiteNumber(physics.stress / 1e6f)},
        {"yield_MPa", finiteNumber(physics.yieldStrength / 1e6f)},
        {"temperature_C", finiteNumber(physics.temperature - 273.15f)},
        {"stressRatio", finiteNumber(physics.stressRatio)},
        {"tempRatio", finiteNumber(physics.tempRatio)},
        {"status", status},
        {"method", validRatio ? "approximate-physics" : "unavailable"},
        {"force_N", finiteNumber(physics.appliedForce)},
        {"material", "Unknown (ECS)"}
    };
}

} // namespace

void TableProjectService::pushSnapshots(double simTime) {
    auto* scene = SimulationEngine::GetInstance().GetScene();
    if (!scene) return;

    auto entities = scene->View<SZM::SceneGraph::PhysicsStateComponent>();
    for (auto e : entities) {
        auto& physics = scene->GetComponent<SZM::SceneGraph::PhysicsStateComponent>(e);
        std::string name = "Entity_" + std::to_string(static_cast<uint32_t>(e));
        if (scene->HasComponent<SZM::SceneGraph::TagComponent>(e)) {
            name = scene->GetComponent<SZM::SceneGraph::TagComponent>(e).name;
        }

        if (!std::isfinite(physics.stress) || !std::isfinite(physics.temperature)
            || !std::isfinite(physics.stressRatio) || !std::isfinite(physics.tempRatio)) {
            continue;
        }
        APIManager::GetInstance().PushComponentSnapshot(
            name,
            physics.stress / 1e6f,
            physics.temperature - 273.15f,
            physics.stressRatio,
            physics.tempRatio,
            simTime);
    }
}

void TableProjectService::applyLoad(float loadKg) {
    m_LoadKg = loadKg;
    if (!m_HasTable) {
        return;
    }

    auto& engine = SimulationEngine::GetInstance();
    const float totalForce = loadKg * kG;

    for (const auto& compPtr : engine.GetComponents()) {
        if (!compPtr) {
            continue;
        }
        const std::string& n = compPtr->name;
        float share = 0.0f;
        if (m_FurnitureType == "ladder") {
            if (n.find("Rail") != std::string::npos) {
                share = 0.35f;
            } else if (n.find("Rung") != std::string::npos) {
                share = 0.05f;
            }
        } else if (m_FurnitureType == "chair") {
            if (n == "Seat") {
                share = 0.55f;
            } else if (n == "Backrest") {
                share = 0.15f;
            } else if (n.find("Leg") != std::string::npos) {
                share = 0.075f;
            }
        } else {
            if (n == "Tabletop") {
                share = 1.0f;
            } else if (n.find("Leg") != std::string::npos) {
                share = 0.25f;
            }
        }
        engine.SetForce(compPtr->id, totalForce * share);
    }
    engine.Tick(0.0);
    pushSnapshots(static_cast<double>(loadKg));
}

nlohmann::json TableProjectService::CreateNewProject(const std::string& name) {
    std::lock_guard<std::mutex> lock(m_Mutex);

    m_ProjectName = name.empty() ? "Table Workshop Project" : name;
    m_HasTable = false;
    m_AIImproved = false;
    m_TopId = 0;
    m_LegIds.clear();
    m_LimitResults.clear();
    m_AIInsights.clear();
    m_LoadKg = 200.0f;
    m_LegArea = 0.05f * 0.05f;

    SimulationEngine::GetInstance().ClearAllComponents();

    std::cout << "[TableProject] New project: " << m_ProjectName << "\n";

    return {
        {"ok", true},
        {"projectName", m_ProjectName},
        {"message", "Empty project created. Pick furniture type and press BUILD."}
    };
}

nlohmann::json TableProjectService::CreateTable(const std::string& materialId, float loadKg) {
    return CreateFurniture("table", materialId, loadKg);
}

nlohmann::json TableProjectService::ValidateFurnitureRequest(const std::string& type,
                                                              const std::string& materialId,
                                                              float loadKg) {
    const std::string requestedType = type.empty() ? "table" : type;
    if (requestedType != "table" && requestedType != "chair" && requestedType != "ladder") {
        return {{"ok", false}, {"status", "unavailable"},
            {"error", "Unsupported furniture type: " + requestedType}};
    }
    if (!std::isfinite(loadKg) || loadKg < 0.0f) {
        return {{"ok", false}, {"status", "unavailable"},
            {"error", "Load must be a finite, non-negative number of kilograms."}};
    }

    const std::string matId = materialId.empty() ? "MAT-STEEL-STRUCT" : materialId;
    auto& db = Materials::MaterialDatabase::GetInstance();
    db.LoadStandardLibraries();
    if (!db.GetMaterial(matId).has_value()) {
        return {{"ok", false}, {"status", "unavailable"},
            {"error", "Unknown material ID: " + matId}};
    }
    return {{"ok", true}};
}

nlohmann::json TableProjectService::CreateFurniture(const std::string& type,
                                                     const std::string& materialId,
                                                     float loadKg) {
    const auto validation = ValidateFurnitureRequest(type, materialId, loadKg);
    if (!validation.value("ok", false)) return validation;

    std::lock_guard<std::mutex> lock(m_Mutex);
    const std::string matId = materialId.empty() ? "MAT-STEEL-STRUCT" : materialId;
    m_MaterialId = matId;
    m_MaterialLabel = materialLabel(matId);
    m_LoadKg = loadKg;
    m_FurnitureType = type.empty() ? "table" : type;
    m_LegArea = 0.05f * 0.05f;

    auto& engine = SimulationEngine::GetInstance();
    engine.ClearAllComponents();
    m_LegIds.clear();

    if (m_FurnitureType == "chair") {
        m_TopId = engine.AddComponent("Seat", m_MaterialId, 0.015f, 0.04f);
        engine.AddComponent("Backrest", m_MaterialId, 0.008f, 0.03f);
        m_LegIds = {
            engine.AddComponent("Leg-FL", m_MaterialId, m_LegArea, 0.45f),
            engine.AddComponent("Leg-FR", m_MaterialId, m_LegArea, 0.45f),
            engine.AddComponent("Leg-RL", m_MaterialId, m_LegArea, 0.45f),
            engine.AddComponent("Leg-RR", m_MaterialId, m_LegArea, 0.45f)
        };
    } else if (m_FurnitureType == "ladder") {
        m_TopId = engine.AddComponent("Rail-Left", m_MaterialId, 0.003f, 0.05f);
        m_LegIds.push_back(engine.AddComponent("Rail-Right", m_MaterialId, 0.003f, 0.05f));
        for (int i = 1; i <= 5; ++i) {
            m_LegIds.push_back(engine.AddComponent("Rung-" + std::to_string(i), m_MaterialId, 0.0012f, 0.02f));
        }
    } else {
        constexpr float kTopL = 0.6f;
        constexpr float kTopB = 0.8f;
        constexpr float kTopT = 0.025f;
        const float topEffArea = (4.0f * kTopB * kTopT * kTopT) / (3.0f * kTopL * kTopL);
        m_TopId = engine.AddComponent("Tabletop", m_MaterialId, topEffArea, kTopT);
        m_LegIds = {
            engine.AddComponent("Leg-FL", m_MaterialId, m_LegArea, 0.75f),
            engine.AddComponent("Leg-FR", m_MaterialId, m_LegArea, 0.75f),
            engine.AddComponent("Leg-RL", m_MaterialId, m_LegArea, 0.75f),
            engine.AddComponent("Leg-RR", m_MaterialId, m_LegArea, 0.75f)
        };
        m_FurnitureType = "table";
    }

    m_HasTable = true;
    m_AIImproved = false;
    m_LimitResults.clear();
    m_AIInsights.clear();

    applyLoad(m_LoadKg);

    nlohmann::json parts = nlohmann::json::array();
    auto* scene = engine.GetScene();
    if (scene) {
        auto entities = scene->View<SZM::SceneGraph::PhysicsStateComponent>();
        for (auto e : entities) {
            std::string name = "Entity_" + std::to_string(static_cast<uint32_t>(e));
            if (scene->HasComponent<SZM::SceneGraph::TagComponent>(e)) {
                name = scene->GetComponent<SZM::SceneGraph::TagComponent>(e).name;
            }
            const auto& physics = scene->GetComponent<SZM::SceneGraph::PhysicsStateComponent>(e);
            parts.push_back(componentRow(e, name, physics));
        }
    }

    std::cout << "[TableProject] " << m_FurnitureType << " created — material=" << m_MaterialLabel
              << " load=" << m_LoadKg << " kg\n";

    return {
        {"ok", true},
        {"furnitureType", m_FurnitureType},
        {"projectName", m_ProjectName},
        {"materialId", m_MaterialId},
        {"material", m_MaterialLabel},
        {"loadKg", m_LoadKg},
        {"parts", parts},
        {"message", m_FurnitureType + " assembled and loaded."}
    };
}

nlohmann::json TableProjectService::SetLoad(float loadKg) {
    if (!std::isfinite(loadKg) || loadKg < 0.0f) {
        return {{"ok", false}, {"status", "unavailable"},
            {"error", "Load must be a finite, non-negative number of kilograms."}};
    }
    std::lock_guard<std::mutex> lock(m_Mutex);
    if (!m_HasTable) {
        return {{"ok", false}, {"status", "unavailable"}, {"error", "Create a furniture project first."}};
    }
    applyLoad(loadKg);

    nlohmann::json parts = nlohmann::json::array();
    auto* scene = SimulationEngine::GetInstance().GetScene();
    if (scene) {
        auto entities = scene->View<SZM::SceneGraph::PhysicsStateComponent>();
        for (auto e : entities) {
            std::string name = "Entity_" + std::to_string(static_cast<uint32_t>(e));
            if (scene->HasComponent<SZM::SceneGraph::TagComponent>(e)) {
                name = scene->GetComponent<SZM::SceneGraph::TagComponent>(e).name;
            }
            const auto& physics = scene->GetComponent<SZM::SceneGraph::PhysicsStateComponent>(e);
            parts.push_back(componentRow(e, name, physics));
        }
    }

    return {{"ok", true}, {"loadKg", m_LoadKg}, {"parts", parts}};
}

nlohmann::json TableProjectService::RunLimitSweep() {
    std::lock_guard<std::mutex> lock(m_Mutex);
    if (!m_HasTable) {
        return {{"ok", false}, {"status", "unavailable"}, {"error", "Create a furniture project first."}};
    }

    const float designLoadKg = m_LoadKg;
    const std::vector<float> testLoads = m_FurnitureType == "ladder"
        ? std::vector<float>{40.0f, 80.0f, 100.0f, 120.0f, 150.0f, 180.0f}
        : std::vector<float>{50.0f, 100.0f, 200.0f, 350.0f, 500.0f, 700.0f};
    std::vector<nlohmann::json> nextResults;
    nextResults.reserve(testLoads.size());

    float firstFailKg = -1.0f;
    std::string criticalPart;

    for (float kg : testLoads) {
        applyLoad(kg);

        float worstRatio = 0.0f;
        std::string worstName;
        bool hasRows = false;
        nlohmann::json parts = nlohmann::json::array();
        auto* scene = SimulationEngine::GetInstance().GetScene();
        if (scene) {
            auto entities = scene->View<SZM::SceneGraph::PhysicsStateComponent>();
            for (auto e : entities) {
                std::string name = "Entity_" + std::to_string(static_cast<uint32_t>(e));
                if (scene->HasComponent<SZM::SceneGraph::TagComponent>(e)) {
                    name = scene->GetComponent<SZM::SceneGraph::TagComponent>(e).name;
                }
                const auto& physics = scene->GetComponent<SZM::SceneGraph::PhysicsStateComponent>(e);
                parts.push_back(componentRow(e, name, physics));
                hasRows = true;
                if (!std::isfinite(physics.stressRatio) || physics.stressRatio < 0.0f) {
                    applyLoad(designLoadKg);
                    return {{"ok", false}, {"status", "unavailable"},
                        {"error", "Limit sweep encountered a non-finite utilization; previous results were preserved."}};
                }
                if (physics.stressRatio > worstRatio) {
                    worstRatio = physics.stressRatio;
                    worstName = name;
                }
            }
        }

        if (!hasRows) {
            applyLoad(designLoadKg);
            return {{"ok", false}, {"status", "unavailable"},
                {"error", "Limit sweep returned no component results; previous results were preserved."}};
        }
        const bool aboveYield = worstRatio >= 1.0f;
        const bool review = worstRatio >= 0.8f;
        if (aboveYield && firstFailKg < 0.0f) {
            firstFailKg = kg;
            criticalPart = worstName;
        }
        nextResults.push_back({
            {"loadKg", kg},
            {"worstUtilization", worstRatio},
            {"criticalPart", worstName},
            {"status", aboveYield ? "ABOVE_YIELD" : (review ? "REVIEW_REQUIRED" : "CALCULATED")},
            {"method", "approximate-physics"},
            {"parts", parts}
        });
    }

    // Sampling must not become the new design load or replace prior results
    // until every sampled row has completed successfully.
    applyLoad(designLoadKg);
    m_LimitResults = nextResults;
    return {
        {"ok", true},
        {"status", "calculated"},
        {"sampledMaximumLoadKg", testLoads.back()},
        {"firstFailureLoadKg", firstFailKg < 0.0f ? nullptr : nlohmann::json(firstFailKg)},
        {"criticalPart", criticalPart},
        {"designLoadKg", designLoadKg},
        {"qualification", "Approximate sampled calculation; not a certified safe-load limit or safety case"},
        {"results", m_LimitResults}
    };
}

nlohmann::json TableProjectService::RunAIImprove() {
    std::lock_guard<std::mutex> lock(m_Mutex);
    // Heuristic geometry/material changes are not AI and have no validated
    // model or confidence evidence. Leave the authored design untouched.
    return {
        {"ok", false},
        {"status", "unavailable"},
        {"error", "AI improvement is unavailable: no validated reasoning provider is configured; no offline heuristic was applied"},
        {"detail", "AI improvement is unavailable: no validated reasoning provider is configured; no offline heuristic was applied"},
        {"insights", nlohmann::json::array()},
        {"parts", nlohmann::json::array()},
        {"confidence", nullptr},
        {"confidence_status", "unavailable — no calibrated AI result"}
    };
}

nlohmann::json TableProjectService::GetProjectState() const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    return {
        {"projectName", m_ProjectName},
        {"hasTable", m_HasTable},
        {"hasFurniture", m_HasTable},
        {"furnitureType", m_FurnitureType},
        {"materialId", m_MaterialId},
        {"material", m_MaterialLabel},
        {"loadKg", m_LoadKg},
        {"aiImproved", m_AIImproved}
    };
}

nlohmann::json TableProjectService::GetAssemblyTree() const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    if (!m_HasTable) {
        return {{"name", m_ProjectName}, {"children", nlohmann::json::array()}};
    }

    const auto& engine = SimulationEngine::GetInstance();
    nlohmann::json legs = nlohmann::json::array();
    for (uint32_t legId : m_LegIds) {
        if (const auto* leg = engine.GetComponent(legId)) {
            legs.push_back({
                {"name", leg->name},
                {"type", "Part"},
                {"material", leg->materialName},
                {"stressRatio", leg->stressRatio}
            });
        }
    }

    nlohmann::json topNode = {{"name", "Tabletop"}, {"type", "Part"}};
    if (const auto* top = engine.GetComponent(m_TopId)) {
        topNode["material"] = top->materialName;
        topNode["stressRatio"] = top->stressRatio;
    }

    return {
        {"name", m_ProjectName},
        {"type", "Assembly"},
        {"loadKg", m_LoadKg},
        {"material", m_MaterialLabel},
        {"children", nlohmann::json::array({
            topNode,
            {{"name", "Legs (x4)"}, {"type", "Group"}, {"children", legs}}
        })}
    };
}

nlohmann::json TableProjectService::GetLimits() const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    return {{"results", m_LimitResults}};
}

nlohmann::json TableProjectService::GetAIInsights() const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    return {
        {"ok", false},
        {"status", "unavailable"},
        {"error", "AI insights are unavailable: no validated reasoning provider is configured."},
        {"detail", "AI insights are unavailable: no validated reasoning provider is configured."},
        {"insights", nlohmann::json::array()},
        {"confidence", nullptr},
        {"confidence_status", "unavailable — no calibrated AI result"},
    };
}

} // namespace SZM::WebAPI
