/**
 * @file test_assembly_port_snap.cpp
 * @brief Assignment 15.003 — snap actual part ports through AttachmentManager.
 *
 * A shaft occurrence is snapped onto a bearing occurrence nested under a
 * rotated/translated housing group. The preview composes both part-local
 * port frames into the world frame (the bearing pose comes from
 * AssemblyGraphManager::ComputeWorldTransform over the live hierarchy),
 * proposes the rigid delta, and commits through one undoable record.
 * Acceptance: coincident origins within 1 um, axes within 0.01 deg, the
 * expected anti-parallel normal sign; an oversized journal is refused with
 * the target, the poses and the project revision all unchanged.
 *
 * Build and run (Eigen is required by the assembly module, as in the
 * 14.002 mate test):
 *   g++ -std=c++20 -Wall -Wextra -I src \
 *       -I "codes/code 4/examples/ThirdPartyLibs" \
 *       src/Assembly/AttachmentManager.cpp src/Assembly/KinematicSolver.cpp \
 *       src/Assembly/AssemblyGraph.cpp src/Data/SceneGraph.cpp \
 *       tests/test_assembly_port_snap.cpp -o /tmp/test_port_snap
 *   /tmp/test_port_snap
 */

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <string>
#include <tuple>
#include <vector>

#include "Assembly/AssemblyGraph.hpp"
#include "Assembly/AttachmentManager.hpp"
#include "Assembly/Definitions.hpp"
#include "Assembly/Mates.hpp"

using namespace SZM;
using namespace SZM::Assembly;

namespace {

int g_checks = 0;
int g_failures = 0;

void Check(bool condition, const std::string& what) {
    ++g_checks;
    if (!condition) {
        ++g_failures;
        std::printf("  FAIL: %s\n", what.c_str());
    }
}

bool Contains(const std::string& text, const std::string& needle) {
    return text.find(needle) != std::string::npos;
}

constexpr double kUm = 1.0e-6;
constexpr double kAcceptOriginM = 1.0e-6;                    // 1 um
constexpr double kAcceptAxisRad = 1.7453292519943295e-4;     // 0.01 deg

Eigen::Isometry3d Pose(const Eigen::Vector3d& translation, const Eigen::Matrix3d& rotation) {
    Eigen::Isometry3d pose = Eigen::Isometry3d::Identity();
    pose.linear() = rotation;
    pose.translation() = translation;
    return pose;
}

Eigen::Matrix3d RotZ(double degrees) {
    return Eigen::AngleAxisd(degrees * 3.14159265358979323846 / 180.0,
                             Eigen::Vector3d::UnitZ()).toRotationMatrix();
}
Eigen::Matrix3d RotX(double degrees) {
    return Eigen::AngleAxisd(degrees * 3.14159265358979323846 / 180.0,
                             Eigen::Vector3d::UnitX()).toRotationMatrix();
}
Eigen::Matrix3d RotY(double degrees) {
    return Eigen::AngleAxisd(degrees * 3.14159265358979323846 / 180.0,
                             Eigen::Vector3d::UnitY()).toRotationMatrix();
}

double MaxAbsDiff(const Eigen::Isometry3d& a, const Eigen::Isometry3d& b) {
    return (a.matrix() - b.matrix()).cwiseAbs().maxCoeff();
}

/// Seat catalog: one clearance pair (the 14.002 acceptance numbers) and one
/// oversized journal against the same bore (20.030-20.050 mm journal in a
/// 20.000-20.020 mm bore: interference, must never snap).
struct Store {
    SeatDefinitionStore definitions;
    bool ok = false;

