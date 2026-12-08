#include "LinearSolver.hpp"
#include "../Materials/MaterialDatabase.hpp"
#include <Eigen/SparseCholesky>
#include <array>
#include <algorithm>
#include <cmath>
#include <limits>

namespace SZM::FEA {

namespace {
    bool ComputeTetStrainMatrix(const SZM::FEA::FEAMesh& mesh,
                                const SZM::FEA::FEAElement& el,
                                const std::unordered_map<size_t, size_t>& idToIndex,
                                bool isContiguous,
                                std::array<size_t, 4>& outIdx,
                                Eigen::Matrix<double, 6, 12>& outB,
                                double& outVolume)
    {
        if (el.NodeIDs.size() != 4) return false;
        for (int k = 0; k < 4; ++k) {
            const size_t id = el.NodeIDs[static_cast<size_t>(k)];
            if (isContiguous) {
                if (id >= mesh.Nodes.size()) return false;
                outIdx[static_cast<size_t>(k)] = id;
            } else {
                auto it = idToIndex.find(id);
                if (it == idToIndex.end()) return false;
                outIdx[static_cast<size_t>(k)] = it->second;
            }
        }

        const Vec3d& p0 = mesh.Nodes[outIdx[0]].Position;
        const Vec3d& p1 = mesh.Nodes[outIdx[1]].Position;
        const Vec3d& p2 = mesh.Nodes[outIdx[2]].Position;
        const Vec3d& p3 = mesh.Nodes[outIdx[3]].Position;
        if (!p0.allFinite() || !p1.allFinite() || !p2.allFinite() || !p3.allFinite()) return false;

        // Scale-aware degeneracy check: 6*V = det relative to longest edge cubed.
        const double lmax = std::max({(p1 - p0).norm(), (p2 - p0).norm(), (p3 - p0).norm(),
                                      (p2 - p1).norm(), (p3 - p1).norm(), (p3 - p2).norm()});
        if (!(lmax > 0.0) || !std::isfinite(lmax)) return false;

        Eigen::Matrix4d M;
        M << 1.0, p0.x(), p0.y(), p0.z(),
             1.0, p1.x(), p1.y(), p1.z(),
             1.0, p2.x(), p2.y(), p2.z(),
             1.0, p3.x(), p3.y(), p3.z();

        // Shift coordinates relative to p0 to avoid determinant cancellation far from origin.
        const Vec3d e1 = p1 - p0, e2 = p2 - p0, e3 = p3 - p0;
        const double det = e1.dot(e2.cross(e3));
        const double scale3 = lmax * lmax * lmax;
        if (!std::isfinite(det) || std::abs(det) <= 1e-12 * scale3) return false;

        outVolume = std::abs(det) / 6.0;

        // Solve M^T * G = I(1:3,:) directly on shifted coordinates for shape-function gradients:
        // [e1 e2 e3]^T * grad(N_1..N_3) = I_3, grad(N_0) = -(grad N_1 + grad N_2 + grad N_3).
        Eigen::Matrix3d J;
        J.col(0) = e1; J.col(1) = e2; J.col(2) = e3;
        // Rows of J^{-1} are gradients of N1, N2, N3 w.r.t. (x,y,z).
        const Eigen::Matrix3d invJ = J.inverse();
        if (!invJ.allFinite()) return false;

        Eigen::Matrix<double, 3, 4> grads;
        grads.col(1) = invJ.row(0).transpose();
        grads.col(2) = invJ.row(1).transpose();
        grads.col(3) = invJ.row(2).transpose();
        grads.col(0) = -(grads.col(1) + grads.col(2) + grads.col(3));

        outB.setZero();
        for (int i = 0; i < 4; ++i) {
            const double b = grads(0, i);
            const double c = grads(1, i);
            const double d = grads(2, i);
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

    double VonMisesFromVoigt(const Vec6d& s) {
        const double sxx = s(0), syy = s(1), szz = s(2);
        const double txy = s(3), tyz = s(4), tzx = s(5);
        const double val = 0.5 * ((sxx - syy) * (sxx - syy) + (syy - szz) * (syy - szz) +
                                  (szz - sxx) * (szz - sxx) + 6.0 * (txy * txy + tyz * tyz + tzx * tzx));
        return std::sqrt(std::max(0.0, val));
    }
} // namespace

LinearStaticSolver::LinearStaticSolver(FEAMesh& mesh) : m_Mesh(mesh) {
    m_DOFCount = m_Mesh.Nodes.size() * 3;
    m_IsContiguousIds = true;
    for (size_t i = 0; i < m_Mesh.Nodes.size(); ++i) {
        if (m_Mesh.Nodes[i].ID != i) m_IsContiguousIds = false;
        if (!m_IdToIndex.emplace(m_Mesh.Nodes[i].ID, i).second) {
            m_AssemblyValid = false;
            m_Diagnostics.errorCode = "MESH_INVALID";
            m_Diagnostics.message = "Duplicate node ID " + std::to_string(m_Mesh.Nodes[i].ID);
        }
    }
    m_K.resize(static_cast<int>(m_DOFCount), static_cast<int>(m_DOFCount));
    m_KFull.resize(static_cast<int>(m_DOFCount), static_cast<int>(m_DOFCount));
    m_F = Eigen::VectorXd::Zero(static_cast<int>(m_DOFCount));
    m_U = Eigen::VectorXd::Zero(static_cast<int>(m_DOFCount));
}

size_t LinearStaticSolver::ResolveNode(size_t id) const {
    if (m_IsContiguousIds) return id < m_Mesh.Nodes.size() ? id : std::numeric_limits<size_t>::max();
    auto it = m_IdToIndex.find(id);
    return it != m_IdToIndex.end() ? it->second : std::numeric_limits<size_t>::max();
}

// ----------------------------------------------- AssembleSystem -----
void LinearStaticSolver::AssembleSystem() {
    if (!m_Diagnostics.errorCode.empty()) { m_AssemblyValid = false; return; }
    m_AssemblyValid = false;
    m_F.setZero();

    for (const auto& load : m_Mesh.Loads) {
        const size_t idx = ResolveNode(load.NodeID);
        if (idx >= m_Mesh.Nodes.size()) {
            m_Diagnostics.errorCode = "INVALID_INPUT";
            m_Diagnostics.message = "Load references unknown node ID " + std::to_string(load.NodeID);
            return;
        }
        if (!load.Force.allFinite()) {
            m_Diagnostics.errorCode = "INVALID_INPUT";
            m_Diagnostics.message = "Non-finite nodal force on node ID " + std::to_string(load.NodeID);
            return;
        }
        const auto base = static_cast<Eigen::Index>(idx * 3);
        m_F(base + 0) += load.Force.x();
        m_F(base + 1) += load.Force.y();
        m_F(base + 2) += load.Force.z();
    }

    if (m_Mesh.Elements.empty()) {
        // Non-fatal at assembly time (T13 calls AssembleSystem on an empty mesh);
        // Solve() will report INVALID_INPUT if no elements exist.
        m_K.setZero();
        m_KFull.setZero();
        m_AssemblyValid = true;
        return;
    }

    std::vector<Eigen::Triplet<double>> triplets;
    triplets.reserve(m_Mesh.Elements.size() * 144);

    for (const auto& el : m_Mesh.Elements) {
        if (el.NodeIDs.size() != 4) {
            m_Diagnostics.errorCode = "UNSUPPORTED_CAPABILITY";
            m_Diagnostics.message = "Element " + std::to_string(el.ID) + " has " +
                std::to_string(el.NodeIDs.size()) + " nodes; LinearStaticSolver validates Tet4 only. "
                "Former fake diagonal springs on extra DOFs have been removed.";
            return;
        }
        bool ok = false;
        const Eigen::MatrixXd ke = ComputeElementStiffness(el, ok);
        if (!ok) {
            if (m_Diagnostics.errorCode.empty()) {
                m_Diagnostics.errorCode = "MESH_INVALID";
                m_Diagnostics.message = "Element " + std::to_string(el.ID) + " is degenerate or references unknown nodes";
            }
            return;
        }
        for (size_t i = 0; i < 4; ++i) {
            const int row = static_cast<int>(ResolveNode(el.NodeIDs[i])) * 3;
            for (size_t j = 0; j < 4; ++j) {
                const int col = static_cast<int>(ResolveNode(el.NodeIDs[j])) * 3;
                for (int d1 = 0; d1 < 3; ++d1) {
                    for (int d2 = 0; d2 < 3; ++d2) {
                        triplets.emplace_back(row + d1, col + d2,
                                              ke(static_cast<int>(i) * 3 + d1, static_cast<int>(j) * 3 + d2));
                    }
                }
            }
        }
    }

    m_KFull.setFromTriplets(triplets.begin(), triplets.end());
    m_KFull.makeCompressed();
    m_K = m_KFull;
    m_AssemblyValid = true;
}

// -------------------------------------- ApplyBoundaryConditions -----
void LinearStaticSolver::ApplyBoundaryConditions() {
    if (m_DOFCount == 0) return;
    m_Constrained.assign(m_DOFCount, false);

    for (const auto& bc : m_Mesh.BCs) {
        const size_t idx = ResolveNode(bc.NodeID);
        if (idx >= m_Mesh.Nodes.size()) {
            m_AssemblyValid = false;
            m_Diagnostics.errorCode = "INVALID_INPUT";
            m_Diagnostics.message = "Boundary condition references unknown node ID " + std::to_string(bc.NodeID);
            return;
        }
        const size_t base = idx * 3;
        if (bc.FixX) m_Constrained[base + 0] = true;
        if (bc.FixY) m_Constrained[base + 1] = true;
        if (bc.FixZ) m_Constrained[base + 2] = true;
    }

    size_t fixed = 0;
    for (bool c : m_Constrained) if (c) ++fixed;
    m_Diagnostics.constrainedDofCount = fixed;

    for (int col = 0; col < m_K.outerSize(); ++col) {
        const bool colC = m_Constrained[static_cast<size_t>(col)];
        for (Eigen::SparseMatrix<double>::InnerIterator it(m_K, col); it; ++it) {
            const size_t row = static_cast<size_t>(it.row());
            if (colC || m_Constrained[row]) {
                it.valueRef() = (row == static_cast<size_t>(col) && colC) ? 1.0 : 0.0;
            }
        }
    }
    for (size_t dof = 0; dof < m_DOFCount; ++dof) {
        if (!m_Constrained[dof]) continue;
        const auto d = static_cast<Eigen::Index>(dof);
        if (m_K.coeff(d, d) == 0.0) m_K.coeffRef(d, d) = 1.0;
        m_F(d) = 0.0; // homogeneous Dirichlet u = 0
    }
    m_K.prune(0.0);
    m_K.makeCompressed();
}

// ---------------------------------------------------------------- Solve
bool LinearStaticSolver::Solve() {
    m_Diagnostics.converged = false;
    m_Reactions.clear();
    auto fail = [this](const std::string& code, const std::string& msg) {
        m_Diagnostics.converged = false;
        m_Diagnostics.errorCode = code;
        m_Diagnostics.message = msg;
        return false;
    };

    if (!m_AssemblyValid) {
        if (m_Diagnostics.errorCode.empty()) m_Diagnostics.errorCode = "INVALID_INPUT";
        if (m_Diagnostics.message.empty()) m_Diagnostics.message = "System assembly failed";
        return false;
    }
    if (m_DOFCount == 0 || m_Mesh.Elements.empty()) {
        return fail("INVALID_INPUT", "Mesh has no nodes/elements to solve");
    }
    if (m_Constrained.size() != m_DOFCount) {
        return fail("INVALID_INPUT", "ApplyBoundaryConditions() must be called before Solve()");
    }
    // 3D Tet4 body has 6 rigid-body modes; fewer than 6 constrained DOFs is underconstrained.
    if (m_Diagnostics.constrainedDofCount < 6) {
        return fail("SINGULAR_SYSTEM", "Fewer than 6 constrained DOFs: 3D rigid-body modes are not restrained");
    }

    // Disconnected/unreferenced nodes have zero diagonal stiffness -> singular.
    for (Eigen::Index d = 0; d < m_K.rows(); ++d) {
        if (!m_Constrained[static_cast<size_t>(d)] && m_K.coeff(d, d) <= 0.0) {
            return fail("SINGULAR_SYSTEM", "Unconstrained DOF " + std::to_string(d) + " has zero stiffness (disconnected node or mechanism)");
        }
    }

    // Symmetric Jacobi equilibration: K_hat = D^-1/2 K D^-1/2, F_hat = D^-1/2 F.
    const Eigen::VectorXd diag = m_K.diagonal();
    if ((diag.array() <= 0.0).any() || !diag.allFinite()) {
        return fail("SINGULAR_SYSTEM", "Non-positive diagonal in constrained stiffness matrix");
    }
    const Eigen::VectorXd invSqrtD = diag.cwiseSqrt().cwiseInverse();
    Eigen::SparseMatrix<double> Khat = m_K;
    for (int col = 0; col < Khat.outerSize(); ++col) {
        for (Eigen::SparseMatrix<double>::InnerIterator it(Khat, col); it; ++it) {
            it.valueRef() *= invSqrtD(it.row()) * invSqrtD(col);
        }
    }
    const Eigen::VectorXd Fhat = invSqrtD.cwiseProduct(m_F);

    Eigen::ConjugateGradient<Eigen::SparseMatrix<double>, Eigen::Lower | Eigen::Upper,
                             Eigen::DiagonalPreconditioner<double>> cg;
    cg.setTolerance(1e-12);
    cg.setMaxIterations(static_cast<int>(std::max<size_t>(2000, m_DOFCount * 4)));
    cg.compute(Khat);

    Eigen::VectorXd y;
    bool solvedIteratively = false;
    if (cg.info() == Eigen::Success) {
        y = cg.solveWithGuess(Fhat, Fhat);
        if (cg.info() == Eigen::Success && y.allFinite()) {
            m_U = invSqrtD.cwiseProduct(y);
            m_Diagnostics.solverMethod = "jacobi_pcg";
            m_Diagnostics.iterations = static_cast<int>(cg.iterations());
            solvedIteratively = true;
        }
    }

    if (!solvedIteratively) {
        m_Diagnostics.warnings.push_back("PCG did not reach 1e-12 tolerance; falling back to SimplicialLDLT");
        Eigen::SimplicialLDLT<Eigen::SparseMatrix<double>> ldlt;
        ldlt.compute(Khat);
        if (ldlt.info() != Eigen::Success) {
            return fail("SINGULAR_SYSTEM", "Both PCG and SimplicialLDLT failed: stiffness matrix is singular/ill-posed");
        }
        y = ldlt.solve(Fhat);
        if (ldlt.info() != Eigen::Success || !y.allFinite()) {
            return fail("NOT_CONVERGED", "SimplicialLDLT solve failed or produced non-finite values");
        }
        m_U = invSqrtD.cwiseProduct(y);
        m_Diagnostics.solverMethod = "simplicial_ldlt";
    }

    // Backward error on the true (unscaled) constrained system.
    const Eigen::VectorXd res = m_K * m_U - m_F;
    double kInf = 0.0;
    for (int col = 0; col < m_K.outerSize(); ++col) {
        for (Eigen::SparseMatrix<double>::InnerIterator it(m_K, col); it; ++it) {
            kInf = std::max(kInf, std::abs(it.value()));
        }
    }
    const double denom = kInf * m_U.cwiseAbs().maxCoeff() + m_F.cwiseAbs().maxCoeff();
    m_Diagnostics.relativeResidual = (denom > 0.0) ? res.cwiseAbs().maxCoeff() / denom : 0.0;
    if (!(m_Diagnostics.relativeResidual <= 1e-8)) {
        return fail("NOT_CONVERGED", "Relative backward error " + std::to_string(m_Diagnostics.relativeResidual) + " exceeds 1e-8");
    }

    // Support reactions from unconstrained stiffness: r = K_full * U - F_applied (nonzero on fixed DOFs).
    const Eigen::VectorXd rAll = m_KFull * m_U - m_F;
    Vec3d sumF = Vec3d::Zero();
    Vec3d sumR = Vec3d::Zero();
    for (size_t i = 0; i < m_Mesh.Nodes.size(); ++i) {
        const auto base = static_cast<Eigen::Index>(i * 3);
        sumF += Vec3d(m_F(base), m_F(base + 1), m_F(base + 2));
        Vec3d rNode = Vec3d::Zero();
        bool anyFixed = false;
        for (int d = 0; d < 3; ++d) {
            if (m_Constrained[i * 3 + static_cast<size_t>(d)]) {
                rNode(d) = rAll(base + d);
                anyFixed = true;
            }
        }
        if (anyFixed) {
            m_Reactions[m_Mesh.Nodes[i].ID] = rNode;
            sumR += rNode;
        }
        m_Mesh.Nodes[i].Displacement = Vec3d(m_U(base), m_U(base + 1), m_U(base + 2));
    }
    m_Diagnostics.equilibriumResidualN = (sumF + sumR).cwiseAbs().maxCoeff();
    m_Diagnostics.forceScaleN = std::max({sumF.cwiseAbs().maxCoeff(), sumR.cwiseAbs().maxCoeff(),
                                          m_F.cwiseAbs().maxCoeff()});
    const double eqBound = 1e-8 * std::max(1e-30, m_Diagnostics.forceScaleN);
    if (!(m_Diagnostics.equilibriumResidualN <= eqBound)) {
        return fail("OUTPUT_VALIDATION_FAILED",
                    "Global force equilibrium residual " + std::to_string(m_Diagnostics.equilibriumResidualN) +
                    " N exceeds bound " + std::to_string(eqBound) + " N");
    }

    double maxU = 0.0;
    for (const auto& n : m_Mesh.Nodes) maxU = std::max(maxU, n.Displacement.norm());
    m_Diagnostics.maxDisplacementM = maxU;
    if (!std::isfinite(maxU)) {
        return fail("NOT_CONVERGED", "Non-finite displacement norm");
    }

    CalculateStresses();
    m_Diagnostics.converged = true;
    m_Diagnostics.errorCode.clear();
    m_Diagnostics.message = "Linear static Tet4 solve converged and passed equilibrium gate";
    return true;
}

// -------------------------------------------- CalculateStresses -----
void LinearStaticSolver::CalculateStresses() {
    const size_t nNodes = m_Mesh.Nodes.size();
    std::vector<double> nodalStressSum(nNodes, 0.0);
    std::vector<double> nodalVolumeSum(nNodes, 0.0);

    for (auto& node : m_Mesh.Nodes) node.VonMisesStress = 0.0;
    m_Diagnostics.maxElementVonMisesPa = 0.0;

    for (auto& el : m_Mesh.Elements) {
        if (el.NodeIDs.size() != 4) continue;
        auto optMat = SZM::Materials::MaterialDatabase::GetInstance().GetMaterial(el.MaterialID);
        if (!optMat) continue;
        const double E = optMat->youngsModulus * 1e9;
        const double nu = optMat->poissonsRatio;
        const Mat6d D = ComputeConstitutiveMatrix(E, nu);

        std::array<size_t, 4> idx{};
        Eigen::Matrix<double, 6, 12> B;
        double volume = 0.0;
        if (!ComputeTetStrainMatrix(m_Mesh, el, m_IdToIndex, m_IsContiguousIds, idx, B, volume)) continue;

        Eigen::Matrix<double, 12, 1> uEl;
        for (int i = 0; i < 4; ++i) {
            uEl.segment<3>(i * 3) = m_Mesh.Nodes[idx[static_cast<size_t>(i)]].Displacement;
        }
        el.StrainTensor = B * uEl;
        el.StressTensor = D * el.StrainTensor;
        const double vm = VonMisesFromVoigt(el.StressTensor);
        m_Diagnostics.maxElementVonMisesPa = std::max(m_Diagnostics.maxElementVonMisesPa, vm);

        // Volume-weighted nodal smoothing (documented: smoothing underestimates concentrations).
        for (size_t nid : idx) {
            nodalStressSum[nid] += vm * volume;
            nodalVolumeSum[nid] += volume;
        }
    }

    m_Diagnostics.maxNodalVonMisesPa = 0.0;
    for (size_t i = 0; i < nNodes; ++i) {
        if (nodalVolumeSum[i] > 0.0) {
            m_Mesh.Nodes[i].VonMisesStress = nodalStressSum[i] / nodalVolumeSum[i];
            m_Diagnostics.maxNodalVonMisesPa = std::max(m_Diagnostics.maxNodalVonMisesPa, m_Mesh.Nodes[i].VonMisesStress);
        }
    }
}

// ---------------------------------------- ComputeConstitutiveMatrix -
Mat6d LinearStaticSolver::ComputeConstitutiveMatrix(double E, double nu) {
    Mat6d D = Mat6d::Zero();
    const double f = E / ((1.0 + nu) * (1.0 - 2.0 * nu));
    D(0, 0) = D(1, 1) = D(2, 2) = f * (1.0 - nu);
    D(0, 1) = D(0, 2) = D(1, 0) = D(1, 2) = D(2, 0) = D(2, 1) = f * nu;
    D(3, 3) = D(4, 4) = D(5, 5) = f * (1.0 - 2.0 * nu) / 2.0;
    return D;
}

// ----------------------------------------- ComputeElementStiffness --
Eigen::MatrixXd LinearStaticSolver::ComputeElementStiffness(const FEAElement& el, bool& ok) {
    ok = false;
    auto mat = SZM::Materials::MaterialDatabase::GetInstance().GetMaterial(el.MaterialID);
    if (!mat) {
        m_Diagnostics.errorCode = "MATERIAL_NOT_FOUND";
        m_Diagnostics.message = "Unknown material '" + el.MaterialID + "' on element " + std::to_string(el.ID) +
                                " (silent 200 GPa steel default removed)";
        return Eigen::MatrixXd::Zero(12, 12);
    }
    const double E = mat->youngsModulus * 1e9; // MaterialDatabase stores GPa
    const double nu = mat->poissonsRatio;
    if (!(E > 0.0) || !std::isfinite(E)) {
        m_Diagnostics.errorCode = "INVALID_INPUT";
        m_Diagnostics.message = "Material '" + el.MaterialID + "' has non-positive Young's modulus";
        return Eigen::MatrixXd::Zero(12, 12);
    }
    if (!std::isfinite(nu) || nu <= -1.0 || nu >= 0.5) {
        m_Diagnostics.errorCode = "INVALID_INPUT";
        m_Diagnostics.message = "Material '" + el.MaterialID + "' has unstable Poisson ratio " +
                                std::to_string(nu) + " (isotropic stability requires -1 < nu < 0.5)";
        return Eigen::MatrixXd::Zero(12, 12);
    }

    std::array<size_t, 4> idx{};
    Eigen::Matrix<double, 6, 12> B;
    double volume = 0.0;
    if (!ComputeTetStrainMatrix(m_Mesh, el, m_IdToIndex, m_IsContiguousIds, idx, B, volume)) {
        return Eigen::MatrixXd::Zero(12, 12); // MESH_INVALID set by caller
    }

    const Mat6d D = ComputeConstitutiveMatrix(E, nu);
    Eigen::Matrix<double, 12, 12> ke = B.transpose() * D * B * volume;
    ke = 0.5 * (ke + ke.transpose());
    ok = true;
    return ke;
}

} // namespace SZM::FEA
