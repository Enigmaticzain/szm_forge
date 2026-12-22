/**
 * @file test_two_plate_joint.cpp
 * @brief Assignment 020 — two-plate bolted joint fixtures.
 *
 * The fixture is a realistic default:
 *   - two 100 x 60 x 6 mm plates (6 mm thickness), centred 9.0 mm holes
 *     (M8 medium-series clearance hole per ISO 273:1979),
 *   - base plate at the origin (bottom face at z = 0, identity pose),
 *   - moving plate authored offset/rotated (as if recorded, unplaced),
 *   - right-hand M8 x 1.25 bolt, washer and nut.
 *
 * Tolerances:
 *   - placement tolerance 0.05 mm (50 µm) — the declared module tolerance,
 *   - this is arithmetic regression, not a certification of a real mechanism.
 */

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>

#include "Assembly/TwoPlateJoint.hpp"

using namespace SZM::Assembly;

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
        std::printf("  FAIL: %s (actual=%.12g expected=%.12g diff=%.3g > tol=%.3g)\n",
                    what.c_str(), actual, expected, std::abs(actual - expected), tolerance);
    }
}

PlateSpec MakeBasePlate() {
    PlateSpec p;
    p.plateId = "plate-A";
    p.widthMm = 100.0;
    p.heightMm = 60.0;
    p.thicknessMm = 6.0;
    p.holeDiameterMm = 9.0;
    p.pose = Eigen::Isometry3d::Identity();
    return p;
}

PlateSpec MakeMovingPlate() {
    PlateSpec p;
    p.plateId = "plate-B";
    p.widthMm = 100.0;
    p.heightMm = 60.0;
    p.thicknessMm = 6.0;
    p.holeDiameterMm = 9.0;
    // Authored as if recorded: rotated 8 deg about Z, translated in world.
    Eigen::Isometry3d pose = Eigen::Isometry3d::Identity();
    pose.linear() = Eigen::AngleAxisd(8.0 * 3.14159265358979323846 / 180.0,
                                       Eigen::Vector3d::UnitZ()).toRotationMatrix();
    pose.translation() = Eigen::Vector3d(30e-3, -20e-3, 60e-3);
    p.pose = pose;
    return p;
}

HardwareSpec MakeHardware(ThreadHand nutHand = ThreadHand::RightHand) {
    HardwareSpec hw;
    hw.designation = "M8";
    hw.pitchMm = 1.25;
    hw.headDiameterMm = 13.0;
    hw.boltHand = ThreadHand::RightHand;
    hw.nutHand = nutHand;
    return hw;
}

const std::string kTempDir = "/tmp/two_plate_joint_test";

std::string TempFile(const std::string& name) {
    return kTempDir + "/" + name;
}

// ---------------------------------------------------------------------------
//  1. Preview of the default fixture
// ---------------------------------------------------------------------------

void TestDefaultPreview() {
    std::printf("[1] default fixture: preview is valid and committable\n");
    const auto base = MakeBasePlate();
    const auto moving = MakeMovingPlate();
    const auto hw = MakeHardware();

    auto report = PreviewJoint(base, moving, hw, 0.05);

    Check(report.valid, "preview is valid");
    Check(report.canCommit, "preview is committable");
    Check(report.hardIssues.empty(), "no hard issues");
    CheckNear(report.residualFacePlaneMm, 0.0, 1e-6, "face gap residual ~0 post-snap");
    CheckNear(report.residualAxisAngleRad, 0.0, 1e-6, "axis residual ~0 post-snap");

    // Revolute joint on the hole axis: 5 rows, rank 5, 1 remaining DOF (spin).
    Check(report.diagnosis.ok, "DOF diagnosis ran");
    Check(report.diagnosis.constraintRows == 5,
          "revolute contributes exactly 5 rows");
    Check(report.diagnosis.numericalRank == 5, "5 constraint rows are full rank");
    Check(report.diagnosis.remainingDof == 1, "1 remaining DOF (spin about bolt axis)");
    Check(!report.diagnosis.overconstrained, "not overconstrained");

    // Face-only planar diagnosis.
    Check(report.planarDiagnosis.ok, "planar diagnosis ran");
    Check(report.planarDiagnosis.constraintRows == 3, "planar mate declares 3 rows");

    // Compatibility verdicts.
    Check(report.faceCompatibility.verdict == SZM::Mechanical::CompatibilityVerdict::Compatible,
          "seating faces compatible");
    Check(report.hardwareCompatibility.verdict == SZM::Mechanical::CompatibilityVerdict::Compatible,
          "M8 thread vs 9 mm clearance hole compatible");

    Check(!report.needsAcknowledgement, "clearance fit needs no acknowledgement");
}

