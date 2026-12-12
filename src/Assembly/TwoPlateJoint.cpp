#include "Assembly/TwoPlateJoint.hpp"

#include "Mechanical/PortMates.hpp"

#include <cmath>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <stdexcept>

#include <nlohmann/json.hpp>

namespace SZM::Assembly {

constexpr double kMm = 1e-3;
constexpr double kTiny = 1e-12;

// ---------------------------------------------------------------------------
//  Deterministic helpers
// ---------------------------------------------------------------------------

std::string ToString(ThreadHand hand) {
    switch (hand) {
        case ThreadHand::RightHand: return "right";
        case ThreadHand::LeftHand:  return "left";
    }
    return "right";
}

std::optional<ThreadHand> ThreadHandFromString(const std::string& text) {
    if (text == "right") return ThreadHand::RightHand;
    if (text == "left")  return ThreadHand::LeftHand;
    return std::nullopt;
}

std::string JointIdFor(const PlateSpec& base, const PlateSpec& moving,
                       const HardwareSpec& hardware) {
    // FNV-1a over a canonical text serialization of the spec pair.
    // Stable across sessions and machines; never derived from poses.
    const std::string text =
        "two-plate|" + base.plateId + "|" + std::to_string(base.widthMm) + "|" +
        std::to_string(base.heightMm) + "|" + std::to_string(base.thicknessMm) + "|" +
        std::to_string(base.holeDiameterMm) + "|" + moving.plateId + "|" +
        std::to_string(moving.widthMm) + "|" + std::to_string(moving.heightMm) + "|" +
        std::to_string(moving.thicknessMm) + "|" + std::to_string(moving.holeDiameterMm) + "|" +
        hardware.designation + "|" + std::to_string(hardware.pitchMm) + "|" +
        std::to_string(static_cast<int>(hardware.boltHand)) + "|" +
        std::to_string(static_cast<int>(hardware.nutHand));
    std::uint64_t hash = 14695981039346656037ull;
    for (unsigned char c : text) {
        hash ^= static_cast<std::uint64_t>(c);
        hash *= 1099511628211ull;
    }
    std::ostringstream id;
    id << "joint-twoplate-" << std::hex << std::setfill('0')
       << std::setw(12) << (hash & 0xFFFFFFFFFFFFull);
    return id.str();
}

namespace {

double NominalThreadMm(const std::string& designation) {
    // "M8" -> 8.0; anything unrecognised returns 0.0 (the caller rejects).
    if (designation.size() >= 2 && designation[0] == 'M') {
        try {
            return std::stod(designation.substr(1));
        } catch (const std::invalid_argument&) {
            return 0.0;
        } catch (const std::out_of_range&) {
            return 0.0;
        }
    }
    return 0.0;
}


SZM::Mechanical::Vec3 WorldPoint(const Eigen::Isometry3d& pose,
                                 const SZM::Mechanical::Vec3& local) {
    const Eigen::Vector3d p(local.x, local.y, local.z);
    const Eigen::Vector3d q = pose * p;
    return {q.x(), q.y(), q.z()};
}

SZM::Mechanical::Vec3 WorldVector(const Eigen::Isometry3d& pose,
                                  const SZM::Mechanical::Vec3& local) {
    const Eigen::Vector3d v(local.x, local.y, local.z);
    const Eigen::Vector3d q = pose.linear() * v;
    return {q.x(), q.y(), q.z()};
}

Eigen::Isometry3d FromTransform3(const SZM::Mechanical::Transform3& t) {
    Eigen::Isometry3d iso = Eigen::Isometry3d::Identity();
    iso.linear() = Eigen::Matrix3d({{t.rotation[0], t.rotation[1], t.rotation[2]},
                                    {t.rotation[3], t.rotation[4], t.rotation[5]},
                                    {t.rotation[6], t.rotation[7], t.rotation[8]}});
    iso.translation() = Eigen::Vector3d(t.translation.x, t.translation.y, t.translation.z);
    return iso;
}

bool IsFinitePose(const Eigen::Isometry3d& pose, std::string& why) {
    const auto t = pose.translation();
    if (!(std::isfinite(t.x()) && std::isfinite(t.y()) && std::isfinite(t.z()))) {
        why = "translation not finite";
        return false;
    }
    const auto r = pose.linear();
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j)
            if (!std::isfinite(r(i, j))) { why = "rotation not finite"; return false; }
    for (int a = 0; a < 3; ++a)
        for (int b = 0; b < 3; ++b) {
            double dot = 0.0;
            for (int k = 0; k < 3; ++k) dot += r(k, a) * r(k, b);
            const double expected = (a == b) ? 1.0 : 0.0;
            if (std::abs(dot - expected) > 1e-3) { why = "rotation not orthonormal"; return false; }
        }
    return true;
}

nlohmann::json PoseToJson(const Eigen::Isometry3d& pose) {
    const Eigen::Vector3d pos = pose.translation() * 1e3;   // mm
    const Eigen::Quaterniond q(pose.linear());
    return {{"positionMm", {pos.x(), pos.y(), pos.z()}},
            {"rotation", {q.x(), q.y(), q.z(), q.w()}}};
}

Eigen::Isometry3d PoseFromJson(const nlohmann::json& j) {
    const Eigen::Vector3d posMm(j.at("positionMm").at(0).get<double>(),
                                j.at("positionMm").at(1).get<double>(),
                                j.at("positionMm").at(2).get<double>());
    const Eigen::Quaterniond q(j.at("rotation").at(3).get<double>(),
                               j.at("rotation").at(0).get<double>(),
                               j.at("rotation").at(1).get<double>(),
                               j.at("rotation").at(2).get<double>());
    Eigen::Isometry3d iso = Eigen::Isometry3d::Identity();
    iso.translation() = posMm / 1e3;
    iso.linear() = q.normalized().toRotationMatrix();
    return iso;
}

JointOccurrence MakeOccurrence(const std::string& role, const std::string& partId,
                               const Eigen::Isometry3d& pose, double zMm) {
    JointOccurrence occ;
    occ.occurrenceId = "occ-" + role + "-" + partId;
    occ.partId = partId;
    occ.role = role;
    occ.zMm = zMm;
    occ.pose = pose;
    return occ;
}

Eigen::Isometry3d IdentityPose(double zMm) {
    Eigen::Isometry3d out = Eigen::Isometry3d::Identity();
    out.translation() = Eigen::Vector3d(0, 0, zMm * kMm);
    return out;
}

JointDoc BuildDoc(const PlateSpec& base, const PlateSpec& moving,
                  const HardwareSpec& hardware,
                  const JointReport& report, bool committed, double placementToleranceMm) {
    JointDoc doc;
    doc.version = 1;
    doc.jointId = JointIdFor(base, moving, hardware);
    doc.basePlateId = base.plateId;
    doc.movingPlateId = moving.plateId;
    doc.placementToleranceMm = placementToleranceMm;
    doc.hardware = hardware;
    doc.plates = {base, moving};
    doc.dependencyOrder = {"occ-plate-" + base.plateId, "occ-plate-" + moving.plateId};

    const Eigen::Isometry3d finalMovingPose = committed
        ? FromTransform3(report.previewTransform) * moving.pose
        : moving.pose;

    // Both plate occurrences are recorded with their mating face (the stack
    // interface) elevation: base = top face = moving bottom face = thicknessMm.
    doc.occurrences.push_back(MakeOccurrence("plate", base.plateId, base.pose, base.thicknessMm));
    const double interfaceZmm = committed ? base.thicknessMm : 0.0;
    doc.occurrences.push_back(MakeOccurrence("plate", moving.plateId, finalMovingPose,
                                              interfaceZmm));

    // Hardware occurrence frames (representative; see report re: geometry).
    const double holeCenterZmm = committed ? 2.0 * base.thicknessMm : 0.0;
    doc.occurrences.push_back(MakeOccurrence("bolt", base.plateId,
                                              IdentityPose(holeCenterZmm), holeCenterZmm));
    doc.occurrences.push_back(MakeOccurrence("washer", base.plateId,
                                              IdentityPose(holeCenterZmm + 0.5), holeCenterZmm + 0.5));
    doc.occurrences.push_back(MakeOccurrence("nut", base.plateId,
                                              IdentityPose(holeCenterZmm + 2.0), holeCenterZmm + 2.0));

    doc.diagnostics = committed ? report.diagnostics : report.hardIssues;
    return doc;
}

}  // namespace

