#pragma once

#include "Definitions.hpp"
#include "KinematicTypes.hpp"

#include <cmath>
#include <memory>
#include <string>
#include <vector>

namespace SZM::Assembly {

    // ----------------------------------------------------------------
    //  CoincidentPlanarMate
    //  Constrains: 1 distance DOF + 2 orientation DOFs = 3 equations
    //
    //  Residuals:
    //    r[0] = (worldPB − worldPA) · worldNA         (point-on-plane)
    //    r[1] = (worldNA × worldNB).x
    //    r[2] = worldNA · worldNB - targetDot         (+1 aligned, -1 anti-aligned)
    // ----------------------------------------------------------------
    class CoincidentPlanarMate : public IMate3D {
    public:
        uint32_t         BodyA, BodyB;
        Eigen::Vector3d  LocalPointA,  LocalNormalA;
        Eigen::Vector3d  LocalPointB,  LocalNormalB;
        MateAlignment    Alignment;

        const RigidBodyState* StateA;
        const RigidBodyState* StateB;

        CoincidentPlanarMate(
            uint32_t bA, uint32_t bB,
            Eigen::Vector3d pA, Eigen::Vector3d nA,
            Eigen::Vector3d pB, Eigen::Vector3d nB,
            MateAlignment align,
            const RigidBodyState* sA = nullptr,
            const RigidBodyState* sB = nullptr)
            : BodyA(bA), BodyB(bB)
            , LocalPointA(std::move(pA)),  LocalNormalA(std::move(nA))
            , LocalPointB(std::move(pB)),  LocalNormalB(std::move(nB))
            , Alignment(align)
            , StateA(sA), StateB(sB) {}

        int GetConstraintCount() const override { return 3; }
        uint32_t GetBodyA_ID()  const override { return BodyA; }
        uint32_t GetBodyB_ID()  const override { return BodyB; }

        void BindStates(const RigidBodyState* stateA, const RigidBodyState* stateB) override {
            StateA = stateA;
            StateB = stateB;
        }

        void EvaluateResidual(Eigen::VectorXd& residual, int row) const override {
            if (!StateA || !StateB) return;
            Eigen::Vector3d wPA = StateA->Transform * LocalPointA;
            Eigen::Vector3d wNA = StateA->Transform.rotation() * LocalNormalA;
            Eigen::Vector3d wPB = StateB->Transform * LocalPointB;
            Eigen::Vector3d wNB = StateB->Transform.rotation() * LocalNormalB;

            // 1. Distance: point B on plane A
            residual(row) = (wPB - wPA).dot(wNA);

            // 2-3. Orientation: two orthogonal components for full axis alignment
            const double targetDot =
                (Alignment == MateAlignment::AntiAligned) ? -1.0 : 1.0;
            Eigen::Vector3d targetNormal = targetDot * wNA;
            Eigen::Vector3d basisU = wNA.unitOrthogonal();
            Eigen::Vector3d basisV = wNA.cross(basisU).normalized();
            residual(row + 1) = (wNB - targetNormal).dot(basisU);
            residual(row + 2) = (wNB - targetNormal).dot(basisV);
        }

