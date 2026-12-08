#pragma once

#include <cstddef>
#include <string>

#include <httplib.h>
#include <nlohmann/json.hpp>

namespace SZM::WebAPI::EcsApi {

    /**
     * @brief Live EnTT registry statistics, component pools and system timings.
     *
     * `GET /api/ecs/stats`
     */
    nlohmann::json BuildStats();

    /**
     * @brief Flat entity list, capped at `limit` entries.
     *
     * `GET /api/ecs/entities?limit=N`
     */
    nlohmann::json BuildEntities(std::size_t limit);

    /// System pipeline timings. `GET /api/ecs/systems`
    nlohmann::json BuildSystems();

    /**
     * @brief Enable/disable a system by name.
     *
     * `POST /api/ecs/systems/{name}/enabled` with `{"enabled": true|false}`.
     *
     * @return false when no matching system exists.
     */
    bool SetSystemEnabled(const std::string& name, bool enabled);

    /// Register every `/api/ecs/*` route on an existing httplib server.
    void RegisterRoutes(httplib::Server& server);

} // namespace SZM::WebAPI::EcsApi

namespace SZM::WebAPI {

    /// Backwards-friendly alias used by FastAPIBridge.cpp.
    inline void RegisterEcsRoutes(httplib::Server& server) { EcsApi::RegisterRoutes(server); }

} // namespace SZM::WebAPI