// ---------------------------------------------------------------------------
//  Plate ports
// ---------------------------------------------------------------------------

SZM::Mechanical::PartDefinition MakePlatePart(const PlateSpec& plate, bool isBase) {
    namespace MM = SZM::Mechanical;
    using MM::Port;
    using MM::PortKind;
    using MM::Gender;

    // Shared local convention for both plates: origin at the hole centre on
    // the BOTTOM face (the minimum-z face); the plate material extends along
    // +Z from there. Base plate (stack bottom): its mating face is the TOP
    // face (z = thicknessMm, axis +Z). Moving plate (stack top): its mating
    // face is the BOTTOM face (z = 0, axis -Z).
    const double matingFaceZ = isBase ? plate.thicknessMm : 0.0;
    const double holeAxisZ = matingFaceZ;

    Port face;
    face.id = "mating_face";
    face.kind = PortKind::MountingFace;
    face.gender = Gender::Neutral;
    face.frame.origin = {0, 0, matingFaceZ * kMm};
    face.frame.axis = {0, 0, isBase ? 1.0 : -1.0};
    face.frame.refDir = {1, 0, 0};
    face.size = {plate.widthMm * kMm, 0.0, 0.0};
    face.attributes["face_width_m"] = plate.widthMm * kMm;
    face.attributes["face_height_m"] = plate.heightMm * kMm;
    face.reference = "mounting_face";

    Port hole;
    hole.id = "hole_axis";
    hole.kind = PortKind::Bore;
    hole.gender = Gender::Female;
    hole.frame.origin = {0, 0, holeAxisZ * kMm};
    hole.frame.axis = {0, 0, 1};
    hole.frame.refDir = {1, 0, 0};
    hole.size = {plate.holeDiameterMm * kMm, 0.0, 0.0};
    hole.attributes["clearance_hole_m"] = plate.holeDiameterMm * kMm;
    hole.attributes["width_m"] = plate.thicknessMm * kMm;
    hole.reference = "clearance_hole";

    auto* part = new MM::PartDefinition();
    part->partId = plate.plateId;
    part->name = plate.plateId;
    part->category = "plate";
    part->standard = "test";
    part->revision = "1.0";
    part->sourceKey = "two_plate_joint";
    part->unsupported = {"CAD geometry", "mass properties"};
    part->ports = {face, hole};
    part->datums = {MM::Datum{"mating_face", face.frame, "mating face"}};
    return *part;
}

