/**
 * @file test_assembly_bearing_seat_mate.cpp
 * @brief Assignment 14.002 — the bearing-seat mate and the manager's snap gate.
 *
 * The classifier itself is proven in test_assembly_bearing_seat_fit.cpp on a
 * bare compiler. This file adds the two integration points that need the
 * assembly module: the concentric mate command refuses a seat whose fit does
 * not allow a snap (and keeps the caller's previous command untouched), and
 * AttachmentManager refuses a bolt placement or a placement preview on such an
 * occurrence without changing its own state.
 *
 * Build and run (needs Eigen, which the assembly module already requires):
 *   g++ -std=c++20 -Wall -Wextra -I src \
 *       -I "codes/code 4/examples/ThirdPartyLibs" \
 *       src/Assembly/AttachmentManager.cpp src/Assembly/KinematicSolver.cpp \
 *       tests/test_assembly_bearing_seat_mate.cpp -o /tmp/test_assembly_bearing_seat_mate
 *   /tmp/test_assembly_bearing_seat_mate
 */

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>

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

/// Four synthetic seats on one basic size each, authored in SI metres.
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
        // Interference seat: bore 20.000–20.010, shaft 20.015–20.025.
        added = added && definitions.AddDefinition(
            {"HSG-PRESS", 1, "Press housing bore", SeatRole::HousingBore,
             SeatDiameter::Toleranced(0.020, 0.0, 10 * kUm, "definition HSG-PRESS rev 1")},
            diagnostic);
        added = added && definitions.AddDefinition(
            {"BRG-PRESS", 1, "Press bearing outer ring", SeatRole::BearingOuterRing,
             SeatDiameter::Toleranced(0.020, 15 * kUm, 25 * kUm, "definition BRG-PRESS rev 1")},
            diagnostic);
        // Transition seat: bore 20.000–20.020, shaft 20.008–20.022.
        added = added && definitions.AddDefinition(
            {"BRG-TRANS", 1, "Transition bearing outer ring", SeatRole::BearingOuterRing,
             SeatDiameter::Toleranced(0.020, 8 * kUm, 22 * kUm, "definition BRG-TRANS rev 1")},
            diagnostic);
        // Undeclared seat: a nominal only.
        added = added && definitions.AddDefinition(
            {"BRG-NOMINAL", 1, "Bearing with no limits", SeatRole::BearingOuterRing,
             SeatDiameter::Undeclared(0.020, "definition BRG-NOMINAL rev 1")},
            diagnostic);
        added = added && definitions.AddOccurrence({11, "occ-bore", "HSG-6202", 1}, diagnostic);
        added = added && definitions.AddOccurrence({12, "occ-bearing", "BRG-6202", 1}, diagnostic);
        added = added && definitions.AddOccurrence({21, "occ-bore-press", "HSG-PRESS", 1}, diagnostic);
        added = added && definitions.AddOccurrence({22, "occ-bearing-press", "BRG-PRESS", 1}, diagnostic);
        added = added && definitions.AddOccurrence({31, "occ-bearing-trans", "BRG-TRANS", 1}, diagnostic);
        added = added && definitions.AddOccurrence({41, "occ-bearing-nominal", "BRG-NOMINAL", 1}, diagnostic);
        ok = added;
    }
};

SurfaceReference FaceOn(uint32_t instanceId) {
    SurfaceReference surface;
    surface.instanceId = instanceId;
    surface.worldPosition = Geometry::Vector3(0.0f, 0.0f, 0.0f);
    surface.surfaceNormal = Geometry::Vector3(0.0f, 0.0f, 1.0f);
    return surface;
}

void TestClearanceSeatBuildsTheMate() {
    std::printf("Clearance seat builds the concentric mate\n");
    Store store;
    Check(store.ok, "the synthetic store registers");

    const RigidBodyState boreState(11);
    const RigidBodyState bearingState(12);
    BearingSeatMateCommand command;
    std::string diagnostic;
    const bool built = CreateBearingSeatMate(
        store.definitions, 11, 12,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &boreState, &bearingState, command, diagnostic);

    Check(built, "a guaranteed clearance seat builds its mate: " + diagnostic);
    Check(diagnostic.empty(), "a successful build leaves no diagnostic");
    Check(command.Mate != nullptr, "the mate object exists");
    Check(command.GetConstraintRowCount() == 4, "the concentric mate carries four rows");
    Check(command.GetIdealRemainingRelativeDOF() == 2, "two relative DOFs stay free");
    Check(command.Seat.fit.fit == SeatFitKind::Clearance, "the command carries the fit class");
    Check(command.Seat.fit.minClearanceNm == 10000 && command.Seat.fit.maxClearanceNm == 50000,
          "the command carries 10..50 um of clearance");
    Check(Contains(command.InspectorLine, "10.000 um to 50.000 um"),
          "the inspector line shows micrometres");
    Check(Contains(command.InspectorLine, "HSG-6202 rev 1"), "the inspector line shows the bore source");
    Check(command.Seat.snap.Allowed(), "the seat is snap eligible");

    // Coincident origins on one axis leave every residual at zero.
    Eigen::VectorXd residual(4);
    residual.setZero();
    command.Mate->EvaluateResidual(residual, 0);
    Check(residual.norm() < 1e-12, "coincident axes give a zero residual");
}