    Store() {
        std::string diagnostic;
        bool added = definitions.AddDefinition(
            {"HSG-6202", 1, "Housing bore", SeatRole::HousingBore,
             SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm, "definition HSG-6202 rev 1")},
            diagnostic);
        added = added && definitions.AddDefinition(
            {"BRG-6202", 1, "Bearing outer ring", SeatRole::BearingOuterRing,
             SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm, "definition BRG-6202 rev 1")},
            diagnostic);
        added = added && definitions.AddDefinition(
            {"JRN-OVERSIZE", 1, "Oversized journal", SeatRole::ShaftJournal,
             SeatDiameter::Toleranced(0.020, 30 * kUm, 50 * kUm, "definition JRN-OVERSIZE rev 1")},
            diagnostic);
        added = added && definitions.AddOccurrence({11, "occ-bearing", "HSG-6202", 1}, diagnostic);
        added = added && definitions.AddOccurrence({12, "occ-shaft", "BRG-6202", 1}, diagnostic);
        added = added && definitions.AddOccurrence({21, "occ-bearing-2", "HSG-6202", 1}, diagnostic);
        added = added && definitions.AddOccurrence({22, "occ-journal-oversize", "JRN-OVERSIZE", 1}, diagnostic);
        added = added && definitions.AddOccurrence({31, "occ-bearing-3", "HSG-6202", 1}, diagnostic);
        added = added && definitions.AddOccurrence({32, "occ-shaft-3", "BRG-6202", 1}, diagnostic);
        ok = added;
    }
};

/// The nested bearing: assembly root -> rotated/translated housing group ->
/// bearing occurrence. Returns {root guard, bearing node, world pose composed
/// independently in Eigen}. The root guard must stay alive: Entity parents
/// are weak pointers, so dropping the ancestors would sever the chain and
/// the composition would (correctly) see only the bearing's local pose.
std::tuple<std::shared_ptr<SZM::Entity>, std::shared_ptr<SZM::Entity>, Eigen::Isometry3d>
BuildNestedBearing() {
    auto root = std::make_shared<SZM::Entity>("assembly");
    const Eigen::Isometry3d groupPose = Pose({0.5, -0.2, 0.3}, RotZ(30.0) * RotX(20.0));
    const Eigen::Isometry3d bearingLocal = Pose({0.1, 0.05, 0.02}, RotY(45.0));

    auto group = std::make_shared<SZM::Entity>("housing-group");
    group->SetLocalTransform(ToSceneTransform(groupPose));
    root->AddChild(group);
    auto bearing = std::make_shared<SZM::Entity>("bearing");
    bearing->SetLocalTransform(ToSceneTransform(bearingLocal));
    group->AddChild(bearing);
    return {root, bearing, groupPose * bearingLocal};
}

AttachmentManager::PortSnapRequest ShaftIntoBearing(uint32_t baseInstance, uint32_t movingInstance) {
    AttachmentManager::PortSnapRequest request;
    request.BaseInstanceId = baseInstance;
    request.MovingInstanceId = movingInstance;
    request.BasePortId = "bore";
    request.MovingPortId = "shaft";
    // Part-local port frames [m]. The shaft origin sits 10 mm behind the
    // shaft occurrence origin, so the snap must honour local offsets.
    request.BasePort.LocalOriginMeters = Eigen::Vector3d(0.0, 0.0, 0.005);
    request.BasePort.LocalAxis = Eigen::Vector3d::UnitZ();
    request.BasePort.LocalReferenceAxis = Eigen::Vector3d::UnitX();
    request.MovingPort.LocalOriginMeters = Eigen::Vector3d(0.0, 0.0, -0.010);
    request.MovingPort.LocalAxis = Eigen::Vector3d::UnitZ();
    request.MovingPort.LocalReferenceAxis = Eigen::Vector3d::UnitX();
    return request;
}

const Eigen::Isometry3d kShaftPose = Pose({-0.3, 0.4, 0.1}, RotX(70.0) * RotZ(-15.0));

