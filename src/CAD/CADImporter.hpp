#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "KernelClient.hpp"

namespace SZM::Geometry {
    class SolidBody;
}

namespace SZM::CAD {

/**
 * @brief Imports CAD files (STEP, IGES, STL) into the SZM scene.
 *
 * STEP/IGES go through the authoritative OpenCascade kernel service
 * (see KernelClient); the returned tessellation is converted into a
 * Geometry::SolidBody. There is no mock geometry fallback: if the kernel is
 * unavailable the import fails with an explicit diagnostic.
 */
class CADImporter {
public:
    enum class FileFormat {
        STEP,
        IGES,
        STL,
        BREP,
        UNKNOWN
    };

    struct ImportConfig {
        bool preserveHierarchy = true;
        bool autoMesh = true;
        bool computeInertia = true;
        float meshTolerance = 0.01f;
        bool importMaterials = true;
    };

    struct ImportResult {
        bool success = false;
        uint32_t componentCount = 0;
        uint32_t meshCount = 0;
        uint32_t assemblyCount = 0;
        uint32_t solidCount = 0;
        uint32_t brepFaceCount = 0;
        std::string errorMessage;
        std::string kernel;
        std::string kernelVersion;
        std::vector<std::string> warnings;
        float importTimeMs = 0.0f;
    };

    CADImporter() = default;
    ~CADImporter() = default;

    /** Kernel service endpoint (defaults to 127.0.0.1:8010). */
    void SetKernelEndpoint(std::string host, uint16_t port) {
        m_Kernel = KernelClient(std::move(host), port);
    }

    /**
     * @brief Detect file format from extension
     */
    static FileFormat DetectFormat(const std::string& filePath);

    /**
     * @brief Import CAD file into scene
     */
    ImportResult ImportFile(const std::string& filePath, const ImportConfig& config);
    ImportResult ImportFile(const std::string& filePath);

    /**
     * @brief Import STEP file through the OpenCascade kernel
     */
    ImportResult ImportSTEP(const std::string& filePath, const ImportConfig& config);

    /**
     * @brief Import via FreeCAD headless bridge — builds a parametric part
     *        and imports the resulting STEP into the scene.
     */
    struct FreeCADParams {
        std::string shape        = "box";
        float length             = 0.1f;
        float width              = 0.05f;
        float height             = 0.02f;
        float filletRadius       = 0.0f;
        std::string outputPath;
    };
    ImportResult ImportFromFreeCAD(const FreeCADParams& params);

    /**
     * @brief Import IGES file through the OpenCascade kernel
     */
    ImportResult ImportIGES(const std::string& filePath, const ImportConfig& config);

    /**
     * @brief Import STL file (triangle mesh, no B-Rep)
     */
    ImportResult ImportSTL(const std::string& filePath, const ImportConfig& config);

    ImportResult GetLastImportResult() const { return m_LastResult; }

    /** Imported bodies in document order (one per kernel solid group). */
    const std::vector<std::shared_ptr<Geometry::SolidBody>>& GetImportedBodies() const {
        return m_Bodies;
    }

private:
    ImportResult m_LastResult;
    ImportConfig m_CurrentConfig;
    KernelClient m_Kernel;
    std::vector<std::shared_ptr<Geometry::SolidBody>> m_Bodies;

    ImportResult ImportViaKernel(const std::string& filePath, const ImportConfig& config,
                                 const char* formatName);
    std::shared_ptr<Geometry::SolidBody> MeshToBody(const KernelClient::MeshData& mesh) const;
    KernelClient::KernelInfo ProbeKernel(ImportResult& result) const;
};

/**
 * @brief Exports SZM components to CAD formats.
 *
 * STL is written from the actual triangles of the configured bodies. STEP
 * requires an exact B-Rep source, so it is delegated to the OpenCascade kernel
 * using a workbench spec; without either source the exporter fails with an
 * error instead of writing a placeholder file.
 */
class CADExporter {
public:
    struct ExportConfig {
        bool includeAssembly = true;
        bool includeMaterials = true;
        float meshTolerance = 0.01f;
    };

    void SetBodies(std::vector<std::shared_ptr<Geometry::SolidBody>> bodies) {
        m_Bodies = std::move(bodies);
    }

    /** Configure the exact B-Rep source for STEP export (workbench spec JSON). */
    void SetKernelSource(std::string specJson, std::string host = "127.0.0.1", uint16_t port = 8010) {
        m_KernelSpec = std::move(specJson);
        m_Kernel = KernelClient(std::move(host), port);
    }

    bool ExportToSTEP(const std::string& outputPath, const ExportConfig& config);
    bool ExportToSTEP(const std::string& outputPath);
    bool ExportToSTL(const std::string& outputPath, const ExportConfig& config);
    bool ExportToSTL(const std::string& outputPath);
    bool ExportComponentToSTEP(uint32_t componentId, const std::string& outputPath);

    const std::string& GetLastError() const { return m_LastError; }
    const std::string& GetLastDeclaration() const { return m_LastDeclaration; }

private:
    std::vector<std::shared_ptr<Geometry::SolidBody>> m_Bodies;
    std::string m_KernelSpec;
    KernelClient m_Kernel;
    std::string m_LastError;
    std::string m_LastDeclaration;
};

} // namespace SZM::CAD