void TestBlockedSeatKeepsThePreviousCommand() {
    std::printf("Blocked seats refuse the mate and keep the last good command\n");
    Store store;
    Check(store.ok, "the synthetic store registers");

    const RigidBodyState boreState(11);
    const RigidBodyState bearingState(12);
    BearingSeatMateCommand command;
    std::string diagnostic;
    const bool good = CreateBearingSeatMate(
        store.definitions, 11, 12,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &boreState, &bearingState, command, diagnostic);
    Check(good, "the clearance seat is built first");
    const std::shared_ptr<ConcentricMate> keptMate = command.Mate;
    const std::string keptLine = command.InspectorLine;

    const RigidBodyState pressBore(21);
    const RigidBodyState pressBearing(22);
    diagnostic.clear();
    const bool pressed = CreateBearingSeatMate(
        store.definitions, 21, 22,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &pressBore, &pressBearing, command, diagnostic);
    Check(!pressed, "an interference seat is refused");
    Check(Contains(diagnostic, "E_FIT_INTERFERENCE"), "the refusal names the interference code");
    Check(command.Mate == keptMate, "the previous mate object is untouched");
    Check(command.InspectorLine == keptLine, "the previous inspector line is untouched");

    // A transition fit is Marginal: refused until the policy accepts it.
    const RigidBodyState transBore(11);
    const RigidBodyState transBearing(31);
    diagnostic.clear();
    const bool transitionRefused = CreateBearingSeatMate(
        store.definitions, 11, 31,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &transBore, &transBearing, command, diagnostic);
    Check(!transitionRefused, "a transition seat is refused under the default policy");
    Check(Contains(diagnostic, "W_FIT_TRANSITION"), "the refusal names the transition warning");

    SeatSnapPolicy accepting;
    accepting.acceptTransitionFit = true;
    BearingSeatMateCommand accepted;
    diagnostic.clear();
    const bool transitionAccepted = CreateBearingSeatMate(
        store.definitions, 11, 31,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &transBore, &transBearing, accepted, diagnostic, accepting);
    Check(transitionAccepted, "the accepted policy builds the transition seat: " + diagnostic);
    Check(accepted.Seat.fit.fit == SeatFitKind::Transition, "the accepted seat keeps its class");
    Check(accepted.Seat.fit.minClearanceNm == -22000 && accepted.Seat.fit.maxClearanceNm == 12000,
          "the accepted seat reads -22..12 um");

    // Undeclared limits stay refused: no guessing.
    const RigidBodyState nominalBore(11);
    const RigidBodyState nominalBearing(41);
    diagnostic.clear();
    const bool nominalBuilt = CreateBearingSeatMate(
        store.definitions, 11, 41,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &nominalBore, &nominalBearing, command, diagnostic);
    Check(!nominalBuilt, "an undeclared seat is refused");
    Check(Contains(diagnostic, "E_FIT_LIMITS_UNDECLARED"), "the refusal names the undeclared code");
    Check(command.Mate == keptMate, "every refusal left the last good command in place");

    // Structural refusals do not reach the classifier at all.
    diagnostic.clear();
    const bool selfMate = CreateBearingSeatMate(
        store.definitions, 11, 11,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &boreState, &boreState, command, diagnostic);
    Check(!selfMate && Contains(diagnostic, "E_MISSING_PART_REFERENCE"),
          "an occurrence cannot build a seat with itself");
    diagnostic.clear();
    const bool noState = CreateBearingSeatMate(
        store.definitions, 11, 12,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        nullptr, &bearingState, command, diagnostic);
    Check(!noState && Contains(diagnostic, "E_MISSING_PART_REFERENCE"), "a missing body state is refused");
    diagnostic.clear();
    const bool zeroAxis = CreateBearingSeatMate(
        store.definitions, 11, 12,
        Eigen::Vector3d::Zero(), Eigen::Vector3d::Zero(),
        Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
        &boreState, &bearingState, command, diagnostic);
    Check(!zeroAxis && Contains(diagnostic, "E_MATE_PORT_REFERENCE"), "a zero axis is refused");
}

