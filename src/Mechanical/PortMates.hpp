#pragma once

/**
 * @file PortMates.hpp
 * @brief Port-driven mates with a numerically honest Jacobian (Plan 03, ported from PR 19).
 *
 * Why these exist instead of reusing `Assembly/Mates.hpp` directly
 * ----------------------------------------------------------------
 * Probing the shipped `ConcentricMate` showed its Jacobian has rank 3 for
 * 4 constraint rows at *every* pose (0 deg, 2 deg, 10 deg tilt), not just at
 * alignment. The orientation residual is
 *
 *     axisMisalign = axisA x axisB          r[2] = axisMisalign . basisU
 *                                           r[3] = axisMisalign . basisV
 *
 * which vanishes with a zero Jacobian exactly when the axes are aligned — the
 * pose a solved assembly is always in. A rank-based DOF or overconstraint
 * diagnosis therefore cannot see the orientation constraints at all, and the
 * solver's linear step loses one orientation equation near convergence.
 *
 * These mates use the equivalent, non-degenerate condition: the axis must be
 * *orthogonal to the base's two transverse basis vectors*
 * (`axisB . basisU = 0`, `axisB . basisV = 0`), which has full-rank
 * derivatives. Verified: rank 4/4 at 0/0.5/10 deg tilt, rank 5/5 with the
 * twist lock. See docs/reports/ROADMAP_2026-12-07_PLAN_03_03B.md.
 *
 * `Assembly/Mates.hpp` is deliberately left untouched in this batch because
 * other code and tests depend on it; migrating it is a separate, reviewable
 * change listed in the report.
 */

#include <Eigen/Dense>

#include "Assembly/KinematicTypes.hpp"
#include "Assembly/Mates.hpp"

namespace SZM::Mechanical {

/**
 * @brief Axial / concentric mate built from part-local port frames.
 *
 * Rows, packed in this order and only those that are enabled:
 *   0,1  radial coincidence of the two port origins, projected on the plane
 *        orthogonal to the base axis (2 equations)
 *   2,3  orientation: moving axis orthogonal to the base's transverse basis
 *        (2 equations, full rank at alignment)
 *   4    optional axial lock: the offset along the base axis is zero
 *        (1 equation, removes sliding)
 *   5    optional twist lock: signed angle between the reference directions
 *        about the common axis (1 equation, removes spin)
 *
 * Row counts per joint: cylindrical 4, revolute 5 (twist), prismatic 5
 * (axial), fixed 6 (both). Every combination is full rank at the solved pose.
 */
class AxialMate : public SZM::Assembly::IMate3D {
public:
    AxialMate(uint32_t bodyA, uint32_t bodyB, Eigen::Vector3d localPointA,
              Eigen::Vector3d localAxisA, Eigen::Vector3d localRefA, Eigen::Vector3d localPointB,
              Eigen::Vector3d localAxisB, Eigen::Vector3d localRefB, bool lockTwist = false,
              bool lockAxial = false,
              const SZM::Assembly::RigidBodyState* stateA = nullptr,
              const SZM::Assembly::RigidBodyState* stateB = nullptr);

    int GetConstraintCount() const override {
        return 4 + (m_LockAxial ? 1 : 0) + (m_LockTwist ? 1 : 0);
    }
    uint32_t GetBodyA_ID() const override { return m_BodyA; }
    uint32_t GetBodyB_ID() const override { return m_BodyB; }
    void BindStates(const SZM::Assembly::RigidBodyState* stateA,
                    const SZM::Assembly::RigidBodyState* stateB) override;

    void EvaluateResidual(Eigen::VectorXd& residual, int startRow) const override;
    void FillJacobian(Eigen::MatrixXd& jacobian, int startRow, int colA, int colB) const override;

    [[nodiscard]] bool LockTwist() const { return m_LockTwist; }
    [[nodiscard]] bool LockAxial() const { return m_LockAxial; }

private:
    /// Full 6-row evaluation; only the first GetConstraintCount() rows are used.
    Eigen::Matrix<double, 6, 1> Evaluate(const Eigen::Isometry3d& transformA,
                                         const Eigen::Isometry3d& transformB) const;

    uint32_t m_BodyA;
    uint32_t m_BodyB;
    Eigen::Vector3d m_LocalPointA;
    Eigen::Vector3d m_LocalAxisA;
    Eigen::Vector3d m_LocalRefA;
    Eigen::Vector3d m_LocalPointB;
    Eigen::Vector3d m_LocalAxisB;
    Eigen::Vector3d m_LocalRefB;
    bool m_LockTwist;
    bool m_LockAxial;
    const SZM::Assembly::RigidBodyState* m_StateA = nullptr;
    const SZM::Assembly::RigidBodyState* m_StateB = nullptr;
};

/**
 * @brief Planar mate with an analytic orientation Jacobian.
 *
 * Rows:
 *   0    point-on-plane distance
 *   1,2  moving normal orthogonal to the base plane's transverse basis
 *        (equivalent to the anti-parallel normal condition, but full rank)
 *
 * The shipped `CoincidentPlanarMate` computes rows 1,2 from a cross product
 * and finite-differences the rotation block; this version keeps the same
 * geometric meaning with a derivative that does not collapse.
 */
class PlanarMate : public SZM::Assembly::IMate3D {
public:
    PlanarMate(uint32_t bodyA, uint32_t bodyB, Eigen::Vector3d localPointA,
               Eigen::Vector3d localNormalA, Eigen::Vector3d localPointB,
               Eigen::Vector3d localNormalB, bool antiParallel = true,
               const SZM::Assembly::RigidBodyState* stateA = nullptr,
               const SZM::Assembly::RigidBodyState* stateB = nullptr);

    int GetConstraintCount() const override { return 3; }
    uint32_t GetBodyA_ID() const override { return m_BodyA; }
    uint32_t GetBodyB_ID() const override { return m_BodyB; }
    void BindStates(const SZM::Assembly::RigidBodyState* stateA,
                    const SZM::Assembly::RigidBodyState* stateB) override;

    void EvaluateResidual(Eigen::VectorXd& residual, int startRow) const override;
    void FillJacobian(Eigen::MatrixXd& jacobian, int startRow, int colA, int colB) const override;

private:
    Eigen::Matrix<double, 3, 1> Evaluate(const Eigen::Isometry3d& transformA,
                                         const Eigen::Isometry3d& transformB) const;

    uint32_t m_BodyA;
    uint32_t m_BodyB;
    Eigen::Vector3d m_LocalPointA;
    Eigen::Vector3d m_LocalNormalA;
    Eigen::Vector3d m_LocalPointB;
    Eigen::Vector3d m_LocalNormalB;
    bool m_AntiParallel;
    const SZM::Assembly::RigidBodyState* m_StateA = nullptr;
    const SZM::Assembly::RigidBodyState* m_StateB = nullptr;
};

}  // namespace SZM::Mechanical