void TestWorldCompositionAndSnap() {
    std::printf("Nested rotated bearing accepts its shaft (C1, C2)\n");
    ClearSeatFitRegistry();
    Store store;
    Check(store.ok, "the synthetic store registers");
    Check(RegisterSeatPairFit(EvaluateSeatPair(store.definitions, 11, 12)),
          "the clearance seat verdict is registered for both occurrences");

    auto [rootGuard, bearingNode, expectedWorld] = BuildNestedBearing();
    (void)rootGuard;
    AssemblyGraphManager graph(std::make_shared<SZM::Entity>("root"));
    const Eigen::Isometry3d world = ToIsometry3d(graph.ComputeWorldTransform(bearingNode));
    Check(MaxAbsDiff(world, expectedWorld) < 1e-6,
          "ComputeWorldTransform composes the nested hierarchy once");
    const Eigen::Isometry3d identity = ToIsometry3d(graph.ComputeWorldTransform(nullptr));
    Check(MaxAbsDiff(identity, Eigen::Isometry3d::Identity()) < 1e-12,
          "a null node composes to identity");

    const AttachmentManager::PortSnapRequest request = ShaftIntoBearing(11, 12);
    AttachmentManager manager;
    const auto preview = manager.PreviewPortSnap(request, world, kShaftPose);
    Check(preview.Valid, "the preview is geometrically valid: " + preview.Diagnostic);
    Check(preview.CanCommit, "a guaranteed-clearance seat may commit without acknowledgement");
    Check(!preview.NeedsAcknowledgement, "no acknowledgement is needed for the clearance seat");
    Check(preview.FitCode == "N_FIT_CLEARANCE", "the preview names the clearance fit code");
    Check(Contains(preview.InspectorLine, "10.000 um to 50.000 um"),
          "the preview inspector line carries the source limits from 14.002");
    Check(preview.ResidualOriginM <= kAcceptOriginM,
          "residual origin within 1 um (actual " + std::to_string(preview.ResidualOriginM * 1e6) + " um)");
    Check(preview.ResidualAxisRad <= kAcceptAxisRad,
          "residual axis within 0.01 deg (actual " +
              std::to_string(preview.ResidualAxisRad * 180.0 / 3.14159265358979323846) + " deg)");
    Check(preview.AxisDotAfter < -0.999999,
          "shaft axis ends anti-parallel to the bore axis (expected normal sign)");

    // Independent recomputation of the engaged frames.
    const Eigen::Vector3d expectedBaseOriginW = world * request.BasePort.LocalOriginMeters;
    const Eigen::Vector3d snappedOriginW =
        preview.SnappedMovingPose * request.MovingPort.LocalOriginMeters;
    Check((snappedOriginW - expectedBaseOriginW).norm() <= kAcceptOriginM,
          "independent check: snapped shaft origin coincides with the bore origin");
    const Eigen::Vector3d baseAxisW = (world.rotation() * request.BasePort.LocalAxis).normalized();
    const Eigen::Vector3d snappedAxisW =
        (preview.SnappedMovingPose.rotation() * request.MovingPort.LocalAxis).normalized();
    Check(snappedAxisW.dot(baseAxisW) < -0.999999,
          "independent check: snapped shaft axis opposes the bore axis");
    const Eigen::Vector3d baseRefW =
        (world.rotation() * request.BasePort.LocalReferenceAxis).normalized();
    const Eigen::Vector3d snappedRefW = (preview.SnappedMovingPose.rotation() *
                                         request.MovingPort.LocalReferenceAxis).normalized();
    // 1e-6 rather than 1e-9: the hierarchy pose arrives through the float
    // SZM::Transform storage (composition diff measured 4.3e-8).
    Check((snappedRefW - baseRefW).norm() < 1e-6,
          "independent check: reference directions align after the twist");
    Check(preview.DeltaTranslationM > 0.1, "the preview reports a real translation change");
    Check(preview.DeltaRotationRad > 0.1, "the preview reports a real rotation change");
    Check(MaxAbsDiff(preview.SnapDelta * kShaftPose, preview.SnappedMovingPose) < 1e-12,
          "snapped pose = snap delta composed once with the current pose");
    Check(manager.GetPortSnapRevision() == 0, "a preview alone changes no revision");

    // Commit through the placement command, as one undoable transaction.
    manager.RegisterPortSnapPose(12, kShaftPose);
    RigidBodyState shaftState(12);
    shaftState.Transform = kShaftPose;
    const uint64_t revisionBefore = manager.GetPortSnapRevision();
    const auto commit = manager.CommitPortSnap(preview, false, &shaftState);
    Check(commit.Committed, "the clearance snap commits: " + commit.Detail);
    Check(commit.RecordId == 1, "the commit is record 1 in the project storage");
    Check(manager.GetPortSnapRevision() == revisionBefore + 1,
          "the project revision advances by exactly one on commit");
    Eigen::Isometry3d posed = Eigen::Isometry3d::Identity();
    Check(manager.GetPortSnapPose(12, posed) && MaxAbsDiff(posed, preview.SnappedMovingPose) < 1e-12,
          "the registered moving pose is the snapped pose");
    Check(MaxAbsDiff(shaftState.Transform, preview.SnappedMovingPose) < 1e-12,
          "the solver body state is written through on commit");
    Check(manager.GetPortSnapRecords().size() == 1, "one record is stored");
    const std::string json = manager.PortSnapRecordsToJson();
    Check(Contains(json, "\"base_port\":\"bore\"") && Contains(json, "\"moving_port\":\"shaft\""),
          "the project JSON stores the instance/port references");
    Check(Contains(json, "\"fit_code\":\"N_FIT_CLEARANCE\""), "the project JSON stores the fit code");

    // Two-pose round-trip: undo restores the stored previous pose exactly,
    // redo reapplies the stored snapped pose exactly.
    std::string summary;
    Check(manager.UndoPortSnap(&summary), "undo succeeds: " + summary);
    Check(manager.GetPortSnapPose(12, posed) && MaxAbsDiff(posed, kShaftPose) < 1e-12,
          "undo restores the exact previous pose (two-pose round-trip)");
    Check(manager.RedoPortSnap(&summary), "redo succeeds: " + summary);
    Check(manager.GetPortSnapPose(12, posed) &&
              MaxAbsDiff(posed, preview.SnappedMovingPose) < 1e-12,
          "redo reapplies the exact snapped pose");
    Check(manager.PortSnapUndoDepth() == 1 && manager.PortSnapRedoDepth() == 0,
          "the history depths are consistent after the round-trip");
}

