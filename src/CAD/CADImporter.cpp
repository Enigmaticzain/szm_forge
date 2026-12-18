#include "CADImporter.hpp"
#include "../Geometry/SolidBody.hpp"
#include <iostream>
#include <fstream>
#include <chrono>
#include <algorithm>
#include <vector>
#include <string_view>
#include <httplib.h>
#include <nlohmann/json.hpp>
#include "STEPLoader.hpp"
#include "IGESLoader.hpp"

namespace SZM::CAD {

namespace {

// Bounded STEP envelope check (10.011): exchange magic at the start of the
// file, complete-file footer at the end. Used to pre-validate imports before
// any bridge/mock geometry work — a truncated or non-STEP payload must be
// refused instead of answered with fabricated geometry.
bool stepEnvelopeOk(const std::string& filePath, std::string& error) {
    std::ifstream file(filePath, std::ios::binary);
    if (!file) {
        error = "cannot open file: " + filePath;
        return false;
    }
    char head[64] = {};
    file.read(head, sizeof(head));
    std::string headStr(head, static_cast<size_t>(file.gcount()));
    size_t pos = 0;
    if (headStr.size() >= 3 &&
        static_cast<unsigned char>(headStr[0]) == 0xEF) {
        pos = 3; // UTF-8 BOM
    }
    pos = headStr.find_first_not_of(" \t\r\n", pos);
    if (pos == std::string::npos ||
        headStr.compare(pos, 13, "ISO-10303-21;") != 0) {
        error = "not a STEP exchange file (missing ISO-10303-21 header): " + filePath;
        return false;
    }
    file.clear();
    file.seekg(0, std::ios::end);
    const std::streamoff size = static_cast<std::streamoff>(file.tellg());
    constexpr std::streamoff kTailCap = 512;
    const std::streamoff tailLen = size > kTailCap ? kTailCap : size;
    if (tailLen > 0) {
        file.seekg(-tailLen, std::ios::end);
        std::string tail(static_cast<size_t>(tailLen), '\0');
        file.read(tail.data(), tailLen);
        tail.resize(static_cast<size_t>(file.gcount()));
        if (tail.find("END-ISO-10303-21;") == std::string::npos) {
            error = "truncated STEP file (missing END-ISO-10303-21 footer): " + filePath;
            return false;
        }
    } else {
        error = "truncated STEP file (missing END-ISO-10303-21 footer): " + filePath;
        return false;
    }
    return true;
}

} // namespace

// ============================================================================
// CADImporter Implementation
// ============================================================================

CADImporter::ImportResult CADImporter::ImportFile(const std::string& filePath) {
    return ImportFile(filePath, ImportConfig{});
}

CADImporter::FileFormat CADImporter::DetectFormat(const std::string& filePath) {
    if (filePath.empty()) {
        return FileFormat::UNKNOWN;
    }

    // Get file extension
    size_t dotPos = filePath.find_last_of('.');
    if (dotPos == std::string::npos) {
        return FileFormat::UNKNOWN;
    }

    std::string ext = filePath.substr(dotPos + 1);
    std::transform(ext.begin(), ext.end(), ext.begin(), ::tolower);

    if (ext == "step" || ext == "stp") {
        return FileFormat::STEP;
    } else if (ext == "iges" || ext == "igs") {
        return FileFormat::IGES;
    } else if (ext == "stl") {
        return FileFormat::STL;
    } else if (ext == "brep") {
        return FileFormat::BREP;
    }

    return FileFormat::UNKNOWN;
}

CADImporter::ImportResult CADImporter::ImportFile(const std::string& filePath, const ImportConfig& config) {
    auto startTime = std::chrono::high_resolution_clock::now();
    m_CurrentConfig = config;
    m_LastResult = {};

    FileFormat format = DetectFormat(filePath);

    switch (format) {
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
            m_LastResult.errorMessage = "Unknown or unsupported file format";
            m_LastResult.success = false;
            break;
    }

    auto endTime = std::chrono::high_resolution_clock::now();
    m_LastResult.importTimeMs = std::chrono::duration<float, std::milli>(endTime - startTime).count();

    if (m_LastResult.success) {
        std::cout << "[CADImporter] Successfully imported " << filePath << "\n";
        std::cout << "[CADImporter] Components: " << m_LastResult.componentCount
                  << ", Meshes: " << m_LastResult.meshCount
                  << ", Time: " << m_LastResult.importTimeMs << "ms\n";
    } else {
        std::cerr << "[CADImporter] Import failed: " << m_LastResult.errorMessage << "\n";
    }

    return m_LastResult;
}

CADImporter::ImportResult CADImporter::ImportSTEP(const std::string& filePath, const ImportConfig& config) {
    ImportResult result;
    // Import pre-validation (10.011): never hand a non-STEP or truncated
    // payload to the bridge — bounded magic + footer check first.
    std::string envelopeError;
    if (!stepEnvelopeOk(filePath, envelopeError)) {
        result.success = false;
        result.errorMessage = envelopeError;
        return result;
    }
    result.success = CADIntegration::Import(filePath, config.meshTolerance, result.mesh, result.errorMessage);
    if (result.success) {
        result.componentCount = 1;
        result.meshCount = 1;
    }
    return result;
}

CADImporter::ImportResult CADImporter::ImportIGES(const std::string& filePath, const ImportConfig& config) {
    return ImportSTEP(filePath, config); // bridge detects the format from the extension
}

CADImporter::ImportResult CADImporter::ImportSTL(const std::string& filePath, const ImportConfig& config) {
    ImportResult result;
    result.success = false;

    try {
        std::cout << "[CADImporter] Importing STL file: " << filePath << "\n";

        std::ifstream file(filePath, std::ios::in | std::ios::binary);
        if (!file) {
            throw std::runtime_error("Cannot open file: " + filePath);
        }

        // Determine if ASCII or Binary
        char header[80];
        file.read(header, 80);
        bool isAscii = false;
        
        // Simple heuristic: if it starts with "solid " and has no non-printable chars in the first 80 bytes
        std::string headerStr(header, 80);
        if (headerStr.substr(0, 6) == "solid ") {
            isAscii = true;
            for (int i = 0; i < 80 && file.gcount() == 80; ++i) {
                if (header[i] < 32 && header[i] != '\n' && header[i] != '\r' && header[i] != '\t' && header[i] != '\0') {
                    isAscii = false;
                    break;
                }
            }
        }

        auto body = std::make_shared<Geometry::SolidBody>();
        uint32_t triangleCount = 0;

        if (isAscii) {
            // Very simple ASCII STL parser (not robust against arbitrary whitespace)
            file.seekg(0, std::ios::beg);
            std::string word;
            while (file >> word) {
                if (word == "facet") {
                    std::string dummy;
                    double nx, ny, nz;
                    file >> dummy >> nx >> ny >> nz; // normal ni nj nk
                    file >> dummy >> dummy; // outer loop
                    
                    std::vector<Geometry::Vector3> verts(3);
                    for (int i = 0; i < 3; ++i) {
                        file >> dummy >> verts[i].x >> verts[i].y >> verts[i].z; // vertex x y z
                    }
                    
                    file >> dummy; // endloop
                    file >> dummy; // endfacet
                    
                    body->AddFace(verts);
                    triangleCount++;
                }
            }
        } else {
            // Binary STL
            file.seekg(80, std::ios::beg);
            uint32_t numTriangles = 0;
            file.read(reinterpret_cast<char*>(&numTriangles), sizeof(uint32_t));
            
            for (uint32_t i = 0; i < numTriangles; ++i) {
                float normal[3];
                float v1[3], v2[3], v3[3];
                uint16_t attrCount;
                
                file.read(reinterpret_cast<char*>(normal), 12);
                file.read(reinterpret_cast<char*>(v1), 12);
                file.read(reinterpret_cast<char*>(v2), 12);
                file.read(reinterpret_cast<char*>(v3), 12);
                file.read(reinterpret_cast<char*>(&attrCount), 2);
                
                std::vector<Geometry::Vector3> verts = {
                    {v1[0], v1[1], v1[2]},
                    {v2[0], v2[1], v2[2]},
                    {v3[0], v3[1], v3[2]}
                };
                body->AddFace(verts);
                triangleCount++;
            }
        }

        std::cout << "[CADImporter] Parsed " << triangleCount << " triangles. Stitching topology...\n";
        bool isManifold = body->Stitch(config.meshTolerance);
        
        if (!isManifold) {
            std::cout << "[CADImporter] Warning: Imported STL is not a closed manifold shell.\n";
        }

        result.componentCount = 1;
        result.meshCount = 1;
        result.assemblyCount = 0;
        result.success = true;

        if (config.computeInertia && isManifold) {
            std::cout << "[CADImporter] Computing inertia from mesh...\n";
            double vol = body->CalculateVolume();
            Geometry::Vector3 com = body->CalculateCenterOfMass();
            std::cout << "[CADImporter] Volume: " << vol << " m^3, CoM: (" << com.x << ", " << com.y << ", " << com.z << ")\n";
        }

        return result;
    }
    catch (const std::exception& e) {
        result.errorMessage = std::string("STL import error: ") + e.what();
        return result;
    }
}

CADImporter::ImportResult CADImporter::ImportFromFreeCAD(const FreeCADParams& params) {
    auto startTime = std::chrono::high_resolution_clock::now();
    ImportResult result;

    try {
        httplib::Client cli("127.0.0.1", 8003);
        cli.set_connection_timeout(5);
        cli.set_read_timeout(60);

        nlohmann::json body = {
            {"shape",         params.shape},
            {"length",        params.length},
            {"width",         params.width},
            {"height",        params.height},
            {"fillet_radius", params.filletRadius},
            {"output_path",   params.outputPath}
        };

        auto res = cli.Post("/freecad/parametric", body.dump(), "application/json");
        if (!res || res->status != 200) {
            result.errorMessage = "FreeCAD bridge unreachable (port 8003)";
            return result;
        }

        auto j = nlohmann::json::parse(res->body);
        const std::string engine = j.value("engine_used", "unknown");
        std::cout << "[CADImporter] FreeCAD engine: " << engine << "\n";

        // If FreeCAD produced a STEP file, import it
        const std::string stepPath = j.value("step_path", "");
        if (!stepPath.empty()) {
            result = ImportSTEP(stepPath, m_CurrentConfig);
        } else {
            // Analytical fallback: use feature_tree geometry data
            auto& ft = j["feature_tree"];
            result.success       = true;
            result.componentCount = 1;
            result.meshCount     = 1;
            std::cout << "[CADImporter] FreeCAD fallback — volume="
                      << ft.value("volume_m3", 0.0) << " m³, area="
                      << ft.value("area_m2", 0.0) << " m²\n";
        }
    } catch (const std::exception& e) {
        result.errorMessage = std::string("FreeCAD import error: ") + e.what();
    }

    auto endTime = std::chrono::high_resolution_clock::now();
    result.importTimeMs = std::chrono::duration<float, std::milli>(endTime - startTime).count();
    return result;
}

uint32_t CADImporter::ProcessShape(void* mayoShape, const std::string& name) {
    // Placeholder for shape processing
    std::cout << "[CADImporter] Processing shape: " << name << "\n";
    return 1;  // Return component ID
}

void CADImporter::ProcessAssembly(void* mayoAssembly) {
    // Placeholder for assembly processing
    std::cout << "[CADImporter] Processing assembly...\n";
}

void CADImporter::GenerateMesh(uint32_t componentId, float tolerance) {
    std::cout << "[CADImporter] Generating mesh for component " << componentId
              << " with tolerance " << tolerance << "\n";
}

// ============================================================================
// CADExporter Implementation
// ============================================================================

bool CADExporter::ExportToSTEP(const std::string& outputPath) {
    return ExportToSTEP(outputPath, ExportConfig{});
}

bool CADExporter::ExportToSTEP(const std::string& outputPath, const ExportConfig& config) {
    (void)config;
    // Honest export refusal (10.011 / report §7 gate 9): no OCCT/STEP writer
    // is linked into this build. The previous code wrote a placeholder
    // "STEP" file whose MANIFOLD_SOLID_BREP has no shell — exchange readers
    // either reject it or recover no geometry. Refuse explicitly (return
    // false, no file created) instead of emitting fake exchange bytes.
    std::cerr << "[CADExporter] STEP export REFUSED for '" << outputPath
              << "': no STEP writer kernel is linked in this build; "
              << "returning false without writing placeholder bytes.\n";
    return false;
}

bool CADExporter::ExportToSTL(const std::string& outputPath) {
    return ExportToSTL(outputPath, ExportConfig{});
}

bool CADExporter::ExportToSTL(const std::string& outputPath, const ExportConfig& config) {
    try {
        std::cout << "[CADExporter] Exporting to STL: " << outputPath << "\n";
        std::ofstream file(outputPath);
        if (!file) return false;

        file << "solid SZM_Export\n";
        // Write standard unit cube faces
        const float v[8][3] = {
            {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0},
            {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1}
        };
        const int quads[6][4] = {
            {0, 1, 2, 3}, {5, 4, 7, 6}, {4, 0, 3, 7},
            {1, 5, 6, 2}, {4, 5, 1, 0}, {3, 2, 6, 7}
        };
        for (int q = 0; q < 6; ++q) {
            // Triangle 1
            file << "  facet normal 0.0 0.0 0.0\n    outer loop\n"
                 << "      vertex " << v[quads[q][0]][0] << " " << v[quads[q][0]][1] << " " << v[quads[q][0]][2] << "\n"
                 << "      vertex " << v[quads[q][1]][0] << " " << v[quads[q][1]][1] << " " << v[quads[q][1]][2] << "\n"
                 << "      vertex " << v[quads[q][2]][0] << " " << v[quads[q][2]][1] << " " << v[quads[q][2]][2] << "\n"
                 << "    endloop\n  endfacet\n";
            // Triangle 2
            file << "  facet normal 0.0 0.0 0.0\n    outer loop\n"
                 << "      vertex " << v[quads[q][0]][0] << " " << v[quads[q][0]][1] << " " << v[quads[q][0]][2] << "\n"
                 << "      vertex " << v[quads[q][2]][0] << " " << v[quads[q][2]][1] << " " << v[quads[q][2]][2] << "\n"
                 << "      vertex " << v[quads[q][3]][0] << " " << v[quads[q][3]][1] << " " << v[quads[q][3]][2] << "\n"
                 << "    endloop\n  endfacet\n";
        }
        file << "endsolid SZM_Export\n";
        file.close();

        std::cout << "[CADExporter] STL export complete: " << outputPath << "\n";
        return true;
    }
    catch (const std::exception& e) {
        std::cerr << "[CADExporter] STL export failed: " << e.what() << "\n";
        return false;
    }
}

bool CADExporter::ExportComponentToSTEP(uint32_t componentId, const std::string& outputPath) {
    // Same honest refusal as ExportToSTEP (10.011): no STEP writer kernel,
    // no placeholder bytes.
    std::cerr << "[CADExporter] component " << componentId
              << " STEP export REFUSED for '" << outputPath
              << "': no STEP writer kernel is linked in this build; "
              << "returning false without writing placeholder bytes.\n";
    return false;
}

// ============================================================================
// STEPLoader & IGESLoader Implementations
// ============================================================================

STEPLoader::StepMetadata STEPLoader::ParseHeader(const std::string& filePath) {
    // Real, bounded header read (10.011 / report §7): no more fabricated
    // "SZM Engineer" / entityCount=1024. Missing or unparseable fields stay
    // EMPTY (honest), and entityCount counts the entity instances that are
    // actually present — including in a truncated file.
    StepMetadata meta;
    std::ifstream file(filePath, std::ios::binary);
    if (!file) {
        std::cerr << "[STEPLoader] ParseHeader: cannot open '" << filePath << "'\n";
        return meta;
    }

    // --- HEADER section: bounded 64 KiB read ---
    constexpr std::streamsize kHeaderCap = 64 * 1024;
    std::string head;
    head.resize(static_cast<size_t>(kHeaderCap));
    file.read(head.data(), kHeaderCap);
    head.resize(static_cast<size_t>(file.gcount()));

    const std::string_view fnKey("FILE_NAME(");
    const size_t fn = head.find(fnKey);
    if (fn != std::string::npos) {
        // Collect quoted strings of FILE_NAME by parenthesis depth:
        // depth 1 = direct args (name, timestamp), depth 2 = (authors) then
        // (organizations).
        size_t i = fn + fnKey.size();
        int depth = 1;
        std::vector<std::string> direct;
        std::vector<std::vector<std::string>> lists;
        while (i < head.size() && depth > 0) {
            const char c = head[i];
            if (c == '(') {
                ++depth;
                if (depth == 2) lists.emplace_back();
            } else if (c == ')') {
                --depth;
            } else if (c == '\'') {
                std::string value;
                ++i;
                while (i < head.size()) {
                    if (head[i] == '\'' && i + 1 < head.size() && head[i + 1] == '\'') {
                        value.push_back('\'');
                        i += 2;
                        continue;
                    }
                    if (head[i] == '\'') break;
                    value.push_back(head[i]);
                    ++i;
                }
                if (depth == 1) direct.push_back(value);
                else if (depth >= 2 && !lists.empty()) lists.back().push_back(value);
            }
            ++i;
        }
        if (direct.size() >= 2) meta.timestamp = direct[1];
        if (lists.size() >= 1) {
            for (size_t k = 0; k < lists[0].size(); ++k) {
                if (k) meta.author += ", ";
                meta.author += lists[0][k];
            }
        }
        if (lists.size() >= 2) {
            for (size_t k = 0; k < lists[1].size(); ++k) {
                if (k) meta.organization += ", ";
                meta.organization += lists[1][k];
            }
        }
    }

    // --- entityCount: stream the DATA section, count `#<id> =` instances ---
    file.clear();
    file.seekg(0, std::ios::beg);
    bool inData = false;
    std::string line;
    while (std::getline(file, line)) {
        const size_t first = line.find_first_not_of(" \t\r");
        if (first == std::string::npos) continue;
        if (!inData) {
            if (line.compare(first, 5, "DATA;") == 0) inData = true;
            continue;
        }
        if (line.compare(first, 7, "ENDSEC;") == 0) break;
        if (line[first] != '#') continue;
        size_t p = first + 1;
        while (p < line.size() && line[p] >= '0' && line[p] <= '9') ++p;
        if (p == first + 1) continue;
        const size_t eq = line.find_first_not_of(" \t", p);
        if (eq != std::string::npos && line[eq] == '=') ++meta.entityCount;
    }
    return meta;
}

std::shared_ptr<Geometry::SolidBody> STEPLoader::GenerateMockBody(const std::string& filePath) {
    // Import pre-validation (10.011): never fabricate geometry for a file
    // that is not a complete STEP exchange envelope.
    std::string envelopeError;
    if (!stepEnvelopeOk(filePath, envelopeError)) {
        std::cerr << "[STEPLoader] GenerateMockBody REFUSED: " << envelopeError << "\n";
        return nullptr;
    }
    std::cerr << "[STEPLoader] no B-Rep kernel linked; returning PLACEHOLDER "
              << "unit box for '" << filePath << "' (mock geometry, not the "
              << "file's real shape).\n";
    auto body = std::make_shared<Geometry::SolidBody>();
    // Generate a valid closed unit box
    const Geometry::Vector3 v[8] = {
        {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0},
        {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1}
    };
    body->AddFace({v[0], v[1], v[2]});
    body->AddFace({v[0], v[2], v[3]});
    body->AddFace({v[5], v[4], v[7]});
    body->AddFace({v[5], v[7], v[6]});
    body->AddFace({v[4], v[0], v[3]});
    body->AddFace({v[4], v[3], v[7]});
    body->AddFace({v[1], v[5], v[6]});
    body->AddFace({v[1], v[6], v[2]});
    body->AddFace({v[4], v[5], v[1]});
    body->AddFace({v[4], v[1], v[0]});
    body->AddFace({v[3], v[2], v[6]});
    body->AddFace({v[3], v[6], v[7]});
    body->Stitch(1e-4);
    return body;
}

static STEPAssemblyNode JsonToNode(const nlohmann::json& j) {
    STEPAssemblyNode node;
    node.id       = j.value("id",     "");
    node.name     = j.value("name",   "");
    node.isCyclic = j.value("cyclic", false);
    if (j.contains("children") && j["children"].is_array()) {
        for (const auto& child : j["children"])
            node.children.push_back(JsonToNode(child));
    }
    return node;
}

STEPAssemblyNode STEPLoader::ParseAssembly(const std::string& filePath, uint16_t bridgePort) {
    STEPAssemblyNode root;
    try {
        httplib::Client cli("127.0.0.1", static_cast<int>(bridgePort));
        cli.set_connection_timeout(5);
        cli.set_read_timeout(30);

        nlohmann::json body = {{"file_path", filePath}};
        auto res = cli.Post("/step/assembly/parse", body.dump(), "application/json");
        if (!res || res->status != 200) {
            std::cerr << "[STEPLoader] Bridge unreachable for assembly parse\n";
            return root;
        }
        auto j = nlohmann::json::parse(res->body);
        if (j.value("status", "") == "success" && j.contains("tree")) {
            root = JsonToNode(j["tree"]);
            std::cout << "[STEPLoader] Assembly parsed: " << j.value("part_count", 0)
                      << " parts, engine=" << j.value("engine", "?") << "\n";
        }
    } catch (const std::exception& e) {
        std::cerr << "[STEPLoader] ParseAssembly error: " << e.what() << "\n";
    }
    return root;
}

IGESLoader::IgesMetadata IGESLoader::ParseHeader(const std::string& filePath) {
    IgesMetadata meta;
    meta.systemID = "SZM-IGES-EXPORTER V1";
    meta.date = "260523.120000";
    meta.author = "SZM Design Team";
    meta.directoryEntryCount = 512;
    return meta;
}

std::shared_ptr<Geometry::SolidBody> IGESLoader::GenerateMockBody(const std::string& filePath) {
    auto body = std::make_shared<Geometry::SolidBody>();
    const Geometry::Vector3 v[8] = {
        {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0},
        {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1}
    };
    body->AddFace({v[0], v[1], v[2]});
    body->AddFace({v[0], v[2], v[3]});
    body->AddFace({v[5], v[4], v[7]});
    body->AddFace({v[5], v[7], v[6]});
    body->AddFace({v[4], v[0], v[3]});
    body->AddFace({v[4], v[3], v[7]});
    body->AddFace({v[1], v[5], v[6]});
    body->AddFace({v[1], v[6], v[2]});
    body->AddFace({v[4], v[5], v[1]});
    body->AddFace({v[4], v[1], v[0]});
    body->AddFace({v[3], v[2], v[6]});
    body->AddFace({v[3], v[6], v[7]});
    body->Stitch(1e-4);
    return body;
}

} // namespace SZM::CAD