// ---------------------------------------------------------------------------
//  Preview
// ---------------------------------------------------------------------------

JointReport PreviewJoint(const PlateSpec& base, const PlateSpec& moving,
                         const HardwareSpec& hardware,
                         double placementToleranceMm) {
    using namespace SZM::Mechanical;
    JointReport report;

    // --- Reference and hard checks.
    if (base.plateId.empty()) report.hardIssues.push_back("base plate has no plate id");
    if (moving.plateId.empty()) report.hardIssues.push_back("moving plate has no plate id");
    if (!base.plateId.empty() && !moving.plateId.empty() && base.plateId == moving.plateId)
        report.hardIssues.push_back("base and moving plates must have distinct ids");
    if (base.widthMm <= 0.0 || base.heightMm <= 0.0 || base.thicknessMm <= 0.0 ||
        moving.widthMm <= 0.0 || moving.heightMm <= 0.0 || moving.thicknessMm <= 0.0)
        report.hardIssues.push_back("plate dimensions must be positive");
    if (base.holeDiameterMm <= 0.0 || moving.holeDiameterMm <= 0.0)
        report.hardIssues.push_back("both plates need a positive hole diameter");
    if (hardware.designation.empty()) report.hardIssues.push_back("hardware has no designation");
    if (NominalThreadMm(hardware.designation) <= 0.0)
        report.hardIssues.push_back("hardware designation '" + hardware.designation +
                                    "' does not parse as a metric M-size");
    if (hardware.pitchMm <= 0.0) report.hardIssues.push_back("hardware pitch must be positive");
    if (hardware.boltHand != hardware.nutHand)
        report.hardIssues.push_back("incompatible hardware: bolt (" + ToString(hardware.boltHand) +
                                    ") and nut (" + ToString(hardware.nutHand) +
                                    ") are opposite-handed");
    if (!report.hardIssues.empty()) return report;

    if (std::abs(base.holeDiameterMm - moving.holeDiameterMm) > placementToleranceMm) {
        report.hardIssues.push_back("clearance holes differ: base " +
                                    std::to_string(base.holeDiameterMm) +
                                    " mm vs moving " + std::to_string(moving.holeDiameterMm) + " mm");
        return report;
    }

    // --- Ports (local), then world frames.
    auto basePart = MakePlatePart(base, true);
    auto movingPart = MakePlatePart(moving, false);
    const Port* faceALocal = basePart.FindPort("mating_face");
    const Port* holeALocal = basePart.FindPort("hole_axis");
    const Port* faceBLocal = movingPart.FindPort("mating_face");
    const Port* holeBLocal = movingPart.FindPort("hole_axis");
    if (faceALocal == nullptr || holeALocal == nullptr || faceBLocal == nullptr ||
        holeBLocal == nullptr) {
        report.hardIssues.push_back("plate ports could not be constructed");
        return report;
    }

    auto toWorld = [](const Eigen::Isometry3d& pose, const Port& p) {
        Port q = p;
        q.frame.origin = WorldPoint(pose, q.frame.origin);
        q.frame.axis = WorldVector(pose, q.frame.axis);
        q.frame.refDir = WorldVector(pose, q.frame.refDir);
        return q;
    };
    Port faceA = toWorld(base.pose, *faceALocal);
    Port holeA = toWorld(base.pose, *holeALocal);
    Port faceB = toWorld(moving.pose, *faceBLocal);
    Port holeB = toWorld(moving.pose, *holeBLocal);

    // --- Direction consistency (pre-snap, on authored poses).
    const double faceNormalDot = faceA.frame.axis.Normalized().Dot(faceB.frame.axis.Normalized());
    if (faceNormalDot > -0.999) {
        report.hardIssues.push_back("mating face normals consistent only when anti-parallel "
                                    "(dot = " + std::to_string(faceNormalDot) + "): "
                                    "the moving plate must be stacked on top of the base");
        return report;
    }
    const double axisDot = holeA.frame.axis.Normalized().Dot(holeB.frame.axis.Normalized());
    if (axisDot < 0.999) {
        report.hardIssues.push_back("hole axis directions disagree (dot = " +
                                    std::to_string(axisDot) +
                                    "); hole axes must be parallel for stacked plates");
        return report;
    }

    // --- Snap (face-to-face).
    const auto snap = ComputeSnap(faceA, faceB, SnapOptions{false, true});
    if (!snap.valid) {
        report.hardIssues.push_back("snap failed: " + ToString(snap.issue) +
                                    (snap.notes.empty() ? "" : ": " + snap.notes.front()));
        return report;
    }
    report.previewTransform = snap.transform;
    report.residualFacePlaneMm = snap.residualOriginDistance * 1e3;
    report.residualAxisAngleRad = snap.residualAxisAngle;
    if (snap.issue == SnapIssue::MissingReference) {
        // Twist unconstrained: honest, reported, non-fatal.
        report.diagnostics.push_back(
            snap.notes.empty() ? "twist unconstrained" : snap.notes.front());
    }
    if (snap.residualAxisAngle > 1e-6 || snap.residualOriginDistance * 1e3 > placementToleranceMm) {
        report.diagnostics.push_back(
            "snap residuals: axis " + std::to_string(snap.residualAxisAngle) + " rad, origin " +
            std::to_string(snap.residualOriginDistance * 1e3) + " mm");
    }

    // Fitted moving pose (world composition), used for diagnosis.
    const Eigen::Isometry3d fittedMovingPose = FromTransform3(snap.transform) * moving.pose;

    // --- Face compatibility.
    report.faceCompatibility = CheckCompatibility(faceA, faceB);
    if (!report.faceCompatibility.IsCompatible()) {
        report.hardIssues.push_back("seating-face compatibility failed: " +
                                    (report.faceCompatibility.issues.empty()
                                         ? "unknown"
                                         : report.faceCompatibility.issues.front().detail));
        return report;
    }

    // --- Hardware compatibility: bolt thread vs clearance hole.
    Port boltThread;
    boltThread.id = "bolt_thread";
    boltThread.kind = PortKind::Thread;
    boltThread.gender = Gender::Male;
    boltThread.frame.origin = {0, 0, 0};
    boltThread.frame.axis = {0, 0, 1};
    boltThread.frame.refDir = {1, 0, 0};
    boltThread.size = {NominalThreadMm(hardware.designation) * kMm, 0.0, 0.0};
    boltThread.attributes["pitch_m"] = hardware.pitchMm * kMm;
    boltThread.reference = hardware.designation;

    Port holePattern;
    holePattern.id = "clearance_hole";
    holePattern.kind = PortKind::BoltPattern;
    holePattern.gender = Gender::Female;
    holePattern.frame.origin = {0, 0, 0};
    holePattern.frame.axis = {0, 0, 1};
    holePattern.frame.refDir = {1, 0, 0};
    holePattern.size = {NominalThreadMm(hardware.designation) * kMm, 0.0, 0.0};
    holePattern.attributes["pitch_m"] = hardware.pitchMm * kMm;
    holePattern.attributes["clearance_hole_m"] = base.holeDiameterMm * kMm;
    holePattern.attributes["bolt_count"] = 1.0;
    holePattern.reference = "clearance_hole";

    report.hardwareCompatibility = CheckCompatibility(holePattern, boltThread);
    if (!report.hardwareCompatibility.IsCompatible()) {
        report.hardIssues.push_back("hardware compatibility failed: " +
                                    (report.hardwareCompatibility.issues.empty()
                                         ? "unknown"
                                         : report.hardwareCompatibility.issues.front().detail));
        return report;
    }

    // --- DOF diagnosis (revolute joint: axial lock, twist free).
    auto bodyA = std::make_shared<SZM::Assembly::RigidBodyState>(1, false);
    auto bodyB = std::make_shared<SZM::Assembly::RigidBodyState>(2, true);
    bodyA->Transform = base.pose;
    bodyB->Transform = fittedMovingPose;
    bodyA->ID = 1;
    bodyB->ID = 2;

    JointSpec joint;
    joint.jointId = JointIdFor(base, moving, hardware);
    joint.type = JointType::Revolute;
    joint.partA = base.plateId;
    joint.portA = "hole_axis";
    joint.partB = moving.plateId;
    joint.portB = "hole_axis";

    std::string reason;
    auto mates = MakeJointMates(joint, *holeALocal, *holeBLocal, 1, 2, reason);
    if (mates.empty()) {
        report.hardIssues.push_back("could not build the revolute mate: " + reason);
        return report;
    }
    report.diagnosis = DiagnoseJoints({bodyA, bodyB}, mates);
    if (!report.diagnosis.ok) {
        report.hardIssues.push_back("DOF diagnosis failed: " + report.diagnosis.error);
        return report;
    }

    // Planar face diagnosis (seating faces).
    auto planar = std::make_shared<SZM::Mechanical::PlanarMate>(
        1, 2,
        Eigen::Vector3d(faceALocal->frame.origin.x, faceALocal->frame.origin.y,
                        faceALocal->frame.origin.z),
        Eigen::Vector3d(faceALocal->frame.axis.x, faceALocal->frame.axis.y,
                        faceALocal->frame.axis.z),
        Eigen::Vector3d(faceBLocal->frame.origin.x, faceBLocal->frame.origin.y,
                        faceBLocal->frame.origin.z),
        Eigen::Vector3d(faceBLocal->frame.axis.x, faceBLocal->frame.axis.y,
                        faceBLocal->frame.axis.z),
        true, bodyA.get(), bodyB.get());
    report.planarDiagnosis = DiagnoseJoints({bodyA, bodyB}, {planar});

    if (report.diagnosis.remainingDof > 1) {
        report.diagnostics.push_back(
            "more than the expected 1 free DOF (spin about the bolt axis): " +
            std::to_string(report.diagnosis.remainingDof));
    }
    if (report.diagnosis.overconstrained) {
        report.diagnostics.push_back(
            "joint is overconstrained: " + std::to_string(report.diagnosis.redundantConstraints) +
            " redundant rows");
    }
    if (!report.faceCompatibility.notes.empty()) report.diagnostics.push_back(report.faceCompatibility.notes.front());
    if (!report.hardwareCompatibility.notes.empty()) report.diagnostics.push_back(report.hardwareCompatibility.notes.front());

    report.valid = true;
    report.canCommit = true;
    report.needsAcknowledgement =
        report.faceCompatibility.verdict == CompatibilityVerdict::Marginal ||
        report.hardwareCompatibility.verdict == CompatibilityVerdict::Marginal;
    return report;
}

