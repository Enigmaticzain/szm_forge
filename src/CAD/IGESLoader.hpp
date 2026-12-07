#pragma once

#include <cstdint>
#include <string>

namespace SZM::CAD {

/**
 * @class IGESLoader
 * @brief IGES header (Start/Global section) parser.
 *
 * Geometry translation is performed by the OpenCascade kernel through
 * CADImporter::ImportIGES; this class reads and reports the file's own header
 * values and never synthesises stand-in geometry.
 */
class IGESLoader {
public:
    struct IgesMetadata {
        std::string systemID;
        std::string date;
        std::string author;
        std::string organization;
        std::string units;
        uint32_t directoryEntryCount = 0;
        std::string error;
    };

    /** Parse the Start and Global sections of an IGES file. */
    static IgesMetadata ParseHeader(const std::string& filePath);
};

} // namespace SZM::CAD
