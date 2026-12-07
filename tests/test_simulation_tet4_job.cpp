// SimulationEngine::SubmitTet4Mesh integration test.
//
// Exercises the real dispatch path used by CAD-backed components: an external
// Tet4 mesh is solved by the validated LinearStaticSolver on a worker thread,
// then marshalled into the component/viewport fields by Tick().

#include "Simulation/SimulationEngine.hpp"

#include <chrono>
#include <cmath>
#include <iostream>
#include <string>
#include <thread>

namespace {

int Fail(const std::string& message) {
    std::cerr << "FAIL: " << message << '\n';
    return 1;
}

SZM::SimulationEngine::Tet4MeshPayload UnitTetPayload() {
    SZM::SimulationEngine::Tet4MeshPayload payload;
    payload.nodes = {
        SZM::Geometry::Vector3(0.0, 0.0, 0.0),
        SZM::Geometry::Vector3(1.0, 0.0, 0.0),
        SZM::Geometry::Vector3(0.0, 1.0, 0.0),
        SZM::Geometry::Vector3(0.0, 0.0, 1.0),
    };
    payload.elements = {{{0, 1, 2, 3}}};
    payload.fixedNodeIds = {0, 2, 3};
    payload.loads = {{1, SZM::Geometry::Vector3(1000.0, 0.0, 0.0)}};
    payload.source = "client_mesh";
    return payload;
}

bool WaitForResult(SZM::SimulationEngine& engine, uint32_t componentId, double timeoutSeconds) {
    const auto deadline = std::chrono::steady_clock::now() +
                          std::chrono::duration<double>(timeoutSeconds);
    while (std::chrono::steady_clock::now() < deadline) {
        const auto* component = engine.GetComponent(componentId);
        if (component && component->feaResultAvailable) {
            return true;
        }
        engine.Tick(0.001);
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    return false;
}

} // namespace

int main() {
    auto& engine = SZM::SimulationEngine::GetInstance();
    engine.Init();
    engine.ClearAllComponents();

    const uint32_t id = engine.AddComponent("cad_bracket", "MAT-STEEL-STRUCT", 0.01f, 0.01f);
    auto* component = engine.GetComponent(id);
    if (!component) {
        return Fail("component was not created");
    }
    // Force a utilization above 1.0 to prove the ratio is not clamped.
    component->yieldStrength = 1.0e3f;

    const auto payload = UnitTetPayload();
    if (!engine.SubmitTet4Mesh(id, payload)) {
        return Fail("valid Tet4 mesh was rejected");
    }

    // A second submission while the first job is in flight must be refused.
    if (engine.SubmitTet4Mesh(id, payload)) {
        return Fail("concurrent duplicate submission was accepted");
    }

    if (!WaitForResult(engine, id, 10.0)) {
        return Fail("solver result did not arrive within 10 s");
    }

    component = engine.GetComponent(id);
    if (component->feaSolver != "SZM.Tet4.LinearStatic") {
        return Fail("unexpected solver label: " + component->feaSolver);
    }
    if (component->feaMeshSource != "client_mesh") {
        return Fail("mesh provenance was not propagated");
    }
    if (component->feaNodePositions.size() != payload.nodes.size()) {
        return Fail("nodal position field is misaligned");
    }
    if (component->nodalStressField.size() != payload.nodes.size() ||
        component->nodalDisplacementField.size() != payload.nodes.size()) {
        return Fail("nodal result fields are misaligned");
    }
    if (component->feaTet4Elements.size() != payload.elements.size()) {
        return Fail("element topology was not published");
    }
    if (!(component->stress > 0.0f) || !std::isfinite(component->stress)) {
        return Fail("peak stress is not a finite positive value");
    }
    if (!(component->maxDisplacement > 0.0f) || !std::isfinite(component->maxDisplacement)) {
        return Fail("max displacement is not a finite positive value");
    }
    if (component->stressRatio <= 1.0f) {
        return Fail("utilization above yield was clamped (Plan 04 forbids this): stress=" +
                    std::to_string(component->stress) + " Pa, yield=" +
                    std::to_string(component->yieldStrength) + " Pa, ratio=" +
                    std::to_string(component->stressRatio));
    }
    if (!component->isDangerous) {
        return Fail("yielding component was not flagged dangerous");
    }
    if (component->nodalDisplacementField[1].x <= 0.0) {
        return Fail("loaded node did not displace in the load direction");
    }

    // Invalid meshes must fail closed and must not leave the component in a
    // half-solved state or block later submissions.
    const uint32_t badId = engine.AddComponent("bad_mesh", "MAT-STEEL-STRUCT", 0.01f, 0.01f);
    auto bad = UnitTetPayload();
    bad.elements = {{{0, 1, 2, 99}}};
    if (engine.SubmitTet4Mesh(badId, bad)) {
        return Fail("out-of-range element index was accepted");
    }
    bad = UnitTetPayload();
    bad.nodes[1] = SZM::Geometry::Vector3(std::nan(""), 0.0, 0.0);
    if (engine.SubmitTet4Mesh(badId, bad)) {
        return Fail("non-finite node was accepted");
    }
    bad = UnitTetPayload();
    bad.fixedNodeIds.clear();
    if (engine.SubmitTet4Mesh(badId, bad)) {
        return Fail("unconstrained mesh was accepted");
    }
    bad = UnitTetPayload();
    bad.elements.clear();
    if (engine.SubmitTet4Mesh(badId, bad)) {
        return Fail("empty mesh was accepted");
    }

    // Degenerate (coplanar) tetrahedron: the solver must reject it, and the
    // claim on the input signature must be released.
    const uint32_t degenerateId = engine.AddComponent("degenerate", "MAT-STEEL-STRUCT", 0.01f, 0.01f);
    auto degenerate = UnitTetPayload();
    degenerate.nodes[3] = SZM::Geometry::Vector3(0.0, 1.0, 0.0);
    if (!engine.SubmitTet4Mesh(degenerateId, degenerate)) {
        return Fail("degenerate payload was rejected before the solver (expected async rejection)");
    }
    for (int i = 0; i < 500; ++i) {
        engine.Tick(0.001);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        if (!engine.GetComponent(degenerateId)->feaResultAvailable) {
            continue;
        }
        return Fail("degenerate mesh produced a published result");
    }
    if (engine.GetComponent(degenerateId)->feaResultAvailable) {
        return Fail("degenerate mesh produced a published result");
    }
    // The worker thread is reaped by Tick(); let it drain before resubmitting.
    for (int i = 0; i < 20; ++i) {
        engine.Tick(0.001);
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    if (!engine.SubmitTet4Mesh(degenerateId, UnitTetPayload())) {
        return Fail("engine refused a valid mesh after a failed solve");
    }

    std::cout << "peak_stress_pa=" << component->stress
              << " max_displacement_m=" << component->maxDisplacement
              << " stress_ratio=" << component->stressRatio
              << " nodes=" << component->feaNodePositions.size()
              << " elements=" << component->feaTet4Elements.size() << '\n';
    std::cout << "SimulationEngine Tet4 mesh dispatch test passed.\n";

    engine.Shutdown();
    return 0;
}
