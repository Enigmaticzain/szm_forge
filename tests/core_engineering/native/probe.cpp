// Run on a fresh synthetic fixture. Exit 1 for product defects, 2 for setup failures.
#include "DigitalTwin/SensorTelemetry.hpp"
#include "Simulation/SimulationEngine.hpp"
#include "Workshop3D/WorkshopSceneSync.hpp"
#include "physics.hpp"
#include <chrono>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <thread>

using namespace SZM;

namespace {
int failures = 0;

void require(bool ok, const char* what) {
    if (!ok) throw std::runtime_error(what);
}

void check(const char* id, bool ok, const char* description) {
    std::cout << id << (ok ? " PASS " : " FAIL ") << description << '\n';
    if (!ok) ++failures;
}

void workshop(const std::string& dir) {
    Workshop3D::PartLibrary library;
    auto part = library.CreatePart("plate");
    part->GetVertices() = {{0,0,0}, {0.01,0,0}, {0,0.01,0}};
    part->GetIndices() = {0,1,2};
    auto assembly = std::make_shared<Workshop3D::Assembly>("pair");
    const auto a = assembly->AddInstance(part);
    const auto b = assembly->AddInstance(part);
    assembly->AddConstraint(a, b, "fixed");

    SceneGraph::Scene scene;
    Workshop3D::WorkshopSceneSync sync;
    auto x = [&](auto id) {
        return scene.GetComponent<SceneGraph::MeshComponent>(sync.EntityFor(id)).vertices.at(1).x;
    };
    sync.Sync(scene, assembly);
    require(x(a) == 0.01 && x(b) == 0.01, "initial mesh");
    const auto left = sync.EntityFor(a), right = sync.EntityFor(b);
    auto& vertices = part->GetVertices();
    vertices[1].x = 0.02;
    sync.Sync(scene, assembly);
    check("NAT-01", x(a) == 0.02 && x(b) == 0.02, "same Part, new vertices in both ECS instances");
    std::cout << "scene_x_m=" << x(a) << ',' << x(b) << '\n';
    require(sync.EntityFor(a) == left && sync.EntityFor(b) == right && part->GetBBoxMax().x == 0.02,
            "geometry update replaced occurrence handles or retained stale bounds");
    part->GetIndices() = {0,2,1};
    part->GetNormals() = {{0,0,-1}, {0,0,-1}, {0,0,-1}};
    sync.Sync(scene, assembly);
    const auto& mesh = scene.GetComponent<SceneGraph::MeshComponent>(right);
    require(mesh.indices.at(1) == 2 && mesh.normals.at(0).z == -1, "topology and normals");
    vertices[1].x = 0.03;
    sync.Sync(scene, assembly);
    require(x(a) == 0.03 && x(b) == 0.03, "retained vector reference");
    vertices[1].x = 0.02;
    sync.Clear(scene);
    sync.Sync(scene, assembly);
    require(x(a) == 0.02 && x(b) == 0.02, "clear/rebuild mesh");

    const auto path = dir + "/pair.txt";
    require(library.SaveLibrary(dir) && assembly->SaveToJSON(path, library), "save assembly");
    Workshop3D::Assembly reopened("copy");
    require(reopened.LoadFromJSON(path, library) && reopened.GetInstanceCount() == 2, "warm read");
    Workshop3D::PartLibrary fresh;
    require(fresh.LoadLibrary(dir) && fresh.GetPartByName("plate"), "read library");
    require(reopened.LoadFromJSON(path, fresh), "cold read");
    check("NAT-02", fresh.GetPart(part->GetID()) && reopened.GetInstance(a) && reopened.GetInstance(b)
          && reopened.GetConstraints().size() == 1, "cold read resolves both constrained endpoints");
    std::cout << "reloaded_instances=" << reopened.GetInstanceCount()
              << " constraints=" << reopened.GetConstraints().size() << '\n';

    require(!assembly->AddConstraint(a, a, "self") && !assembly->AddConstraint(a, b, "fixed") &&
            !assembly->AddConstraint(99, b, "bad") && !assembly->AddConstraint(b, 99, "bad") &&
            assembly->GetConstraints().size() == 1, "invalid joint changed assembly");
    require(assembly->RemoveInstance(b) && assembly->GetConstraints().empty(), "remove endpoint");
    check("NAT-03", assembly->GetInstance(a)->GetConstraints().empty(), "no local dangling constraint");
    const auto c = assembly->AddInstance(part);
    const auto d = assembly->AddInstance(part);
    require(assembly->AddConstraint(a, c, "hinge") && assembly->AddConstraint(d, c, "fixed") &&
            assembly->RemoveInstance(d) && assembly->GetConstraints().size() == 1 &&
            assembly->GetInstance(a)->GetConstraints().at(0).first == c, "unrelated edge lost");
}

void nestedFrames() {
    SceneGraph::Scene scene;
    const auto base = scene.CreateEntity("base");
    const auto arm = scene.CreateEntity("arm", base);
    const auto tip = scene.CreateEntity("tip", arm);
    scene.GetComponent<SceneGraph::TransformComponent>(tip).position = {1,0,0};
    scene.GetComponent<SceneGraph::TransformComponent>(arm).rotation = {0,90,0};
    scene.UpdateWorldTransforms();
    require(std::abs(scene.GetWorldTransform(tip).position.z + 1) < 1e-12, "single rotation");
    scene.GetComponent<SceneGraph::TransformComponent>(base).rotation = {90,0,0};
    scene.UpdateWorldTransforms();
    const auto p = scene.GetWorldTransform(tip).position;
    // Child Ry(+90) sends +X to -Z. Parent Rx(+90) sends -Z to +Y.
    check("NAT-07", std::abs(p.x) < 1e-12 && std::abs(p.y - 1) < 1e-12 && std::abs(p.z) < 1e-12,
          "nested rotation uses parent times child");
    // Parent nonuniform scale acts after child rotation, including on mesh points.
    auto& root = scene.GetComponent<SceneGraph::TransformComponent>(base);
    root.scale = {2,3,4};
    root.position = {10,20,30};
    scene.UpdateWorldTransforms();
    const auto& frame = scene.GetWorldTransform(arm);
    const auto vertex = frame.TransformPoint({1,1,0});
    require(std::abs(vertex.x-10) < 1e-12 && std::abs(vertex.y-24) < 1e-12 &&
            std::abs(vertex.z-33) < 1e-12 &&
            std::abs(scene.GetWorldTransform(tip).position.y-24) < 1e-12, "nested scaled point");
    std::cout << "tip_m=" << p.x << ',' << p.y << ',' << p.z << '\n';
}

void telemetry(const std::string& dir) {
    auto& t = SensorTelemetry::GetInstance();
    t.Initialize();
    require(t.LoadFromDisk(dir + "/preview.json") && t.SaveToDisk(dir + "/replay.json"),
            "native preview read/write");
    t.Shutdown();
    t.Initialize();
    require(t.CreateStream("s", "asset-1"), "create stream");
    t.PushData("s", "T", 20, 300);
    t.PushData("s", "T", 10, 290);
    check("NAT-04a", t.GetLatestValue("s", "T") == 300, "event time wins over arrival order");
    std::cout << "latest=" << t.GetLatestValue("s", "T") << '\n';
    const auto path = dir + "/sensor.json";
    const auto payload = t.ExportToJSON("s");
    require(t.SaveToDisk(path) && t.DeleteStream("s") && t.LoadFromDisk(path)
            && t.GetStatistics("s", "T").count == 2, "disk data round trip");
    require(t.DeleteStream("s"), "clear stream");
    check("NAT-04b", t.ImportFromJSON(payload) && t.GetStatistics("s", "T").count == 2,
          "panel JSON round trip restores both observations");
    std::cout << "panel_count=" << t.GetStatistics("s", "T").count << '\n';
    t.Shutdown();
    t.Initialize();
    require(t.CreateStream("s", "asset-1"), "recreate stream");
    t.ImportFromJSON(R"({"streamId":"s","assetUUID":"asset-2","data":[{"sensorType":"T","timestamp":21,"value":301}]})");
    check("NAT-04c", t.GetStatistics("s", "T").count == 0, "stream rejects a different asset");
    t.Shutdown();
}

void simulation() {
    auto& engine = SimulationEngine::GetInstance();
    engine.Init();
    const auto id = engine.AddComponent("tet", "MAT-STEEL-STRUCT", 0.01f, 0.01f);
    auto* part = engine.GetComponent(id);
    require(part && !engine.SetComponentMaterial(id, "unknown"), "unknown material setter");
    SimulationEngine::Tet4MeshPayload m;
    m.nodes = {{0,0,0}, {1,0,0}, {0,1,0}, {0,0,1}};
    m.elements = {{{0,1,2,3}}};
    m.fixedNodeIds = {0,2,3};
    m.loads = {{1, {1000,0,0}}};
    auto awaitMesh = [&](double x) {
        using namespace std::chrono_literals;
        const auto end = std::chrono::steady_clock::now() + 10s;
        do {
            engine.Tick(0.001);
            if (part->feaResultAvailable && part->feaNodePositions.at(1).x == x) return;
            std::this_thread::sleep_for(2ms);
        } while (std::chrono::steady_clock::now() < end);
        throw std::runtime_error("mesh timeout");
    };
    require(engine.SubmitTet4Mesh(id, m), "first solve");
    awaitMesh(1);
    m.nodes[1].x = 2;
    require(engine.SubmitTet4Mesh(id, m), "second solve");
    check("NAT-05", !part->feaResultAvailable, "old mesh withdrawn before next Tick");
    awaitMesh(2);

    const auto bad = engine.AddComponent("bad", "unknown", 0.01f, 0.01f);
    const auto* missing = engine.GetComponent(bad);
    check("NAT-06", !missing || missing->materialId.empty(), "unknown material never becomes steel");
    if (missing) std::cout << "resolved_material=" << missing->materialId << '\n';
    engine.Shutdown();
}
} // namespace

int main(int argc, char** argv) try {
    if (argc != 2) return 2;
    workshop(argv[1]);
    telemetry(argv[1]);
    simulation();
    nestedFrames();
    verifyPhysics(argv[1]);
    std::cout << "Failed product expectations: " << failures << '\n';
    return failures ? 1 : 0;
} catch (const std::exception& error) {
    std::cerr << "Fixture failure: " << error.what() << '\n';
    return 2;
}