        void FillJacobian(Eigen::MatrixXd& J, int row,
                           int colA, int colB) const override
        {
            if (!StateA || !StateB) return;
            auto evalResidualForTransforms =
                [this](const Eigen::Isometry3d& tA, const Eigen::Isometry3d& tB) {
                    Eigen::Vector3d r = Eigen::Vector3d::Zero();
                    const Eigen::Vector3d wPA = tA * LocalPointA;
                    const Eigen::Vector3d wNA = tA.rotation() * LocalNormalA;
                    const Eigen::Vector3d wPB = tB * LocalPointB;
                    const Eigen::Vector3d wNB = tB.rotation() * LocalNormalB;

                    r(0) = (wPB - wPA).dot(wNA);
                    const double targetDot =
                        (Alignment == MateAlignment::AntiAligned) ? -1.0 : 1.0;
                    Eigen::Vector3d targetNormal = targetDot * wNA;
                    Eigen::Vector3d basisU = wNA.unitOrthogonal();
                    Eigen::Vector3d basisV = wNA.cross(basisU).normalized();
                    r(1) = (wNB - targetNormal).dot(basisU);
                    r(2) = (wNB - targetNormal).dot(basisV);
                    return r;
                };

            const Eigen::Isometry3d& tA = StateA->Transform;
            const Eigen::Isometry3d& tB = StateB->Transform;
            const Eigen::Vector3d baseResidual = evalResidualForTransforms(tA, tB);

            // Translational terms are analytic and stable.
            const Eigen::Vector3d wNA = tA.rotation() * LocalNormalA;
            if (colA >= 0) {
                J(row + 0, colA + 0) = -wNA.x();
                J(row + 0, colA + 1) = -wNA.y();
                J(row + 0, colA + 2) = -wNA.z();
            }
            if (colB >= 0) {
                J(row + 0, colB + 0) = wNA.x();
                J(row + 0, colB + 1) = wNA.y();
                J(row + 0, colB + 2) = wNA.z();
            }

            // Rotational terms are estimated via finite-difference in world axes.
            static constexpr double kEps = 1e-6;
            for (int axis = 0; axis < 3; ++axis) {
                Eigen::Vector3d worldAxis = Eigen::Vector3d::Zero();
                worldAxis(axis) = 1.0;
                const Eigen::Matrix3d dR =
                    Eigen::AngleAxisd(kEps, worldAxis).toRotationMatrix();

                if (colA >= 0) {
                    Eigen::Isometry3d pertA = tA;
                    pertA.linear() = dR * pertA.linear();
                    const Eigen::Vector3d pertResidual =
                        evalResidualForTransforms(pertA, tB);
                    const Eigen::Vector3d deriv = (pertResidual - baseResidual) / kEps;

                    J(row + 0, colA + 3 + axis) = deriv(0);
                    J(row + 1, colA + 3 + axis) = deriv(1);
                    J(row + 2, colA + 3 + axis) = deriv(2);
                }

                if (colB >= 0) {
                    Eigen::Isometry3d pertB = tB;
                    pertB.linear() = dR * pertB.linear();
                    const Eigen::Vector3d pertResidual =
                        evalResidualForTransforms(tA, pertB);
                    const Eigen::Vector3d deriv = (pertResidual - baseResidual) / kEps;

                    J(row + 0, colB + 3 + axis) = deriv(0);
                    J(row + 1, colB + 3 + axis) = deriv(1);
                    J(row + 2, colB + 3 + axis) = deriv(2);
                }
            }
        }
    };

    // ----------------------------------------------------------------
    //  ConcentricMate  (4 constraints)
    //  Locks:
    //    - radial offset between axes (2 translational constraints)
    //    - relative axis tilt (2 orientational constraints)
    //
    //  Leaves free:
    //    - translation along common axis
    //    - rotation around common axis
    // ----------------------------------------------------------------
    class ConcentricMate : public IMate3D {
    public:
        uint32_t         BodyA, BodyB;
        Eigen::Vector3d  LocalPointA, LocalAxisA;
        Eigen::Vector3d  LocalPointB, LocalAxisB;
        const RigidBodyState* StateA;
        const RigidBodyState* StateB;

        ConcentricMate(
            uint32_t bA, uint32_t bB,
            Eigen::Vector3d pA, Eigen::Vector3d axisA,
            Eigen::Vector3d pB, Eigen::Vector3d axisB,
            const RigidBodyState* sA = nullptr,
            const RigidBodyState* sB = nullptr)
            : BodyA(bA), BodyB(bB)
            , LocalPointA(std::move(pA)), LocalAxisA(std::move(axisA))
            , LocalPointB(std::move(pB)), LocalAxisB(std::move(axisB))
            , StateA(sA), StateB(sB) {}

        int GetConstraintCount() const override { return 4; }
        uint32_t GetBodyA_ID()  const override { return BodyA; }
        uint32_t GetBodyB_ID()  const override { return BodyB; }