void TestManagerSnapGate() {
    std::printf("AttachmentManager snap gate\n");
    ClearSeatFitRegistry();
    Store store;
    Check(store.ok, "the synthetic store registers");

    AttachmentManager manager;
    BoltSpec spec;  // M10 x 1.5 x 30 mm default
    size_t placed = 0;

    // No seat registered: previous behaviour is unchanged.
    Check(!HasRegisteredSeatFit(99), "an unregistered occurrence has no seat verdict");
    Check(SeatSnapDecisionForInstance(99).eligibility == SeatSnapEligibility::Unchecked,
          "an unregistered occurrence reports Unchecked");
    const UUID freeBolt = manager.PlaceBolt(99, FaceOn(99), spec);
    Check(!freeBolt.IsNull(), "unregistered placement is not gated");
    placed = manager.GetBoltCount();
    Check(placed == 1, "the unregistered bolt was placed");

    // Record the interference seat for both occurrences.
    const SeatPairFit pressSeat = EvaluateSeatPair(store.definitions, 21, 22);
    Check(pressSeat.fit.fit == SeatFitKind::Interference, "the press seat is an interference fit");
    Check(RegisterSeatPairFit(pressSeat), "the press verdict is registered for both occurrences");
    Check(HasRegisteredSeatFit(21) && HasRegisteredSeatFit(22),
          "both occurrences of the seat carry the verdict");
    Check(SeatSnapDecisionForInstance(22).code == "E_FIT_INTERFERENCE",
          "the shaft occurrence reports the interference block");
    Check(Contains(SeatInspectorLineForInstance(21), "press 5.000 um to 25.000 um"),
          "the inspector line shows the press interval in micrometres");

    bool refused = false;
    std::string message;
    try {
        manager.PlaceBolt(22, FaceOn(22), spec);
    } catch (const std::invalid_argument& error) {
        refused = true;
        message = error.what();
    }
    Check(refused, "a bolt on a blocked seat is refused");
    Check(Contains(message, "E_SEAT_FIT_BLOCKED"), "the refusal names the seat gate");
    Check(Contains(message, "E_FIT_INTERFERENCE"), "the refusal repeats the fit reason code");
    Check(manager.GetBoltCount() == placed, "the refused placement left no partial bolt");

    // The placement preview is not offered for a blocked seat, so the snap
    // cannot be confirmed.
    manager.StartBoltPlacement(spec);
    manager.UpdatePlacementPreview(FaceOn(21), Geometry::Vector3(0.0f, 0.0f, 0.0f));
    Check(manager.ConfirmPlacement().IsNull(), "a blocked seat never confirms a snap");
    Check(manager.GetBoltCount() == placed, "the blocked preview placed nothing");
    manager.CancelPlacement();

    // Registering the clearance seat makes the same occurrence snappable.
    const SeatPairFit clearanceSeat = EvaluateSeatPair(store.definitions, 11, 12);
    Check(RegisterSeatPairFit(clearanceSeat), "the clearance verdict is registered");
    Check(SeatSnapDecisionForInstance(11).Allowed(), "the bore occurrence is now snap eligible");
    Check(Contains(SeatInspectorLineForInstance(12), "10.000 um to 50.000 um"),
          "the inspector reports 10..50 um for the clearance seat");
    manager.StartBoltPlacement(spec);
    manager.UpdatePlacementPreview(FaceOn(11), Geometry::Vector3(0.0f, 0.0f, 0.0f));
    const UUID snapped = manager.ConfirmPlacement();
    Check(!snapped.IsNull(), "the clearance seat confirms the snapped placement");
    Check(manager.GetBoltCount() == placed + 1, "the snapped bolt was placed once");
    const UUID placedBolt = manager.PlaceBolt(12, FaceOn(12), spec);
    Check(manager.GetBoltCount() == placed + 2, "the clearance seat accepts a second bolt");

    // RegisterSeatPairFit refuses a degenerate pair and keeps the last good state.
    SeatPairFit degenerate = clearanceSeat;
    degenerate.shaftInstanceId = degenerate.holeInstanceId;
    Check(!RegisterSeatPairFit(degenerate), "a seat cannot be registered for one occurrence twice");
    Check(SeatSnapDecisionForInstance(11).Allowed(), "the rejected registration kept the good verdict");

    Check(!placedBolt.IsNull(), "the placed bolt has a real identity");
    ClearSeatFitRegistry();
    Check(!HasRegisteredSeatFit(11), "the registry can be cleared for a new assembly");
}

}  // namespace

int main() {
    TestClearanceSeatBuildsTheMate();
    TestBlockedSeatKeepsThePreviousCommand();
    TestManagerSnapGate();

    std::printf("%d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
