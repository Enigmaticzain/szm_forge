/**
 * SZM Forge — Plan 06: ECS REST endpoint test
 *
 * Boots the `/api/ecs/…` routes on an ephemeral port and exercises them with a
 * real HTTP client: stats, entity listing, system timings and even the
 * enable/disable round-trip.
 */

#include "Simulation/SimulationEngine.hpp"
#include "WebAPI/EcsApi.hpp"

#include <chrono>
#include <cstdlib>
#include <iostream>
#include <string>
#include <thread>

#include <httplib.h>
#include <nlohmann/json.hpp>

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

#define CHECK(expr) Check((expr), #expr, __LINE__)

constexpr int kPort = 18471;

} // namespace

int main() {
    std::cout << "SZM Forge — ECS REST API test (Plan 06)\n";

    auto& engine = SZM::SimulationEngine::GetInstance();
    engine.Init();
    engine.ClearAllComponents();
    engine.AddComponent("Beam A", "MAT-STEEL-STRUCT", 0.01f, 0.02f);
    engine.AddComponent("Beam B", "MAT-AL-6061-T6", 0.02f, 0.01f);
    engine.Tick(1.0);

    httplib::Server server;
    SZM::WebAPI::EcsApi::RegisterRoutes(server);

    std::thread serverThread([&] { server.listen("127.0.0.1", kPort); });

    // Give the listener a moment to bind.
    for (int attempt = 0; attempt < 50; ++attempt) {
        httplib::Client probe("127.0.0.1", kPort);
        if (auto response = probe.Get("/api/ecs/stats")) {
            break;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(20));
    }

    httplib::Client client("127.0.0.1", kPort);

    // ── stats ────────────────────────────────────────────────────────────
    if (auto response = client.Get("/api/ecs/stats")) {
        CHECK(response->status == 200);
        const auto json = nlohmann::json::parse(response->body, nullptr, false);
        CHECK(!json.is_discarded());
        CHECK(json.value("ok", false));
        CHECK(json.value("backend", "") == std::string("entt"));
        CHECK(json.value("entityCount", 0) == 2);
        CHECK(json.contains("components"));
        CHECK(json.contains("systems"));
        CHECK(json["components"].size() >= 5u);
        CHECK(json["systems"].size() == 2u);
    } else {
        CHECK(false);
    }

    // ── entities ─────────────────────────────────────────────────────────
    if (auto response = client.Get("/api/ecs/entities?limit=1")) {
        CHECK(response->status == 200);
        const auto json = nlohmann::json::parse(response->body, nullptr, false);
        CHECK(!json.is_discarded());
        CHECK(json.value("total", 0) == 2);
        CHECK(json.value("returned", 0) == 1);
        CHECK(json["entities"].size() == 1u);
        CHECK(json["entities"][0].value("name", "") == std::string("Beam A"));
        CHECK(json["entities"][0].contains("usdPath"));
    } else {
        CHECK(false);
    }

    // ── systems ──────────────────────────────────────────────────────────
    if (auto response = client.Get("/api/ecs/systems")) {
        CHECK(response->status == 200);
        const auto json = nlohmann::json::parse(response->body, nullptr, false);
        CHECK(!json.is_discarded());
        CHECK(json.value("ok", false));
        CHECK(json.value("count", 0) == 2);
        bool foundSolver = false;
        for (const auto& system : json["systems"]) {
            if (system.value("name", "") == std::string("StructuralThermal")) {
                foundSolver = true;
                CHECK(system.value("runs", 0) >= 1);
            }
        }
        CHECK(foundSolver);
    } else {
        CHECK(false);
    }

    // ── enable / disable ─────────────────────────────────────────────────
    if (auto response = client.Post("/api/ecs/systems/StructuralThermal/enabled",
                                    R"({"enabled":false})", "application/json")) {
        CHECK(response->status == 200);
        const auto json = nlohmann::json::parse(response->body, nullptr, false);
        CHECK(!json.is_discarded());
        CHECK(json.value("ok", false));
        CHECK(!json.value("enabled", true));
    } else {
        CHECK(false);
    }

    auto* solver = engine.GetEcsScheduler()
                       ? engine.GetEcsScheduler()->FindSystem("StructuralThermal")
                       : nullptr;
    CHECK(solver != nullptr);
    if (solver) {
        CHECK(!solver->IsEnabled());
        engine.GetEcsScheduler()->SetSystemEnabled("StructuralThermal", true);
    }

    if (auto response = client.Post("/api/ecs/systems/DoesNotExist/enabled",
                                    R"({"enabled":true})", "application/json")) {
        CHECK(response->status == 404);
    } else {
        CHECK(false);
    }

    server.stop();
    if (serverThread.joinable()) {
        serverThread.join();
    }

    engine.Shutdown();

    std::cout << "Checks: " << g_Checks << "   Failures: " << g_Failures << "\n";
    std::cout << (g_Failures == 0 ? "RESULT: PASS\n" : "RESULT: FAIL\n");
    return g_Failures == 0 ? 0 : 1;
}