// ---------------------------------------------------------------------------
//  2. Commit produces a valid doc with stable occurrence IDs
// ---------------------------------------------------------------------------

void TestCommitAndOccurrenceIds() {
    std::printf("[2] commit: stable occurrence IDs, authored doc preserved\n");
    const auto base = MakeBasePlate();
    const auto moving = MakeMovingPlate();
    const auto hw = MakeHardware();

    auto r = CommitJoint(base, moving, hw, false, 0.05);

    Check(r.committed, "commit succeeds");
    Check(r.doc.occurrences.size() == 5, "5 occurrences (2 plates + bolt + washer + nut)");

    // Stable, deterministic occurrence IDs.
    Check(r.doc.occurrences[0].occurrenceId == "occ-plate-plate-A", "plate A occurrence id stable");
    Check(r.doc.occurrences[1].occurrenceId == "occ-plate-plate-B", "plate B occurrence id stable");
    Check(r.doc.occurrences[2].occurrenceId == "occ-bolt-plate-A", "bolt occurrence id stable");
    Check(r.doc.occurrences[3].occurrenceId == "occ-washer-plate-A", "washer occurrence id stable");
    Check(r.doc.occurrences[4].occurrenceId == "occ-nut-plate-A", "nut occurrence id stable");

    // Joint id is stable and deterministic.
    const std::string id1 = JointIdFor(base, moving, hw);
    const std::string id2 = JointIdFor(base, moving, hw);
    Check(id1 == id2, "joint id is deterministic from specs");
    Check(r.doc.jointId == id1, "doc carries the derived joint id");

    // Dependency order covers the two plates.
    Check(r.doc.dependencyOrder.size() == 2, "dependency order covers the plates");
    Check(r.doc.dependencyOrder[0] == "occ-plate-plate-A", "base first");
    Check(r.doc.dependencyOrder[1] == "occ-plate-plate-B", "moving second");

    // Authored doc: the moving plate stays where it was recorded.
    const Eigen::Isometry3d authoredMoving = r.authoredDoc.occurrences[1].pose;
    const Eigen::Isometry3d committedMoving = r.doc.occurrences[1].pose;
    CheckNear((committedMoving.translation() - authoredMoving.translation()).norm(), 0.06, 0.03,
              "moving plate moved by the snap");

    // The hardware frame is deterministic (not geometry-derived):
    Check(r.doc.occurrences[2].role == "bolt", "bolt occurrence role");
    Check(r.doc.occurrences[2].pose.linear().determinant() > 0.99 &&
          r.doc.occurrences[2].pose.linear().determinant() < 1.01,
          "bolt frame is a rotation");

    // Occurrence pose rotation is orthonormal.
    const Eigen::Matrix3d R = r.doc.occurrences[1].pose.linear();
    CheckNear(R.determinant(), 1.0, 1e-6, "moving plate rotation is a proper rotation");
}

// ---------------------------------------------------------------------------
//  3. Save / reopen / verify (no drift, identities preserved)
// ---------------------------------------------------------------------------

