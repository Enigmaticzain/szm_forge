/**
 * @file test_mechanical_snap_joints.cpp
 * @brief Plan 03B fixtures: port snapping, preview/commit/undo, joints and DOF
 *        overconstraint diagnosis.
 *
 * Tolerances:
 *   - transforms: 1e-12 m absolute (millimetre-scale catalogue geometry)
 *   - angles:     1e-9 rad
 *   - these are arithmetic regression only; they do not certify a real
 *     mechanism's accuracy.
 */

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>

#include "Assembly/KinematicSolver.hpp"
#include "Assembly/Mates.hpp"
#include "Mechanical/Joints.hpp"
#include "Mechanical/PlacementHistory.hpp"
#include "Mechanical/PortMates.hpp"
#include "Mechanical/Snap.hpp"

using namespace SZM::Mechanical;

/// Inline bearing fixture (replaces the 03A catalogue lookup). Geometry taken
/// from the canonical catalogue record for BRG-6202: d=15 mm H7 bore,
/// D=35 mm outer, B=11 mm width; limits per ISO 286-2:2010 for the 10-18 mm
/// band (H7: +18 µm / 0). Recorded in the report as the one specification kept
/// out of this port.
PartDefinition MakeBearing6202() {
    PartDefinition part;
    part.partId = "BRG-6202";
    part.name = "6202 deep groove ball bearing";
    part.category = "bearing";
    part.standard = "ISO 15:2017";
    part.revision = "2026-12-07";
    part.sourceKey = "ISO15-2017";

    Port bore;
    bore.id = "bore";
    bore.kind = PortKind::Bore;
    bore.gender = Gender::Female;
    bore.frame.origin = Vec3{0,0,0};
    bore.frame.axis = Vec3{0,0,1};
    bore.size = {15e-3, 18e-6, 0.0};
    bore.attributes["width_m"] = 11e-3;
    bore.reference = "H7";

    Port outer;
    outer.id = "outer";
    outer.kind = PortKind::Bore;
    outer.gender = Gender::Female;
    outer.frame.origin = Vec3{0,0,0};
    outer.frame.axis = Vec3{0,0,1};
    outer.size = {35e-3, 0.0, 0.0};
    outer.attributes["width_m"] = 11e-3;

    part.ports = {bore, outer};
    return part;
}