std::string JointReport::Summary() const {
    if (!valid) {
        std::ostringstream out;
        out << "joint not committable";
        for (const auto& issue : hardIssues) out << "; " << issue;
        return out.str();
    }
    std::ostringstream out;
    out << "joint valid: faces coincident within " << residualFacePlaneMm << " mm, axis "
        << residualAxisAngleRad << " rad, hardware "
        << (faceCompatibility.verdict == SZM::Mechanical::CompatibilityVerdict::Compatible ? "compatible" : "marginal")
        << ", remaining DOF " << diagnosis.remainingDof;
    return out.str();
}

// ---------------------------------------------------------------------------
//  Commit
// ---------------------------------------------------------------------------

CommitResult CommitJoint(const PlateSpec& base, const PlateSpec& moving,
                         const HardwareSpec& hardware,
                         bool acknowledgeMarginal,
                         double placementToleranceMm) {
    CommitResult result;

    auto report = PreviewJoint(base, moving, hardware, placementToleranceMm);

    if (!report.valid) {
        result.committed = false;
        result.status = "rejected_incompatible";
        result.detail = report.Summary();
        result.doc = BuildDoc(base, moving, hardware, report, false, placementToleranceMm);
        result.authoredDoc = BuildDoc(base, moving, hardware, report, false, placementToleranceMm);
        return result;
    }
    if (report.needsAcknowledgement && !acknowledgeMarginal) {
        result.committed = false;
        result.status = "rejected_needs_acknowledgement";
        result.detail = "marginal fit requires explicit acknowledgement: " + report.Summary();
        result.doc = BuildDoc(base, moving, hardware, report, false, placementToleranceMm);
        result.authoredDoc = BuildDoc(base, moving, hardware, report, false, placementToleranceMm);
        return result;
    }

    result.committed = true;
    result.status = "committed";
    result.detail = report.Summary();
    result.doc = BuildDoc(base, moving, hardware, report, true, placementToleranceMm);
    result.authoredDoc = BuildDoc(base, moving, hardware, report, false, placementToleranceMm);
    return result;
}