        void BindStates(const RigidBodyState* stateA, const RigidBodyState* stateB) override {
            StateA = stateA;
            StateB = stateB;
        }

        void EvaluateResidual(Eigen::VectorXd& residual, int row) const override {
            if (!StateA || !StateB) return;
            const Eigen::Vector3d wPA = StateA->Transform * LocalPointA;
            const Eigen::Vector3d wPB = StateB->Transform * LocalPointB;

            Eigen::Vector3d wAxisA = StateA->Transform.rotation() * LocalAxisA;
            Eigen::Vector3d wAxisB = StateB->Transform.rotation() * LocalAxisB;
            if (wAxisA.norm() < 1e-12 || wAxisB.norm() < 1e-12) {
                residual.segment<4>(row).setZero();
                return;
            }
            wAxisA.normalize();
            wAxisB.normalize();

            Eigen::Vector3d basisU = wAxisA.unitOrthogonal();
            Eigen::Vector3d basisV = wAxisA.cross(basisU).normalized();
            const Eigen::Vector3d d = wPB - wPA;

            // Radial coincidence in plane orthogonal to axisA.
            residual(row + 0) = d.dot(basisU);
            residual(row + 1) = d.dot(basisV);

            // Require the moving axis to be orthogonal to both transverse
            // basis vectors. Unlike axisA x axisB, these residuals retain a
            // non-zero derivative at the aligned pose, so rank/DOF diagnosis
            // and Newton steps do not lose an orientation equation.
            residual(row + 2) = wAxisB.dot(basisU);
            residual(row + 3) = wAxisB.dot(basisV);
        }

        void FillJacobian(Eigen::MatrixXd& J, int row,
                          int colA, int colB) const override
        {
            if (!StateA || !StateB) return;
            auto evalResidualForTransforms =
                [this](const Eigen::Isometry3d& tA, const Eigen::Isometry3d& tB) {
                    Eigen::Matrix<double, 4, 1> r = Eigen::Matrix<double, 4, 1>::Zero();
                    const Eigen::Vector3d wPA = tA * LocalPointA;
                    const Eigen::Vector3d wPB = tB * LocalPointB;

                    Eigen::Vector3d wAxisA = tA.rotation() * LocalAxisA;
                    Eigen::Vector3d wAxisB = tB.rotation() * LocalAxisB;
                    if (wAxisA.norm() < 1e-12 || wAxisB.norm() < 1e-12) {
                        return r;
                    }
                    wAxisA.normalize();
                    wAxisB.normalize();

                    const Eigen::Vector3d basisU = wAxisA.unitOrthogonal();
                    const Eigen::Vector3d basisV = wAxisA.cross(basisU).normalized();
                    const Eigen::Vector3d d = wPB - wPA;

                    r(0) = d.dot(basisU);
                    r(1) = d.dot(basisV);

                    // This equivalent alignment residual remains first-order
                    // sensitive when the axes are already coincident.
                    r(2) = wAxisB.dot(basisU);
                    r(3) = wAxisB.dot(basisV);
                    return r;
                };

            const Eigen::Isometry3d& tA = StateA->Transform;
            const Eigen::Isometry3d& tB = StateB->Transform;
            const Eigen::Matrix<double, 4, 1> baseResidual = evalResidualForTransforms(tA, tB);

            // Analytic translational jacobian for radial equations.
            Eigen::Vector3d wAxisA = tA.rotation() * LocalAxisA;
            if (wAxisA.norm() > 1e-12) {
                wAxisA.normalize();
                const Eigen::Vector3d basisU = wAxisA.unitOrthogonal();
                const Eigen::Vector3d basisV = wAxisA.cross(basisU).normalized();
                if (colA >= 0) {
                    J(row + 0, colA + 0) = -basisU.x();
                    J(row + 0, colA + 1) = -basisU.y();
                    J(row + 0, colA + 2) = -basisU.z();
                    J(row + 1, colA + 0) = -basisV.x();
                    J(row + 1, colA + 1) = -basisV.y();
                    J(row + 1, colA + 2) = -basisV.z();
                }
                if (colB >= 0) {
                    J(row + 0, colB + 0) = basisU.x();
                    J(row + 0, colB + 1) = basisU.y();
                    J(row + 0, colB + 2) = basisU.z();
                    J(row + 1, colB + 0) = basisV.x();
                    J(row + 1, colB + 1) = basisV.y();
                    J(row + 1, colB + 2) = basisV.z();
                }
            }

            static constexpr double kEps = 1e-6;
            for (int axis = 0; axis < 3; ++axis) {
                Eigen::Vector3d worldAxis = Eigen::Vector3d::Zero();
                worldAxis(axis) = 1.0;
                const Eigen::Matrix3d dR =
                    Eigen::AngleAxisd(kEps, worldAxis).toRotationMatrix();

                if (colA >= 0) {
                    Eigen::Isometry3d pertA = tA;
                    pertA.linear() = dR * pertA.linear();
                    const auto pertResidual = evalResidualForTransforms(pertA, tB);
                    const auto deriv = (pertResidual - baseResidual) / kEps;
                    for (int r = 0; r < 4; ++r) {
                        J(row + r, colA + 3 + axis) = deriv(r);
                    }
                }

                if (colB >= 0) {
                    Eigen::Isometry3d pertB = tB;
                    pertB.linear() = dR * pertB.linear();
                    const auto pertResidual = evalResidualForTransforms(tA, pertB);
                    const auto deriv = (pertResidual - baseResidual) / kEps;
                    for (int r = 0; r < 4; ++r) {
                        J(row + r, colB + 3 + axis) = deriv(r);
                    }
                }
            }
        }
    };