namespace {

int g_failures = 0;
int g_checks = 0;

void Check(bool condition, const std::string& what) {
    ++g_checks;
    if (!condition) {
        ++g_failures;
        std::printf("  FAIL: %s\n", what.c_str());
    }
}

void CheckNear(double actual, double expected, double tolerance, const std::string& what) {
    ++g_checks;
    if (!(std::abs(actual - expected) <= tolerance)) {
        ++g_failures;
        std::printf("  FAIL: %s (actual=%.12g expected=%.12g diff=%.3g > tol=%.3g)\n", what.c_str(),
                    actual, expected, std::abs(actual - expected), tolerance);
    }
}

bool NearVec(const Vec3& a, const Vec3& b, double tolerance) {
    return (a - b).Norm() <= tolerance;
}

Port MakePort(const std::string& id, PortKind kind, Gender gender, const Vec3& origin,
              const Vec3& axis, double nominal, double upper = 0.0, double lower = 0.0) {
    Port port;
    port.id = id;
    port.kind = kind;
    port.gender = gender;
    port.frame.origin = origin;
    port.frame.axis = axis;
    port.size = {nominal, upper, lower};
    return port;
}

// ---------------------------------------------------------------------------
//  1. Snap geometry
// ---------------------------------------------------------------------------

void TestAxisAlignment() {
    std::printf("[1] snap axis alignment\n");

    // Base bore: at origin, outward normal +Z. Moving shaft: at (5,3,-2) mm
    // pointing +X. After snap the shaft origin must be at the bore origin and
    // its axis anti-parallel to +Z.
    Port bore = MakePort("bore", PortKind::Bore, Gender::Female, {0, 0, 0}, {0, 0, 1}, 15e-3);
    Port shaft = MakePort("shaft", PortKind::Shaft, Gender::Male, {5e-3, 3e-3, -2e-3}, {1, 0, 0},
                          15e-3);
    bore.attributes["width_m"] = 11e-3;
    shaft.attributes["width_m"] = 11e-3;

    const SnapResult snap = ComputeSnap(bore, shaft);
    Check(snap.valid, "snap is valid");
    CheckNear(snap.residualOriginDistance, 0.0, 1e-12, "origins coincide after snap");
    CheckNear(snap.residualAxisAngle, 0.0, 1e-9, "axes aligned after snap");

    // The moved origin must land exactly on the base origin.
    const Vec3 movedOrigin = snap.transform.Apply(shaft.frame.origin);
    Check(NearVec(movedOrigin, bore.frame.origin, 1e-12), "moved origin == base origin");

    // Rotation must be orthonormal.
    const Transform3& t = snap.transform;
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            double dot = 0.0;
            for (int k = 0; k < 3; ++k) dot += t.rotation[row * 3 + k] * t.rotation[col * 3 + k];
            CheckNear(dot, row == col ? 1.0 : 0.0, 1e-12, "rotation matrix orthonormal");
        }
    }
    CheckNear(t.rotation[0] * (t.rotation[4] * t.rotation[8] - t.rotation[5] * t.rotation[7]) -
                  t.rotation[1] * (t.rotation[3] * t.rotation[8] - t.rotation[5] * t.rotation[6]) +
                  t.rotation[2] * (t.rotation[3] * t.rotation[7] - t.rotation[4] * t.rotation[6]),
              1.0, 1e-12, "rotation determinant +1 (no mirror)");

    // Anti-parallel convention: the moved axis must be opposite the bore axis.
    const Vec3 movedAxis = snap.transform.ApplyVector(shaft.frame.axis.Normalized());
    CheckNear(movedAxis.Dot(bore.frame.axis.Normalized()), -1.0, 1e-9,
              "moved axis anti-parallel to bore normal");
}

void TestRotationMatrixKnownValues() {
    std::printf("[2] exact 180 deg flip (the anti-parallel branch)\n");
    // Base +Z. Moving axis is *the same* +Z, so under the anti-parallel
    // convention it must be turned through 180 deg. This is precisely the
    // branch that was unreachable while the "already aligned" test was written
    // as `dot > 1 - eps`: it also matches dot = -1, so the flip silently
    // returned identity and the residuals reported a perfect snap.
    Port base = MakePort("b", PortKind::MountingFace, Gender::Neutral, {0, 0, 0}, {0, 0, 1}, 20e-3);
    base.attributes["face_height_m"] = 20e-3;
    base.frame.refDir = {1, 0, 0};
    Port moving = base;
    moving.id = "m";
    moving.frame.axis = {0, 0, 1};
    moving.frame.refDir = {1, 0, 0};

    const SnapResult snap = ComputeSnap(base, moving, SnapOptions{});
    Check(snap.valid, "anti-parallel snap valid");
    const Vec3 movedAxis = snap.transform.ApplyVector(moving.frame.axis.Normalized());
    CheckNear(movedAxis.z, -1.0, 1e-9, "moving axis flipped to -Z");
    CheckNear(snap.residualAxisAngle, 0.0, 1e-9, "residual angle zero after flip");

    // A proper 180 deg rotation has trace -1 and is not the identity.
    const Transform3& t = snap.transform;
    CheckNear(t.rotation[0] + t.rotation[4] + t.rotation[8], -1.0, 1e-12,
              "flip rotation has trace -1");
    // The flip axis is perpendicular to Z, here X, so R[0] legitimately stays 1.
    // Rotation by 180 deg about X: R * (0,0,1) = (0,0,-1), so column 3 flips.
    CheckNear(t.rotation[2], 0.0, 1e-12, "no out-of-plane tilt from the flip");
    CheckNear(t.rotation[8], -1.0, 1e-12, "flip sends +Z to -Z (trace -1)");
    CheckNear(t.rotation[4], -1.0, 1e-12, "flip about X leaves Y reversed");

    // A moving axis that is already anti-parallel must be left alone.
    Port already = moving;
    already.frame.axis = {0, 0, -1};
    const SnapResult noop = ComputeSnap(base, already, SnapOptions{});
    CheckNear(noop.transform.rotation[0], 1.0, 1e-12, "already-engaged axis is not rotated");
    CheckNear(noop.residualAxisAngle, 0.0, 1e-9, "already-engaged residual zero");
}

