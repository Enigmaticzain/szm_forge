#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace SZM::CAD {

/**
 * @brief Thin HTTP client for the authoritative CAD kernel service.
 *
 * The kernel is OpenCascade (OCP) inside `cad_service` (default port 8010).
 * Nothing in this client invents geometry: every method reports the kernel's
 * answer, including "unavailable", so callers can fail loudly.
 */
class KernelClient {
public:
    struct MeshData {
        std::vector<float>    vertices;   // xyz triplets, mm
        std::vector<float>    normals;    // xyz triplets
        std::vector<uint32_t> indices;    // triangle triplets
        std::vector<uint32_t> faceIds;    // per-triangle B-Rep face id
        uint32_t triangleCount = 0;
        uint32_t vertexCount   = 0;
        uint32_t solidCount    = 0;
        uint32_t faceCount     = 0;
        bool     valid         = false;
        std::string error;
    };

    struct KernelInfo {
        bool        available = false;
        std::string kernel;
        std::string version;
        std::string license;
        std::string detail;
        bool        stepCapable = false;
    };

    explicit KernelClient(std::string host = "127.0.0.1", uint16_t port = 8010);

    KernelInfo Info() const;

    /**
     * @brief Import a STEP/IGES file through the kernel and receive a tessellation.
     * @param filePath absolute path readable by the kernel process
     * @param deflection chordal deflection in mm
     */
    MeshData ImportFile(const std::string& filePath, float deflection = 0.1f) const;

    /**
     * @brief Ask the kernel to export an exact B-Rep STEP file from a spec JSON.
     *
     * `specJson` uses the workbench schema, e.g.
     * {"kind":"box","length":10,"width":10,"height":10}. On success the kernel
     * writes `outputPath` and returns the kernel declaration in `detail`.
     */
    bool ExportStep(const std::string& specJson, const std::string& outputPath,
                    std::string& detail) const;

private:
    std::string   m_Host;
    uint16_t      m_Port;
};

} // namespace SZM::CAD
