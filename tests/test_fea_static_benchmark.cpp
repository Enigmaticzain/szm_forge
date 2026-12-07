#include "FEA/LinearSolver.hpp"
#include "Materials/MaterialDatabase.hpp"

#include <cmath>
#include <iostream>
#include <string>

namespace {

void Require(bool condition, const std::string& message) {
    if (!condition) {
        std::cerr << "FAIL: " << message << '\n';
        std::exit(1);
    }
}

SZM::FEA::FEAMesh MakeUnitTet() {
    using namespace SZM::FEA;
    FEAMesh mesh;
    mesh.Nodes.push_back({0, Vec3d(0.0, 0.0, 0.0)});
    mesh.Nodes.push_back({1, Vec3d(1.0, 0.0, 0.0)});
    mesh.Nodes.push_back({2, Vec3d(0.0, 1.0, 0.0)});
    mesh.Nodes.push_back({3, Vec3d(0.0, 0.0, 1.0)});

    FEAElement element;
    element.ID = 0;
    element.NodeIDs = {0, 1, 2, 3};
    element.MaterialID = "MAT-STEEL-STRUCT";
    mesh.Elements.push_back(element);

    // Constrain the three nodes opposite node 1. Only the loaded node's X
    // displacement remains free; this is a closed-form one-element patch test.
    mesh.BCs = {
        {0, true, true, true},
        {2, true, true, true},
        {3, true, true, true},
        {1, false, true, true}
    };
    mesh.Loads.push_back({1, Vec3d(1000.0, 0.0, 0.0)});
    return mesh;
}

} // namespace

int main() {
    using namespace SZM::FEA;
    SZM::Materials::MaterialDatabase::GetInstance().LoadBuiltinMaterials();

    auto mesh = MakeUnitTet();
    LinearStaticSolver solver(mesh);
    solver.AssembleSystem();
    Require(solver.IsMeshValid(), "well-formed Tet4 mesh validates");
    solver.ApplyBoundaryConditions();
    Require(solver.Solve(), "constrained Tet4 benchmark solves");
    solver.CalculateStresses();

    // Unit tetrahedron volume is 1/6 m^3. With node 1 as the only free DOF,
    // equilibrium gives sigma_xx = F / volume = 6000 Pa. The other normal
    // stresses are the constrained Poisson response, nu/(1-nu)*sigma_xx;
    // compare the resulting von Mises invariant, not just sigma_xx. This
    // exercises assembly, boundary elimination, solve, and stress recovery.
    constexpr double sigmaXXPa = 6000.0;
    constexpr double poissonRatio = 0.30;
    constexpr double expectedStressPa = sigmaXXPa * (1.0 - 2.0 * poissonRatio) / (1.0 - poissonRatio);
    const double stressError = std::abs(mesh.Nodes[1].VonMisesStress - expectedStressPa);
    Require(std::abs(mesh.Elements[0].StressTensor(0) - sigmaXXPa) < sigmaXXPa * 1e-8,
            "recovered axial stress matches F divided by tetrahedron volume");
    Require(stressError < expectedStressPa * 1e-8,
            "Von Mises recovery matches the analytical constrained unit-tet benchmark");
    Require(mesh.Nodes[1].Displacement.x() > 0.0,
            "loaded node displaces in the applied force direction");
    for (const auto& node : mesh.Nodes) {
        Require(node.Displacement.allFinite(), "all nodal displacements remain finite");
        Require(std::isfinite(node.VonMisesStress), "all nodal stresses remain finite");
    }

    auto degenerate = MakeUnitTet();
    degenerate.Nodes[3].Position = degenerate.Nodes[2].Position;
    LinearStaticSolver degenerateSolver(degenerate);
    degenerateSolver.AssembleSystem();
    Require(!degenerateSolver.IsMeshValid(), "degenerate Tet4 is rejected");
    Require(!degenerateSolver.GetValidationError().empty(), "invalid mesh explains why it was rejected");
    Require(!degenerateSolver.Solve(), "invalid mesh cannot return a nominal solution");

    auto quadratic = MakeUnitTet();
    quadratic.Elements[0].NodeIDs = {0, 1, 2, 3, 0, 1, 2, 3, 0, 1};
    LinearStaticSolver quadraticSolver(quadratic);
    quadraticSolver.AssembleSystem();
    Require(!quadraticSolver.IsMeshValid(), "unimplemented Tet10 is explicitly rejected");
    Require(quadraticSolver.GetValidationError().find("Tet4") != std::string::npos,
            "unsupported element order is identified in validation diagnostics");

    auto badReference = MakeUnitTet();
    badReference.Loads[0].NodeID = badReference.Nodes.size();
    LinearStaticSolver badReferenceSolver(badReference);
    badReferenceSolver.AssembleSystem();
    Require(!badReferenceSolver.IsMeshValid(), "out-of-range load node is rejected");

    std::cout << "FEA Tet4 analytical benchmark and invalid-mesh cases passed.\n";
    return 0;
}