void TestParallelOption() {
    std::printf("[3] parallel vs anti-parallel convention\n");
    Port base = MakePort("b", PortKind::Shaft, Gender::Male, {0, 0, 0}, {0, 0, 1}, 10e-3);
    Port moving = base;
    moving.id = "m";

    SnapOptions anti;
    anti.parallelAxes = false;
    const Vec3 antiAxis = ComputeSnap(base, moving, anti).transform.ApplyVector({0, 0, 1});
    CheckNear(antiAxis.z, -1.0, 1e-9, "anti-parallel flips the axis");

    SnapOptions parallel;
    parallel.parallelAxes = true;
    const Vec3 parAxis = ComputeSnap(base, moving, parallel).transform.ApplyVector({0, 0, 1});
    CheckNear(parAxis.z, 1.0, 1e-9, "parallel keeps the axis direction");
}

void TestDegenerateAndMissingReference() {
    std::printf("[4] degenerate frames reported, not guessed\n");
    Port base = MakePort("b", PortKind::Shaft, Gender::Male, {0, 0, 0}, {0, 0, 0}, 10e-3);
    Port moving = MakePort("m", PortKind::Bore, Gender::Female, {0, 0, 0}, {0, 0, 1}, 10e-3);
    const SnapResult degenerate = ComputeSnap(base, moving);
    Check(!degenerate.valid, "zero axis is invalid");
    Check(degenerate.issue == SnapIssue::DegeneratePortFrame, "degenerate frame issue reported");

    // refDir parallel to axis -> twist unconstrained, reported as such.
    Port b2 = base;
    b2.frame.axis = {0, 0, 1};
    b2.frame.refDir = {0, 0, 1};
    Port m2 = moving;
    m2.frame.axis = {0, 0, -1};
    m2.frame.refDir = {0, 0, -1};
    const SnapResult noRef = ComputeSnap(b2, m2);
    Check(noRef.valid, "snap still valid without a usable reference");
    Check(noRef.issue == SnapIssue::MissingReference, "missing reference is reported");
}

// ---------------------------------------------------------------------------
//  5. Preview / commit / undo
// ---------------------------------------------------------------------------