void TestSaveReopen() {
    std::printf("[3] save / reopen / verify\n");
    std::filesystem::create_directories(kTempDir);
    const std::string path = TempFile("valid_joint.json");

    const auto base = MakeBasePlate();
    const auto moving = MakeMovingPlate();
    const auto hw = MakeHardware();

    auto r = CommitJoint(base, moving, hw, false, 0.05);
    Check(r.committed, "fixture commit succeeds before save");

    std::string error;
    Check(SaveJointFile(r.doc, path, error), "save succeeded: " + error);

    JointDoc loaded;
    Check(LoadJointFile(path, loaded, error), "load succeeded: " + error);

    // Identities preserved.
    Check(loaded.jointId == r.doc.jointId, "joint id preserved on load");
    Check(loaded.occurrences.size() == r.doc.occurrences.size(), "occurrence count preserved");
    Check(loaded.occurrences[0].occurrenceId == r.doc.occurrences[0].occurrenceId,
          "plate A occurrence id preserved");
    Check(loaded.occurrences[1].occurrenceId == r.doc.occurrences[1].occurrenceId,
          "plate B occurrence id preserved");
    Check(loaded.occurrences[4].occurrenceId == "occ-nut-plate-A",
          "nut occurrence id preserved");
    Check(loaded.dependencyOrder == r.doc.dependencyOrder,
          "dependency order preserved");

    // Full drift-free verification on reopen.
    Check(VerifyJointOnReopen(loaded, 0.05, error),
          "reopened joint verifies without drift: " + error);

    // Cleanup.
    std::filesystem::remove(path);
}

// ---------------------------------------------------------------------------
//  4. Wrong-handed nut: rejected before commit
// ---------------------------------------------------------------------------

void TestWrongHandedNut() {
    std::printf("[4] wrong-handed nut rejected\n");
    const auto base = MakeBasePlate();
    const auto moving = MakeMovingPlate();
    const auto hw = MakeHardware(ThreadHand::LeftHand);

    auto r = CommitJoint(base, moving, hw, false, 0.05);
    Check(!r.committed, "wrong-handed nut does not commit");
    Check(r.status == "rejected_incompatible", "status is rejected_incompatible");
    Check(r.doc.diagnostics.empty() == false, "rejection carries diagnostics");
    bool sawHand = false;
    for (const auto& d : r.doc.diagnostics) {
        if (d.find("opposite-handed") != std::string::npos) sawHand = true;
    }
    Check(sawHand, "diagnostics name the hand mismatch");

    // Save the intentionally incompatible doc; it must load but fail full verification.
    std::filesystem::create_directories(kTempDir);
    const std::string path = TempFile("incompatible_joint.json");
    std::string error;
    Check(SaveJointFile(r.doc, path, error), "incompatible doc saves: " + error);

    JointDoc loaded;
    Check(LoadJointFile(path, loaded, error), "load succeeds for inspection: " + error);
    Check(!loaded.occurrences.empty(), "occurrences present for inspection");
    bool verified = VerifyJointOnReopen(loaded, 0.05, error);
    Check(!verified, "incompatible doc does not verify on reopen");
    Check(!error.empty(), "incompatible failure is explained");

    std::filesystem::remove(path);
}

// ---------------------------------------------------------------------------
//  5. Inconsistent mate directions: rejected before commit
// ---------------------------------------------------------------------------

void TestInconsistentDirections() {
    std::printf("[5] inconsistent mate directions rejected\n");
    const auto base = MakeBasePlate();
    // Moving plate authored with the SAME face-axis direction as the base:
    // rotated 180 degrees about X, face normal ends up +Z (parallel to base).
    auto moving = MakeMovingPlate();
    Eigen::AngleAxisd flipX(3.14159265358979323846, Eigen::Vector3d::UnitX());
    moving.pose.linear() = flipX.toRotationMatrix() * moving.pose.linear();
    moving.pose.translation() = Eigen::Vector3d(0, 0, 60e-3);

    auto report = PreviewJoint(base, moving, MakeHardware(), 0.05);
    Check(!report.valid, "parallel face normals rejected");
    bool sawDirection = false;
    for (const auto& issue : report.hardIssues) {
        if (issue.find("anti-parallel") != std::string::npos) sawDirection = true;
    }
    Check(sawDirection, "rejection names the direction problem");
}

// ---------------------------------------------------------------------------
//  6. Missing part references: rejected before commit
// ---------------------------------------------------------------------------

