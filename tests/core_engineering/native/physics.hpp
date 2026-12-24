#pragma once

#include "DigitalTwin/SensorTelemetry.hpp"
#include "Materials/MaterialDatabase.hpp"
#include "Simulation/SimulationEngine.hpp"
#include "WebAPI/TableProjectService.hpp"

#include <chrono>
#include <cmath>
#include <iostream>
#include <limits>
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
    const auto mid = engine.AddComponent("mesh", "MAT-STEEL-STRUCT", .01f, .01f);
    const auto* meshPart = engine.GetComponent(mid);
    expect(meshPart, "missing mesh component");
    SimulationEngine::Tet4MeshPayload mesh;
    mesh.nodes = {{0,0,0}, {1,0,0}, {0,1,0}, {0,0,1}};
    mesh.elements = {{{0,1,2,3}}};
    mesh.fixedNodeIds = {0,2,3};
    mesh.loads = {{1, {1000,0,0}}};
    auto ecsStress = [&] {
        return scene.GetComponent<SceneGraph::PhysicsStateComponent>(engine.GetEntityForComponent(mid)).stress;
    };
    auto waitForMesh = [&] {
        using namespace std::chrono_literals;
        const auto end = std::chrono::steady_clock::now() + 10s;
        while (!meshPart->feaResultAvailable && std::chrono::steady_clock::now() < end) {
            engine.Tick(.001);
            std::this_thread::sleep_for(2ms);
        }
        expect(meshPart->feaResultAvailable && meshPart->feaMeshSource == mesh.source, "missing result");
        engine.Tick(.001);
        expect(meshPart->stress == ecsStress(), "inconsistent solver views after Tick");
    };
    auto withdrawn = [&] {
        expect(!meshPart->feaResultAvailable && meshPart->feaNodePositions.empty() &&
               meshPart->feaTet4Elements.empty() && meshPart->feaSurfaceTriangles.empty() &&
               meshPart->nodalStressField.empty() && meshPart->nodalDisplacementField.empty() &&
               meshPart->feaSolver.empty() && meshPart->feaMeshSource.empty() &&
               meshPart->maxDisplacement == 0 && meshPart->stress == 0 && ecsStress() == 0,
               "stale simulation fields");
    };
    expect(engine.SubmitTet4Mesh(mid, mesh), "submit fixture");
    waitForMesh();
    const float before = meshPart->maxDisplacement;
    auto invalid = mesh;
    invalid.fixedNodeIds.clear();
    expect(!engine.SubmitTet4Mesh(mid, invalid) && meshPart->feaResultAvailable &&
           meshPart->maxDisplacement == before, "rejected edit damaged last result");
    mesh.loads.front().second.x = 2000;
    expect(engine.SubmitTet4Mesh(mid, mesh), "load change");
    withdrawn();
    mesh.loads.front().second.x = 500; // editing the caller's copy must not affect the worker
    waitForMesh();
    expect(before > 0 && std::abs(meshPart->maxDisplacement / before - 2) < 1e-5,
           "load scaling or immutable snapshot");
    mesh.loads.front().second.x = 2000;
    mesh.fixedNodeIds = {0,1,3};
    expect(engine.SubmitTet4Mesh(mid, mesh), "support change");
    withdrawn();
    // Change away and back before Tick. Equal final inputs cannot revive an old request.
    expect(engine.SetComponentGeometry(mid, .02f, .01f) && engine.SetComponentGeometry(mid, .01f, .01f),
           "geometry edits");
    mesh.fixedNodeIds = {0,2,3};
    mesh.source = "replacement";
    using namespace std::chrono_literals;
    const auto end = std::chrono::steady_clock::now() + 10s;
    while (!engine.SubmitTet4Mesh(mid, mesh)) {
        engine.Tick(.001);
        withdrawn();
        expect(std::chrono::steady_clock::now() < end, "stale job not reaped");
        std::this_thread::sleep_for(2ms);
    }
    waitForMesh();
    expect(engine.SetComponentMaterial(mid, "MAT-CU-C110"), "material edit");
    withdrawn();
    std::cout << "NAT-05 PASS remesh, load, support, revision and ECS consistency\n";
    engine.Shutdown();

    auto& telemetry = SensorTelemetry::GetInstance();
    telemetry.Initialize();
    expect(telemetry.CreateStream("ordered", "machine"), "telemetry fixture");
    telemetry.SetAlertThreshold("ordered", {"T", 285, 295, 280, 298});
    expect(!telemetry.CheckAlerts("ordered"), "missing measurement treated as zero");
    telemetry.PushData("ordered", "T", 20, 300);
    telemetry.PushData("ordered", "T", 10, 290);
    expect(telemetry.CheckAlerts("ordered"), "late point suppressed alarm");
    expect(telemetry.GetStatistics("ordered", "T", 5).count == 1, "time window regressed");
    telemetry.PushData("ordered", "T", 20, 292);
    telemetry.PushData("ordered", "T", 21, std::numeric_limits<double>::infinity());
    telemetry.PushData("ordered", "T", std::numeric_limits<double>::quiet_NaN(), 310);
    const auto plot = telemetry.QueryByTimeRange("ordered", 0, 20);
    expect(plot.size() == 3 && plot[0].timestamp == 10 && plot[1].value == 300 && plot[2].value == 292,
           "plot uses arrival order or unstable ties");
    expect(telemetry.GetStreams().at("ordered").history.front().timestamp == 20 &&
           telemetry.GetStatistics("ordered", "T").count == 3 &&
           telemetry.GetLatestValue("ordered", "T") == 292 && !telemetry.CheckAlerts("ordered"),
           "arrival history or equal time convention");
    std::cout << "NAT-04a PASS timestamps, statistical window and alert history\n";
    telemetry.Shutdown();
}

} // namespace SZM
