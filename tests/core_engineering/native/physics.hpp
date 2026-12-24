#pragma once

#include "DigitalTwin/SensorTelemetry.hpp"
#include "Materials/MaterialDatabase.hpp"
#include "Simulation/SimulationEngine.hpp"
#include "WebAPI/TableProjectService.hpp"

#include <chrono>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <thread>

namespace SZM {

inline void verifyPhysics(const std::string& dir) {
    const auto expect = [](bool ok, const char* reason) {
        if (!ok) throw std::runtime_error(reason);
    };
    auto& engine = SimulationEngine::GetInstance();
    engine.Init();
    engine.ClearAllComponents();
    const auto id = engine.AddComponent("explicit", "MAT-AL-6061-T6", 0.01f, 0.01f);
    const auto* comp = engine.GetComponent(id);
    expect(comp && comp->materialId == "MAT-AL-6061-T6" && comp->density == 2700.0f &&
           comp->youngsModulus == 68.9e9f && comp->yieldStrength == 276e6f, "material SI conversion");
    const auto entity = engine.GetEntityForComponent(id);
    const auto& scene = *engine.GetScene();
    expect(scene.GetComponent<SceneGraph::MaterialComponent>(entity).materialId == comp->materialId,
           "material absent in ECS");
    Materials::IMaterial missingYield("synthetic", "missing yield", 10, .25, 0, 20, 1000);
    expect(Materials::MaterialDatabase::GetInstance().AddCustomMaterial(missingYield), "register fixture");
    for (const auto& material : {"", "unknown", "synthetic"}) {
        expect(engine.AddComponent("invalid", material, 0.01f, 0.01f) == 0, "invalid material accepted");
        expect(!engine.SetComponentMaterial(id, material), "invalid material edit");
    }
    expect(engine.AddComponent("invalid", "MAT-STEEL-STRUCT", -1, 1) == 0, "invalid geometry accepted");
    expect(engine.GetComponents().size() == 1 && comp->materialId == "MAT-AL-6061-T6" &&
           engine.GetEntityForComponent(id + 1) == SceneGraph::NullEntity, "rejection left a component");
    auto& service = WebAPI::TableProjectService::GetInstance();
    expect(!service.CreateTable("unknown", 5).at("ok").get<bool>() && engine.GetComponent(id) == comp,
           "rejected table replaced previous design");
    engine.SetPaused(true); // Check project assembly without dispatching a network solver.
    const auto table = service.CreateTable("MAT-CU-C110", 5);
    engine.SetPaused(false);
    expect(table.at("ok").get<bool>() && table.at("parts").size() == 5 &&
           engine.GetComponents().size() == 5, "valid table creation");
    for (const auto& part : engine.GetComponents()) {
        expect(part->materialId == "MAT-CU-C110", "table used wrong material");
    }
    expect(!service.CreateFurniture("ladder", "", 10).at("ok").get<bool>() &&
           engine.GetComponents().size() == 5, "invalid ladder replaced table");
    std::cout << "NAT-06 PASS explicit material, SI, ECS and table preservation\n";
    engine.ClearAllComponents();
    engine.Shutdown();
}

} // namespace SZM
