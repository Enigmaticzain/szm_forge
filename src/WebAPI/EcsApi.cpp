#include "EcsApi.hpp"

#include "../Scene/Scene.hpp"
#include "../Scene/SceneSystems.hpp"
#include "../Simulation/SimulationEngine.hpp"

#include <algorithm>
#include <string>

namespace SZM::WebAPI::EcsApi {

namespace {

nlohmann::json SystemTimingsJson() {
    nlohmann::json json = nlohmann::json::array();

    auto* scheduler = SimulationEngine::GetInstance().GetEcsScheduler();
    if (!scheduler) {
        return json;
    }

    for (const auto& timing : scheduler->GetTimings()) {
        json.push_back({
            {"name", timing.name},
            {"enabled", timing.enabled},
            {"priority", timing.priority},
            {"lastMs", timing.lastDurationMs},
            {"avgMs", timing.averageDurationMs},
            {"runs", timing.runs},
        });
    }

    return json;
}

const nlohmann::json& MissingSceneJson() {
    static const nlohmann::json json = {
        {"ok", false},
        {"error", "no active ECS scene"},
        {"backend", "entt"},
    };
    return json;
}

std::size_t ParseLimit(const httplib::Request& request, std::size_t fallback,
                       std::size_t maximum) {
    if (!request.has_param("limit")) {
        return fallback;
    }

    try {
        const long value = std::stol(request.get_param_value("limit"));
        if (value <= 0) {
            return fallback;
        }
        return std::min(static_cast<std::size_t>(value), maximum);
    } catch (...) {
        return fallback;
    }
}

} // namespace

nlohmann::json BuildStats() {
    auto* scene = SimulationEngine::GetInstance().GetScene();
    if (!scene) {
        return MissingSceneJson();
    }

    const auto stats = scene->GetStats();

    nlohmann::json json;
    json["ok"] = true;
    json["backend"] = "entt";
    json["entityCount"] = stats.entityCount;
    json["rootEntityCount"] = stats.rootEntityCount;
    json["componentTypes"] = stats.componentTypes;
    json["componentInstances"] = stats.componentInstances;
    json["componentBytes"] = stats.componentBytes;
    json["nextEntityId"] = stats.nextEntityId;

    json["components"] = nlohmann::json::array();
    for (const auto& component : stats.components) {
        json["components"].push_back({
            {"name", component.name},
            {"count", component.count},
            {"bytesPerInstance", component.bytesPerInstance},
            {"totalBytes", component.totalBytes},
        });
    }

    json["systems"] = SystemTimingsJson();
    if (auto* scheduler = SimulationEngine::GetInstance().GetEcsScheduler()) {
        json["frame"] = scheduler->GetFrameIndex();
    }

    return json;
}

nlohmann::json BuildEntities(std::size_t limit) {
    auto* scene = SimulationEngine::GetInstance().GetScene();
    if (!scene) {
        return MissingSceneJson();
    }

    const auto infos = scene->GetEntityInfos();
    const std::size_t count = std::min(limit, infos.size());

    nlohmann::json entities = nlohmann::json::array();
    for (std::size_t i = 0; i < count; ++i) {
        const auto& info = infos[i];
        entities.push_back({
            {"handle", info.handle},
            {"id", info.id},
            {"name", info.name},
            {"usdPath", info.usdPath},
            {"parentHandle", info.parentHandle},
            {"childCount", info.childCount},
            {"hasMesh", info.hasMesh},
            {"hasMaterial", info.hasMaterial},
            {"hasPhysics", info.hasPhysics},
            {"selected", info.selected},
            {"visible", info.visible},
            {"stress", info.stress},
            {"temperature", info.temperature},
            {"stressRatio", info.stressRatio},
            {"tempRatio", info.tempRatio},
            {"dangerous", info.dangerous},
        });
    }

    nlohmann::json json;
    json["ok"] = true;
    json["backend"] = "entt";
    json["total"] = infos.size();
    json["returned"] = entities.size();
    json["entities"] = std::move(entities);
    return json;
}

nlohmann::json BuildSystems() {
    nlohmann::json json;
    json["ok"] = true;
    json["backend"] = "entt";
    json["systems"] = SystemTimingsJson();

    if (auto* scheduler = SimulationEngine::GetInstance().GetEcsScheduler()) {
        json["frame"] = scheduler->GetFrameIndex();
        json["count"] = scheduler->GetSystemCount();
    } else {
        json["count"] = 0;
    }

    return json;
}

bool SetSystemEnabled(const std::string& name, bool enabled) {
    auto* scheduler = SimulationEngine::GetInstance().GetEcsScheduler();
    return scheduler && scheduler->SetSystemEnabled(name, enabled);
}

void RegisterRoutes(httplib::Server& server) {
    server.Get("/api/ecs/stats", [](const httplib::Request&, httplib::Response& response) {
        response.set_content(BuildStats().dump(2), "application/json");
    });

    server.Get("/api/ecs/entities",
               [](const httplib::Request& request, httplib::Response& response) {
                   const std::size_t limit = ParseLimit(request, 200, 5000);
                   response.set_content(BuildEntities(limit).dump(2), "application/json");
               });

    server.Get("/api/ecs/systems", [](const httplib::Request&, httplib::Response& response) {
        response.set_content(BuildSystems().dump(2), "application/json");
    });

    server.Post(R"(/api/ecs/systems/([A-Za-z0-9_]+)/enabled)",
                [](const httplib::Request& request, httplib::Response& response) {
                    bool enabled = true;
                    try {
                        const auto body = nlohmann::json::parse(
                            request.body.empty() ? std::string("{}") : request.body);
                        enabled = body.value("enabled", true);
                    } catch (...) {
                        response.status = 400;
                        response.set_content(R"({"ok":false,"error":"invalid JSON"})",
                                             "application/json");
                        return;
                    }

                    const std::string name = request.matches[1];
                    if (!SetSystemEnabled(name, enabled)) {
                        response.status = 404;
                        response.set_content(R"({"ok":false,"error":"unknown system"})",
                                             "application/json");
                        return;
                    }

                    nlohmann::json json;
                    json["ok"] = true;
                    json["system"] = name;
                    json["enabled"] = enabled;
                    response.set_content(json.dump(2), "application/json");
                });
}

} // namespace SZM::WebAPI::EcsApi
