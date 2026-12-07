#pragma once

#include "FEADataTypes.hpp"
#include <Eigen/Sparse>
#include <Eigen/IterativeLinearSolvers>
#include <string>
#include <unordered_map>
#include <vector>

namespace SZM::FEA {

    /**
     * @brief Verification & provenance diagnostics for LinearStaticSolver (SI units).
     */
    struct LinearStaticDiagnostics {
        bool   converged = false;
        std::string errorCode;   ///< Empty on success; INVALID_INPUT / MESH_INVALID / MATERIAL_NOT_FOUND / UNSUPPORTED_CAPABILITY / SINGULAR_SYSTEM / NOT_CONVERGED / OUTPUT_VALIDATION_FAILED
        std::string message;
        std::vector<std::string> warnings;
        std::string solverMethod;           ///< "jacobi_pcg" or "simplicial_ldlt"
        int    iterations = 0;
        double relativeResidual = 0.0;      ///< ||K*U - F||_inf / (||K||_inf * ||U||_inf + ||F||_inf) [-]
        double equilibriumResidualN = 0.0;  ///< ||sum(F_applied) + sum(R_support)||_inf [N]
        double forceScaleN = 0.0;           ///< max(|sum(F_applied)|, |sum(R_support)|, ||F||_inf) [N]
        double maxDisplacementM = 0.0;      ///< max nodal |u| [m]
        double maxElementVonMisesPa = 0.0;  ///< unsmoothed element-constant peak von Mises [Pa]
        double maxNodalVonMisesPa = 0.0;    ///< volume-weighted smoothed nodal von Mises [Pa]
        size_t constrainedDofCount = 0;
    };

    /**
     * @class LinearStaticSolver
     * @brief 3D small-strain isotropic linear elasticity on 4-node tetrahedra (Tet4).
     *
     * SI units: positions [m], forces [N], Young's modulus & stress [Pa], displacements [m].
     *
     * Plan 04 hardening:
     *   - Strict Tet4 formulation. Hex8/Tet10 are rejected explicitly rather than
     *     fabricating diagonal spring stabilizers on extra nodes.
     *   - Scale-relative Jacobian degeneracy check (sub-mm features are valid).
     *   - Node IDs may be arbitrary/non-contiguous; resolved via ID->index map.
     *   - Missing materials and unstable Poisson ratios (nu >= 0.5 or nu <= -1) fail closed.
     *   - Symmetric Jacobi equilibration + PCG with SimplicialLDLT fallback, verified by
     *     backward error and global support-reaction force equilibrium.
     */
    class LinearStaticSolver {
    public:
        explicit LinearStaticSolver(FEAMesh& mesh);
        ~LinearStaticSolver() = default;

        void AssembleSystem();
        void ApplyBoundaryConditions();
        bool Solve();
        void CalculateStresses();

        const LinearStaticDiagnostics& GetDiagnostics() const { return m_Diagnostics; }

        /// Compatibility shim for callers/tests written against the earlier API.
        [[nodiscard]] bool IsMeshValid() const { return m_AssemblyValid; }

        /// Human-readable validation failure (`errorCode: message`), empty when valid.
        [[nodiscard]] std::string GetValidationError() const {
            if (m_Diagnostics.errorCode.empty()) return {};
            return m_Diagnostics.errorCode + ": " + m_Diagnostics.message;
        }

        /// Support reaction forces [N] per node ID (valid after successful Solve()).
        const std::unordered_map<size_t, Vec3d>& GetSupportReactions() const { return m_Reactions; }

    private:
        FEAMesh& m_Mesh;
        size_t   m_DOFCount = 0;
        LinearStaticDiagnostics m_Diagnostics;
        bool m_AssemblyValid = false;
        bool m_IsContiguousIds = true;
        std::unordered_map<size_t, size_t> m_IdToIndex;
        std::vector<bool> m_Constrained;
        std::unordered_map<size_t, Vec3d> m_Reactions;

        Eigen::SparseMatrix<double> m_K;       ///< Constrained global stiffness matrix
        Eigen::SparseMatrix<double> m_KFull;   ///< Unconstrained stiffness (for reactions)
        Eigen::VectorXd             m_F;       ///< Applied nodal force vector [N]
        Eigen::VectorXd             m_U;       ///< Global displacement solution [m]

        size_t ResolveNode(size_t id) const;

        /// Build 12x12 local stiffness matrix for one Tet4 (returns zero on invalid element)
        Eigen::MatrixXd ComputeElementStiffness(const FEAElement& el, bool& ok);

        /// 6x6 isotropic linear-elastic constitutive matrix
        Mat6d ComputeConstitutiveMatrix(double E, double nu);
    };

} // namespace SZM::FEA
