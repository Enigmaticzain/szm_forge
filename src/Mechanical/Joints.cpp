#include "Mechanical/Joints.hpp"

#include "Mechanical/PortMates.hpp"

#include <algorithm>
#include <cmath>

namespace SZM::Mechanical {

namespace {

constexpr double kTiny = 1e-12;

}  // namespace

std::string ToString(JointType type) {
    switch (type) {
        case JointType::Fixed: return "fixed";
        case JointType::Revolute: return "revolute";
        case JointType::Prismatic: return "prismatic";
        case JointType::Cylindrical: return "cylindrical";
        case JointType::Gear: return "gear";
    }
    return "fixed";
}

std::optional<JointType> JointTypeFromString(const std::string& text) {
    if (text == "fixed") return JointType::Fixed;
    if (text == "revolute") return JointType::Revolute;
    if (text == "prismatic") return JointType::Prismatic;
    if (text == "cylindrical") return JointType::Cylindrical;
    if (text == "gear") return JointType::Gear;
    return std::nullopt;
}

PortFrameVectors ToEigen(const Port& port) {
    PortFrameVectors out;
    out.point = Eigen::Vector3d(port.frame.origin.x, port.frame.origin.y, port.frame.origin.z);
    Eigen::Vector3d axis(port.frame.axis.x, port.frame.axis.y, port.frame.axis.z);
    if (axis.norm() < kTiny) axis = Eigen::Vector3d::UnitZ();
    out.axis = axis.normalized();
    Eigen::Vector3d reference(port.frame.refDir.x, port.frame.refDir.y, port.frame.refDir.z);
    if (reference.norm() < kTiny) {
        reference = out.axis.unitOrthogonal();
    } else {
        reference = reference.normalized();
    }
    out.reference = reference;
    return out;
}

// ---------------------------------------------------------------------------
//  Joint mates
// ---------------------------------------------------------------------------

std::vector<std::shared_ptr<SZM::Assembly::IMate3D>> MakeJointMates(
    const JointSpec& joint, const Port& portA, const Port& portB, uint32_t bodyA,
    uint32_t bodyB, std::string& reason) {
    using namespace SZM::Assembly;

    std::vector<std::shared_ptr<IMate3D>> mates;
    const PortFrameVectors a = ToEigen(portA);
    const PortFrameVectors b = ToEigen(portB);

    if (joint.type == JointType::Gear) {
        // Gears are not coaxial: the port origins are the pitch-circle contact
        // points and the axes are parallel but offset by the centre distance.
        // A coaxial mate would be geometrically wrong, so the joint is the
        // single point datum that fixes the contact point, with the ratio
        // carried as a parameter for the 03C kinematics stage.
        if (std::abs(joint.ratio) < kTiny) {
            reason = "gear joint ratio must be non-zero";
            return {};
        }
        mates.push_back(std::make_shared<PlanarMate>(bodyA, bodyB, a.point, a.axis, b.point,
                                                     b.axis, false, nullptr, nullptr));
        return mates;
    }

    // Every remaining joint type is coaxial. Exactly one axial mate carries the
    // radial + tilt constraints (4 rows) plus the locks that type needs; the
    // earlier implementation stacked a second concentric mate on top for
    // revolute, giving 7 constraint rows for a 5-DOF joint.
    const bool lockTwist = (joint.type == JointType::Fixed) ||
                           (joint.type == JointType::Prismatic);
    const bool lockAxial = (joint.type == JointType::Fixed) ||
                           (joint.type == JointType::Revolute);
    auto axial = std::make_shared<AxialMate>(bodyA, bodyB, a.point, a.axis, a.reference, b.point,
                                             b.axis, b.reference, lockTwist, lockAxial, nullptr,
                                             nullptr);
    mates.push_back(axial);

    const int expected = 4 + (lockTwist ? 1 : 0) + (lockAxial ? 1 : 0);
    if (axial->GetConstraintCount() != expected) {
        reason = "internal: unexpected constraint count for " + ToString(joint.type);
        return {};
    }
    return mates;
}

// ---------------------------------------------------------------------------
//  DOF diagnosis
// ---------------------------------------------------------------------------

JointDiagnosis DiagnoseJoints(
    const std::vector<std::shared_ptr<SZM::Assembly::RigidBodyState>>& bodies,
    const std::vector<std::shared_ptr<SZM::Assembly::IMate3D>>& mates, double rankTolerance) {
    using namespace SZM::Assembly;

    JointDiagnosis diag;

    // Column map: 6 per free body.
    std::vector<int> columnOfBody;
    int activeDof = 0;
    for (const auto& body : bodies) {
        if (!body) {
            columnOfBody.push_back(-1);
            continue;
        }
        if (body->IsGrounded) {
            columnOfBody.push_back(-1);
        } else {
            columnOfBody.push_back(activeDof);
            activeDof += 6;
        }
    }
    diag.freeBodies = activeDof / 6;
    diag.activeDof = activeDof;

    int rows = 0;
    for (const auto& mate : mates) {
        if (mate) rows += mate->GetConstraintCount();
    }
    diag.constraintRows = rows;
    diag.remainingDof = activeDof;
    diag.numericalRank = 0;

    if (activeDof == 0) {
        // Everything grounded: a valid, fully determined (trivial) assembly.
        diag.ok = true;
        diag.remainingDof = 0;
        diag.redundantConstraints = rows;
        diag.overconstrained = rows > 0;
        if (rows > 0) {
            diag.messages.push_back("all bodies are grounded; " + std::to_string(rows) +
                                    " constraint rows are redundant");
        }
        return diag;
    }
    if (rows == 0) {
        diag.ok = true;
        diag.messages.push_back("no constraints: all " + std::to_string(activeDof) +
                                " DOF remain free");
        return diag;
    }

    Eigen::MatrixXd jacobian = Eigen::MatrixXd::Zero(rows, activeDof);
    Eigen::VectorXd residual = Eigen::VectorXd::Zero(rows);

    auto findBody = [&bodies](uint32_t id) -> std::shared_ptr<RigidBodyState> {
        for (const auto& body : bodies) {
            if (body && body->ID == id) return body;
        }
        return nullptr;
    };
    auto columnFor = [&](uint32_t id) -> int {
        for (std::size_t i = 0; i < bodies.size(); ++i) {
            if (bodies[i] && bodies[i]->ID == id) return columnOfBody[i];
        }
        return -1;
    };

    int row = 0;
    for (const auto& mate : mates) {
        if (!mate) continue;
        auto bodyA = findBody(mate->GetBodyA_ID());
        auto bodyB = findBody(mate->GetBodyB_ID());
        if (!bodyA || !bodyB) {
            diag.ok = false;
            diag.error = "mate references an unregistered body";
            return diag;
        }
        // Bind live states (const_cast is confined to the solver interface,
        // which stores non-const pointers; poses are not modified here).
        mate->BindStates(bodyA.get(), bodyB.get());
        const int colA = columnFor(mate->GetBodyA_ID());
        const int colB = columnFor(mate->GetBodyB_ID());
        mate->EvaluateResidual(residual, row);
        mate->FillJacobian(jacobian, row, colA, colB);
        row += mate->GetConstraintCount();
    }

    // ComputeV is required: the null-space directions come from V. Asking for
    // it explicitly is also what made the missing-matrix assertion visible.
    Eigen::JacobiSVD<Eigen::MatrixXd> svd(jacobian,
                                          Eigen::ComputeThinU | Eigen::ComputeFullV);
    const Eigen::VectorXd& singularValues = svd.singularValues();
    int rank = 0;
    for (int i = 0; i < singularValues.size(); ++i) {
        if (singularValues(i) > rankTolerance) ++rank;
    }
    diag.numericalRank = rank;
    diag.remainingDof = activeDof - rank;
    diag.redundantConstraints = rows - rank;
    diag.overconstrained = diag.redundantConstraints > 0;
    diag.ok = true;

    if (diag.overconstrained) {
        diag.messages.push_back(
            "overconstrained: " + std::to_string(diag.redundantConstraints) +
            " redundant constraint row(s); solver may converge on a least-squares pose");
    }
    if (diag.remainingDof < 0) {
        diag.messages.push_back(
            "rank exceeds remaining DOF: constraints are mutually inconsistent");
    }

    // Unconstrained directions: null space of J (transposed layout).
    if (diag.remainingDof > 0 && rank > 0) {
        Eigen::MatrixXd vt = svd.matrixV();
        for (int i = rank; i < activeDof && i < vt.cols(); ++i) {
            Direction direction;
            // Aggregate the null vector per body (single free body is typical).
            const Eigen::VectorXd v = vt.col(i);
            if (v.size() >= 6) {
                direction.x = v(0);
                direction.y = v(1);
                direction.z = v(2);
                direction.rx = v(3);
                direction.ry = v(4);
                direction.rz = v(5);
            }
            diag.unconstrainedDirections.push_back(direction);
        }
    }

    return diag;
}

}  // namespace SZM::Mechanical
