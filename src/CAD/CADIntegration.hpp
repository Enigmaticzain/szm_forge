#pragma once

#include "Geometry/MathTypes.hpp"
#include <cstdint>
#include <string>
#include <vector>

namespace SZM::CAD {
// Bridge coordinates are millimetres; positions here are converted to metres.
struct CADMesh {
    std::vector<Geometry::Vector3> vertices;
    std::vector<Geometry::Vector3> normals;
    std::vector<uint32_t> indices;
};

class CADIntegration {
public:
    static bool Import(const std::string& path, double tolerance, CADMesh& mesh,
                       std::string& error, int port = 8003);
};
}
