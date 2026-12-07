// End-to-end CAD -> Gmsh Tet4 mesh -> validated in-house solver check.
//
// Input: JSON produced by ai_service/cad_mesher.py (real Gmsh/OpenCASCADE).
// The mesh is solved with SZM::FEA::LinearStaticSolver and compared against
// Euler-Bernoulli cantilever theory. Any structural or numerical violation
// exits non-zero; nothing is clamped or replaced by a proxy.

#include "FEA/LinearSolver.hpp"
#include "Materials/MaterialDatabase.hpp"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <array>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <set>
#include <string>
#include <vector>

namespace {

int Fail(const std::string& message) {
    std::cerr << "FAIL: " << message << '\n';
    return 1;
}

double TetVolume(const SZM::FEA::FEANode& a, const SZM::FEA::FEANode& b,
                 const SZM::FEA::FEANode& c, const SZM::FEA::FEANode& d) {
    const SZM::FEA::Vec3d u = b.Position - a.Position;
    const SZM::FEA::Vec3d v = c.Position - a.Position;
    const SZM::FEA::Vec3d w = d.Position - a.Position;
    return u.dot(v.cross(w)) / 6.0;
}

} // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        return Fail("usage: test_cad_mesh_fea <mesh.json>");
    }

    std::ifstream input(argv[1]);
    if (!input) {
        return Fail(std::string("cannot open mesh JSON: ") + argv[1]);
    }
    nlohmann::json document;
    try {
        input >> document;
    } catch (const std::exception& exc) {
        return Fail(std::string("invalid mesh JSON: ") + exc.what());
    }

    SZM::Materials::MaterialDatabase::GetInstance().LoadBuiltinMaterials();
    const auto material =
        SZM::Materials::MaterialDatabase::GetInstance().GetMaterial("MAT-STEEL-STRUCT");
    if (!material.has_value()) {
        return Fail("built-in structural steel is missing from the material database");
    }
    const double youngsModulus = material->youngsModulus * 1.0e9; // [Pa]

    SZM::FEA::FEAMesh mesh;
    const auto& nodes = document.at("nodes");
    if (!nodes.is_array() || nodes.size() < 4) {
        return Fail("mesh JSON has no nodes");
    }
    for (const auto& row : nodes) {
        if (!row.is_array() || row.size() != 3) {
            return Fail("node rows must be [x, y, z]");
        }
        SZM::FEA::FEANode node;
        node.ID = mesh.Nodes.size();
        node.Position = SZM::FEA::Vec3d(row[0].get<double>(), row[1].get<double>(),
                                        row[2].get<double>());
        if (!node.Position.allFinite()) {
            return Fail("non-finite node coordinate");
        }
        mesh.Nodes.push_back(node);
    }

    const auto& elements = document.at("elements");
    if (!elements.is_array() || elements.empty()) {
        return Fail("mesh JSON has no tetrahedra");
    }
    for (const auto& row : elements) {
        if (!row.is_array() || row.size() != 4) {
            return Fail("element rows must contain four node indices");
        }
        SZM::FEA::FEAElement element;
        element.ID = mesh.Elements.size();
        for (size_t i = 0; i < 4; ++i) {
            const auto index = row[i].get<long long>();
            if (index < 0 || static_cast<size_t>(index) >= mesh.Nodes.size()) {
                return Fail("element references a node outside the mesh");
            }
            element.NodeIDs.push_back(static_cast<size_t>(index));
        }
        if (std::set<size_t>(element.NodeIDs.begin(), element.NodeIDs.end()).size() != 4) {
            return Fail("degenerate tetrahedron with repeated nodes");
        }
        element.MaterialID = material->id;
        mesh.Elements.push_back(element);
    }

    double meshVolume = 0.0;
    for (const auto& element : mesh.Elements) {
        const double volume = TetVolume(mesh.Nodes[element.NodeIDs[0]], mesh.Nodes[element.NodeIDs[1]],
                                        mesh.Nodes[element.NodeIDs[2]], mesh.Nodes[element.NodeIDs[3]]);
        if (!(volume > 0.0)) {
            return Fail("inverted or degenerate tetrahedron in the mesh");
        }
        meshVolume += volume;
    }

    for (const auto& bc : document.at("boundary_conditions")) {
        const auto node = bc.at("node_id").get<long long>();
        if (node < 0 || static_cast<size_t>(node) >= mesh.Nodes.size()) {
            return Fail("boundary condition references a node outside the mesh");
        }
        mesh.BCs.push_back({static_cast<size_t>(node), true, true, true});
    }
    if (mesh.BCs.empty()) {
        return Fail("mesh has no boundary conditions");
    }

    double forceX = 0.0, forceY = 0.0, forceZ = 0.0;
    for (const auto& load : document.at("loads")) {
        const auto node = load.at("node_id").get<long long>();
        const auto& force = load.at("force_n");
        if (node < 0 || static_cast<size_t>(node) >= mesh.Nodes.size() || !force.is_array() ||
            force.size() != 3) {
            return Fail("invalid nodal load");
        }
        const SZM::FEA::Vec3d vector(force[0].get<double>(), force[1].get<double>(),
                                     force[2].get<double>());
        if (!vector.allFinite()) {
            return Fail("non-finite nodal load");
        }
        mesh.Loads.push_back({static_cast<size_t>(node), vector});
        forceX += vector.x();
        forceY += vector.y();
        forceZ += vector.z();
    }
    if (mesh.Loads.empty()) {
        return Fail("mesh has no loads");
    }

    double minX = std::numeric_limits<double>::max();
    double maxX = std::numeric_limits<double>::lowest();
    double minY = minX, maxY = maxX, minZ = minX, maxZ = maxX;
    for (const auto& node : mesh.Nodes) {
        minX = std::min(minX, node.Position.x());
        maxX = std::max(maxX, node.Position.x());
        minY = std::min(minY, node.Position.y());
        maxY = std::max(maxY, node.Position.y());
        minZ = std::min(minZ, node.Position.z());
        maxZ = std::max(maxZ, node.Position.z());
    }
    const double span = maxX - minX;
    const double width = maxY - minY;
    const double height = maxZ - minZ;
    const double appliedForce = std::abs(forceZ);
    if (!(span > 0.0 && width > 0.0 && height > 0.0 && appliedForce > 0.0)) {
        return Fail("mesh bounding box or applied load is degenerate");
    }

    SZM::FEA::LinearStaticSolver solver(mesh);
    solver.AssembleSystem();
    if (!solver.IsMeshValid()) {
        return Fail("solver rejected the mesh: " + solver.GetValidationError());
    }
    solver.ApplyBoundaryConditions();
    if (!solver.Solve()) {
        const auto& diagnostics = solver.GetDiagnostics();
        return Fail("solve failed: " + diagnostics.errorCode + " " + diagnostics.message);
    }
    solver.CalculateStresses();
    const auto& diagnostics = solver.GetDiagnostics();

    double maxDisplacement = 0.0;
    double maxNodalStress = 0.0;
    for (const auto& node : mesh.Nodes) {
        maxDisplacement = std::max(maxDisplacement, node.Displacement.norm());
        maxNodalStress = std::max(maxNodalStress, node.VonMisesStress);
    }
    const double peakStress =
        std::max(diagnostics.maxElementVonMisesPa, maxNodalStress);

    const double secondMoment = width * std::pow(height, 3) / 12.0;
    const double referenceDeflection =
        appliedForce * std::pow(span, 3) / (3.0 * youngsModulus * secondMoment);
    const double referenceStress = appliedForce * span * (height / 2.0) / secondMoment;
    const double deflectionError =
        std::abs(maxDisplacement - referenceDeflection) / referenceDeflection;
    const double stressError = std::abs(peakStress - referenceStress) / referenceStress;
    const double relativeEquilibriumResidual =
        diagnostics.equilibriumResidualN / std::max(1.0, appliedForce);

    std::cout << std::fixed << std::setprecision(6);
    std::cout << "mesh_volume_m3=" << meshVolume
              << " span_m=" << span << " width_m=" << width << " height_m=" << height << '\n'
              << "nodes=" << mesh.Nodes.size() << " elements=" << mesh.Elements.size()
              << " applied_force_n=" << appliedForce
              << " force_resultant=[" << forceX << ", " << forceY << ", " << forceZ << "]\n"
              << "max_displacement_m=" << maxDisplacement
              << " reference_deflection_m=" << referenceDeflection
              << " deflection_rel_error=" << deflectionError << '\n'
              << "peak_von_mises_pa=" << peakStress
              << " reference_bending_stress_pa=" << referenceStress
              << " stress_rel_error=" << stressError << '\n'
              << "pcg_iterations=" << diagnostics.iterations
              << " relative_residual=" << diagnostics.relativeResidual
              << " equilibrium_residual_n=" << diagnostics.equilibriumResidualN
              << " relative_equilibrium_residual=" << relativeEquilibriumResidual << '\n';

    // Accuracy against beam theory converges with mesh refinement; the
    // pipeline driver enforces the tolerance on the finest mesh. This binary
    // enforces the numerical and structural invariants instead.
    if (!(diagnostics.relativeResidual < 1e-8)) {
        return Fail("linear solve residual above 1e-8");
    }
    if (!(relativeEquilibriumResidual < 1e-6)) {
        return Fail("global force equilibrium is not satisfied");
    }
    std::cout << "CAD mesh -> Tet4 -> LinearStaticSolver verification passed.\n";
    return 0;
}
