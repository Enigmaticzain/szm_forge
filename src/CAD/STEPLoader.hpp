#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace SZM::CAD {

/**
 * @struct STEPAssemblyNode
 * @brief One node in the STEP product hierarchy tree.
 */
struct STEPAssemblyNode {
    std::string              id;
    std::string              name;
    bool                     isCyclic = false;
    std::vector<STEPAssemblyNode> children;
};

/**
 * @class STEPLoader
 * @brief STEP header metadata (parsed from the file) and assembly hierarchy
 *        (parsed by the Python bridge through OpenCascade XCAF).
 *
 * Geometry import is owned by CADImporter::ImportSTEP through the kernel
 * service; this class no longer fabricates stand-in bodies.
 */
class STEPLoader {
public:
    struct StepMetadata {
        std::string author;
        std::string organization;
        std::string timestamp;
        std::string schema;
        std::string fileName;
        std::string units;
        uint32_t entityCount = 0;
        std::string error;
    };

    /** Parse the ISO-10303-21 HEADER section. Values are read, never invented. */
    static StepMetadata ParseHeader(const std::string& filePath);

    /**
     * @brief Parse full assembly hierarchy from a STEP file via the Python bridge.
     * @param filePath  Absolute path to the .step / .stp file.
     * @param bridgePort  Port of the external_engine_bridge (default 8003).
     * @return Root assembly node; name=="" on failure (caller reports a warning).
     */
    static STEPAssemblyNode ParseAssembly(const std::string& filePath, uint16_t bridgePort = 8003);
};

} // namespace SZM::CAD