    // ----------------------------------------------------------------
    // Port-driven mate command for a single clearance-hole plate joint.
    // Lengths are expressed in metres to match RigidBodyState transforms.
    // Face normals are directed outward: the base face follows the bolt axis,
    // the moving face opposes it, and both hole axes follow the same direction.
    // ----------------------------------------------------------------
    struct MatePortFrame {
        Eigen::Vector3d LocalOriginMeters = Eigen::Vector3d::Zero();
        Eigen::Vector3d LocalAxis = Eigen::Vector3d::UnitZ();
        // In-plane reference completes the reusable local frame; it is not a
        // fifth/sixth rotational lock for the single-bolt revolute mate.
        Eigen::Vector3d LocalReferenceAxis = Eigen::Vector3d::UnitX();
    };

    struct TwoPlateMatePorts {
        MatePortFrame BaseSeatingFace;
        MatePortFrame MovingSeatingFace;
        MatePortFrame BaseClearanceHole;
        MatePortFrame MovingClearanceHole;
    };

    /**
     * Five independent rows for the ideal two-plate revolute mate:
     *   0       seating-face plane distance,
     *   1,2     anti-parallel seating normals,
     *   3,4     radial coincidence of clearance-hole axes.
     *
     * The planar tilt rows are intentionally not duplicated in the hole-axis
     * constraint. A single bolt therefore leaves one relative spin DOF and
     * does not trigger the legacy solver's redundant-row rejection.
     */
    class TwoPlateBoltMate final : public IMate3D {
    public:
        uint32_t BodyA, BodyB;
        Eigen::Vector3d LocalFacePointA, LocalFaceNormalA;
        Eigen::Vector3d LocalFacePointB, LocalFaceNormalB;
        Eigen::Vector3d LocalHolePointA, LocalHoleAxisA;
        Eigen::Vector3d LocalHolePointB, LocalHoleAxisB;
        const RigidBodyState* StateA;
        const RigidBodyState* StateB;

