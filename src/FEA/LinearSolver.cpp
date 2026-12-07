#include "LinearSolver.hpp"
#include "../Materials/MaterialDatabase.hpp"
#include <algorithm>
#include <iostream>
#include <cmath>
#include <unordered_set>
#include <limits>

namespace SZM::FEA {

namespace {
    bool ComputeTetStrainMatrix(const SZM::FEA::FEAMesh& mesh,
                                const SZM::FEA::FEAElement& el,
                                Eigen::Matrix<double, 6, 12>& outB,
                                double& outVolume)
    {
        if (el.NodeIDs.size() < 4) return false;
        const size_t n0 = el.NodeIDs[0], n1 = el.NodeIDs[1], n2 = el.NodeIDs[2], n3 = el.NodeIDs[3];
        if (n0 >= mesh.Nodes.size() || n1 >= mesh.Nodes.size() ||
            n2 >= mesh.Nodes.size() || n3 >= mesh.Nodes.size()) {
            return false;
        }

        const SZM::FEA::Vec3d& p0 = mesh.Nodes[n0].Position;
        const SZM::FEA::Vec3d& p1 = mesh.Nodes[n1].Position;
        const SZM::FEA::Vec3d& p2 = mesh.Nodes[n2].Position;
        const SZM::FEA::Vec3d& p3 = mesh.Nodes[n3].Position;

        Eigen::Matrix4d M;
        M << 1.0, p0.x(), p0.y(), p0.z(),
             1.0, p1.x(), p1.y(), p1.z(),
             1.0, p2.x(), p2.y(), p2.z(),
             1.0, p3.x(), p3.y(), p3.z();

        const double determinant = M.determinant();
        outVolume = std::abs(determinant) / 6.0;
        const double characteristicLength = std::max({
            (p1 - p0).norm(), (p2 - p0).norm(), (p3 - p0).norm(),
            (p2 - p1).norm(), (p3 - p1).norm(), (p3 - p2).norm()
        });
        if (!std::isfinite(outVolume) || characteristicLength <= 0.0 ||
            outVolume <= std::pow(characteristicLength, 3) * 1e-12) return false;

        const Eigen::Matrix4d invM = M.inverse();
        outB.setZero();
        for (int i = 0; i < 4; ++i) {
            const double b = invM(1, i);
            const double c = invM(2, i);
            const double d = invM(3, i);
            const int col = i * 3;

            outB(0, col + 0) = b;
            outB(1, col + 1) = c;
            outB(2, col + 2) = d;

            outB(3, col + 0) = c;
            outB(3, col + 1) = b;

            outB(4, col + 1) = d;
            outB(4, col + 2) = c;

            outB(5, col + 0) = d;
            outB(5, col + 2) = b;
        }
        return true;
    }
} // namespace

LinearStaticSolver::LinearStaticSolver(FEAMesh& mesh) : m_Mesh(mesh) {
    m_DOFCount = m_Mesh.Nodes.size() * 3;
    m_K.resize(static_cast<int>(m_DOFCount), static_cast<int>(m_DOFCount));
    m_F = Eigen::VectorXd::Zero(static_cast<int>(m_DOFCount));
    m_U = Eigen::VectorXd::Zero(static_cast<int>(m_DOFCount));
}

bool LinearStaticSolver::ValidateMesh() {
    m_ValidationError.clear();
    m_MeshValid = false;
    m_SystemAssembled = false;
    m_Solved = false;

    const auto fail = [this](const std::string& reason) {
        m_ValidationError = reason;
        return false;
    };

    if (m_Mesh.Nodes.empty()) return fail("Mesh has no nodes.");
    if (m_Mesh.Elements.empty()) return fail("Mesh has no elements.");
    if (m_Mesh.Nodes.size() > static_cast<size_t>(std::numeric_limits<int>::max() / 3)) {
        return fail("Mesh exceeds the supported sparse-matrix index range.");
    }

    for (size_t i = 0; i < m_Mesh.Nodes.size(); ++i) {
        const auto& node = m_Mesh.Nodes[i];
        if (node.ID != i) return fail("Node IDs must be zero-based indices into FEAMesh::Nodes.");
        if (!node.Position.allFinite()) return fail("Mesh contains a non-finite node coordinate.");
    }

    std::vector<bool> usedNodes(m_Mesh.Nodes.size(), false);
    for (const auto& element : m_Mesh.Elements) {
        if (element.NodeIDs.size() != 4) {
            return fail("LinearStaticSolver supports Tet4 elements only; quadratic Tet10 elements are not implemented.");
        }

        std::unordered_set<size_t> uniqueNodes;
        for (const size_t nodeId : element.NodeIDs) {
            if (nodeId >= m_Mesh.Nodes.size()) return fail("Element references a node outside the mesh.");
            if (!uniqueNodes.insert(nodeId).second) return fail("Tet4 element contains a repeated node index.");
            usedNodes[nodeId] = true;
        }

        Eigen::Matrix<double, 6, 12> B;
        double volume = 0.0;
        if (!ComputeTetStrainMatrix(m_Mesh, element, B, volume)) {
            return fail("Mesh contains a degenerate or numerically singular Tet4 element.");
        }

        double youngsModulus = 200e9;
        double poissonRatio = 0.30;
        if (const auto material = Materials::MaterialDatabase::GetInstance().GetMaterial(element.MaterialID)) {
            youngsModulus = material->youngsModulus * 1e9;
            poissonRatio = material->poissonsRatio;
        }
        if (!std::isfinite(youngsModulus) || youngsModulus <= 0.0 ||
            !std::isfinite(poissonRatio) || poissonRatio <= -1.0 || poissonRatio >= 0.5) {
            return fail("Element material has invalid isotropic elastic properties (E must be positive and -1 < nu < 0.5).");
        }
    }
    if (std::find(usedNodes.begin(), usedNodes.end(), false) != usedNodes.end()) {
        return fail("Mesh contains an unconnected node.");
    }

    for (const auto& bc : m_Mesh.BCs) {
        if (bc.NodeID >= m_Mesh.Nodes.size()) return fail("Boundary condition references a node outside the mesh.");
    }
    for (const auto& load : m_Mesh.Loads) {
        if (load.NodeID >= m_Mesh.Nodes.size()) return fail("Nodal load references a node outside the mesh.");
        if (!load.Force.allFinite()) return fail("Mesh contains a non-finite nodal load.");
    }

    m_MeshValid = true;
    return true;
}

// ----------------------------------------------- AssembleSystem -----
void LinearStaticSolver::AssembleSystem() {
    m_F.setZero();
    m_K.setZero();
    if (!ValidateMesh()) return;
    std::vector<Eigen::Triplet<double>> triplets;
    triplets.reserve(m_Mesh.Elements.size() * 144); // 12×12 per Tet

    // Assemble nodal force vector
    for (const auto& load : m_Mesh.Loads) {
        const size_t dof = static_cast<size_t>(load.NodeID) * 3;
        if (dof + 2 >= m_DOFCount) continue;
        m_F(static_cast<Eigen::Index>(dof))     += load.Force.x();
        m_F(static_cast<Eigen::Index>(dof + 1)) += load.Force.y();
        m_F(static_cast<Eigen::Index>(dof + 2)) += load.Force.z();
    }

    // Assemble global stiffness [K] via element scatter
    for (const auto& el : m_Mesh.Elements) {
        Eigen::MatrixXd ke = ComputeElementStiffness(el);
        for (size_t i = 0; i < el.NodeIDs.size(); ++i) {
            if (el.NodeIDs[i] >= m_Mesh.Nodes.size()) continue;
            for (size_t j = 0; j < el.NodeIDs.size(); ++j) {
                if (el.NodeIDs[j] >= m_Mesh.Nodes.size()) continue;
                int row = static_cast<int>(el.NodeIDs[i]) * 3;
                int col = static_cast<int>(el.NodeIDs[j]) * 3;
                for (int d1 = 0; d1 < 3; ++d1)
                    for (int d2 = 0; d2 < 3; ++d2)
                        triplets.emplace_back(row+d1, col+d2,
                                              ke(static_cast<int>(i)*3+d1,
                                                 static_cast<int>(j)*3+d2));
            }
        }
    }

    m_K.setFromTriplets(triplets.begin(), triplets.end());
    m_SystemAssembled = true;
}

// -------------------------------------- ApplyBoundaryConditions -----
void LinearStaticSolver::ApplyBoundaryConditions() {
    if (!m_MeshValid || !m_SystemAssembled || m_DOFCount == 0) return;

    std::vector<bool> constrainedDofs(m_DOFCount, false);
    for (const auto& bc : m_Mesh.BCs) {
        if (bc.NodeID >= m_Mesh.Nodes.size()) continue;
        size_t base = static_cast<size_t>(bc.NodeID) * 3;
        if (base + 2 >= m_DOFCount) continue;
        if (bc.FixX) constrainedDofs[base + 0] = true;
        if (bc.FixY) constrainedDofs[base + 1] = true;
        if (bc.FixZ) constrainedDofs[base + 2] = true;
    }

    // Zero only existing sparse entries on constrained rows/columns without O(N^2) fill-in.
    for (int col = 0; col < m_K.outerSize(); ++col) {
        const bool colConstrained = constrainedDofs[static_cast<size_t>(col)];
        for (Eigen::SparseMatrix<double>::InnerIterator it(m_K, col); it; ++it) {
            const int row = static_cast<int>(it.row());
            if (colConstrained || constrainedDofs[static_cast<size_t>(row)]) {
                it.valueRef() = (row == col && colConstrained) ? 1.0 : 0.0;
            }
        }
    }

    for (size_t dof = 0; dof < m_DOFCount; ++dof) {
        if (!constrainedDofs[dof]) continue;
        const auto d = static_cast<Eigen::Index>(dof);
        if (m_K.coeff(d, d) == 0.0) {
            m_K.coeffRef(d, d) = 1.0;
        }
        m_F(d) = 0.0;
    }
    m_K.prune(0.0);
}

// ---------------------------------------------------------------- Solve
bool LinearStaticSolver::Solve() {
    m_Solved = false;
    if (!m_MeshValid || !m_SystemAssembled || m_DOFCount == 0) return false;

    Eigen::ConjugateGradient<Eigen::SparseMatrix<double>,
                              Eigen::Lower | Eigen::Upper> cg;
    cg.compute(m_K);
    if (cg.info() != Eigen::Success) {
        std::cerr << "[SZM FEA] Decomposition failed — "
                     "check BCs (matrix may be singular).\n";
        return false;
    }

    m_U = cg.solve(m_F);
    if (cg.info() != Eigen::Success || !m_U.allFinite()) {
        std::cerr << "[SZM FEA] PCG solver failed to converge to a finite solution.\n";
        return false;
    }

    m_Solved = true;
    // Write displacements back to nodes
    for (auto& node : m_Mesh.Nodes) {
        const size_t dof = static_cast<size_t>(node.ID) * 3;
        if (dof + 2 >= m_DOFCount) continue;
        node.Displacement = Vec3d(m_U(static_cast<Eigen::Index>(dof)),
                                  m_U(static_cast<Eigen::Index>(dof + 1)),
                                  m_U(static_cast<Eigen::Index>(dof + 2)));
    }
    std::cout << "[SZM FEA] Linear static solve complete. "
              << "Iterations: " << cg.iterations()
              << " | Error: " << cg.error() << "\n";
    return true;
}

// -------------------------------------------- CalculateStresses -----
void LinearStaticSolver::CalculateStresses() {
    if (!m_MeshValid || !m_Solved) return;

    std::vector<double> nodalStressSum(m_Mesh.Nodes.size(), 0.0);
    std::vector<int> nodalElementCount(m_Mesh.Nodes.size(), 0);

    for (auto& node : m_Mesh.Nodes) {
        node.VonMisesStress = 0.0;
    }

    for (auto& el : m_Mesh.Elements) {
        auto optMat = SZM::Materials::MaterialDatabase::GetInstance()
                          .GetMaterial(el.MaterialID);
        double E = 200e9;
        double nu = 0.30;
        if (optMat) {
            E = optMat->youngsModulus * 1e9; // GPa -> Pa
            nu = optMat->poissonsRatio;
        }
        Mat6d D = ComputeConstitutiveMatrix(E, nu);

        Eigen::Matrix<double, 6, 12> B;
        double volume = 0.0;
        if (ComputeTetStrainMatrix(m_Mesh, el, B, volume)) {
            Eigen::Matrix<double, 12, 1> uEl = Eigen::Matrix<double, 12, 1>::Zero();
            for (size_t i = 0; i < 4; ++i) {
                const size_t dof = static_cast<size_t>(el.NodeIDs[i]) * 3;
                if (dof + 2 < m_DOFCount) {
                    uEl(static_cast<int>(i) * 3 + 0) = m_U(static_cast<Eigen::Index>(dof + 0));
                    uEl(static_cast<int>(i) * 3 + 1) = m_U(static_cast<Eigen::Index>(dof + 1));
                    uEl(static_cast<int>(i) * 3 + 2) = m_U(static_cast<Eigen::Index>(dof + 2));
                }
            }
            el.StrainTensor = B * uEl;
        }

        el.StressTensor = D * el.StrainTensor;

        double sxx = el.StressTensor(0), syy = el.StressTensor(1);
        double szz = el.StressTensor(2), txy = el.StressTensor(3);
        double tyz = el.StressTensor(4), tzx = el.StressTensor(5);

        double vm = std::sqrt(0.5 * (
            std::pow(sxx-syy, 2) + std::pow(syy-szz, 2) + std::pow(szz-sxx, 2) +
            6.0*(txy*txy + tyz*tyz + tzx*tzx)));

        for (size_t nid : el.NodeIDs) {
            if (nid < m_Mesh.Nodes.size()) {
                nodalStressSum[nid] += vm;
                nodalElementCount[nid] += 1;
            }
        }
    }

    for (size_t i = 0; i < m_Mesh.Nodes.size(); ++i) {
        if (nodalElementCount[i] > 0) {
            m_Mesh.Nodes[i].VonMisesStress = nodalStressSum[i] / nodalElementCount[i];
        }
    }
}

// ---------------------------------------- ComputeConstitutiveMatrix -
Mat6d LinearStaticSolver::ComputeConstitutiveMatrix(double E, double nu) {
    Mat6d D = Mat6d::Zero();
    double f = E / ((1.0 + nu) * (1.0 - 2.0*nu));
    D(0,0)=D(1,1)=D(2,2) = f*(1.0-nu);
    D(0,1)=D(0,2)=D(1,0)=D(1,2)=D(2,0)=D(2,1) = f*nu;
    D(3,3)=D(4,4)=D(5,5) = f*(1.0-2.0*nu)/2.0;
    return D;
}

// ----------------------------------------- ComputeElementStiffness --
Eigen::MatrixXd LinearStaticSolver::ComputeElementStiffness(const FEAElement& el) {
    const size_t nodeCount = el.NodeIDs.size();
    if (nodeCount != 4) {
        return Eigen::MatrixXd::Zero(static_cast<Eigen::Index>(nodeCount * 3),
                                     static_cast<Eigen::Index>(nodeCount * 3));
    }
    constexpr int dofs = 12;

    double E = 200e9;
    double nu = 0.30;
    if (auto mat = SZM::Materials::MaterialDatabase::GetInstance().GetMaterial(el.MaterialID)) {
        E = mat->youngsModulus * 1e9; // GPa -> Pa
        nu = mat->poissonsRatio;
    }
    const Mat6d D = ComputeConstitutiveMatrix(E, nu);

    Eigen::Matrix<double, 6, 12> B;
    double volume = 0.0;
    if (!ComputeTetStrainMatrix(m_Mesh, el, B, volume)) {
        return Eigen::MatrixXd::Zero(dofs, dofs);
    }

    Eigen::Matrix<double, 12, 12> ke = B.transpose() * D * B * volume;
    return 0.5 * (ke + ke.transpose());
}

} // namespace SZM::FEA