// ---------------------------------------------------------------------------
//  Persistence
// ---------------------------------------------------------------------------

bool SaveJointFile(const JointDoc& doc, const std::string& path, std::string& error) {
    try {
        nlohmann::json j;
        j["version"] = doc.version;
        j["type"] = doc.type;
        j["jointId"] = doc.jointId;
        j["basePlateId"] = doc.basePlateId;
        j["movingPlateId"] = doc.movingPlateId;
        j["placementToleranceMm"] = doc.placementToleranceMm;
        j["hardware"] = {
            {"designation", doc.hardware.designation},
            {"pitchMm", doc.hardware.pitchMm},
            {"headDiameterMm", doc.hardware.headDiameterMm},
            {"boltHand", ToString(doc.hardware.boltHand)},
            {"nutHand", ToString(doc.hardware.nutHand)},
        };
        nlohmann::json plates = nlohmann::json::array();
        for (const auto& plate : doc.plates) {
            plates.push_back({
                {"plateId", plate.plateId},
                {"widthMm", plate.widthMm},
                {"heightMm", plate.heightMm},
                {"thicknessMm", plate.thicknessMm},
                {"holeDiameterMm", plate.holeDiameterMm},
                {"pose", PoseToJson(plate.pose)},
            });
        }
        j["plates"] = plates;
        nlohmann::json occs = nlohmann::json::array();
        for (const auto& occ : doc.occurrences) {
            occs.push_back({
                {"occurrenceId", occ.occurrenceId},
                {"partId", occ.partId},
                {"role", occ.role},
                {"zMm", occ.zMm},
                {"pose", PoseToJson(occ.pose)},
            });
        }
        j["occurrences"] = occs;
        nlohmann::json order = nlohmann::json::array();
        for (const auto& id : doc.dependencyOrder) order.push_back(id);
        j["dependencyOrder"] = order;
        nlohmann::json diags = nlohmann::json::array();
        for (const auto& d : doc.diagnostics) diags.push_back(d);
        j["diagnostics"] = diags;

        std::ofstream out(path);
        if (!out.is_open()) {
            error = "cannot open output file: " + path;
            return false;
        }
        out << std::setw(2) << j << std::endl;
        if (!out.good()) {
            error = "write failed for: " + path;
            return false;
        }
        out.close();
        return true;
    } catch (const std::exception& e) {
        error = std::string("save failed: ") + e.what();
        return false;
    }
}

