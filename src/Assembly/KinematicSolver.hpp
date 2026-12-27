#pragma once

#include "KinematicTypes.hpp"
#include <vector>
#include <unordered_map>
#include <memory>
#include <string>
#include <cstdint>

namespace SZM::Assembly {

    // ----------------------------------------------------------------
    //  Constraint diagnostics (assignment 24.001)
    //
    //  `Solve` used to report a single boolean plus a DOF count computed as
    //  columns-rows. That stamps unsatisfied revisions as solved when every
    //  body is grounded (no columns, early return), misreports redundant
    //  mates, and leaves bodies at whatever partial pose the last Newton
    //  step reached. The reports below are the actionable layer the editor
    //  needs before a simulation is allowed to run:
    //
    //   * per-mate residuals named by solver joint ID,
    //   * per-connected-component free DOF from the Jacobian rank
    //     (SVD, threshold max(rows,cols) * sigmaMax * kRankRelativeTolerance)
    //     with the dominant free motions named body-by-body,
    //   * grounding as explicit object-level constraints (one entry per
    //     grounded body, locking its 6 DOF), never as missing columns,
    //   * a revision stamp: only a converged solve stamps the current
    //     revision solved; a failed solve restores every body to its last
    //     consistent pose and reports residuals at the least-squares best
    //     pose found while trying, so residual *owners* stay visible
    //     without moving the model.
    // ----------------------------------------------------------------

    /// Residual report for one registered mate (one solver "joint").
    struct MateResidualReport {
        std::string JointId;                 ///< ID given to AddMate (auto `mate-N`)
        uint32_t    BodyA = 0;
        uint32_t    BodyB = 0;
        /// Scalar residuals in mate row order (mixed m / rad units, as the
        /// mate defines them; see IMate3D::EvaluateResidual).
        std::vector<double> Residuals;
        double      Norm = 0.0;              ///< Euclidean norm of Residuals
        bool        Satisfied = true;        ///< Norm <= diagnostic tolerance
        bool        ReferencesRegisteredBodies = true;
        std::string Message;                 ///< actionable owner line
    };

    /// One connected component (bodies linked by mates) and its freedom.
    struct ComponentReport {
        std::vector<uint32_t>    BodyIds;    ///< sorted
        std::vector<std::string> JointIds;   ///< mates inside the component
        bool        IsGrounded = false;      ///< component contains a grounded body
        bool        HasMates = false;        ///< false = disconnected singleton
        int         ActiveDOF = 0;           ///< 6 per ungrounded body
        int         ConstraintRows = 0;      ///< scalar rows of component mates
        int         Rank = 0;                ///< Jacobian rank at current pose
        int         FreeDOF = 0;             ///< ActiveDOF - Rank
        /// Dominant null-space motions, e.g. "body 2 rotation about Z".
        std::vector<std::string> FreeMotions;
        std::string Message;
    };

    /// Grounding as an explicit object-level constraint on one body.
    struct GroundingReport {
        uint32_t    BodyId = 0;
        std::string JointId;                 ///< "ground:<bodyId>"
        std::string Message;                 ///< locks all 6 DOF of the body
    };

    /// Full constraint-health snapshot of the solver at one revision.
    struct SolverDiagnostics {
        bool        Converged = false;       ///< every mate satisfied at report pose
        /// True when body poses equal the last consistent pose (after a
        /// converged solve, or restored after a failed one). Diagnostics
        /// never move bodies.
        bool        PoseIsLastConsistent = true;
        /// True after a failed solve: mate residuals were measured at the
        /// least-squares best pose encountered, not at the restored pose.
        bool        ResidualsAtBestPose = false;
        uint64_t    Revision = 0;            ///< bumped by every registration change
        uint64_t    SolvedRevision = 0;      ///< last revision a converged solve stamped
        double      ResidualTolerance = 1e-6;
        int         SystemFreeDOF = 0;       ///< sum of component FreeDOF
        std::vector<MateResidualReport> Mates;
        std::vector<ComponentReport>    Components;
        std::vector<GroundingReport>    Groundings;
        /// Actionable conflict lines naming the offending joint IDs.
        /// Free DOF are reported in Components, never mixed into this list.
        std::vector<std::string> Conflicts;

        bool HasConflicts() const { return !Conflicts.empty(); }
        bool IsCurrentRevisionSolved() const { return SolvedRevision == Revision; }
    };