        TwoPlateBoltMate(
            uint32_t bodyA, uint32_t bodyB,
            Eigen::Vector3d facePointA, Eigen::Vector3d faceNormalA,
            Eigen::Vector3d facePointB, Eigen::Vector3d faceNormalB,
            Eigen::Vector3d holePointA, Eigen::Vector3d holeAxisA,
            Eigen::Vector3d holePointB, Eigen::Vector3d holeAxisB,
            const RigidBodyState* stateA = nullptr,
            const RigidBodyState* stateB = nullptr)
            : BodyA(bodyA), BodyB(bodyB)
            , LocalFacePointA(std::move(facePointA)), LocalFaceNormalA(std::move(faceNormalA))
            , LocalFacePointB(std::move(facePointB)), LocalFaceNormalB(std::move(faceNormalB))
            , LocalHolePointA(std::move(holePointA)), LocalHoleAxisA(std::move(holeAxisA))
            , LocalHolePointB(std::move(holePointB)), LocalHoleAxisB(std::move(holeAxisB))
            , StateA(stateA), StateB(stateB) {}

        int GetConstraintCount() const override { return 5; }
        uint32_t GetBodyA_ID() const override { return BodyA; }
        uint32_t GetBodyB_ID() const override { return BodyB; }

        void BindStates(const RigidBodyState* stateA, const RigidBodyState* stateB) override {
            StateA = stateA;
            StateB = stateB;
        }

        void EvaluateResidual(Eigen::VectorXd& residual, int startRow) const override {
            if (!StateA || !StateB) return;
            residual.segment<5>(startRow) = Evaluate(StateA->Transform, StateB->Transform);
        }

        void FillJacobian(Eigen::MatrixXd& J, int row, int colA, int colB) const override {
            if (!StateA || !StateB) return;
            const Eigen::Isometry3d& transformA = StateA->Transform;
            const Eigen::Isometry3d& transformB = StateB->Transform;
            const Eigen::Matrix<double, 5, 1> base = Evaluate(transformA, transformB);

            Eigen::Vector3d faceNormalA = transformA.rotation() * LocalFaceNormalA;
            Eigen::Vector3d holeAxisA = transformA.rotation() * LocalHoleAxisA;
            if (faceNormalA.norm() <= 1e-12 || holeAxisA.norm() <= 1e-12) return;
            faceNormalA.normalize();
            holeAxisA.normalize();
            const Eigen::Vector3d holeU = holeAxisA.unitOrthogonal();
            const Eigen::Vector3d holeV = holeAxisA.cross(holeU).normalized();

            if (colA >= 0) {
                for (int axis = 0; axis < 3; ++axis) {
                    J(row, colA + axis) = -faceNormalA(axis);
                    J(row + 3, colA + axis) = -holeU(axis);
                    J(row + 4, colA + axis) = -holeV(axis);
                }
            }
            if (colB >= 0) {
                for (int axis = 0; axis < 3; ++axis) {
                    J(row, colB + axis) = faceNormalA(axis);
                    J(row + 3, colB + axis) = holeU(axis);
                    J(row + 4, colB + axis) = holeV(axis);
                }
            }

            // World-axis finite differences for the rotational blocks. The
            // translational entries above are analytic and scale-stable.
            static constexpr double kEps = 1e-6;
            for (int axis = 0; axis < 3; ++axis) {
                Eigen::Vector3d worldAxis = Eigen::Vector3d::Zero();
                worldAxis(axis) = 1.0;
                const Eigen::Matrix3d deltaRotation =
                    Eigen::AngleAxisd(kEps, worldAxis).toRotationMatrix();
                if (colA >= 0) {
                    Eigen::Isometry3d perturbedA = transformA;
                    perturbedA.linear() = deltaRotation * perturbedA.linear();
                    const auto derivative = (Evaluate(perturbedA, transformB) - base) / kEps;
                    for (int constraint = 0; constraint < 5; ++constraint) {
                        J(row + constraint, colA + 3 + axis) = derivative(constraint);
                    }
                }
                if (colB >= 0) {
                    Eigen::Isometry3d perturbedB = transformB;
                    perturbedB.linear() = deltaRotation * perturbedB.linear();
                    const auto derivative = (Evaluate(transformA, perturbedB) - base) / kEps;
                    for (int constraint = 0; constraint < 5; ++constraint) {
                        J(row + constraint, colB + 3 + axis) = derivative(constraint);
                    }
                }
            }
        }