void TestPreviewAndCommitGating() {
    std::printf("[5] preview gating and commit rules\n");

    PartDefinition bearing = MakeBearing6202();
    const PartDefinition* bearingPtr = &bearing;

    // A shaft part that is declared k6: H7/k6 -> Marginal -> needs ack.
    PartDefinition shaftPart;
    shaftPart.partId = "TEST-SHAFT-15k6";
    shaftPart.name = "Test shaft d15 k6";
    shaftPart.name = "Test shaft d15 k6";
    shaftPart.category = "shaft";
    shaftPart.standard = "test";
    shaftPart.sourceKey = "ISO286-2-2010";
    Port shaft = MakePort("journal", PortKind::Shaft, Gender::Male, {0, 0, 0}, {0, 0, 1},
                          15e-3, 12e-6, 1e-6);
    shaft.attributes["width_m"] = 11e-3;
    shaft.reference = "k6";
    shaftPart.ports = {shaft};

    const auto marginal = PreviewSnap(*bearingPtr, "bore", shaftPart, "journal");
    Check(marginal.snap.valid, "preview has a valid transform");
    Check(marginal.compatibility.verdict == CompatibilityVerdict::Marginal,
          "H7/k6 preview is marginal");
    Check(marginal.NeedsAcknowledgement(), "marginal preview is flagged for acknowledgement");
    Check(!marginal.CanCommit(), "marginal preview cannot commit silently");
    Check(marginal.CanCommitWithAcknowledgement(true), "marginal commits once acknowledged");

    // Undeclared shaft -> undetermined -> still blocked.
    shaftPart.ports[0].size = Tolerance::Exact(15e-3);
    const auto undetermined = PreviewSnap(*bearingPtr, "bore", shaftPart, "journal");
    Check(!undetermined.CanCommit(), "undeclared limits cannot commit");

    // h6 shaft -> clearance -> can commit.
    shaftPart.ports[0].size = {15e-3, 0.0, -11e-6};
    const auto clearance = PreviewSnap(*bearingPtr, "bore", shaftPart, "journal");
    Check(clearance.compatibility.verdict == CompatibilityVerdict::Compatible,
          "H7/h6 preview is compatible");
    Check(clearance.CanCommit(), "compatible preview can commit");
    Check(!clearance.NeedsAcknowledgement(), "clearance needs no acknowledgement");

    // Wrong kind -> incompatible, blocked.
    const auto wrong = PreviewSnap(*bearingPtr, "bore", *bearingPtr, "outer");
    Check(!wrong.CanCommit(), "incompatible pairing cannot commit");

    // Missing port is an error, not a silent success.
    const auto missing = PreviewSnap(*bearingPtr, "nope", shaftPart, "journal");
    Check(!missing.snap.valid, "unknown port yields an invalid snap");
}

void TestUndoRedo() {
    std::printf("[6] commit / undo / redo restores exact poses\n");
    PartDefinition bearing = MakeBearing6202();
    const PartDefinition* bearingPtr = &bearing;

    PartDefinition shaftPart;
    shaftPart.partId = "TEST-SHAFT-15h6";
    shaftPart.name = "Test shaft d15 h6";
    shaftPart.category = "shaft";
    shaftPart.standard = "test";
    shaftPart.sourceKey = "ISO286-2-2010";
    Port shaft = MakePort("journal", PortKind::Shaft, Gender::Male, {0, 0, 0}, {0, 0, 1},
                          15e-3, 0.0, -11e-6);
    shaft.attributes["width_m"] = 11e-3;
    shaftPart.ports = {shaft};

    PlacementHistory history;
    Transform3 original;
    original.translation = {40e-3, 12e-3, -3e-3};
    history.SetPose("TEST-SHAFT-15h6", original);
    history.SetPose("BRG-6202", Transform3::Identity());

    const auto preview = PreviewSnap(*bearingPtr, "bore", shaftPart, "journal");
    Check(preview.CanCommit(), "preview is committable");

    const CommitResult commit = history.Commit(preview, false);
    Check(commit.status == CommitStatus::Committed, "commit succeeded");
    Check(commit.recordId == "PLACE-1", "record id assigned");
    Check(history.UndoDepth() == 1, "undo depth 1");

    const auto* moved = history.GetPart("TEST-SHAFT-15h6");
    Check(NearVec(moved->transform.translation, preview.snap.transform.translation, 1e-12),
          "part moved by the snap transform");

    std::string summary;
    Check(history.Undo(summary), "undo succeeded");
    const auto* restored = history.GetPart("TEST-SHAFT-15h6");
    Check(NearVec(restored->transform.translation, original.translation, 1e-15),
          "undo restored the exact previous translation");
    CheckNear(restored->transform.rotation[0], 1.0, 1e-15, "undo restored rotation");
    Check(history.RedoDepth() == 1, "redo depth 1");

    Check(history.Redo(summary), "redo succeeded");
    const auto* redone = history.GetPart("TEST-SHAFT-15h6");
    Check(NearVec(redone->transform.translation, preview.snap.transform.translation, 1e-15),
          "redo reapplied the snap transform");

    history.Undo(summary);
    Check(!history.Undo(summary), "empty undo stack refuses");
}

