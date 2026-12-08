#include "Mechanical/PortMates.hpp"

#include <cmath>

namespace SZM::Mechanical {

namespace {

constexpr double kEps = 1e-6;
constexpr double kTiny = 1e-12;

Eigen::Vector3d SafeUnit(const Eigen::Vector3d& v) {
    const double n = v.norm();
    if (n < kTiny) return Eigen::Vector3d::UnitZ();
    return v / n;
}

/// Two orthonormal vectors spanning the plane orthogonal to the unit `axis`.
void Basis(const Eigen::Vector3d& axis, Eigen::Vector3d& u, Eigen::Vector3d& v) {
    u = axis.unitOrthogonal();
    v = axis.cross(u).normalized();
}

/// Signed angle from `from` to `to` about the unit `axis`.
double SignedAngleAbout(const Eigen::Vector3d& from, const Eigen::Vector3d& to,
                        const Eigen::Vector3d& axis) {
    const double cosine = from.dot(to);
    const double sine = from.cross(to).dot(axis);
    return std::atan2(sine, cosine);
}

}  // namespace

// ---------------------------------------------------------------------------
//  AxialMate
// ---------------------------------------------------------------------------

AxialMate::AxialMate(uint32_t bodyA, uint32_t bodyB, Eigen::Vector3d localPointA,
                     Eigen::Vector3d localAxisA, Eigen::Vector3d localRefA,
                     Eigen::Vector3d localPointB, Eigen::Vector3d localAxisB,
                     Eigen::Vector3d localRefB, bool lockTwist, bool lockAxial,
                     const SZM::Assembly::RigidBodyState* stateA,
                     const SZM::Assembly::RigidBodyState* stateB)
    : m_BodyA(bodyA),
      m_BodyB(bodyB),
      m_LocalPointA(std::move(localPointA)),
      m_LocalAxisA(SafeUnit(localAxisA)),
      m_LocalRefA(std::move(localRefA)),
      m_LocalPointB(std::move(localPointB)),
      m_LocalAxisB(SafeUnit(localAxisB)),
      m_LocalRefB(std::move(localRefB)),
      m_LockTwist(lockTwist),
      m_LockAxial(lockAxial),
      m_StateA(stateA),
      m_StateB(stateB) {}

void AxialMate::BindStates(const SZM::Assembly::RigidBodyState* stateA,
                           const SZM::Assembly::RigidBodyState* stateB) {
    m_StateA = stateA;
    m_StateB = stateB;
}

Eigen::Matrix<double, 6, 1> AxialMate::Evaluate(const Eigen::Isometry3d& transformA,
                                                const Eigen::Isometry3d& transformB) const {
    Eigen::Matrix<double, 6, 1> residual = Eigen::Matrix<double, 6, 1>::Zero();

    const Eigen::Vector3d worldPointA = transformA * m_LocalPointA;
    const Eigen::Vector3d worldPointB = transformB * m_LocalPointB;
    const Eigen::Vector3d worldAxisA = SafeUnit(transformA.rotation() * m_LocalAxisA);
    const Eigen::Vector3d worldAxisB = SafeUnit(transformB.rotation() * m_LocalAxisB);

    Eigen::Vector3d basisU;
    Eigen::Vector3d basisV;
    Basis(worldAxisA, basisU, basisV);

    // Radial coincidence: the offset between port origins must have no
    // component in the plane orthogonal to the base axis.
    const Eigen::Vector3d offset = worldPointB - worldPointA;
    residual(0) = offset.dot(basisU);
    residual(1) = offset.dot(basisV);

    // Orientation: axes must be collinear. The residual is the cross product
    // projected on the base's transverse basis; the *Jacobian* below is
    // analytic in the rotating axis rather than finite-differenced, which is
    // what keeps these rows full rank at alignment.
    //
    // Two earlier attempts failed, and both failures are recorded because they
    // look correct on paper:
    //   (a) residual = axisB . basis(axisA)  -> invariant to rotating A, so it
    //       carries no information when B is the grounded body (rank 2 of 5).
    //   (b) finite-differencing the cross product about world axes -> the
    //       linearisation is `w x (axisA x axisB)` = 0 at alignment.
    const Eigen::Vector3d axisError = worldAxisA.cross(worldAxisB);
    residual(2) = axisError.dot(basisU);
    residual(3) = axisError.dot(basisV);

    int row = 4;

    // Axial lock: no relative sliding along the common axis.
    if (m_LockAxial) {
        residual(row++) = offset.dot(worldAxisA);
    }

    if (m_LockTwist) {
        const Eigen::Vector3d worldRefA = transformA.rotation() * m_LocalRefA;
        const Eigen::Vector3d worldRefB = transformB.rotation() * m_LocalRefB;
        Eigen::Vector3d refA = worldRefA - worldAxisA * worldRefA.dot(worldAxisA);
        Eigen::Vector3d refB = worldRefB - worldAxisB * worldAxisB.dot(worldAxisB);
        if (refA.norm() > kTiny && refB.norm() > kTiny) {
            refA.normalize();
            refB.normalize();
            residual(row) = SignedAngleAbout(refA, refB, worldAxisA);
        }
    }
    return residual;
}

void AxialMate::EvaluateResidual(Eigen::VectorXd& residual, int startRow) const {
    if (!m_StateA || !m_StateB) return;
    const Eigen::Matrix<double, 6, 1> value = Evaluate(m_StateA->Transform, m_StateB->Transform);
    const int rows = GetConstraintCount();
    for (int i = 0; i < rows; ++i) residual(startRow + i) = value(i);
}

void AxialMate::FillJacobian(Eigen::MatrixXd& jacobian, int startRow, int colA, int colB) const {
    if (!m_StateA || !m_StateB) return;

    const Eigen::Isometry3d& transformA = m_StateA->Transform;
    const Eigen::Isometry3d& transformB = m_StateB->Transform;
    const int rows = GetConstraintCount();

    // Translational block for the two radial equations (analytic).
    const Eigen::Vector3d worldAxisA = SafeUnit(transformA.rotation() * m_LocalAxisA);
    Eigen::Vector3d basisU;
    Eigen::Vector3d basisV;
    Basis(worldAxisA, basisU, basisV);
    if (colA >= 0) {
        for (int k = 0; k < 3; ++k) {
            jacobian(startRow + 0, colA + k) = -basisU(k);
            jacobian(startRow + 1, colA + k) = -basisV(k);
        }
    }
    if (colB >= 0) {
        for (int k = 0; k < 3; ++k) {
            jacobian(startRow + 0, colB + k) = basisU(k);
            jacobian(startRow + 1, colB + k) = basisV(k);
        }
    }

    // Axial lock is pure translation along the base axis: d/dp = +-axisA.
    // Omitting this left the row with only a rotation derivative that vanishes
    // at alignment, so a 5-row revolute diagnosed as rank 4.
    if (m_LockAxial) {
        if (colA >= 0) {
            for (int k = 0; k < 3; ++k) jacobian(startRow + 4, colA + k) = -worldAxisA(k);
        }
        if (colB >= 0) {
            for (int k = 0; k < 3; ++k) jacobian(startRow + 4, colB + k) = worldAxisA(k);
        }
    }

    // Analytic orientation block. d(axisA x axisB) = (dAxisA x axisB) +
    // (axisA x dAxisB), and dAxis = w x axis for a world-axis rotation w. With
    // axisA parallel to axisB the second term vanishes and the first reduces to
    // -[u v]^T w, so the rows stay rank 2 at alignment instead of collapsing.
    if (colA >= 0) {
        for (int k = 0; k < 3; ++k) {
            jacobian(startRow + 2, colA + 3 + k) = -basisU(k);
            jacobian(startRow + 3, colA + 3 + k) = -basisV(k);
        }
    }
    if (colB >= 0) {
        for (int k = 0; k < 3; ++k) {
            jacobian(startRow + 2, colB + 3 + k) = basisU(k);
            jacobian(startRow + 3, colB + 3 + k) = basisV(k);
        }
    }

    // Remaining rows (axial lock, twist lock): central finite difference over
    // world-axis rotations. Only those rows are filled analytically above, so
    // the loop is restricted to rows 4..rows-1.
    for (int axis = 0; axis < 3; ++axis) {
        Eigen::Vector3d worldAxis = Eigen::Vector3d::Zero();
        worldAxis(axis) = 1.0;
        const Eigen::Matrix3d plus =
            Eigen::AngleAxisd(kEps, worldAxis).toRotationMatrix();
        const Eigen::Matrix3d minus =
            Eigen::AngleAxisd(-kEps, worldAxis).toRotationMatrix();

        if (colA >= 0) {
            Eigen::Isometry3d pA = transformA;
            Eigen::Isometry3d mA = transformA;
            pA.linear() = plus * transformA.linear();
            mA.linear() = minus * transformA.linear();
            const Eigen::Matrix<double, 6, 1> derivative =
                (Evaluate(pA, transformB) - Evaluate(mA, transformB)) / (2.0 * kEps);
            for (int r = 4; r < rows; ++r) jacobian(startRow + r, colA + 3 + axis) = derivative(r);
        }
        if (colB >= 0) {
            Eigen::Isometry3d pB = transformB;
            Eigen::Isometry3d mB = transformB;
            pB.linear() = plus * transformB.linear();
            mB.linear() = minus * transformB.linear();
            const Eigen::Matrix<double, 6, 1> derivative =
                (Evaluate(transformA, pB) - Evaluate(transformA, mB)) / (2.0 * kEps);
            for (int r = 4; r < rows; ++r) jacobian(startRow + r, colB + 3 + axis) = derivative(r);
        }
    }

}

// ---------------------------------------------------------------------------
//  PlanarMate
// ---------------------------------------------------------------------------

PlanarMate::PlanarMate(uint32_t bodyA, uint32_t bodyB, Eigen::Vector3d localPointA,
                       Eigen::Vector3d localNormalA, Eigen::Vector3d localPointB,
                       Eigen::Vector3d localNormalB, bool antiParallel,
                       const SZM::Assembly::RigidBodyState* stateA,
                       const SZM::Assembly::RigidBodyState* stateB)
    : m_BodyA(bodyA),
      m_BodyB(bodyB),
      m_LocalPointA(std::move(localPointA)),
      m_LocalNormalA(SafeUnit(localNormalA)),
      m_LocalPointB(std::move(localPointB)),
      m_LocalNormalB(SafeUnit(localNormalB)),
      m_AntiParallel(antiParallel),
      m_StateA(stateA),
      m_StateB(stateB) {}

void PlanarMate::BindStates(const SZM::Assembly::RigidBodyState* stateA,
                            const SZM::Assembly::RigidBodyState* stateB) {
    m_StateA = stateA;
    m_StateB = stateB;
}

Eigen::Matrix<double, 3, 1> PlanarMate::Evaluate(const Eigen::Isometry3d& transformA,
                                                 const Eigen::Isometry3d& transformB) const {
    Eigen::Matrix<double, 3, 1> residual = Eigen::Matrix<double, 3, 1>::Zero();

    const Eigen::Vector3d worldPointA = transformA * m_LocalPointA;
    const Eigen::Vector3d worldPointB = transformB * m_LocalPointB;
    const Eigen::Vector3d worldNormalA = SafeUnit(transformA.rotation() * m_LocalNormalA);
    const Eigen::Vector3d worldNormalB = SafeUnit(transformB.rotation() * m_LocalNormalB);

    residual(0) = (worldPointB - worldPointA).dot(worldNormalA);

    Eigen::Vector3d basisU;
    Eigen::Vector3d basisV;
    Basis(worldNormalA, basisU, basisV);
    // Normals must be collinear; see AxialMate for why the cross-product form
    // is used together with an analytic direction Jacobian.
    const Eigen::Vector3d normalError = worldNormalA.cross(worldNormalB);
    residual(1) = normalError.dot(basisU);
    residual(2) = normalError.dot(basisV);

    // Side selection (which of the two parallel normals is wanted) is a
    // property of the snap transform, not of the mate: a constant bias here
    // would be unmodelled noise with a zero Jacobian. Recorded explicitly so
    // the omission is visible rather than simulated.
    (void)m_AntiParallel;
    return residual;
}

void PlanarMate::EvaluateResidual(Eigen::VectorXd& residual, int startRow) const {
    if (!m_StateA || !m_StateB) return;
    const Eigen::Matrix<double, 3, 1> value = Evaluate(m_StateA->Transform, m_StateB->Transform);
    for (int i = 0; i < 3; ++i) residual(startRow + i) = value(i);
}

void PlanarMate::FillJacobian(Eigen::MatrixXd& jacobian, int startRow, int colA, int colB) const {
    if (!m_StateA || !m_StateB) return;

    const Eigen::Isometry3d& transformA = m_StateA->Transform;
    const Eigen::Isometry3d& transformB = m_StateB->Transform;

    const Eigen::Vector3d worldNormalA = SafeUnit(transformA.rotation() * m_LocalNormalA);
    if (colA >= 0) {
        for (int k = 0; k < 3; ++k) jacobian(startRow + 0, colA + k) = -worldNormalA(k);
    }
    if (colB >= 0) {
        for (int k = 0; k < 3; ++k) jacobian(startRow + 0, colB + k) = worldNormalA(k);
    }

    Eigen::Vector3d basisU;
    Eigen::Vector3d basisV;
    Basis(worldNormalA, basisU, basisV);
    if (colA >= 0) {
        for (int k = 0; k < 3; ++k) {
            jacobian(startRow + 1, colA + 3 + k) = -basisU(k);
            jacobian(startRow + 2, colA + 3 + k) = -basisV(k);
        }
    }
    if (colB >= 0) {
        for (int k = 0; k < 3; ++k) {
            jacobian(startRow + 1, colB + 3 + k) = basisU(k);
            jacobian(startRow + 2, colB + 3 + k) = basisV(k);
        }
    }

    for (int axis = 0; axis < 3; ++axis) {
        Eigen::Vector3d worldAxis = Eigen::Vector3d::Zero();
        worldAxis(axis) = 1.0;
        const Eigen::Matrix3d plus = Eigen::AngleAxisd(kEps, worldAxis).toRotationMatrix();
        const Eigen::Matrix3d minus = Eigen::AngleAxisd(-kEps, worldAxis).toRotationMatrix();

        if (colA >= 0) {
            Eigen::Isometry3d pA = transformA;
            Eigen::Isometry3d mA = transformA;
            pA.linear() = plus * transformA.linear();
            mA.linear() = minus * transformA.linear();
            // Row 0 (point-on-plane) only; rows 1,2 are analytic above.
            jacobian(startRow + 0, colA + 3 + axis) =
                (Evaluate(pA, transformB)(0) - Evaluate(mA, transformB)(0)) / (2.0 * kEps);
        }
        if (colB >= 0) {
            Eigen::Isometry3d pB = transformB;
            Eigen::Isometry3d mB = transformB;
            pB.linear() = plus * transformB.linear();
            mB.linear() = minus * transformB.linear();
            jacobian(startRow + 0, colB + 3 + axis) =
                (Evaluate(transformA, pB)(0) - Evaluate(transformA, mB)(0)) / (2.0 * kEps);
        }
    }
}

}  // namespace SZM::Mechanical
