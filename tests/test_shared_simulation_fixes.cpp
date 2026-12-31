#include <cmath>
#include <cstdlib>
#include <iostream>

#include "Electrical/CircuitSolver.hpp"
#include "Materials/MaterialDatabase.hpp"
#include "Simulation/CouplingManager.hpp"
#include "Simulation/SimulationComponent.hpp"
#include "WebAPI/StructuralSolveService.hpp"
#include "WebAPI/SimulationServer.hpp"

#include <chrono>
#include <thread>

#define SZM_CHECK(cond)                                                     \
    do {                                                                    \
        if (!(cond)) {                                                      \
            std::cerr << "Check failed at " << __FILE__ << ":" << __LINE__  \
                      << " -> " << #cond << "\n";                           \
            return 1;                                                       \
        }                                                                   \
    } while (0)

int main() {
    auto& matDb = SZM::Materials::MaterialDatabase::GetInstance();
    matDb.LoadBuiltinMaterials();

    // 1. CouplingManager: exact E * alpha * |deltaT| without demo 0.01 scale and non-overshooting cooling.
    {
        SZM::CouplingManager coupling;
        coupling.Initialize();

        SZM::SimulationComponent steel;
        steel.materialId = "MAT-STEEL-STRUCT";
        steel.youngsModulus = 200e9f;
        steel.area = 0.01f;
        steel.thickness = 0.01f;
        steel.density = 7850.0f;
        steel.temperature = 313.15f; // deltaT = +20 K
        steel.stress = 10e6f;        // 10 MPa mechanical baseline

        coupling.RegisterComponent(&steel);
        coupling.PreStepCoupling(0.016);

        // Expected constrained thermal stress = 200e9 * 1.2e-5 * 20 = 48 MPa (no 0.01 scale).
        const float expectedThermal = 200e9f * 1.2e-5f * 20.0f;
        SZM_CHECK(std::abs(steel.stress - (10e6f + expectedThermal)) < 1e4f);

        // Re-running at identical temperature must not double-count thermal stress.
        coupling.PreStepCoupling(0.016);
        SZM_CHECK(std::abs(steel.stress - (10e6f + expectedThermal)) < 1e4f);

        // Large dt cooling must clamp at ambient 293.15 K rather than undershooting.
        steel.heatInput = 0.0f;
        coupling.PostStepCoupling(100000.0);
        SZM_CHECK(std::abs(steel.temperature - 293.15f) < 1e-4f);

        // Unknown/unconfigured CTE must not fabricate hardcoded steel CTE.
        SZM::SimulationComponent unknown;
        unknown.materialId = "UNKNOWN-MATERIAL";
        unknown.youngsModulus = 100e9f;
        unknown.temperature = 350.0f;
        unknown.stress = 5e6f;
        coupling.RegisterComponent(&unknown);
        coupling.PreStepCoupling(0.016);
        SZM_CHECK(std::abs(unknown.stress - 5e6f) < 1e-3f);

        coupling.Shutdown();
    }

    // 2. CircuitSolver: MNASolver DC voltage divider + fail-closed reactive + no fake R_thermal=50.
    {
        auto& cs = SZM::Electrical::CircuitSolver::GetInstance();
        cs.Init();

        const uint32_t nGnd = cs.AddNode("GND");
        const uint32_t nVin = cs.AddNode("VIN");
        const uint32_t nMid = cs.AddNode("MID");

        const uint32_t vSrc = cs.AddComponent(SZM::Electrical::ComponentType::VoltageSource, 10.0f, "V1");
        const uint32_t rTop = cs.AddComponent(SZM::Electrical::ComponentType::Resistor, 100.0f, "R1");
        const uint32_t rBot = cs.AddComponent(SZM::Electrical::ComponentType::Resistor, 100.0f, "R2");

        cs.Connect(nVin, nGnd, vSrc);
        cs.Connect(nVin, nMid, rTop);
        cs.Connect(nMid, nGnd, rBot);

        cs.SolveDC();
        SZM_CHECK(std::abs(cs.GetNodeVoltage(nGnd) - 0.0f) < 1e-4f);
        SZM_CHECK(std::abs(cs.GetNodeVoltage(nVin) - 10.0f) < 1e-3f);
        SZM_CHECK(std::abs(cs.GetNodeVoltage(nMid) - 5.0f) < 1e-3f);
        SZM_CHECK(std::abs(cs.GetComponentCurrent(rTop) - 0.05f) < 1e-4f);
        SZM_CHECK(std::abs(cs.GetComponentPower(rTop) - 0.25f) < 1e-4f);

        // Verify temperature was not overwritten by hardcoded R_thermal=50 * P.
        for (const auto& comp : cs.GetComponents()) {
            SZM_CHECK(std::abs(comp.temperature - 293.15f) < 1e-4f);
        }

        // Reactive element in DC analysis must fail closed (zero outputs, no fabricated DC current).
        const uint32_t c1 = cs.AddComponent(SZM::Electrical::ComponentType::Capacitor, 1e-6f, "C1");
        cs.Connect(nMid, nGnd, c1);
        cs.SolveDC();
        SZM_CHECK(std::abs(cs.GetNodeVoltage(nMid)) < 1e-6f);
        SZM_CHECK(std::abs(cs.GetComponentCurrent(rTop)) < 1e-6f);

        cs.Shutdown();
    }

    // 3. StructuralSolveService: reject unknown material IDs explicitly.
    {
        nlohmann::json badReq = {
            {"materialId", "NON_EXISTENT_MAT"},
            {"loadKg", 100.0},
            {"members", nlohmann::json::array({
                {{"id", "m1"}, {"name", "Post"}, {"kind", "beam"}, {"length", 0.75}, {"width", 0.08}, {"height", 0.08}}
            })}
        };
        const auto badRes = SZM::WebAPI::StructuralSolveService::Solve(badReq);
        SZM_CHECK(badRes.value("ok", true) == false);
        SZM_CHECK(badRes.contains("error"));

        nlohmann::json goodReq = {
            {"materialId", "MAT-STEEL-STRUCT"},
            {"loadKg", 100.0},
            {"members", nlohmann::json::array({
                {{"id", "m1"}, {"name", "Post"}, {"kind", "beam"}, {"length", 0.75}, {"width", 0.08}, {"height", 0.08}}
            })}
        };
        const auto goodRes = SZM::WebAPI::StructuralSolveService::Solve(goodReq);
        SZM_CHECK(goodRes.value("ok", false) == true);
        SZM_CHECK(goodRes.value("solver_scope", std::string()) == "simplified_tributary_euler_bernoulli");
    }

    // 4. SimulationServer: no placeholder component, interference, mass, or
    // asynchronous solver result may be presented as a measurement.
    {
        SZM::WebAPI::SimulationServer server;
        const auto missing = server.GetComponentInfo(999999);
        SZM_CHECK(missing.value("status", "") == "unavailable");
        SZM_CHECK(missing["massKg"].is_null());
        SZM_CHECK(missing["volumeM3"].is_null());

        const auto interference = server.CheckInterference(1, 2);
        SZM_CHECK(interference.value("status", "") == "unavailable");
        SZM_CHECK(interference["interference"].is_null());
        SZM_CHECK(interference["clearanceMm"].is_null());

        const auto mass = server.CalculateMassProperties(1);
        SZM_CHECK(mass.value("status", "") == "unavailable");
        SZM_CHECK(mass["massKg"].is_null());
        SZM_CHECK(mass["centerOfMass"].is_null());
        SZM_CHECK(mass["inertia"].is_null());

        SZM::WebAPI::SimulationServer::ServerConfig config;
        config.maxConcurrentJobs = 1;
        SZM::WebAPI::SimulationServer jobServer(config);
        SZM_CHECK(jobServer.Start());
        SZM::WebAPI::SimulationServer::SimulationJob request;
        request.simulationType = "stress";
        request.componentId = 999999;
        const auto jobId = jobServer.SubmitJob(request);
        SZM_CHECK(!jobId.empty());

        auto job = jobServer.GetJobStatus(jobId);
        for (int attempt = 0; attempt < 100
             && job.status != SZM::WebAPI::SimulationServer::JobStatus::Failed; ++attempt) {
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
            job = jobServer.GetJobStatus(jobId);
        }
        SZM_CHECK(job.status == SZM::WebAPI::SimulationServer::JobStatus::Failed);
        SZM_CHECK(job.result.value("status", "") == "unavailable");
        SZM_CHECK(job.result.value("success", true) == false);
        SZM_CHECK(job.result["confidence"].is_null());
        SZM_CHECK(!job.result.contains("metrics"));
        jobServer.Stop();
    }

    std::cout << "[PASS] test_shared_simulation_fixes\n";
    return 0;
}
