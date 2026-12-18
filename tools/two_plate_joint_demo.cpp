/**
 * @file two_plate_joint_demo.cpp
 * @brief Assignment 020 — deterministic generator for the saved two-plate joint
 *        documents (valid + intentionally incompatible).
 *
 * Behavior:
 *   - Obtains the default fixture (two 6 mm plates + right-hand M8x1.25 bolt).
 *   - Preview/commit strictly; on the committed joint saves the valid doc.
 *   - Rejects an opposite-handed nut (wrong-handed nut fixture) and saves the
 *     intentionally incompatible doc (with the recorded diagnostics).
 *   - Re-opens both files and prints verification evidence.
 *
 * Usage: build and run; files land under fixtures/assembly/.
 */

#include "Assembly/TwoPlateJoint.hpp"

#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>

using namespace SZM::Assembly;

namespace {

const std::string kDefaultOutDir = "fixtures/assembly";

bool Check(bool ok, const std::string& what) {
    std::printf("  %s %s\n", ok ? "PASS" : "FAIL", what.c_str());
    return ok;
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
    PlateSpec p = MakeBasePlate();
    p.plateId = "plate-B";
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

}  // namespace

int main(int argc, char** argv) {
    std::string outDir = kDefaultOutDir;
    if (argc >= 2) outDir = argv[1];

    const auto base = MakeBasePlate();
    const auto moving = MakeMovingPlate();

    std::printf("=== two-plate joint demo — Assignment 020 ===\n");
    std::printf("Output directory: %s\n", outDir.c_str());

    // ---------- valid fixture ----------
    std::printf("\n[valid fixture]\n");
    auto r = SZM::Assembly::CommitJoint(base, moving, MakeHardware(), false, 0.05);
    Check(r.committed, "valid two-plate joint commits");
    std::printf("  summary: %s\n", r.detail.c_str());
    std::printf("  joint id: %s\n", r.doc.jointId.c_str());
    std::printf("  hardware: %s x%.2f mm pitch, bolt %s, nut %s\n", r.doc.hardware.designation.c_str(),
                r.doc.hardware.pitchMm, SZM::Assembly::ToString(r.doc.hardware.boltHand).c_str(),
                SZM::Assembly::ToString(r.doc.hardware.nutHand).c_str());

    std::filesystem::create_directories(outDir);
    const std::string validPath = outDir + "/two-plate-joint.valid.json";
    std::string error;
    Check(SZM::Assembly::SaveJointFile(r.doc, validPath, error), "valid doc saved");

    SZM::Assembly::JointDoc reloaded;
    Check(SZM::Assembly::LoadJointFile(validPath, reloaded, error), "valid doc re-loads");
    Check(SZM::Assembly::VerifyJointOnReopen(reloaded, 0.05, error),
          "valid doc verifies on reopen (no drift, identities preserved): " + error);

    // ---------- intentionally incompatible fixture ----------
    std::printf("\n[intentionally incompatible fixture — opposite-handed nut]\n");
    auto ri = SZM::Assembly::CommitJoint(base, moving, MakeHardware(ThreadHand::LeftHand), false, 0.05);
    Check(!ri.committed, "wrong-handed nut does not commit");

    const std::string invalidPath = outDir + "/two-plate-joint.incompatible.json";
    Check(SZM::Assembly::SaveJointFile(ri.doc, invalidPath, error), "incompatible doc saved");

    SZM::Assembly::JointDoc reloadedInvalid;
    Check(SZM::Assembly::LoadJointFile(invalidPath, reloadedInvalid, error),
          "incompatible doc re-loads for inspection");
    std::string errorInvalid;
    bool verified = SZM::Assembly::VerifyJointOnReopen(reloadedInvalid, 0.05, errorInvalid);
    Check(!verified, "incompatible doc must NOT verify on reopen");
    std::printf("  reported: %s\n", errorInvalid.c_str());

    std::printf("\n=== files written ===\n");
    std::printf("  %s (%zu bytes)\n", validPath.c_str(),
                std::filesystem::file_size(validPath));
    std::printf("  %s (%zu bytes)\n", invalidPath.c_str(),
                std::filesystem::file_size(invalidPath));
    return 0;
}
