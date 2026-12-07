#include "CADIntegration.hpp"
#include <httplib.h>
#include <nlohmann/json.hpp>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace SZM::CAD {
bool CADIntegration::Import(const std::string& path, double tolerance, CADMesh& mesh,
                            std::string& error, int port) {
    try {
        httplib::Client client("127.0.0.1", port);
        client.set_connection_timeout(3, 0);
        client.set_read_timeout(120, 0);
        auto response = client.Post("/cad/import", nlohmann::json{{"file_path", path}, {"tolerance", tolerance}}.dump(), "application/json");
        if (!response) throw std::runtime_error("CAD bridge unavailable on 127.0.0.1:" + std::to_string(port));
        auto json = nlohmann::json::parse(response->body);
        if (response->status != 200) {
            throw std::runtime_error(json.contains("detail") && json["detail"].is_string()
                                     ? json["detail"].get<std::string>() : "CAD bridge rejected import");
        }
        const auto& data = json.at("mesh");
        if (data.at("units") != "mm") throw std::runtime_error("Unexpected CAD mesh units");
        auto positions = data.at("vertices").get<std::vector<double>>();
        auto normals = data.at("normals").get<std::vector<double>>();
        auto indices = data.at("indices").get<std::vector<int64_t>>();
        if (positions.empty() || positions.size() % 3 || normals.size() != positions.size() || indices.empty() || indices.size() % 3)
            throw std::runtime_error("Invalid CAD mesh dimensions");
        CADMesh result;
        for (size_t i = 0; i < positions.size(); i += 3) {
            for (size_t j = 0; j < 3; ++j) {
                if (!std::isfinite(positions[i+j]) || !std::isfinite(normals[i+j])) throw std::runtime_error("Non-finite CAD mesh coordinate");
            }
            result.vertices.emplace_back(positions[i]*0.001, positions[i+1]*0.001, positions[i+2]*0.001);
            result.normals.emplace_back(normals[i], normals[i+1], normals[i+2]);
        }
        for (auto index : indices) {
            if (index < 0 || static_cast<uint64_t>(index) >= result.vertices.size() || static_cast<uint64_t>(index) > std::numeric_limits<uint32_t>::max())
                throw std::runtime_error("CAD mesh index out of range");
            result.indices.push_back(static_cast<uint32_t>(index));
        }
        mesh = std::move(result);
        error.clear();
        return true;
    } catch (const std::exception& e) {
        error = e.what();
        return false;
    }
}
}