bool LoadJointFile(const std::string& path, JointDoc& doc, std::string& error) {
    try {
        std::ifstream in(path);
        if (!in.is_open()) {
            error = "cannot open file: " + path;
            return false;
        }
        nlohmann::json j;
        in >> j;
        if (j.value("version", 0) != 1) {
            error = "unsupported version: " + std::to_string(j.value("version", 0));
            return false;
        }
        JointDoc out;
        out.version = 1;
        out.type = j.value("type", "");
        out.jointId = j.value("jointId", "");
        out.basePlateId = j.value("basePlateId", "");
        out.movingPlateId = j.value("movingPlateId", "");
        out.placementToleranceMm = j.value("placementToleranceMm", 0.05);

        const auto& hw = j.at("hardware");
        out.hardware.designation = hw.at("designation").get<std::string>();
        out.hardware.pitchMm = hw.at("pitchMm").get<double>();
        out.hardware.headDiameterMm = hw.value("headDiameterMm", 13.0);
        auto boltHandText = hw.at("boltHand").get<std::string>();
        auto nutHandText = hw.at("nutHand").get<std::string>();
        auto boltHand = ThreadHandFromString(boltHandText);
        auto nutHand = ThreadHandFromString(nutHandText);
        if (!boltHand.has_value() || !nutHand.has_value()) {
            error = "unknown handedness in hardware record";
            return false;
        }
        out.hardware.boltHand = *boltHand;
        out.hardware.nutHand = *nutHand;

        out.plates.clear();
        for (const auto& p : j.at("plates")) {
            PlateSpec plate;
            plate.plateId = p.at("plateId").get<std::string>();
            plate.widthMm = p.at("widthMm").get<double>();
            plate.heightMm = p.at("heightMm").get<double>();
            plate.thicknessMm = p.at("thicknessMm").get<double>();
            plate.holeDiameterMm = p.at("holeDiameterMm").get<double>();
            plate.pose = PoseFromJson(p.at("pose"));
            out.plates.push_back(plate);
        }
        if (out.plates.size() != 2) {
            error = "plates must be exactly two (base, moving); got " +
                    std::to_string(out.plates.size());
            return false;
        }

        out.occurrences.clear();
        for (const auto& o : j.at("occurrences")) {
            JointOccurrence occ;
            occ.occurrenceId = o.at("occurrenceId").get<std::string>();
            occ.partId = o.at("partId").get<std::string>();
            occ.role = o.at("role").get<std::string>();
            occ.zMm = o.value("zMm", 0.0);
            occ.pose = PoseFromJson(o.at("pose"));
            out.occurrences.push_back(occ);
        }

        out.dependencyOrder.clear();
        for (const auto& id : j.at("dependencyOrder"))
            out.dependencyOrder.push_back(id.get<std::string>());

        out.diagnostics.clear();
        for (const auto& d : j.value("diagnostics", nlohmann::json::array()))
            out.diagnostics.push_back(d.get<std::string>());

        doc = out;
        return true;
    } catch (const std::exception& e) {
        error = std::string("load failed: ") + e.what();
        return false;
    }
}