    private:
        Eigen::Matrix<double, 5, 1> Evaluate(
            const Eigen::Isometry3d& transformA,
            const Eigen::Isometry3d& transformB) const
        {
            Eigen::Matrix<double, 5, 1> residual = Eigen::Matrix<double, 5, 1>::Zero();
            Eigen::Vector3d faceNormalA = transformA.rotation() * LocalFaceNormalA;
            Eigen::Vector3d faceNormalB = transformB.rotation() * LocalFaceNormalB;
            Eigen::Vector3d holeAxisA = transformA.rotation() * LocalHoleAxisA;
            if (faceNormalA.norm() <= 1e-12 || faceNormalB.norm() <= 1e-12
                || holeAxisA.norm() <= 1e-12) return residual;
            faceNormalA.normalize();
            faceNormalB.normalize();
            holeAxisA.normalize();

            const Eigen::Vector3d faceU = faceNormalA.unitOrthogonal();
            const Eigen::Vector3d faceV = faceNormalA.cross(faceU).normalized();
            const Eigen::Vector3d holeU = holeAxisA.unitOrthogonal();
            const Eigen::Vector3d holeV = holeAxisA.cross(holeU).normalized();
            const Eigen::Vector3d worldFacePointA = transformA * LocalFacePointA;
            const Eigen::Vector3d worldFacePointB = transformB * LocalFacePointB;
            const Eigen::Vector3d worldHolePointA = transformA * LocalHolePointA;
            const Eigen::Vector3d worldHolePointB = transformB * LocalHolePointB;

            residual(0) = (worldFacePointB - worldFacePointA).dot(faceNormalA);
            const Eigen::Vector3d faceNormalError = faceNormalB + faceNormalA;
            residual(1) = faceNormalError.dot(faceU);
            residual(2) = faceNormalError.dot(faceV);
            const Eigen::Vector3d holeOffset = worldHolePointB - worldHolePointA;
            residual(3) = holeOffset.dot(holeU);
            residual(4) = holeOffset.dot(holeV);
            return residual;
        }
    };

    struct TwoPlateMateCommand {
        std::shared_ptr<TwoPlateBoltMate> Mate;
        // Retain the complete occurrence-local datums, including the in-plane
        // reference axes that are not active constraint rows for a single bolt.
        TwoPlateMatePorts Ports;
        int GetConstraintRowCount() const { return Mate ? Mate->GetConstraintCount() : 0; }
        int GetIdealConstraintRank() const { return Mate ? 5 : 0; }
        int GetIdealRemainingRelativeDOF() const { return Mate ? 1 : 6; }
    };