void TestOversizedJournalIsRefusedWithoutMutation() {
    std::printf("Oversized journal refused, zero mutation (C3)\n");
    ClearSeatFitRegistry();
    Store store;
    Check(store.ok, "the synthetic store registers");
    const SeatPairFit press = EvaluateSeatPair(store.definitions, 21, 22);
    Check(press.fit.fit == SeatFitKind::Interference,
          "bore 20.000-20.020 mm against journal 20.030-20.050 mm is interference");
    Check(RegisterSeatPairFit(press), "the interference verdict is registered");

    auto [rootGuard, bearingNode, expectedWorld] = BuildNestedBearing();
    (void)rootGuard;
    AssemblyGraphManager graph(std::make_shared<SZM::Entity>("root"));
    const Eigen::Isometry3d world = ToIsometry3d(graph.ComputeWorldTransform(bearingNode));

    AttachmentManager manager;
    manager.RegisterPortSnapPose(22, kShaftPose);
    RigidBodyState journalState(22);
    journalState.Transform = kShaftPose;
    const uint64_t revisionBefore = manager.GetPortSnapRevision();
    const Eigen::Isometry3d targetBefore = world;

    const auto preview = manager.PreviewPortSnap(ShaftIntoBearing(21, 22), world, kShaftPose);
    Check(preview.Valid, "the oversized geometry still previews (fit is the blocker)");
    Check(!preview.CanCommit && !preview.NeedsAcknowledgement,
          "an interference seat offers neither commit nor acknowledgement");
    Check(Contains(preview.Diagnostic, "E_SEAT_FIT_BLOCKED") &&
              Contains(preview.Diagnostic, "E_FIT_INTERFERENCE"),
          "the refusal names the failed fit: " + preview.Diagnostic);

    const auto commit = manager.CommitPortSnap(preview, true, &journalState);
    Check(!commit.Committed, "even an acknowledged commit is refused for interference");
    Check(Contains(commit.Detail, "E_FIT_INTERFERENCE"), "the commit refusal repeats the fit code");
    Check(manager.GetPortSnapRevision() == revisionBefore, "the project revision is unchanged");
    Eigen::Isometry3d posed = Eigen::Isometry3d::Identity();
    Check(manager.GetPortSnapPose(22, posed) && MaxAbsDiff(posed, kShaftPose) < 1e-12,
          "the moving pose is unchanged (cancelled snap keeps valid unsnapped state)");
    Check(MaxAbsDiff(journalState.Transform, kShaftPose) < 1e-12,
          "the solver body state is unchanged");
    Check(MaxAbsDiff(world, targetBefore) < 1e-12, "the target (bearing) pose stays fixed");
    Check(manager.PortSnapUndoDepth() == 0 && manager.GetPortSnapRecords().empty(),
          "no record was stored for the refused snap");
}