    /**
     * @class KinematicSolver
     * @brief Newton-Raphson solver for 3-D assembly mates.
     *
     * Mirrors the architecture of ConstraintSolver2D (Module 060) but
     * operates on 6-DOF rigid bodies in 3-D space using Eigen::Isometry3d
     * for pose representation, avoiding Gimbal-Lock on rotation updates.
     *
     * Each ungrounded body contributes 6 columns to the Jacobian.
     * Each mate contributes N rows (N = GetConstraintCount()).
     *
     * System DOF is the rank-based free DOF summed over connected
     * components: sum(6 * ungrounded bodies - rank(J_component)), so
     * redundant-but-consistent mates do not fake full constraint.
     */
    class KinematicSolver {
    public:
        /// Jacobian-rank relative tolerance (documented): a singular value
        /// counts only when sigma > max(rows, cols) * sigmaMax * this.
        static constexpr double kRankRelativeTolerance = 1e-12;

        KinematicSolver() = default;

        void AddBody(std::shared_ptr<RigidBodyState> body);

        /// Register a mate under an explicit joint ID (the ID diagnostics,
        /// mate removal and editor highlighting use). Throws
        /// std::invalid_argument on a duplicate ID.
        void AddMate(std::shared_ptr<IMate3D> mate, std::string jointId);

        /// Register a mate under an auto-generated ID ("mate-1", ...).
        void AddMate(std::shared_ptr<IMate3D> mate);

        /// Unregister a mate by joint ID. Returns false when unknown.
        bool RemoveMate(const std::string& jointId);

        /// Ground/unground a registered body (explicit object-level
        /// constraint). Returns false when the body ID is unknown.
        bool SetBodyGrounded(uint32_t bodyId, bool grounded);

        bool Solve(int maxIterations = 50, double tolerance = 1e-6);

        /// Measure residuals, per-component rank/free DOF and conflicts at
        /// the current poses without moving any body. Stores the result
        /// for GetDiagnostics().
        SolverDiagnostics Diagnose(double residualTolerance = 1e-6);

        /** Last diagnostics from Solve() or Diagnose(). */
        const SolverDiagnostics& GetDiagnostics() const { return m_Diagnostics; }

        /** Rank-based free DOF of the last diagnostics (0 before any). */
        int GetSystemDOF() const { return m_Diagnostics.SystemFreeDOF; }

        uint64_t GetRevision() const { return m_Revision; }
        uint64_t GetSolvedRevision() const { return m_Diagnostics.SolvedRevision; }
        bool IsCurrentRevisionSolved() const {
            return m_Diagnostics.IsCurrentRevisionSolved();
        }

        /** Pose a body had at its last converged solve (or as authored). */
        bool GetLastConsistentPose(uint32_t bodyId, Eigen::Isometry3d& out) const;

    private:
        struct MateEntry {
            std::shared_ptr<IMate3D> Mate;
            std::string              JointId;
        };

        std::vector<std::shared_ptr<RigidBodyState>> m_Bodies;
        std::vector<MateEntry>                       m_Mates;
        std::unordered_map<uint32_t, int>            m_ColumnMap;
        std::unordered_map<uint32_t, Eigen::Isometry3d> m_LastConsistentPoses;

        int m_ActiveDOFCount   = 0;
        int m_TotalConstraints = 0;
        int m_SystemDOF        = 0;  ///< kept in sync with m_Diagnostics

        uint64_t          m_Revision = 0;
        SolverDiagnostics m_Diagnostics;

        std::shared_ptr<RigidBodyState> FindBody(uint32_t id);
        const RigidBodyState* FindBodyConst(uint32_t id) const;
        void ApplyDeltas(const Eigen::VectorXd& delta);
        void RebuildColumnMap();
        void RecomputeConstraintTotal();
        void CaptureConsistentPoses();
        void RestoreConsistentPoses();

        /// Assemble residual vector F and Jacobian J at current poses.
        /// Mates referencing unregistered bodies contribute zero rows.
        void Assemble(Eigen::MatrixXd& J, Eigen::VectorXd& F) const;

        /// Build Mate/Component/Grounding reports. When `bestResiduals`
        /// is non-null its per-mate slices replace the at-pose residuals
        /// (failed-solve reporting at the least-squares best pose).
        SolverDiagnostics BuildDiagnostics(
            const Eigen::VectorXd* bestResiduals, double residualTolerance) const;

        /// Human name for one local component DOF index (null-space label).
        std::string DescribeDof(
            const std::vector<int>& members,
            const std::unordered_map<uint32_t, int>& localCol, int localIndex) const;
    };

} // namespace SZM::Assembly