void TestCommitRejections() {
    std::printf("[7] commit refuses what it cannot justify\n");
    PartDefinition bearing = MakeBearing6202();
    const PartDefinition* bearingPtr = &bearing;

    PartDefinition undeclared;
    undeclared.partId = "TEST-SHAFT-PLAIN";
    undeclared.name = "Plain 15 mm shaft";
    undeclared.category = "shaft";
    undeclared.standard = "test";
    undeclared.sourceKey = "ISO286-2-2010";
    Port shaft = MakePort("journal", PortKind::Shaft, Gender::Male, {0, 0, 0}, {0, 0, 1}, 15e-3);
    shaft.attributes["width_m"] = 11e-3;
    undeclared.ports = {shaft};

    PlacementHistory history;
    history.SetPose("TEST-SHAFT-PLAIN", Transform3::Identity());

    const auto preview = PreviewSnap(*bearingPtr, "bore", undeclared, "journal");
    const CommitResult rejected = history.Commit(preview, false);
    Check(rejected.status == CommitStatus::RejectedIncompatible, "undetermined is rejected");
    Check(history.UndoDepth() == 0, "nothing recorded on rejection");

    // Unregistered moving part -> explicit rejection, not a silent success.
    PlacementHistory fresh;
    const auto preview2 = PreviewSnap(*bearingPtr, "bore", undeclared, "journal");
    (void)preview2;
    PartDefinition h6 = undeclared;
    h6.ports[0].size = {15e-3, 0.0, -11e-6};
    const auto good = PreviewSnap(*bearingPtr, "bore", h6, "journal");
    const CommitResult noAnchor = fresh.Commit(good, false);
    Check(noAnchor.status == CommitStatus::RejectedNoPreviousPose,
          "commit without an undo anchor is refused");
}

// ---------------------------------------------------------------------------
//  8. Joint construction
// ---------------------------------------------------------------------------