void TestAcknowledgementStaleAndCandidates() {
    std::printf("Acknowledgement, stale preview, candidates and degenerate frames\n");
    ClearSeatFitRegistry();  // instances 31/32 stay Unchecked
    auto [rootGuard, bearingNode, expectedWorld] = BuildNestedBearing();
    (void)rootGuard;
    AssemblyGraphManager graph(std::make_shared<SZM::Entity>("root"));
    const Eigen::Isometry3d world = ToIsometry3d(graph.ComputeWorldTransform(bearingNode));

    AttachmentManager manager;
    manager.RegisterPortSnapPose(32, kShaftPose);
    const auto preview = manager.PreviewPortSnap(ShaftIntoBearing(31, 32), world, kShaftPose);
    Check(preview.Valid && preview.NeedsAcknowledgement && !preview.CanCommit,
          "an unchecked seat needs acknowledgement, never a silent commit");
    Check(preview.FitCode == "N_SEAT_FIT_UNCHECKED", "the unchecked state is named");
    const uint64_t revisionBefore = manager.GetPortSnapRevision();
    Check(!manager.CommitPortSnap(preview, false).Committed,
          "an unacknowledged commit is refused");
    Check(manager.GetPortSnapRevision() == revisionBefore, "the refusal changed no revision");
    Check(manager.CommitPortSnap(preview, true).Committed,
          "the acknowledged commit succeeds");

    // Stale preview: the occurrence moved after previewing.
    ClearSeatFitRegistry();
    Store store;
    Check(store.ok, "the synthetic store registers");
    Check(RegisterSeatPairFit(EvaluateSeatPair(store.definitions, 11, 12)), "seat registered");
    const auto fresh = manager.PreviewPortSnap(ShaftIntoBearing(11, 12), world, kShaftPose);
    manager.RegisterPortSnapPose(12, Pose({9.0, 9.0, 9.0}, Eigen::Matrix3d::Identity()));
    const auto stale = manager.CommitPortSnap(fresh, false);
    Check(!stale.Committed && Contains(stale.Detail, "E_PORT_SNAP_STALE_PREVIEW"),
          "a stale preview is refused instead of snapping from the wrong pose");
    manager.RegisterPortSnapPose(12, kShaftPose);

    // Candidate enumeration: bore x {shaft, keyway} plus a degenerate port.
    MatePortFrame keyway;
    keyway.LocalOriginMeters = Eigen::Vector3d(0.0, 0.004, 0.0);
    keyway.LocalAxis = Eigen::Vector3d::UnitY();
    keyway.LocalReferenceAxis = Eigen::Vector3d::UnitX();
    MatePortFrame degenerate = keyway;
    degenerate.LocalAxis = Eigen::Vector3d::Zero();
    const auto request = ShaftIntoBearing(11, 12);
    const std::vector<std::pair<std::string, MatePortFrame>> basePorts{
        {"bore", request.BasePort}};
    const std::vector<std::pair<std::string, MatePortFrame>> movingPorts{
        {"shaft", request.MovingPort}, {"keyway", keyway}, {"broken", degenerate}};
    const auto candidates = manager.PreviewPortSnapCandidates(
        11, basePorts, 12, movingPorts, world, kShaftPose);
    Check(candidates.size() == 3, "every candidate pair is previewed");
    Check(candidates[0].MovingPortId == "shaft" && candidates[0].CanCommit,
          "the shaft candidate is committable against the bore");
    Check(candidates[2].MovingPortId == "broken" && !candidates[2].Valid &&
              Contains(candidates[2].Diagnostic, "E_PORT_SNAP_DEGENERATE_FRAME"),
          "a zero-axis port is refused by name");
    const uint64_t revisionNow = manager.GetPortSnapRevision();
    Check(!manager.CommitPortSnap(candidates[2], true).Committed &&
              manager.GetPortSnapRevision() == revisionNow,
          "committing the degenerate candidate mutates nothing");
}

}  // namespace

int main() {
    TestWorldCompositionAndSnap();
    TestOversizedJournalIsRefusedWithoutMutation();
    TestAcknowledgementStaleAndCandidates();

    std::printf("%d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
