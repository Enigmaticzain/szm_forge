#pragma once

/**
 * @file Joints.hpp
 * @brief Assembly joints driven by typed ports, plus honest DOF diagnosis
 *        (Roadmap Plan 03, batch 03B).
 *
 * This layer converts a 03A `Port` pair into the constraints the existing
 * `SZM::Assembly::KinematicSolver` understands. It does **not** re-implement
 * the solver and it does **not** claim more than the solver can prove.
 *
 * Why the diagnosis module exists
 * -------------------------------
 * The legacy `KinematicSolver::GetSystemDOF()` reports
 * `6 * freeBodies - totalConstraintRows`. That is only the DOF count when the
 * constraint Jacobian has full row rank. Probing the shipped solver showed:
 *
 *   - two identical planar mates (6 rows, rank 3) -> solver converges and
 *     reports DOF 0, but the true remaining DOF is 3 (the duplicate is
 *     redundant). Overconstraint is silently accepted.
 *
 * So 03B adds `DiagnoseJoints()`, which builds the Jacobian once, takes an SVD
 * rank, and reports:
 *   - `remainingDof = 6 * freeBodies - rank(J)`
 *   - redundant rows (`overconstraint`)
 *   - unconstrained translational / rotational directions
 * without mutating any body pose. `KinematicSolver` itself is left untouched;
 * see docs/reports/ROADMAP_2026-12-07_PLAN_03_03B.md for the recommended fix.
 */

#include <Eigen/Dense>

#include <memory>
#include <string>
#include <vector>

#include "Assembly/KinematicTypes.hpp"
#include "Assembly/Mates.hpp"
#include "Mechanical/Ports.hpp"

namespace SZM::Mechanical {

enum class JointType : std::uint8_t {
    Fixed,       ///< welds two parts (6 constraints)
    Revolute,    ///< one rotation about the port axis (5)
    Prismatic,   ///< one translation along the port axis (5)
    Cylindrical, ///< rotation + translation about the axis (4)
    Gear,        ///< pitch-circle tangency + ratio (5 at the datum)
};

[[nodiscard]] std::string ToString(JointType type);
[[nodiscard]] std::optional<JointType> JointTypeFromString(const std::string& text);

/// One joint instance bound to two ports of two parts.
struct JointSpec {
    std::string jointId;
    JointType type = JointType::Fixed;
    std::string partA;
    std::string portA;
    std::string partB;
    std::string portB;

    /// Gear ratio n = zA / zB. Only meaningful for JointType::Gear.
    double ratio = 1.0;
    /// Sign convention: +1 for external mesh (opposite rotation), -1 for internal.
    int meshSign = 1;

    /// Limits are recorded but NOT enforced by the legacy solver.
    std::optional<double> lowerLimit;
    std::optional<double> upperLimit;
};

/// Convert a port frame into the local point/axis the mates expect.
struct PortFrameVectors {
    Eigen::Vector3d point;
    Eigen::Vector3d axis;
    Eigen::Vector3d reference;
};

[[nodiscard]] PortFrameVectors ToEigen(const Port& port);

/**
 * @brief Build the solver mate(s) for a joint.
 *
 * Returns nullptr and fills `reason` when the pair cannot be expressed, e.g.
 * a fixed joint between two coincident planes that do not share an axis.
 * Callers must treat nullptr as a hard error, never as "no constraints".
 */
[[nodiscard]] std::vector<std::shared_ptr<SZM::Assembly::IMate3D>> MakeJointMates(
    const JointSpec& joint, const Port& portA, const Port& portB, uint32_t bodyA,
    uint32_t bodyB, std::string& reason);

// ---------------------------------------------------------------------------
//  DOF diagnosis
// ---------------------------------------------------------------------------

struct Direction {
    double x = 0.0, y = 0.0, z = 0.0;  ///< translational component
    double rx = 0.0, ry = 0.0, rz = 0.0;  ///< rotational component (rad-ish)
};

struct JointDiagnosis {
    bool ok = false;
    int freeBodies = 0;
    int activeDof = 0;         ///< 6 per free body
    int constraintRows = 0;    ///< sum of mate constraint counts
    int numericalRank = 0;     ///< rank of the Jacobian
    int remainingDof = 0;      ///< activeDof - rank
    int redundantConstraints = 0;  ///< rows - rank
    bool overconstrained = false;
    std::vector<std::string> messages;
    std::vector<Direction> unconstrainedDirections;

    /// Set when the diagnosis itself could not run (e.g. singular reference).
    std::string error;
};

/**
 * @brief Diagnose a joint set without moving anything.
 *
 * `bodies` must contain every body referenced by `mates`, with `IsGrounded`
 * set as intended. Poses are read but never written.
 */
[[nodiscard]] JointDiagnosis DiagnoseJoints(
    const std::vector<std::shared_ptr<SZM::Assembly::RigidBodyState>>& bodies,
    const std::vector<std::shared_ptr<SZM::Assembly::IMate3D>>& mates,
    double rankTolerance = 1e-9);

}  // namespace SZM::Mechanical