void TestJointMatesAndDof() {
    std::printf("[8] joints into the legacy solver + DOF diagnosis\n");

    Port bore = MakePort("bore", PortKind::Bore, Gender::Female, {0, 0, 0}, {0, 0, 1}, 15e-3);
    bore.attributes["width_m"] = 11e-3;
    Port shaft = MakePort("journal", PortKind::Shaft, Gender::Male, {0, 0, 0}, {0, 0, 1},
                          15e-3);
    shaft.attributes["width_m"] = 11e-3;

    auto bodyA = std::make_shared<SZM::Assembly::RigidBodyState>(1, false);
    auto bodyB = std::make_shared<SZM::Assembly::RigidBodyState>(2, true);

    JointSpec revolute;
    revolute.jointId = "J-REV";
    revolute.type = JointType::Revolute;
    revolute.partA = "A";
    revolute.portA = "bore";
    revolute.partB = "B";
    revolute.portB = "journal";

    std::string reason;
    const auto mates = MakeJointMates(revolute, bore, shaft, 1, 2, reason);
    Check(!mates.empty(), "revolute joint produced constraints: " + reason);

    const auto diag = DiagnoseJoints({bodyA, bodyB}, mates);
    Check(diag.ok, "diagnosis ran");
    Check(diag.freeBodies == 1, "one free body");
    Check(diag.constraintRows == 5, "revolute contributes exactly 5 rows (not 7)");
    Check(diag.numericalRank == 5, "revolute removes 5 of 6 DOF");
    Check(diag.remainingDof == 1, "revolute leaves exactly 1 DOF");
    Check(!diag.overconstrained, "revolute is not overconstrained");
    Check(diag.unconstrainedDirections.size() == 1, "one free direction reported");

    // Cylindrical: 4 constraints -> 2 DOF (spin + slide).
    JointSpec cylindrical = revolute;
    cylindrical.type = JointType::Cylindrical;
    const auto cylMates = MakeJointMates(cylindrical, bore, shaft, 1, 2, reason);
    const auto cylDiag = DiagnoseJoints({bodyA, bodyB}, cylMates);
    Check(cylDiag.constraintRows == 4, "cylindrical contributes exactly 4 rows");
    Check(cylDiag.numericalRank == 4, "cylindrical removes 4 DOF");
    Check(cylDiag.remainingDof == 2, "cylindrical leaves 2 DOF");

    // Fixed: coincidence of planes + axes with both locks -> 6 rows, 0 DOF.
    JointSpec fixed = revolute;
    fixed.type = JointType::Fixed;
    const auto fixedMates = MakeJointMates(fixed, bore, shaft, 1, 2, reason);
    const auto fixedDiag = DiagnoseJoints({bodyA, bodyB}, fixedMates);
    Check(fixedDiag.constraintRows == 6, "fixed contributes exactly 6 rows");
    Check(fixedDiag.remainingDof == 0, "fixed removes all 6 DOF");
    Check(!fixedDiag.overconstrained, "fixed is not overconstrained");

    // Prismatic: 5 rows (radial + tilt + twist), slide remains.
    JointSpec prismatic = revolute;
    prismatic.type = JointType::Prismatic;
    const auto prismMates = MakeJointMates(prismatic, bore, shaft, 1, 2, reason);
    const auto prismDiag = DiagnoseJoints({bodyA, bodyB}, prismMates);
    Check(prismDiag.constraintRows == 5, "prismatic contributes exactly 5 rows");
    Check(prismDiag.remainingDof == 1, "prismatic leaves 1 DOF");

    // Gear: single datum, ratio required.
    JointSpec gear = revolute;
    gear.type = JointType::Gear;
    gear.ratio = 0.0;
    std::string gearReason;
    Check(MakeJointMates(gear, bore, shaft, 1, 2, gearReason).empty(),
          "gear with zero ratio is refused");
    gear.ratio = 2.0;
    const auto gearMates = MakeJointMates(gear, bore, shaft, 1, 2, gearReason);
    Check(!gearMates.empty(), "gear with a ratio is accepted");

    // Overconstraint: duplicate the revolute joint.
    std::vector<std::shared_ptr<SZM::Assembly::IMate3D>> doubled = mates;
    doubled.insert(doubled.end(), mates.begin(), mates.end());
    const auto over = DiagnoseJoints({bodyA, bodyB}, doubled);
    Check(over.overconstrained, "duplicate joints flagged as overconstrained");
    Check(over.redundantConstraints == 5, "the whole duplicated mate is redundant (5 rows)");
    Check(over.remainingDof == 1, "remaining DOF stays honest at 1, not 0");
}

// ---------------------------------------------------------------------------
//  9. The legacy DOF bug this batch works around
// ---------------------------------------------------------------------------