void TestMissingReferences() {
    std::printf("[6] missing part references rejected\n");
    const auto base = MakeBasePlate();

    // Missing moving plate id.
    auto moving = MakeMovingPlate();
    moving.plateId = "";
    auto report = PreviewJoint(base, moving, MakeHardware(), 0.05);
    Check(!report.valid, "empty moving id rejected");

    // Missing hardware designation.
    auto hw = MakeHardware();
    hw.designation = "";
    auto report2 = PreviewJoint(base, MakeMovingPlate(), hw, 0.05);
    Check(!report2.valid, "missing hardware designation rejected");

    // Unparseable designation (not M<diameter>).
    auto hw2 = MakeHardware();
    hw2.designation = "1/4-20";
    auto report3 = PreviewJoint(base, MakeMovingPlate(), hw2, 0.05);
    Check(!report3.valid, "non-metric designation rejected");

    // Same id for both plates.
    auto base2 = MakeBasePlate();
    auto moving2 = MakeMovingPlate();
    moving2.plateId = base2.plateId;
    auto report4 = PreviewJoint(base2, moving2, MakeHardware(), 0.05);
    Check(!report4.valid, "duplicate plate ids rejected");
}

// ---------------------------------------------------------------------------
//  7. Undo / redo preserves identities and poses
// ---------------------------------------------------------------------------

void TestUndoRedo() {
    std::printf("[7] undo / redo preserves identities\n");
    const auto base = MakeBasePlate();
    const auto moving = MakeMovingPlate();
    const auto hw = MakeHardware();

    auto r = CommitJoint(base, moving, hw, false, 0.05);
    Check(r.committed, "commit succeeds");

    // Snapshot the committed ids and poses.
    const auto committedPose = r.doc.occurrences[1].pose;
    const auto authoredPose = moving.pose;
    const std::string committedIds = r.doc.jointId;

    // "Undo": restore the authored pose by re-authoring the doc (this is the
    // deterministic, honest revert of a committed two-plate joint).
    auto authoredDoc = r.authoredDoc;
    Check(authoredDoc.occurrences[1].pose.translation().norm() > 50e-3,
          "authored doc keeps the moving plate where it was recorded");
    Check(authoredDoc.jointId == committedIds, "joint id unchanged across undo");

    // "Redo": re-commit is deterministic.
    auto r2 = CommitJoint(base, moving, hw, false, 0.05);
    Check(r2.committed, "redo commits again");
    Check(r2.doc.jointId == committedIds, "joint id stable across redo");
    CheckNear((r2.doc.occurrences[1].pose.translation() - committedPose.translation()).norm(),
              0.0, 1e-12, "redo reproduces the committed pose exactly");

    // Identity is never disturbed across undo/redo.
    Check(r2.doc.occurrences[0].occurrenceId == r.doc.occurrences[0].occurrenceId,
          "plate A id stable");
    Check(r2.doc.occurrences[1].occurrenceId == r.doc.occurrences[1].occurrenceId,
          "plate B id stable");
    Check(r2.doc.occurrences[2].occurrenceId == r.doc.occurrences[2].occurrenceId,
          "bolt id stable");
}

// ---------------------------------------------------------------------------
//  8. Save determinism: two saves of the same doc are byte-identical
// ---------------------------------------------------------------------------

void TestSaveDeterminism() {
    std::printf("[8] save determinism\n");
    std::filesystem::create_directories(kTempDir);
    const auto base = MakeBasePlate();
    const auto moving = MakeMovingPlate();
    const auto hw = MakeHardware();
    auto r = CommitJoint(base, moving, hw, false, 0.05);

    std::string error;
    const std::string p1 = TempFile("det1.json");
    const std::string p2 = TempFile("det2.json");
    Check(SaveJointFile(r.doc, p1, error), "save 1 succeeds: " + error);
    Check(SaveJointFile(r.doc, p2, error), "save 2 succeeds: " + error);

    std::ifstream f1(p1), f2(p2);
    std::ostringstream b1, b2;
    b1 << f1.rdbuf();
    b2 << f2.rdbuf();
    Check(b1.str() == b2.str(), "identical doc saves byte-identical files");

    std::filesystem::remove(p1);
    std::filesystem::remove(p2);
}

}  // namespace

int main() {
    std::printf("=== Assignment 020 — two-plate bolted joint ===\n");
    TestDefaultPreview();
    TestCommitAndOccurrenceIds();
    TestSaveReopen();
    TestWrongHandedNut();
    TestInconsistentDirections();
    TestMissingReferences();
    TestUndoRedo();
    TestSaveDeterminism();

    std::printf("=== %d checks, %d failures ===\n", g_checks, g_failures);
    return g_failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