    /**
     * Build the reusable five-row mate command after checking directed port
     * frames in the current world pose. Failure leaves `out` empty and returns
     * a recoverable diagnostic; callers should not register a partial mate.
     */
    inline bool CreateTwoPlateMateCommand(
        uint32_t bodyA,
        uint32_t bodyB,
        const TwoPlateMatePorts& ports,
        const RigidBodyState* stateA,
        const RigidBodyState* stateB,
        TwoPlateMateCommand& out,
        std::string& diagnostic,
        double angularToleranceRad = 1e-6)
    {
        out = TwoPlateMateCommand{};
        diagnostic.clear();
        if (bodyA == bodyB || !stateA || !stateB || stateA->ID != bodyA || stateB->ID != bodyB) {
            diagnostic = "E_MISSING_PART_REFERENCE: the mate requires two distinct registered body states.";
            return false;
        }
        constexpr double kPi = 3.14159265358979323846;
        if (!std::isfinite(angularToleranceRad) || angularToleranceRad <= 0.0
            || angularToleranceRad >= kPi / 2.0) {
            diagnostic = "E_MATE_TOLERANCE: angular tolerance must be finite and between zero and pi/2.";
            return false;
        }
        if (!stateA->Transform.matrix().allFinite() || !stateB->Transform.matrix().allFinite()) {
            diagnostic = "E_NONFINITE_PORT_FRAME: body transforms must be finite.";
            return false;
        }

        const MatePortFrame* frames[] = {
            &ports.BaseSeatingFace, &ports.MovingSeatingFace,
            &ports.BaseClearanceHole, &ports.MovingClearanceHole,
        };
        for (const MatePortFrame* frame : frames) {
            const double axisNorm = frame->LocalAxis.norm();
            const double referenceNorm = frame->LocalReferenceAxis.norm();
            if (!frame->LocalOriginMeters.allFinite() || !frame->LocalAxis.allFinite()
                || !frame->LocalReferenceAxis.allFinite() || !std::isfinite(axisNorm)
                || !std::isfinite(referenceNorm) || axisNorm <= 1e-12 || referenceNorm <= 1e-12) {
                diagnostic = "E_MATE_PORT_REFERENCE: each local port needs a finite origin and two non-zero frame directions.";
                return false;
            }
            if (std::abs(frame->LocalAxis.dot(frame->LocalReferenceAxis))
                > std::sin(angularToleranceRad) * axisNorm * referenceNorm) {
                diagnostic = "E_MATE_PORT_REFERENCE: each port reference direction must be orthogonal to its axis.";
                return false;
            }
        }

        const Eigen::Vector3d baseFaceAxis = ports.BaseSeatingFace.LocalAxis.normalized();
        const Eigen::Vector3d movingFaceAxis = ports.MovingSeatingFace.LocalAxis.normalized();
        const Eigen::Vector3d baseHoleAxis = ports.BaseClearanceHole.LocalAxis.normalized();
        const Eigen::Vector3d movingHoleAxis = ports.MovingClearanceHole.LocalAxis.normalized();
        const Eigen::Vector3d worldBaseFace = (stateA->Transform.rotation() * baseFaceAxis).normalized();
        const Eigen::Vector3d worldMovingFace = (stateB->Transform.rotation() * movingFaceAxis).normalized();
        const Eigen::Vector3d worldBaseHole = (stateA->Transform.rotation() * baseHoleAxis).normalized();
        const Eigen::Vector3d worldMovingHole = (stateB->Transform.rotation() * movingHoleAxis).normalized();
        const double cosTolerance = std::cos(angularToleranceRad);
        if (worldBaseFace.dot(worldMovingFace) > -cosTolerance
            || worldBaseHole.dot(worldMovingHole) < cosTolerance
            || worldBaseFace.dot(worldBaseHole) < cosTolerance
            || worldMovingFace.dot(worldMovingHole) > -cosTolerance) {
            diagnostic = "E_MATE_DIRECTION_INCONSISTENT: seating normals must oppose and both hole axes must follow the same directed bolt axis.";
            return false;
        }

        out.Mate = std::make_shared<TwoPlateBoltMate>(
            bodyA, bodyB,
            ports.BaseSeatingFace.LocalOriginMeters, baseFaceAxis,
            ports.MovingSeatingFace.LocalOriginMeters, movingFaceAxis,
            ports.BaseClearanceHole.LocalOriginMeters, baseHoleAxis,
            ports.MovingClearanceHole.LocalOriginMeters, movingHoleAxis,
            stateA, stateB);
        out.Ports = ports;
        return true;
    }

    // ----------------------------------------------------------------
    // Bearing-seat mate command (assignment 14.002)
    //
    // A bearing seat is two placed occurrences — a bore and a shaft — that pin
    // part-definition revisions. The cylindrical fit is decided from the
    // authored limit deviations (Definitions.hpp) *before* any constraint is
    // registered: when the snap decision is not `Allowed`, the caller receives
    // a reason-coded diagnostic and no mate, so a half-built seat cannot reach
    // the solver or the scene.
    // ----------------------------------------------------------------
    struct BearingSeatMateCommand {
        std::shared_ptr<ConcentricMate> Mate;
        /// Fit numbers, reason codes and the snap decision for the inspector.
        SeatPairFit Seat;
        /// One inspector line: result first, source limits beside it.
        std::string InspectorLine;
        int GetConstraintRowCount() const { return Mate ? Mate->GetConstraintCount() : 0; }
        /// A concentric mate leaves translation and rotation along the axis.
        int GetIdealRemainingRelativeDOF() const { return Mate ? 2 : 6; }
    };