void TestLegacySolverUnderreportsDof() {
    std::printf("[9] legacy solver DOF under-reporting, and the mate-rank defect behind it\n");

    auto a = std::make_shared<SZM::Assembly::RigidBodyState>(1, false);
    auto b = std::make_shared<SZM::Assembly::RigidBodyState>(2, true);

    // ---- (1) The legacy solver reports a confident, wrong number. ----
    SZM::Assembly::KinematicSolver solver;
    solver.AddBody(a);
    solver.AddBody(b);
    for (int i = 0; i < 2; ++i) {
        solver.AddMate(std::make_shared<SZM::Assembly::CoincidentPlanarMate>(
            1, 2, Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(), Eigen::Vector3d::Zero(),
            Eigen::Vector3d::UnitZ(), SZM::Assembly::MateAlignment::Aligned, a.get(), b.get()));
    }
    const bool converged = solver.Solve(100, 1e-6);
    Check(converged, "legacy solver converges on the redundant set");
    // Documented defect: 6 free DOF - 3 redundant rows = 0, but the body still
    // has 3. Pinned so that a future fix is visible as a test change.
    Check(solver.GetSystemDOF() == 0, "legacy solver reports DOF 0 (defect: true value is 3)");

    // ---- (2) Root cause: the legacy mate loses an orientation row. ----
    auto legacy = std::make_shared<SZM::Assembly::CoincidentPlanarMate>(
        1, 2, Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(), Eigen::Vector3d::Zero(),
        Eigen::Vector3d::UnitZ(), SZM::Assembly::MateAlignment::Aligned, a.get(), b.get());
    const auto legacyDiag = DiagnoseJoints({a, b}, {legacy});
    Check(legacyDiag.constraintRows == 3, "legacy planar mate declares 3 rows");
    Check(legacyDiag.numericalRank == 2,
          "legacy planar mate has rank 2 of 3 everywhere (defect)");
    Check(legacyDiag.remainingDof == 4,
          "diagnosis reports 4 DOF where the geometry says 3 (defect traced)");

    // ---- (3) Replacement mate has the correct rank. ----
    auto planar = std::make_shared<PlanarMate>(1, 2, Eigen::Vector3d::Zero(),
                                               Eigen::Vector3d::UnitZ(), Eigen::Vector3d::Zero(),
                                               Eigen::Vector3d::UnitZ(), false, a.get(), b.get());
    const auto planarDiag = DiagnoseJoints({a, b}, {planar});
    Check(planarDiag.constraintRows == 3, "PlanarMate declares 3 rows");
    Check(planarDiag.numericalRank == 3, "PlanarMate is full rank");
    Check(planarDiag.remainingDof == 3, "one planar mate leaves exactly 3 DOF");

    // ---- (4) Redundancy now visible with the correct mate. ----
    auto planar2 = std::make_shared<PlanarMate>(1, 2, Eigen::Vector3d::Zero(),
                                                Eigen::Vector3d::UnitZ(), Eigen::Vector3d::Zero(),
                                                Eigen::Vector3d::UnitZ(), false, a.get(), b.get());
    const auto redundant = DiagnoseJoints({a, b}, {planar, planar2});
    Check(redundant.remainingDof == 3, "duplicated plane still leaves 3 DOF");
    Check(redundant.redundantConstraints == 3, "all 3 duplicated rows are redundant");
    Check(redundant.overconstrained, "duplicate plane flagged overconstrained");
}

// ---------------------------------------------------------------------------
//  10. Real catalogue parts
// ---------------------------------------------------------------------------

void TestRealPartSnap() {
    std::printf("[10] snap against catalogue-style port frames\n");
    PartDefinition bearing = MakeBearing6202();
    const PartDefinition* bearingPtr = &bearing;

    const Port* bearingPort = bearing.FindPort("bore");
    Check(bearingPort != nullptr, "bearing bore port recovered");
    if (bearingPort == nullptr) return;

    // Two identical bearings must not report a valid order-independent snap
    // into each other's bores (bore into bore is same-gender). The snap itself
    // is geometry-valid; the verdict is honestly Undetermined because there is
    // no kind-pair rule for bore-to-bore, so the commit gate refuses it.
    const auto same = PreviewSnap(*bearingPtr, "bore", *bearingPtr, "bore");
    Check(!same.CanCommit(), "bore-to-bore cannot commit");
    Check(same.compatibility.verdict == CompatibilityVerdict::Undetermined,
          "bore-to-bore is honestly undetermined, not silently accepted");
}

}  // namespace

int main() {
    std::printf("=== Plan 03B — snapping, preview/undo, joints and DOF diagnosis ===\n");
    TestAxisAlignment();
    TestRotationMatrixKnownValues();
    TestParallelOption();
    TestDegenerateAndMissingReference();
    TestPreviewAndCommitGating();
    TestUndoRedo();
    TestCommitRejections();
    TestJointMatesAndDof();
    TestLegacySolverUnderreportsDof();
    TestRealPartSnap();

    std::printf("=== %d checks, %d failures ===\n", g_checks, g_failures);
    return g_failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
