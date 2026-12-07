#include "KernelClient.hpp"

#include <httplib.h>
#include <nlohmann/json.hpp>

#include <iostream>

namespace SZM::CAD {

using nlohmann::json;

KernelClient::KernelClient(std::string host, uint16_t port)
    : m_Host(std::move(host)), m_Port(port) {}

KernelClient::KernelInfo KernelClient::Info() const {
    KernelInfo info;
    try {
        httplib::Client client(m_Host, static_cast<int>(m_Port));
        client.set_connection_timeout(2);
        client.set_read_timeout(5);
        auto response = client.Get("/cad/info");
        if (!response || response->status != 200) {
            info.detail = response ? ("HTTP " + std::to_string(response->status))
                                   : "kernel service unreachable";
            return info;
        }
        auto payload = json::parse(response->body);
        info.available   = payload.value("available", false);
        info.kernel      = payload.value("kernel", "");
        info.version     = payload.value("version", "");
        info.license     = payload.value("license", "");
        info.stepCapable = payload.contains("capabilities") && payload["capabilities"].value("step_write", false);
        info.detail      = info.available ? (info.kernel + " " + info.version) : payload.value("error", "");
    } catch (const std::exception& exc) {
        info.detail = std::string("kernel probe failed: ") + exc.what();
    }
    return info;
}

KernelClient::MeshData KernelClient::ImportFile(const std::string& filePath, float deflection) const {
    MeshData mesh;
    try {
        httplib::Client client(m_Host, static_cast<int>(m_Port));
        client.set_connection_timeout(5);
        client.set_read_timeout(120);

        json body = {{"path", filePath}, {"tessellate", true}, {"deflection", deflection}};
        auto response = client.Post("/cad/kernel/import", body.dump(), "application/json");
        if (!response) {
            mesh.error = "CAD kernel service unreachable (is cad_service running on port " +
                         std::to_string(m_Port) + "?)";
            return mesh;
        }
        if (response->status != 200) {
            mesh.error = "kernel import HTTP " + std::to_string(response->status) + ": " + response->body;
            return mesh;
        }
        auto payload = json::parse(response->body);
        if (!payload.contains("mesh")) {
            mesh.error = "kernel returned no tessellation for " + filePath;
            return mesh;
        }
        const auto& meshJson = payload["mesh"];
        mesh.vertices      = meshJson.value("vertices", std::vector<float>{});
        mesh.normals       = meshJson.value("normals", std::vector<float>{});
        auto rawIndices    = meshJson.value("indices", std::vector<int>{});
        mesh.indices.assign(rawIndices.begin(), rawIndices.end());
        mesh.vertexCount   = meshJson.value("vertex_count", 0u);
        mesh.triangleCount = meshJson.value("triangle_count", 0u);

        if (payload.contains("topology")) {
            mesh.solidCount = payload["topology"].value("solids", 0u);
            mesh.faceCount  = payload["topology"].value("faces", 0u);
        }
        mesh.faceIds.assign(mesh.triangleCount, 0u);
        if (meshJson.contains("face_groups")) {
            for (const auto& group : meshJson["face_groups"]) {
                uint32_t start = group.value("start_index", 0u) / 3u;
                uint32_t count = group.value("triangle_count", 0u);
                uint32_t id    = group.value("face_id", 0u);
                for (uint32_t i = 0; i < count && (start + i) < mesh.faceIds.size(); ++i) {
                    mesh.faceIds[start + i] = id;
                }
            }
        }
        mesh.valid = mesh.triangleCount > 0 && !mesh.vertices.empty();
        if (!mesh.valid) {
            mesh.error = "kernel tessellation contained no triangles";
        }
        std::cout << "[KernelClient] Imported " << filePath << ": " << mesh.solidCount
                  << " solids, " << mesh.faceCount << " faces, " << mesh.triangleCount
                  << " triangles\n";
    } catch (const std::exception& exc) {
        mesh.error = std::string("kernel import failed: ") + exc.what();
    }
    return mesh;
}

bool KernelClient::ExportStep(const std::string& specJson, const std::string& outputPath,
                              std::string& detail) const {
    try {
        json spec;
        try {
            spec = json::parse(specJson);
        } catch (const std::exception& exc) {
            detail = std::string("spec is not valid JSON: ") + exc.what();
            return false;
        }
        httplib::Client client(m_Host, static_cast<int>(m_Port));
        client.set_connection_timeout(5);
        client.set_read_timeout(120);
        json body = {{"spec", spec}, {"format", "step"}, {"output_path", outputPath}};
        auto response = client.Post("/cad/export", body.dump(), "application/json");
        if (!response) {
            detail = "CAD kernel service unreachable; STEP export requires OpenCascade";
            return false;
        }
        if (response->status != 200) {
            detail = "kernel STEP export HTTP " + std::to_string(response->status) + ": " + response->body;
            return false;
        }
        detail = response->body;
        return true;
    } catch (const std::exception& exc) {
        detail = std::string("kernel STEP export failed: ") + exc.what();
        return false;
    }
}

} // namespace SZM::CAD