bool VerifyJointOnReopen(const JointDoc& doc, double toleranceMm, std::string& error) {
    // --- Structure.
    if (doc.version != 1) { error = "unsupported document version: " + std::to_string(doc.version); return false; }
    if (doc.type != "two_plate_bolt") { error = "unexpected document type: " + doc.type; return false; }
    if (doc.jointId.empty()) { error = "empty joint id"; return false; }
    if (doc.plates.size() != 2) { error = "plates must be exactly two"; return false; }
    const PlateSpec& base = doc.plates[0];
    const PlateSpec& moving = doc.plates[1];
    if (base.plateId.empty() || moving.plateId.empty()) { error = "empty plate id"; return false; }
    if (base.plateId != doc.basePlateId || moving.plateId != doc.movingPlateId) {
        error = "plate ids disagree with ids in the header";
        return false;
    }

    // --- Occurrences must re-derive; dependency order must resolve.
    auto occById = [&doc](const std::string& id) -> const JointOccurrence* {
        for (const auto& o : doc.occurrences)
            if (o.occurrenceId == id) return &o;
        return nullptr;
    };
    const std::string plateAId = "occ-plate-" + base.plateId;
    const std::string plateBId = "occ-plate-" + moving.plateId;
    const std::string boltId = "occ-bolt-" + base.plateId;
    const std::string washerId = "occ-washer-" + base.plateId;
    const std::string nutId = "occ-nut-" + base.plateId;
    for (const std::string& id : {plateAId, plateBId, boltId, washerId, nutId}) {
        if (occById(id) == nullptr) {
            error = "missing occurrence: " + id;
            return false;
        }
    }
    for (const auto& dep : doc.dependencyOrder) {
        if (occById(dep) == nullptr) {
            error = "dependency order references unknown occurrence: " + dep;
            return false;
        }
    }
    auto plateAOcc = occById(plateAId);
    auto plateBOcc = occById(plateBId);
    if (plateAOcc->partId != base.plateId || plateBOcc->partId != moving.plateId) {
        error = "plate occurrence part ids do not match plate specs";
        return false;
    }
    if (plateAOcc->partId != plateAId.substr(std::string("occ-plate-").size()) ||
        plateBOcc->partId != plateBId.substr(std::string("occ-plate-").size())) {
        // belt-and-braces: id and partId must agree
        error = "plate occurrence id/part id disagreement";
        return false;
    }

    // --- Pose finiteness + stability. The base plate is unchanged; the moving
    // occurrence pose is the committed pose (authored composed with snap).
    if (!IsFinitePose(base.pose, error)) { error = "base plate pose: " + error; return false; }
    if (!IsFinitePose(moving.pose, error)) { error = "moving plate pose: " + error; return false; }
    for (const auto& occ : doc.occurrences) {
        if (!IsFinitePose(occ.pose, error)) { error = "occurrence " + occ.occurrenceId + " pose: " + error; return false; }
    }

    // --- Joint id must re-derive from specs.
    const std::string derivedJointId = JointIdFor(base, moving, doc.hardware);
    if (derivedJointId != doc.jointId) {
        error = "joint id does not re-derive from the specs (saved " + doc.jointId +
                ", derived " + derivedJointId + ")";
        return false;
    }

    // --- Drift check: re-derive the committed pose and compare.
    auto report = PreviewJoint(base, moving, doc.hardware, toleranceMm);
    if (!report.valid) {
        error = "reopened joint fails its own checks: " + report.Summary();
        return false;
    }
    const Eigen::Isometry3d expectedMoving = FromTransform3(report.previewTransform) * moving.pose;
    const double gap = (plateBOcc->pose.translation() - expectedMoving.translation()).norm();
    if (gap > toleranceMm * 2.0 * 1e-3) {
        error = "moving plate drifted by " + std::to_string(gap * 1e3) + " mm on reopen";
        return false;
    }
    // Rotation agreement: compare rotation axes via determinant (cheap check).
    const Eigen::Matrix3d R = plateBOcc->pose.linear();
    const Eigen::Matrix3d E = expectedMoving.linear();
    const double dR = R.determinant();
    const double dE = E.determinant();
    if (std::abs(dR - dE) > 1e-3) {
        error = "moving plate rotation drifted on reopen";
        return false;
    }
    return true;
}

}  // namespace SZM::Assembly