    /**
     * Build the concentric bearing-seat mate after classifying the seat fit.
     *
     * @param store           definition catalog with the two occurrences
     * @param boreInstanceId  occurrence playing the bore (housing or bearing bore)
     * @param shaftInstanceId occurrence playing the shaft (journal or bearing OD)
     * @param boreLocalOrigin bore axis point in the bore's local frame [m]
     * @param boreLocalAxis   bore axis direction in the bore's local frame
     * @param shaftLocalOrigin shaft axis point in the shaft's local frame [m]
     * @param shaftLocalAxis  shaft axis direction in the shaft's local frame
     * @param boreState/shaftState registered body states for the two occurrences
     * @param out             filled only on success
     * @param diagnostic      reason-coded text on refusal; cleared on success
     * @param policy          snap policy (transition acceptance and zero minimum)
     *
     * Refusals keep the caller's previous command object untouched: `out` is
     * only assigned when the fit allows the seat.
     */
    inline bool CreateBearingSeatMate(
        const SeatDefinitionStore& store,
        std::uint32_t boreInstanceId,
        std::uint32_t shaftInstanceId,
        const Eigen::Vector3d& boreLocalOrigin,
        const Eigen::Vector3d& boreLocalAxis,
        const Eigen::Vector3d& shaftLocalOrigin,
        const Eigen::Vector3d& shaftLocalAxis,
        const RigidBodyState* boreState,
        const RigidBodyState* shaftState,
        BearingSeatMateCommand& out,
        std::string& diagnostic,
        const SeatSnapPolicy& policy = {})
    {
        diagnostic.clear();
        if (boreInstanceId == shaftInstanceId || boreState == nullptr || shaftState == nullptr) {
            diagnostic = "E_MISSING_PART_REFERENCE: a bearing seat needs two distinct registered body states.";
            return false;
        }
        if (boreState->ID != boreInstanceId || shaftState->ID != shaftInstanceId) {
            diagnostic = "E_MISSING_PART_REFERENCE: each body state must belong to the occurrence it is paired with.";
            return false;
        }
        const double boreAxisNorm = boreLocalAxis.norm();
        const double shaftAxisNorm = shaftLocalAxis.norm();
        if (!boreLocalOrigin.allFinite() || !shaftLocalOrigin.allFinite()
            || !boreLocalAxis.allFinite() || !shaftLocalAxis.allFinite()
            || !std::isfinite(boreAxisNorm) || !std::isfinite(shaftAxisNorm)
            || boreAxisNorm <= 1e-12 || shaftAxisNorm <= 1e-12) {
            diagnostic = "E_MATE_PORT_REFERENCE: each seat frame needs a finite origin and a non-zero axis.";
            return false;
        }

        BearingSeatMateCommand candidate;
        candidate.Seat = EvaluateSeatPair(store, boreInstanceId, shaftInstanceId, policy);
        candidate.InspectorLine = candidate.Seat.fit.InspectorLine();
        if (candidate.Seat.snap.eligibility != SeatSnapEligibility::Allowed) {
            diagnostic = candidate.Seat.snap.code + ": " + candidate.Seat.snap.detail;
            return false;
        }
        candidate.Mate = std::make_shared<ConcentricMate>(
            boreInstanceId, shaftInstanceId,
            boreLocalOrigin, boreLocalAxis.normalized(),
            shaftLocalOrigin, shaftLocalAxis.normalized(),
            boreState, shaftState);
        out = std::move(candidate);
        return true;
    }

} // namespace SZM::Assembly
