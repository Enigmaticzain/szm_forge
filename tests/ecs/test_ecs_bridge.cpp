/**
 * SZM Forge — Plan 06: SimulationEngine <-> EnTT bridge test
 *
 * Verifies that legacy `SimulationComponent` instances and ECS entities stay
 * in lockstep: creation, material/geometry sync, per-tick physics results,
 * removal and clearing.
 *
 * Built and run by ./scripts/test_ecs.sh (needs httplib + nlohmann/json).
 */

#include "Scene/Scene.hpp"
#include "Scene/SceneSystems.hpp"
#include "Simulation/SimulationEngine.hpp"

#include <cmath>
#include <iostream>
#include <string>

using namespace SZM;
using namespace SZM::SceneGraph;

namespace {

int g_Checks = 0;
int g_Failures = 0;

void Check(bool condition, const char* expression, int line) {
    ++g_Checks;
    if (!condition) {
        ++g_Failures;
        std::cout << "  FAIL  line " << line << "  " << expression << "\n";
    }
}

void CheckNear(double actual, double expected, double tolerance, const char* expression,
               int line) {
    ++g_Checks;
    if (std::fabs(actual - expected) > tolerance) {
        ++g_Failures;
        std::cout << "  FAIL  line " << line << "  " << expression << "  (actual=" << actual
                  << ", expected=" << expected << ")\n";
    }
}

#define CHECK(expr) Check((expr), #expr, __LINE__)
#define CHECK_NEAR(actual, expected, tol) \
    CheckNear((actual), (expected), (tol), #actual " ~= " #expected, __LINE__)

} // namespace

int main() {
    std::cout << "SZM Forge — SimulationEngine/EnTT bridge test (Plan 06)\n";

    auto& engine = SimulationEngine::GetInstance();
    engine.Init();
    engine.ClearAllComponents();

    Scene* scene = engine.GetScene();
    CHECK(scene != nullptr);
    CHECK(engine.GetEcsScheduler() != nullptr);

    if (!scene || !engine.GetEcsScheduler()) {
        return 1;
    }

    CHECK(scene->GetStats().entityCount == 0u);

    // ----------------------------------------------------------------
    //  Creation mirrors components into entities
    // ----------------------------------------------------------------
    const uint32_t steelId = engine.AddComponent("Steel Beam", "MAT-STEEL-STRUCT", 0.01f, 0.01f);
    const uint32_t aluId = engine.AddComponent("Alu Plate", "MAT-AL-6061-T6", 0.02f, 0.005f);

    CHECK(scene->GetStats().entityCount == 2u);

    const Entity steelEntity = engine.GetEntityForComponent(steelId);
    CHECK(scene->IsValid(steelEntity));

    if (scene->IsValid(steelEntity)) {
        const auto* tag = scene->TryGetComponent<TagComponent>(steelEntity);
        CHECK(tag != nullptr);
        if (tag) {
            CHECK(tag->name == std::string("Steel Beam"));
        }

        const auto* mesh = scene->TryGetComponent<MeshComponent>(steelEntity);
        CHECK(mesh != nullptr);
        if (mesh) {
            CHECK_NEAR(mesh->area, 0.01, 1e-9);
            CHECK_NEAR(mesh->thickness, 0.01, 1e-9);
        }

        const auto* material = scene->TryGetComponent<MaterialComponent>(steelEntity);
        CHECK(material != nullptr);
        if (material) {
            CHECK(material->materialId == std::string("MAT-STEEL-STRUCT"));
            CHECK_NEAR(material->density, 7850.0, 1e-6);
        }

        const auto* link = scene->TryGetComponent<SimulationLinkComponent>(steelEntity);
        CHECK(link != nullptr);
        if (link) {
            CHECK(link->componentId == steelId);
        }
    }

    // Material selection is reflected in the ECS material component.
    if (scene->IsValid(engine.GetEntityForComponent(aluId))) {
        const auto* aluMaterial = scene->TryGetComponent<MaterialComponent>(
            engine.GetEntityForComponent(aluId));
        CHECK(aluMaterial != nullptr);
        if (aluMaterial) {
            CHECK_NEAR(aluMaterial->density, 2700.0, 1e-6);
        }
    }

    // ----------------------------------------------------------------
    //  Tick: ECS computes, legacy component mirrors the result
    // ----------------------------------------------------------------
    engine.SetForce(steelId, 1000.0f);
    engine.Tick(1.0);

    auto* steel = engine.GetComponent(steelId);
    CHECK(steel != nullptr);
    if (steel) {
        CHECK_NEAR(steel->stress, 100000.0, 1.0);
        CHECK_NEAR(steel->stressRatio, 100000.0 / steel->yieldStrength, 1e-6);
        CHECK(!steel->isDangerous);

        const auto* physics = scene->TryGetComponent<PhysicsStateComponent>(steelEntity);
        CHECK(physics != nullptr);
        if (physics) {
            CHECK_NEAR(physics->stress, steel->stress, 1e-6);
            CHECK_NEAR(physics->temperature, steel->temperature, 1e-6);
        }
    }

    // Heating followed by passive cooling, still mirrored both ways.
    engine.SetHeatInput(steelId, 25.0f);
    engine.Tick(1.0);
    if (steel) {
        CHECK(steel->temperature > 293.15f);
    }

    const float hotTemperature = steel ? steel->temperature : 0.0f;
    engine.SetHeatInput(steelId, 0.0f);
    engine.Tick(1.0);
    if (steel) {
        CHECK(steel->temperature < hotTemperature);
        CHECK(steel->temperature > 293.15f);
    }

    // Overload trips danger on both sides.
    engine.SetForce(steelId, 5.0e6f);
    engine.Tick(1.0);
    if (steel) {
        CHECK(steel->isDangerous);
        CHECK(steel->stressRatio >= 0.99f);
        const auto* physics = scene->TryGetComponent<PhysicsStateComponent>(steelEntity);
        CHECK(physics != nullptr);
        if (physics) {
            CHECK(physics->isDangerous);
        }
    }

    // ----------------------------------------------------------------
    //  System telemetry
    // ----------------------------------------------------------------
    auto* hierarchy = engine.GetEcsScheduler()->FindSystem("TransformHierarchy");
    auto* solver = engine.GetEcsScheduler()->FindSystem("StructuralThermal");
    CHECK(hierarchy != nullptr);
    CHECK(solver != nullptr);
    if (hierarchy && solver) {
        CHECK(hierarchy->GetRunCount() >= 3u);
        CHECK(solver->GetRunCount() >= 3u);
        CHECK(hierarchy->GetLastDurationMs() >= 0.0);
    }

    const auto timings = engine.GetEcsScheduler()->GetTimings();
    CHECK(timings.size() == 2u);

    auto* structural = dynamic_cast<StructuralThermalSystem*>(solver);
    CHECK(structural != nullptr);
    if (structural) {
        CHECK(structural->GetLastStepCount() >= 1u);
        CHECK(structural->GetDangerCount() >= 1u);
    }

    // ----------------------------------------------------------------
    //  Removal keeps scene and legacy list in sync
    // ----------------------------------------------------------------
    engine.RemoveComponent(aluId);
    CHECK(engine.GetComponent(aluId) == nullptr);
    CHECK(!scene->IsValid(engine.GetEntityForComponent(aluId)));
    CHECK(scene->GetStats().entityCount == 1u);

    engine.ClearAllComponents();
    CHECK(scene->GetStats().entityCount == 0u);
    CHECK(engine.GetComponents().empty());

    engine.Shutdown();

    std::cout << "Checks: " << g_Checks << "   Failures: " << g_Failures << "\n";
    std::cout << (g_Failures == 0 ? "RESULT: PASS\n" : "RESULT: FAIL\n");
    return g_Failures == 0 ? 0 : 1;
}
