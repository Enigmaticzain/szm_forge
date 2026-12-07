/**
 * SZM Forge — Plan 06: EnTT ECS core test suite
 *
 * Covers the scene graph, component catalog, hierarchy safety, world
 * transforms, the system pipeline and the ECS structural/thermal solver.
 *
 * Build & run (no CMake required):
 *   ./scripts/test_ecs.sh
 *
 * Exit code 0 == every check passed.
 */

#include "Scene/Scene.hpp"
#include "Scene/SceneSystems.hpp"

#include <chrono>
#include <cmath>
#include <concepts>
#include <cstdint>
#include <iostream>
#include <iterator>
#include <string>
#include <vector>

using namespace SZM::SceneGraph;

namespace {

int g_Checks = 0;
int g_Failures = 0;
std::string g_CurrentSuite = "general";

void Suite(const std::string& name) {
    g_CurrentSuite = name;
    std::cout << "\n[SUITE] " << name << "\n";
}

void Check(bool condition, const char* expression, int line) {
    ++g_Checks;
    if (!condition) {
        ++g_Failures;
        std::cout << "  FAIL  " << g_CurrentSuite << ":" << line << "  " << expression << "\n";
    }
}

template <typename T>
concept Streamable = requires(std::ostream& stream, const T& value) { stream << value; };

template <typename A, typename B>
void CheckEq(const A& actual, const B& expected, const char* expression, int line) {
    ++g_Checks;
    if (!(actual == expected)) {
        ++g_Failures;
        std::cout << "  FAIL  " << g_CurrentSuite << ":" << line << "  " << expression;
        if constexpr (Streamable<A> && Streamable<B>) {
            std::cout << "  (actual=" << actual << ", expected=" << expected << ")";
        }
        std::cout << "\n";
    }
}

void CheckNear(double actual, double expected, double tolerance, const char* expression,
               int line) {
    ++g_Checks;
    if (std::fabs(actual - expected) > tolerance) {
        ++g_Failures;
        std::cout << "  FAIL  " << g_CurrentSuite << ":" << line << "  " << expression
                  << "  (actual=" << actual << ", expected=" << expected << ")\n";
    }
}

#define CHECK(expr) Check((expr), #expr, __LINE__)
#define CHECK_EQ(actual, expected) CheckEq((actual), (expected), #actual " == " #expected, __LINE__)
#define CHECK_NEAR(actual, expected, tol) \
    CheckNear((actual), (expected), (tol), #actual " ~= " #expected, __LINE__)

SZM::Geometry::Vector3 V3(double x, double y, double z) { return {x, y, z}; }

// ============================================================================
//  1. Entity lifecycle & indices
// ============================================================================

void TestEntityLifecycle() {
    Suite("entity lifecycle");

    Scene scene;
    CHECK_EQ(scene.GetStats().entityCount, 0u);
    CHECK_EQ(scene.GetEntities().size(), 0u);

    const Entity beam = scene.CreateEntity("Beam");
    const Entity plate = scene.CreateEntity("Plate");

    CHECK(scene.IsValid(beam));
    CHECK(scene.IsValid(plate));
    CHECK(beam != plate);
    CHECK_EQ(scene.GetStats().entityCount, 2u);
    CHECK_EQ(scene.GetName(beam), std::string("Beam"));
    CHECK_EQ(scene.FindByName("Plate"), plate);
    CHECK_EQ(scene.FindByName("missing"), NullEntity);

    const auto* identity = scene.TryGetComponent<IdComponent>(beam);
    CHECK(identity != nullptr);
    if (identity) {
        CHECK_EQ(identity->id, 1u);
        CHECK_EQ(scene.FindById(identity->id), beam);
    }

    CHECK(scene.HasComponent<TagComponent>(beam));
    CHECK(scene.HasComponent<TransformComponent>(beam));
    CHECK(scene.HasComponent<WorldTransformComponent>(beam));
    CHECK(scene.HasComponent<IdComponent>(beam));
    CHECK(scene.HasComponent<VisibilityComponent>(beam));

    scene.SetName(beam, "Main Beam");
    CHECK_EQ(scene.GetName(beam), std::string("Main Beam"));
    CHECK_EQ(scene.FindByName("Main Beam"), beam);
    CHECK_EQ(scene.FindByName("Beam"), NullEntity);

    const std::string usdPath = scene.GetUsdPath(beam);
    CHECK(usdPath.rfind("/Root/Main Beam_1", 0) == 0);

    scene.DestroyEntity(beam);
    CHECK(!scene.IsValid(beam));
    CHECK_EQ(scene.GetStats().entityCount, 1u);
    CHECK_EQ(scene.FindByName("Main Beam"), NullEntity);

    // Destroying a dead handle is a no-op.
    scene.DestroyEntity(beam);
    CHECK_EQ(scene.GetStats().entityCount, 1u);

    scene.Clear();
    CHECK_EQ(scene.GetStats().entityCount, 0u);
    CHECK_EQ(scene.GetRootEntities().size(), 0u);
}

// ============================================================================
//  2. Components & views
// ============================================================================

void TestComponentsAndViews() {
    Suite("components & views");

    Scene scene;
    const Entity e = scene.CreateEntity("Bracket");

    // Re-adding a component must replace, not assert (CreateEntity already
    // attached a TransformComponent).
    auto& transform = scene.AddComponent<TransformComponent>(e, TransformComponent{});
    transform.position = V3(1.0, 2.0, 3.0);
    CHECK_EQ(scene.GetComponent<TransformComponent>(e).position.y, 2.0);

    auto& mesh = scene.AddComponent<MeshComponent>(e, MeshComponent{});
    mesh.meshId = "mesh.bracket";
    mesh.area = 0.02f;
    mesh.thickness = 0.004f;

    CHECK(scene.HasComponent<MeshComponent>(e));
    CHECK_EQ(scene.View<MeshComponent>().size(), 1u);
    {
        auto both = scene.View<TagComponent, MeshComponent>();
        CHECK_EQ(static_cast<std::size_t>(std::distance(both.begin(), both.end())), 1u);
    }
    CHECK_EQ(scene.View<MaterialComponent>().size(), 0u);

    std::size_t visited = 0;
    scene.ForEach<MeshComponent>([&](Entity entity, MeshComponent& component) {
        ++visited;
        CHECK_EQ(entity, e);
        CHECK_EQ(component.meshId, std::string("mesh.bracket"));
    });
    CHECK_EQ(visited, 1u);

    scene.RemoveComponent<MeshComponent>(e);
    CHECK(!scene.HasComponent<MeshComponent>(e));
    CHECK_EQ(scene.View<MeshComponent>().size(), 0u);
}

// ============================================================================
//  3. Hierarchy
// ============================================================================

void TestHierarchy() {
    Suite("hierarchy");

    Scene scene;
    const Entity root = scene.CreateEntity("Root");
    const Entity arm = scene.CreateEntity("Arm");
    const Entity hand = scene.CreateEntity("Hand");
    const Entity finger = scene.CreateEntity("Finger");

    CHECK(scene.SetParent(arm, root));
    CHECK(scene.SetParent(hand, arm));
    CHECK(scene.SetParent(finger, hand));

    CHECK_EQ(scene.GetParent(arm), root);
    CHECK_EQ(scene.GetChildren(root).size(), 1u);
    CHECK_EQ(scene.GetChildren(arm).size(), 1u);
    CHECK_EQ(scene.GetDepth(finger), 3u);
    CHECK_EQ(scene.GetRootEntities().size(), 1u);
    CHECK(scene.IsAncestorOf(root, finger));
    CHECK(!scene.IsAncestorOf(finger, root));

    // Cycle guard: reparenting a parent under its own descendant must fail.
    CHECK(!scene.SetParent(root, finger));
    CHECK(!scene.SetParent(arm, arm));
    CHECK_EQ(scene.GetParent(root), NullEntity);

    // Reparenting moves the child between parent link lists.
    const Entity other = scene.CreateEntity("Other");
    CHECK(scene.SetParent(hand, other));
    CHECK_EQ(scene.GetChildren(arm).size(), 0u);
    CHECK_EQ(scene.GetChildren(other).size(), 1u);
    CHECK_EQ(scene.GetDepth(finger), 2u);

    // Detach.
    CHECK(scene.DetachFromParent(hand));
    CHECK_EQ(scene.GetParent(hand), NullEntity);
    CHECK_EQ(scene.GetChildren(other).size(), 0u);

    // Destroying a node removes the whole subtree.
    CHECK(scene.SetParent(hand, arm));
    CHECK(scene.SetParent(finger, hand));
    scene.DestroyEntity(arm);
    CHECK(!scene.IsValid(arm));
    CHECK(!scene.IsValid(hand));
    CHECK(!scene.IsValid(finger));
    CHECK(scene.IsValid(root));
    CHECK_EQ(scene.GetChildren(root).size(), 0u);
    CHECK_EQ(scene.GetStats().entityCount, 2u);
}

// ============================================================================
//  4. World transforms
// ============================================================================

void TestWorldTransforms() {
    Suite("world transforms");

    Scene scene;
    const Entity parent = scene.CreateEntity("Parent");
    const Entity child = scene.CreateEntity("Child");
    scene.SetParent(child, parent);

    scene.GetComponent<TransformComponent>(parent).position = V3(10.0, 0.0, 0.0);
    scene.GetComponent<TransformComponent>(child).position = V3(1.0, 0.0, 0.0);

    scene.UpdateWorldTransforms();
    const auto& childWorld = scene.GetWorldTransform(child);
    CHECK_NEAR(childWorld.position.x, 11.0, 1e-9);
    CHECK_NEAR(childWorld.position.y, 0.0, 1e-9);

    // 90° yaw on the parent rotates the child's offset onto +Y.
    scene.GetComponent<TransformComponent>(parent).rotation = V3(0.0, 0.0, 90.0);
    scene.UpdateWorldTransforms();
    const auto& rotated = scene.GetWorldTransform(child);
    CHECK_NEAR(rotated.position.x, 10.0, 1e-9);
    CHECK_NEAR(rotated.position.y, 1.0, 1e-9);

    // Parent scale multiplies the child's local offset.
    scene.GetComponent<TransformComponent>(parent).rotation = V3(0.0, 0.0, 0.0);
    scene.GetComponent<TransformComponent>(parent).scale = V3(2.0, 2.0, 2.0);
    scene.UpdateWorldTransforms();
    const auto& scaled = scene.GetWorldTransform(child);
    CHECK_NEAR(scaled.position.x, 12.0, 1e-9);

    // Three levels compose.
    const Entity grandChild = scene.CreateEntity("GrandChild");
    scene.SetParent(grandChild, child);
    scene.GetComponent<TransformComponent>(grandChild).position = V3(0.5, 0.0, 0.0);
    scene.UpdateWorldTransforms();
    CHECK_NEAR(scene.GetWorldTransform(grandChild).position.x, 13.0, 1e-9);
    CHECK_NEAR(scene.GetWorldTransform(grandChild).scale.x, 2.0, 1e-9);
}

// ============================================================================
//  5. Stats & introspection
// ============================================================================

void TestStatsAndIntrospection() {
    Suite("stats & introspection");

    Scene scene;
    const Entity assembly = scene.CreateEntity("Assembly");
    const Entity part = scene.CreateEntity("Part", assembly);
    scene.AddComponent<MeshComponent>(part);
    scene.AddComponent<MaterialComponent>(part);
    scene.AddComponent<PhysicsStateComponent>(part);

    const SceneStats stats = scene.GetStats();
    CHECK_EQ(stats.entityCount, 2u);
    CHECK_EQ(stats.rootEntityCount, 1u);
    CHECK_EQ(stats.nextEntityId, 3u);
    CHECK(stats.componentTypes >= 11u);
    CHECK(stats.componentInstances > 0u);
    CHECK(stats.componentBytes > 0u);

    std::size_t tagCount = 0;
    bool foundPhysics = false;
    for (const auto& component : stats.components) {
        if (component.name == "Tag") {
            tagCount = component.count;
        }
        if (component.name == "PhysicsState") {
            foundPhysics = true;
            CHECK_EQ(component.count, 1u);
            CHECK(component.totalBytes >= sizeof(PhysicsStateComponent));
        }
    }
    CHECK_EQ(tagCount, 2u);
    CHECK(foundPhysics);

    const EntityInfo info = scene.GetEntityInfo(part);
    CHECK_EQ(info.name, std::string("Part"));
    CHECK_EQ(info.parentHandle, static_cast<uint32_t>(assembly));
    CHECK(info.hasMesh);
    CHECK(info.hasMaterial);
    CHECK(info.hasPhysics);
    CHECK(info.visible);

    const auto infos = scene.GetEntityInfos();
    CHECK_EQ(infos.size(), 2u);
    CHECK_EQ(infos.front().name, std::string("Assembly"));
}

// ============================================================================
//  6. System pipeline
// ============================================================================

void TestSystemPipeline() {
    Suite("system pipeline");

    Scene scene;
    SystemScheduler scheduler;

    auto& hierarchy = scheduler.AddSystem<TransformHierarchySystem>();
    auto& structural = scheduler.AddSystem<StructuralThermalSystem>();
    (void)hierarchy;
    (void)structural;

    CHECK_EQ(scheduler.GetSystemCount(), 2u);
    CHECK(scheduler.FindSystem("TransformHierarchy") == &hierarchy);
    CHECK(scheduler.FindSystem("StructuralThermal") == &structural);
    CHECK(scheduler.FindSystem("Nope") == nullptr);

    const Entity e = scene.CreateEntity("Part");
    scheduler.Update(scene, 0.016f);
    scheduler.Update(scene, 0.016f);

    CHECK_EQ(scheduler.GetFrameIndex(), 2u);
    CHECK_EQ(hierarchy.GetRunCount(), 2u);
    CHECK_EQ(structural.GetRunCount(), 2u);

    const auto timings = scheduler.GetTimings();
    CHECK_EQ(timings.size(), 2u);
    CHECK_EQ(timings[0].name, std::string("TransformHierarchy"));
    CHECK_EQ(timings[1].name, std::string("StructuralThermal"));
    CHECK(timings[0].priority < timings[1].priority);
    CHECK(timings[0].lastDurationMs >= 0.0);

    // Disabling a system skips it but keeps it registered.
    CHECK(scheduler.SetSystemEnabled("StructuralThermal", false));
    scheduler.Update(scene, 0.016f);
    CHECK_EQ(structural.GetRunCount(), 2u);
    CHECK_EQ(hierarchy.GetRunCount(), 3u);

    CHECK(scheduler.SetSystemEnabled("StructuralThermal", true));
    scheduler.Update(scene, 0.016f);
    CHECK_EQ(structural.GetRunCount(), 3u);

    scheduler.ResetTimings();
    CHECK_EQ(hierarchy.GetRunCount(), 0u);
    CHECK_EQ(structural.GetRunCount(), 0u);

    CHECK(scheduler.RemoveSystem("TransformHierarchy"));
    CHECK_EQ(scheduler.GetSystemCount(), 1u);
    CHECK(!scheduler.RemoveSystem("TransformHierarchy"));
    CHECK(scene.IsValid(e));
}

// ============================================================================
//  7. Structural / thermal solver
// ============================================================================

void TestStructuralThermalSystem() {
    Suite("structural / thermal solver");

    Scene scene;
    SystemScheduler scheduler;
    auto& solver = scheduler.AddSystem<StructuralThermalSystem>();
    (void)solver;

    const Entity part = scene.CreateEntity("Loaded Part");
    scene.AddComponent<MeshComponent>(part, MeshComponent{"mesh", 0.01f, 0.01f});
    scene.AddComponent<MaterialComponent>(part, MaterialComponent{"MAT-STEEL-STRUCT", 7850.0f, 250e6f});

    auto& physics = scene.AddComponent<PhysicsStateComponent>(part, PhysicsStateComponent{});
    physics.appliedForce = 1000.0f; // 1 kN over 0.01 m²
    physics.temperature = 293.15f;

    scheduler.Update(scene, 1.0f);

    CHECK_NEAR(physics.stress, 100000.0f, 1e-3f);
    CHECK_NEAR(physics.stressRatio, 100000.0f / 250e6f, 1e-6f);
    CHECK_NEAR(physics.temperature, 293.15f, 1e-6f);
    CHECK(!physics.isDangerous);
    CHECK_EQ(solver.GetLastStepCount(), 1u);

    // Heating: dT = heat * dt / (mass * specificHeat)
    physics.heatInput = 10.0f;
    scheduler.Update(scene, 1.0f);
    const double mass = 0.01 * 0.01 * 7850.0;
    const double expectedDelta = 10.0 / (mass * 900.0);
    CHECK_NEAR(physics.temperature, 293.15 + expectedDelta, 1e-6);

    // Cooling with no heat input: T -= (T - ambient) * 0.1 * dt
    physics.heatInput = 0.0f;
    physics.temperature = 400.0f;
    scheduler.Update(scene, 1.0f);
    CHECK_NEAR(physics.temperature, 400.0 - (400.0 - 293.15) * 0.1, 1e-3);

    // Overload trips the danger flag. The utilization is NOT clamped: values
    // above 1.0 must remain observable (Plan 04 fail-visibly contract).
    physics.appliedForce = 3.0e6f;
    scheduler.Update(scene, 1.0f);
    CHECK_NEAR(physics.stressRatio, 1.2f, 1e-6f);
    CHECK(physics.isDangerous);
    CHECK_EQ(solver.GetDangerCount(), 1u);

    // Material change is picked up on the next step. Reset the (still hot)
    // temperature so this check is about stress only.
    scene.GetComponent<MaterialComponent>(part).yieldStrength = 5.0e6f;
    physics.appliedForce = 1000.0f;
    physics.temperature = 293.15f;
    scheduler.Update(scene, 1.0f);
    CHECK_NEAR(physics.stressRatio, 100000.0f / 5.0e6f, 1e-6f);
    CHECK(!physics.isDangerous);
}

// ============================================================================
//  8. Scale / throughput
// ============================================================================

void TestScale() {
    Suite("scale");

    constexpr std::size_t kEntities = 100000;

    Scene scene;
    SystemScheduler scheduler;
    scheduler.AddSystem<TransformHierarchySystem>();
    scheduler.AddSystem<StructuralThermalSystem>();

    const auto createStart = std::chrono::steady_clock::now();
    std::vector<Entity> entities;
    entities.reserve(kEntities);
    for (std::size_t i = 0; i < kEntities; ++i) {
        const Entity e = scene.CreateEntity("Entity_" + std::to_string(i));
        scene.AddComponent<MeshComponent>(e, MeshComponent{"mesh", 0.01f, 0.01f});
        scene.AddComponent<MaterialComponent>(e, MaterialComponent{});
        auto& physics = scene.AddComponent<PhysicsStateComponent>(e, PhysicsStateComponent{});
        physics.appliedForce = static_cast<float>(i % 1000);
        entities.push_back(e);
    }
    const auto createEnd = std::chrono::steady_clock::now();

    const double createMs =
        std::chrono::duration<double, std::milli>(createEnd - createStart).count();

    const auto tickStart = std::chrono::steady_clock::now();
    scheduler.Update(scene, 0.016f);
    const auto tickEnd = std::chrono::steady_clock::now();
    const double tickMs = std::chrono::duration<double, std::milli>(tickEnd - tickStart).count();

    CHECK_EQ(scene.GetStats().entityCount, kEntities);
    CHECK_EQ(scene.View<PhysicsStateComponent>().size(), kEntities);

    // Parent every entity under the first one and recompute transforms.
    const auto parentStart = std::chrono::steady_clock::now();
    for (std::size_t i = 1; i < 256 && i < entities.size(); ++i) {
        scene.SetParent(entities[i], entities[0]);
    }
    const auto parentEnd = std::chrono::steady_clock::now();
    const double parentMs =
        std::chrono::duration<double, std::milli>(parentEnd - parentStart).count();

    std::cout << "  entities=" << kEntities << "  create=" << createMs << " ms ("
              << (kEntities / (createMs / 1000.0) / 1e6) << " M entities/s)"
              << "  tick=" << tickMs << " ms"
              << "  reparent(255)=" << parentMs << " ms\n";

    // Very generous ceilings — the point is to catch accidental O(n²) paths.
    CHECK(createMs < 10000.0);
    CHECK(tickMs < 5000.0);

    // Spot-check the solver on a sample entity.
    const auto* sample = scene.TryGetComponent<PhysicsStateComponent>(entities[500]);
    CHECK(sample != nullptr);
    if (sample) {
        CHECK_NEAR(sample->temperature, 293.15, 1e-3);
    }
}

} // namespace

int main() {
    std::cout << "SZM Forge — ECS core test suite (Plan 06)\n";
    std::cout << "EnTT " << ENTT_VERSION_MAJOR << "." << ENTT_VERSION_MINOR << "."
              << ENTT_VERSION_PATCH << " / C++20\n";

    TestEntityLifecycle();
    TestComponentsAndViews();
    TestHierarchy();
    TestWorldTransforms();
    TestStatsAndIntrospection();
    TestSystemPipeline();
    TestStructuralThermalSystem();
    TestScale();

    std::cout << "\n----------------------------------------------\n";
    std::cout << "Checks: " << g_Checks << "   Failures: " << g_Failures << "\n";
    std::cout << (g_Failures == 0 ? "RESULT: PASS\n" : "RESULT: FAIL\n");
    return g_Failures == 0 ? 0 : 1;
}
