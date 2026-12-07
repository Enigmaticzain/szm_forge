#include "CADImporter.hpp"

#include "../Geometry/SolidBody.hpp"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <functional>
#include <iostream>
#include <stdexcept>
#include <vector>

#include <httplib.h>
#include <nlohmann/json.hpp>

#include "IGESLoader.hpp"
#include "STEPLoader.hpp"

namespace SZM::CAD {

// ============================================================================
// Helpers
// ============================================================================

namespace {

std::string ToLower(std::string value) {
    std::transform(value.begin(), value.end(), value.begin(),
                   [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return value;
}

} // namespace

CADImporter::FileFormat CADImporter::DetectFormat(const std::string& filePath) {
    if (filePath.empty()) {
        return FileFormat::UNKNOWN;
    }
    const size_t dotPos = filePath.find_last_of('.');
    if (dotPos == std::string::npos) {
        return FileFormat::UNKNOWN;
    }
    const std::string ext = ToLower(filePath.substr(dotPos + 1));
    if (ext == "step" || ext == "stp") return FileFormat::STEP;
    if (ext == "iges" || ext == "igs") return FileFormat::IGES;
    if (ext == "stl") return FileFormat::STL;
    if (ext == "brep") return FileFormat::BREP;
    return FileFormat::UNKNOWN;
}

KernelClient::KernelInfo CADImporter::ProbeKernel(ImportResult& result) const {
    const auto info = m_Kernel.Info();
    result.kernel = info.kernel;
    result.kernelVersion = info.version;
    if (!info.available) {
        result.errorMessage =
            "OpenCascade kernel unavailable: " + info.detail +
            " — start cad_service (port 8010) or install the kernel; "
            "no mock geometry is substituted";
    }
    return info;
}

CADImporter::ImportResult CADImporter::ImportFile(const std::string& filePath) {
    return ImportFile(filePath, ImportConfig{});
}

CADImporter::ImportResult CADImporter::ImportFile(const std::string& filePath, const ImportConfig& config) {
    const auto startTime = std::chrono::high_resolution_clock::now();
    m_CurrentConfig = config;
    m_LastResult = {};
    m_Bodies.clear();

    switch (DetectFormat(filePath)) {
        case FileFormat::STEP:
            m_LastResult = ImportSTEP(filePath, config);
            break;
        case FileFormat::IGES:
            m_LastResult = ImportIGES(filePath, config);
            break;
        case FileFormat::STL:
            m_LastResult = ImportSTL(filePath, config);
            break;
        default:
            m_LastResult.errorMessage = "Unknown or unsupported file format: " + filePath;
            m_LastResult.success = false;
            break;
    }

    const auto endTime = std::chrono::high_resolution_clock::now();
    m_LastResult.importTimeMs = std::chrono::duration<float, std::milli>(endTime - startTime).count();

    if (m_LastResult.success) {
        std::cout << "[CADImporter] Imported " << filePath << " via "
                  << (m_LastResult.kernel.empty() ? "mesh reader" : m_LastResult.kernel)
                  << ": " << m_LastResult.solidCount << " solids, "
                  << m_LastResult.brepFaceCount << " B-Rep faces, "
                  << m_Bodies.size() << " mesh bod(ies), "
                  << m_LastResult.importTimeMs << " ms\n";
    } else {
        std::cerr << "[CADImporter] Import failed for " << filePath << ": "
                  << m_LastResult.errorMessage << "\n";
    }
    return m_LastResult;
}

std::shared_ptr<Geometry::SolidBody> CADImporter::MeshToBody(const KernelClient::MeshData& mesh) const {
    auto body = std::make_shared<Geometry::SolidBody>();
    for (uint32_t triangle = 0; triangle < mesh.triangleCount; ++triangle) {
        std::vector<Geometry::Vector3> vertices;
        vertices.reserve(3);
        for (uint32_t corner = 0; corner < 3; ++corner) {
            const uint32_t index = mesh.indices[triangle * 3 + corner];
            vertices.push_back({
                mesh.vertices[index * 3 + 0],
                mesh.vertices[index * 3 + 1],
                mesh.vertices[index * 3 + 2],
            });
        }
        body->AddFace(vertices);
    }
    body->Stitch(m_CurrentConfig.meshTolerance);
    return body;
}

CADImporter::ImportResult CADImporter::ImportViaKernel(const std::string& filePath,
                                                       const ImportConfig& config,
                                                       const char* formatName) {
    ImportResult result;
    const auto info = ProbeKernel(result);
    if (!info.available) {
        return result;
    }

    const auto mesh = m_Kernel.ImportFile(filePath, config.meshTolerance * 10.0f);
    if (!mesh.valid) {
        result.errorMessage = std::string(formatName) + " import failed: " + mesh.error;
        return result;
    }

    auto body = MeshToBody(mesh);
    if (config.autoMesh && !body->IsClosed()) {
        result.warnings.push_back("tessellation is not a closed manifold shell");
    }
    if (config.computeInertia) {
        std::cout << "[CADImporter] Mesh volume " << body->CalculateVolume()
                  << " mm^3, CoM (" << body->CalculateCenterOfMass().x << ", "
                  << body->CalculateCenterOfMass().y << ", "
                  << body->CalculateCenterOfMass().z << ") mm (from exact B-Rep tessellation)\n";
    }

    m_Bodies.push_back(body);
    result.success = true;
    result.componentCount = 1;
    result.meshCount = 1;
    result.solidCount = mesh.solidCount;
    result.brepFaceCount = mesh.faceCount;
    return result;
}

CADImporter::ImportResult CADImporter::ImportSTEP(const std::string& filePath, const ImportConfig& config) {
    ImportResult result;

    // Header metadata is read from the file text — real values, no placeholders.
    const auto metadata = STEPLoader::ParseHeader(filePath);
    if (!metadata.error.empty()) {
        result.errorMessage = "STEP header parse failed: " + metadata.error;
        return result;
    }
    std::cout << "[CADImporter] STEP header: author='" << metadata.author
              << "', organization='" << metadata.organization
              << "', schema='" << metadata.schema
              << "', entities=" << metadata.entityCount << "\n";

    // Optional assembly hierarchy through the AI bridge (port 8003). Failure is
    // reported as a warning; it never substitutes geometry.
    if (config.preserveHierarchy) {
        const auto assemblyRoot = STEPLoader::ParseAssembly(filePath);
        if (!assemblyRoot.name.empty()) {
            std::function<void(const STEPAssemblyNode&, int)> printTree;
            printTree = [&](const STEPAssemblyNode& node, int depth) {
                std::cout << std::string(static_cast<size_t>(depth) * 2, ' ') << "- " << node.name << "\n";
                for (const auto& child : node.children) printTree(child, depth + 1);
            };
            std::cout << "[CADImporter] Assembly hierarchy:\n";
            printTree(assemblyRoot, 1);
            result.assemblyCount = static_cast<uint32_t>(assemblyRoot.children.size());
        } else {
            result.warnings.push_back("assembly hierarchy bridge unavailable; geometry import continues");
        }
    }

    auto geometry = ImportViaKernel(filePath, config, "STEP");
    geometry.assemblyCount = result.assemblyCount;
    geometry.warnings.insert(geometry.warnings.end(), result.warnings.begin(), result.warnings.end());
    geometry.kernel = geometry.kernel.empty() ? result.kernel : geometry.kernel;
    geometry.kernelVersion = geometry.kernelVersion.empty() ? result.kernelVersion : geometry.kernelVersion;
    return geometry;
}

CADImporter::ImportResult CADImporter::ImportIGES(const std::string& filePath, const ImportConfig& config) {
    const auto metadata = IGESLoader::ParseHeader(filePath);
    if (!metadata.error.empty()) {
        ImportResult result;
        result.errorMessage = "IGES header parse failed: " + metadata.error;
        return result;
    }
    std::cout << "[CADImporter] IGES header: system='" << metadata.systemID
              << "', date='" << metadata.date
              << "', entities=" << metadata.directoryEntryCount << "\n";
    return ImportViaKernel(filePath, config, "IGES");
}

CADImporter::ImportResult CADImporter::ImportSTL(const std::string& filePath, const ImportConfig& config) {
    ImportResult result;

    try {
        std::ifstream file(filePath, std::ios::in | std::ios::binary);
        if (!file) {
            throw std::runtime_error("Cannot open file: " + filePath);
        }

        char header[80] = {0};
        file.read(header, 80);
        const std::string headerStr(header, static_cast<size_t>(file.gcount()));
        bool isAscii = headerStr.rfind("solid ", 0) == 0;
        if (isAscii) {
            for (char c : headerStr) {
                const unsigned char uc = static_cast<unsigned char>(c);
                if (uc < 32 && c != '\n' && c != '\r' && c != '\t' && c != '\0') {
                    isAscii = false;
                    break;
                }
            }
        }

        auto body = std::make_shared<Geometry::SolidBody>();
        uint32_t triangleCount = 0;

        if (isAscii) {
            file.seekg(0, std::ios::beg);
            std::string word;
            while (file >> word) {
                if (word != "facet") continue;
                std::string dummy;
                double nx, ny, nz;
                file >> dummy >> nx >> ny >> nz;
                file >> dummy >> dummy;
                std::vector<Geometry::Vector3> vertices(3);
                for (auto& vertex : vertices) {
                    file >> dummy >> vertex.x >> vertex.y >> vertex.z;
                }
                file >> dummy;  // endloop
                file >> dummy;  // endfacet
                body->AddFace(vertices);
                ++triangleCount;
            }
        } else {
            file.seekg(80, std::ios::beg);
            uint32_t numTriangles = 0;
            file.read(reinterpret_cast<char*>(&numTriangles), sizeof(uint32_t));
            for (uint32_t i = 0; i < numTriangles && file; ++i) {
                float normal[3], v1[3], v2[3], v3[3];
                uint16_t attrCount = 0;
                file.read(reinterpret_cast<char*>(normal), 12);
                file.read(reinterpret_cast<char*>(v1), 12);
                file.read(reinterpret_cast<char*>(v2), 12);
                file.read(reinterpret_cast<char*>(v3), 12);
                file.read(reinterpret_cast<char*>(&attrCount), 2);
                body->AddFace({{v1[0], v1[1], v1[2]}, {v2[0], v2[1], v2[2]}, {v3[0], v3[1], v3[2]}});
                ++triangleCount;
            }
        }

        if (triangleCount == 0) {
            result.errorMessage = "STL file contained no triangles";
            return result;
        }

        std::cout << "[CADImporter] Parsed " << triangleCount << " STL triangles; stitching topology\n";
        const bool isManifold = body->Stitch(config.meshTolerance);
        if (!isManifold) {
            result.warnings.push_back("imported STL is not a closed manifold shell");
        }

        m_Bodies.clear();
        m_Bodies.push_back(body);
        result.success = true;
        result.componentCount = 1;
        result.meshCount = 1;
        result.solidCount = isManifold ? 1 : 0;
        if (config.computeInertia && isManifold) {
            std::cout << "[CADImporter] Mesh volume " << body->CalculateVolume() << " mm^3\n";
        }
        return result;
    } catch (const std::exception& e) {
        result.errorMessage = std::string("STL import error: ") + e.what();
        return result;
    }
}

CADImporter::ImportResult CADImporter::ImportFromFreeCAD(const FreeCADParams& params) {
    const auto startTime = std::chrono::high_resolution_clock::now();
    ImportResult result;

    try {
        httplib::Client client("127.0.0.1", 8003);
        client.set_connection_timeout(5);
        client.set_read_timeout(60);

        nlohmann::json body = {
            {"shape", params.shape},
            {"length", params.length},
            {"width", params.width},
            {"height", params.height},
            {"fillet_radius", params.filletRadius},
            {"output_path", params.outputPath},
        };

        auto response = client.Post("/freecad/parametric", body.dump(), "application/json");
        if (!response || response->status != 200) {
            result.errorMessage = "FreeCAD bridge unreachable (port 8003)";
            return result;
        }

        auto payload = nlohmann::json::parse(response->body);
        const std::string engine = payload.value("engine_used", "unknown");
        std::cout << "[CADImporter] FreeCAD engine: " << engine << "\n";
        if (engine.find("analytical") != std::string::npos) {
            result.errorMessage =
                "FreeCAD headless unavailable; the bridge only produced analytical numbers, "
                "which are not geometry and cannot be imported";
            return result;
        }

        const std::string stepPath = payload.value("step_path", "");
        if (stepPath.empty()) {
            result.errorMessage = "FreeCAD bridge reported success but produced no STEP file";
            return result;
        }
        result = ImportSTEP(stepPath, m_CurrentConfig);
    } catch (const std::exception& e) {
        result.errorMessage = std::string("FreeCAD import error: ") + e.what();
    }

    const auto endTime = std::chrono::high_resolution_clock::now();
    result.importTimeMs = std::chrono::duration<float, std::milli>(endTime - startTime).count();
    return result;
}

// ============================================================================
// CADExporter
// ============================================================================

bool CADExporter::ExportToSTEP(const std::string& outputPath) {
    return ExportToSTEP(outputPath, ExportConfig{});
}

bool CADExporter::ExportToSTEP(const std::string& outputPath, const ExportConfig& config) {
    (void)config;
    m_LastError.clear();
    m_LastDeclaration.clear();

    if (m_KernelSpec.empty()) {
        m_LastError =
            "STEP export requires an exact B-Rep source. Configure CADExporter::SetKernelSource() "
            "with a part spec and run the OpenCascade kernel service; a triangle mesh cannot be "
            "converted back into a valid STEP solid here.";
        std::cerr << "[CADExporter] " << m_LastError << "\n";
        return false;
    }

    std::string detail;
    if (!m_Kernel.ExportStep(m_KernelSpec, outputPath, detail)) {
        m_LastError = detail;
        std::cerr << "[CADExporter] " << m_LastError << "\n";
        return false;
    }
    m_LastDeclaration = detail;
    std::cout << "[CADExporter] STEP written by kernel: " << outputPath << "\n";
    return true;
}

bool CADExporter::ExportToSTL(const std::string& outputPath) {
    return ExportToSTL(outputPath, ExportConfig{});
}

bool CADExporter::ExportToSTL(const std::string& outputPath, const ExportConfig& config) {
    (void)config;
    m_LastError.clear();
    m_LastDeclaration.clear();

    if (m_Bodies.empty()) {
        m_LastError = "STL export requires at least one body (CADExporter::SetBodies)";
        std::cerr << "[CADExporter] " << m_LastError << "\n";
        return false;
    }

    try {
        std::ofstream file(outputPath, std::ios::binary);
        if (!file) {
            m_LastError = "cannot open " + outputPath + " for writing";
            return false;
        }

        char header[80] = {0};
        std::snprintf(header, sizeof(header), "SZM Forge STL export (triangles from scene bodies)");
        file.write(header, sizeof(header));

        uint32_t triangleCount = 0;
        for (const auto& body : m_Bodies) {
            if (!body) continue;
            triangleCount += static_cast<uint32_t>(body->GetFaceCount());
        }
        file.write(reinterpret_cast<const char*>(&triangleCount), sizeof(triangleCount));

        for (const auto& body : m_Bodies) {
            if (!body) continue;
            for (size_t faceIdx = 0; faceIdx < body->GetFaceCount(); ++faceIdx) {
                const auto vertices = body->GetFaceVertices(static_cast<uint32_t>(faceIdx));
                if (vertices.size() < 3) continue;

                const float normal[3] = {static_cast<float>(body->GetFaces()[faceIdx].normal.x),
                                         static_cast<float>(body->GetFaces()[faceIdx].normal.y),
                                         static_cast<float>(body->GetFaces()[faceIdx].normal.z)};
                file.write(reinterpret_cast<const char*>(normal), 12);
                for (size_t corner = 0; corner < 3; ++corner) {
                    const float vertex[3] = {static_cast<float>(vertices[corner].x),
                                             static_cast<float>(vertices[corner].y),
                                             static_cast<float>(vertices[corner].z)};
                    file.write(reinterpret_cast<const char*>(vertex), 12);
                }
                const uint16_t attribute = 0;
                file.write(reinterpret_cast<const char*>(&attribute), 2);
            }
        }
        file.close();
        m_LastDeclaration = "{\"format\":\"STL\",\"units\":\"mm\",\"history\":\"flattened\","
                            "\"triangles\":" + std::to_string(triangleCount) + "}";
        std::cout << "[CADExporter] STL export complete: " << outputPath
                  << " (" << triangleCount << " triangles)\n";
        return true;
    } catch (const std::exception& e) {
        m_LastError = std::string("STL export failed: ") + e.what();
        return false;
    }
}

bool CADExporter::ExportComponentToSTEP(uint32_t componentId, const std::string& outputPath) {
    if (m_KernelSpec.empty()) {
        m_LastError = "component STEP export needs a B-Rep spec (CADExporter::SetKernelSource)";
        return false;
    }
    std::cout << "[CADExporter] Exporting component " << componentId << " to STEP via kernel\n";
    return ExportToSTEP(outputPath, ExportConfig{});
}

} // namespace SZM::CAD
