/**
 * @file test_assembly_bearing_seat_fit.cpp
 * @brief Assignment 14.002 — classify a bearing-seat fit from signed limits.
 *
 * Every expected number below is hand-calculated from the authored limits and
 * written as an integer number of nanometres, so the comparisons are exact:
 * no tolerance is claimed or needed. The synthetic table is original SZM test
 * data; no standard fit class (H7/k6 and friends) is named or claimed, so no
 * licensed table is reproduced here.
 *
 * Build and run (header-only, no Eigen, no CMake configure):
 *   g++ -std=c++20 -Wall -Wextra -I src tests/test_assembly_bearing_seat_fit.cpp \
 *       -o /tmp/test_assembly_bearing_seat_fit
 *   /tmp/test_assembly_bearing_seat_fit
 */

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>

#include "Assembly/Definitions.hpp"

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

constexpr double kUm = 1.0e-6;  ///< one micrometre in the SI unit of a deviation

bool Contains(const std::string& text, const std::string& needle) {
    return text.find(needle) != std::string::npos;
}

// ---------------------------------------------------------------------------
// Synthetic limit table. All diameters share the 20.000 mm basic size.
// ---------------------------------------------------------------------------
struct TableRow {
    const char* name;
    SeatDiameter hole;
    SeatDiameter shaft;
    SeatFitKind expectedFit;
    std::int64_t expectedMinNm;
    std::int64_t expectedMaxNm;
    const char* expectedCode;  ///< nullptr when a plain clearance has no issue code
};

const TableRow kTable[] = {
    // Guaranteed clearance: bore 20.000–20.020, shaft 19.990–19.995.
    //   min = 20.000 − 19.995 = 0.005 mm   max = 20.020 − 19.990 = 0.030 mm
    {"guaranteed-clearance",
     SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
     SeatDiameter::Toleranced(0.020, -10 * kUm, -5 * kUm),
     SeatFitKind::Clearance, 5000, 30000, nullptr},
    // Acceptance check C2: the brief's own pair.
    //   min = 20.000 − 19.990 = 0.010 mm   max = 20.020 − 19.970 = 0.050 mm
    {"acceptance-clearance",
     SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
     SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm),
     SeatFitKind::Clearance, 10000, 50000, nullptr},
    // Guaranteed interference: bore 20.000–20.010, shaft 20.015–20.025.
    //   min = 20.000 − 20.025 = −0.025 mm   max = 20.010 − 20.015 = −0.005 mm
    {"guaranteed-interference",
     SeatDiameter::Toleranced(0.020, 0.0, 10 * kUm),
     SeatDiameter::Toleranced(0.020, 15 * kUm, 25 * kUm),
     SeatFitKind::Interference, -25000, -5000, "E_FIT_INTERFERENCE"},
    // Transition: bore 20.000–20.020, shaft 20.008–20.022.
    //   min = 20.000 − 20.022 = −0.022 mm   max = 20.020 − 20.008 = 0.012 mm
    {"transition",
     SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
     SeatDiameter::Toleranced(0.020, 8 * kUm, 22 * kUm),
     SeatFitKind::Transition, -22000, 12000, "W_FIT_TRANSITION"},
    // Zero endpoint on the clearance side: bore 20.020–20.030, shaft 20.000–20.020.
    //   min = 20.020 − 20.020 = 0   max = 20.030 − 20.000 = 0.030 mm
    {"zero-minimum-clearance",
     SeatDiameter::Toleranced(0.020, 20 * kUm, 30 * kUm),
     SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
     SeatFitKind::Clearance, 0, 30000, "W_FIT_ZERO_ENDPOINT"},
    // Zero endpoint on the interference side: bore 20.000–20.010, shaft 20.010–20.020.
    //   min = 20.000 − 20.020 = −0.020 mm   max = 20.010 − 20.010 = 0
    {"zero-maximum-clearance",
     SeatDiameter::Toleranced(0.020, 0.0, 10 * kUm),
     SeatDiameter::Toleranced(0.020, 10 * kUm, 20 * kUm),
     SeatFitKind::Interference, -20000, 0, "E_FIT_INTERFERENCE"},
    // The acceptance pair with the two members exchanged: the arithmetic
    // follows, and the answer must flip to interference.
    //   min = 19.970 − 20.020 = −0.050 mm   max = 19.990 − 20.000 = −0.010 mm
    {"swapped-members",
     SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm),
     SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
     SeatFitKind::Interference, -50000, -10000, "E_FIT_INTERFERENCE"},
    // Two exact design dimensions of the same size: line-to-line, not undeclared.
    {"exact-design-dimensions",
     SeatDiameter::Exact(0.020),
     SeatDiameter::Exact(0.020),
     SeatFitKind::Clearance, 0, 0, "W_FIT_ZERO_ENDPOINT"},
};

void TestSyntheticTable() {
    std::printf("Synthetic limit table (%zu rows)\n", sizeof(kTable) / sizeof(kTable[0]));
    for (const TableRow& row : kTable) {
        const SeatFitReport report = ClassifySeatFit(row.hole, row.shaft);
        const std::string label = std::string("[") + row.name + "] ";
        Check(!report.rejected, label + "a well-formed pair is not rejected");
        Check(report.definite, label + "the fit is decided");
        Check(report.fit == row.expectedFit,
              label + "fit is " + ToString(row.expectedFit) + " (observed " + ToString(report.fit) + ")");
        Check(report.minClearanceNm == row.expectedMinNm,
              label + "min clearance is " + std::to_string(row.expectedMinNm) + " nm (observed " +
                  std::to_string(report.minClearanceNm) + ")");
        Check(report.maxClearanceNm == row.expectedMaxNm,
              label + "max clearance is " + std::to_string(row.expectedMaxNm) + " nm (observed " +
                  std::to_string(report.maxClearanceNm) + ")");
        if (row.expectedCode != nullptr) {
            Check(report.HasCode(row.expectedCode),
                  label + "reason code " + row.expectedCode + " is present");
        }
        // The interval must never be inverted, whatever the class.
        Check(report.minClearanceNm <= report.maxClearanceNm, label + "interval is ordered");
    }
}

void TestAcceptanceClearanceInMicrometres() {
    std::printf("Acceptance pair in micrometres and SI\n");
    const SeatFitReport report = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm, "definition HSG-6202 rev 1"),
        SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm, "definition BRG-6202 rev 1"));

    // Display values are exact: 10000 nm / 1000 = 10 µm and 50000 nm / 1000 = 50 µm.
    Check(report.MinClearanceUm() == 10.0, "min clearance displays as 10.000 um");
    Check(report.MaxClearanceUm() == 50.0, "max clearance displays as 50.000 um");
    // SI stays authoritative: 10 µm is 1e-5 m, 50 µm is 5e-5 m.
    Check(std::abs(report.MinClearanceM() - 1.0e-5) < 1.0e-18, "min clearance is 1e-5 m internally");
    Check(std::abs(report.MaxClearanceM() - 5.0e-5) < 1.0e-18, "max clearance is 5e-5 m internally");
    Check(report.holeLimits.minNm == 20000000 && report.holeLimits.maxNm == 20020000,
          "bore endpoints land on 20.000 mm and 20.020 mm");
    Check(report.shaftLimits.minNm == 19970000 && report.shaftLimits.maxNm == 19990000,
          "shaft endpoints land on 19.970 mm and 19.990 mm");

    const std::string clearance = report.ClearanceText();
    Check(Contains(clearance, "10.000 um to 50.000 um"), "clearance text names 10.000..50.000 um");
    Check(Contains(clearance, "0.010000 mm to 0.050000 mm"), "clearance text keeps the mm equivalent");

    const std::string inspector = report.InspectorLine();
    Check(Contains(inspector, "clearance fit:"), "inspector line starts with the fit class");
    Check(Contains(inspector, "10.000 um to 50.000 um"), "inspector line shows micrometres");
    Check(Contains(inspector, "definition HSG-6202 rev 1"), "inspector line shows the bore source");
    Check(Contains(inspector, "definition BRG-6202 rev 1"), "inspector line shows the shaft source");

    const SeatSnapDecision snap = EvaluateSeatSnap(report);
    Check(snap.Allowed(), "a guaranteed clearance allows the snap");
    Check(snap.code == "N_FIT_CLEARANCE", "the snap decision carries the clearance code");
}

void TestSnapEligibility() {
    std::printf("Snap eligibility\n");
    const SeatFitReport clearance = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm));
    Check(EvaluateSeatSnap(clearance).eligibility == SeatSnapEligibility::Allowed,
          "clearance is snappable");

    const SeatFitReport interference = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 0.0, 10 * kUm),
        SeatDiameter::Toleranced(0.020, 15 * kUm, 25 * kUm));
    const SeatSnapDecision blocked = EvaluateSeatSnap(interference);
    Check(blocked.eligibility == SeatSnapEligibility::Blocked, "interference blocks the snap");
    Check(blocked.code == "E_FIT_INTERFERENCE", "the block names the interference code");
    Check(Contains(blocked.detail, "press"), "the block explains the press requirement");

    const SeatFitReport transition = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, 8 * kUm, 22 * kUm));
    Check(EvaluateSeatSnap(transition).eligibility == SeatSnapEligibility::NeedsConfirmation,
          "a transition fit needs confirmation under the default policy");
    SeatSnapPolicy accepting;
    accepting.acceptTransitionFit = true;
    const SeatSnapDecision accepted = EvaluateSeatSnap(transition, accepting);
    Check(accepted.eligibility == SeatSnapEligibility::Allowed,
          "a transition fit is allowed once the policy accepts it");
    Check(accepted.code == "N_FIT_TRANSITION_ACCEPTED", "the accepted transition keeps its code");

    const SeatFitReport zeroMinimum = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 20 * kUm, 30 * kUm),
        SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm));
    Check(EvaluateSeatSnap(zeroMinimum).eligibility == SeatSnapEligibility::NeedsConfirmation,
          "a zero minimum clearance needs confirmation");
    SeatSnapPolicy zeroAccepting;
    zeroAccepting.acceptZeroMinimumClearance = true;
    Check(EvaluateSeatSnap(zeroMinimum, zeroAccepting).eligibility == SeatSnapEligibility::Allowed,
          "a zero minimum clearance is allowed once the policy accepts it");
}

void TestUndeclaredIsNotExact() {
    std::printf("Undeclared limits versus exact design dimensions\n");
    const SeatFitReport undeclared =
        ClassifySeatFit(SeatDiameter::Undeclared(0.020), SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm));
    Check(!undeclared.rejected, "an undeclared bore is not a malformed input");
    Check(!undeclared.definite, "an undeclared bore leaves the fit undecided");
    Check(undeclared.fit == SeatFitKind::Undetermined, "the fit stays undetermined");
    Check(undeclared.HasCode("E_FIT_LIMITS_UNDECLARED"), "the undeclared code is reported");
    Check(undeclared.minClearanceNm == 0 && undeclared.maxClearanceNm == 0,
          "no clearance numbers are published for undeclared limits");
    Check(EvaluateSeatSnap(undeclared).eligibility == SeatSnapEligibility::Blocked,
          "undeclared limits block the snap");

    const SeatFitReport exactHole = ClassifySeatFit(SeatDiameter::Exact(0.020), SeatDiameter::Exact(0.020));
    Check(exactHole.definite, "two exact design dimensions still decide a fit");
    Check(!exactHole.HasCode("E_FIT_LIMITS_UNDECLARED"),
          "an exact design dimension is not reported as undeclared");
    Check(exactHole.HasCode("W_FIT_ZERO_ENDPOINT"), "the exact pair is line-to-line at both endpoints");

    const SeatFitReport exactVersusUndeclared =
        ClassifySeatFit(SeatDiameter::Exact(0.020), SeatDiameter::Undeclared(0.020));
    Check(exactVersusUndeclared.fit == SeatFitKind::Undetermined,
          "one exact side cannot rescue an undeclared side");

    SeatDiameter contradictory = SeatDiameter::Exact(0.020);
    contradictory.upperDeviationM = 5 * kUm;
    const SeatFitReport contradiction = ClassifySeatFit(contradictory, SeatDiameter::Exact(0.020));
    Check(contradiction.rejected, "an exact diameter carrying deviations is rejected");
    Check(contradiction.HasCode("E_FIT_LIMIT_DECLARATION"), "the contradiction names its code");
}

void TestInvalidLimitsAreRejected() {
    std::printf("Invalid limits are rejected\n");
    // Inverted (lower above upper): the acceptance check's explicit rejection.
    const SeatFitReport reversed = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 20 * kUm, 0.0),
        SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm));
    Check(reversed.rejected, "an inverted lower/upper limit is rejected");
    Check(reversed.fit == SeatFitKind::Undetermined, "a rejected pair publishes no fit class");
    Check(!reversed.definite, "a rejected pair is not definite");
    Check(reversed.HasCode("E_FIT_LIMIT_REVERSED"), "the rejection names the reversed limits");
    Check(reversed.minClearanceNm == 0 && reversed.maxClearanceNm == 0,
          "a rejected pair publishes no clearance numbers");
    Check(EvaluateSeatSnap(reversed).eligibility == SeatSnapEligibility::Blocked,
          "a rejected pair blocks the snap");

    // Reversed on the shaft side only.
    const SeatFitReport reversedShaft = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, -10 * kUm, -30 * kUm));
    Check(reversedShaft.rejected && reversedShaft.HasCode("E_FIT_LIMIT_REVERSED"),
          "a reversed shaft limit is rejected too");

    // Limits finer than the shared 1 nm grid cannot be represented exactly.
    const SeatFitReport tooFine = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, 0.0, 5.0e-10));
    Check(tooFine.rejected && tooFine.HasCode("E_FIT_LIMIT_RESOLUTION"),
          "a sub-nanometre limit is rejected instead of rounded");

    // One nanometre is representable and must be exact.
    const SeatFitReport oneNanometre = ClassifySeatFit(
        SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, -2.0e-9, -1.0e-9));
    Check(!oneNanometre.rejected, "a one-nanometre tolerance is accepted");
    // shaft limits 19.999998–19.999999 mm against bore 20.000–20.020 mm:
    //   min = 20.000000 − 19.999999 = 0.000001 mm = 1 nm
    //   max = 20.020000 − 19.999998 = 0.020002 mm = 20002 nm
    Check(oneNanometre.minClearanceNm == 1 && oneNanometre.maxClearanceNm == 20002,
          "nanometre limits subtract exactly (1 nm and 20002 nm)");

    // Non-finite and non-positive nominal values.
    const SeatFitReport notFinite = ClassifySeatFit(
        SeatDiameter::Toleranced(std::nan(""), 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm));
    Check(notFinite.rejected && notFinite.HasCode("E_FIT_LIMIT_NONFINITE"),
          "a non-finite nominal is rejected");
    const SeatFitReport zeroNominal = ClassifySeatFit(
        SeatDiameter::Toleranced(0.0, 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm));
    Check(zeroNominal.rejected && zeroNominal.HasCode("E_FIT_LIMIT_NOMINAL"),
          "a zero nominal is rejected");

    // Different basic sizes are not a fit at all, and are not silently counted.
    const SeatFitReport mismatch = ClassifySeatFit(
        SeatDiameter::Toleranced(0.025, 0.0, 20 * kUm),
        SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm));
    Check(!mismatch.rejected && !mismatch.definite, "a nominal mismatch is not classified");
    Check(mismatch.HasCode("E_FIT_SIZE_MISMATCH"), "the mismatch carries its own code");
    Check(!mismatch.HasCode("E_FIT_LIMITS_UNDECLARED"), "the mismatch is not an undeclared-limits case");
    Check(EvaluateSeatSnap(mismatch).code == "E_FIT_SIZE_MISMATCH",
          "the snap decision repeats the mismatch code");
}

// ---------------------------------------------------------------------------
// Definitions versus occurrences
// ---------------------------------------------------------------------------

struct SeatFixture {
    SeatDefinitionStore store;
    bool ok = false;

    SeatFixture() {
        std::string diagnostic;
        bool added = store.AddDefinition(
            {"HSG-6202", 1, "Housing bore 6202", SeatRole::HousingBore,
             SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm, "definition HSG-6202 rev 1")}, diagnostic);
        added = added && store.AddDefinition(
            {"BRG-6202", 1, "Bearing 6202 outer ring", SeatRole::BearingOuterRing,
             SeatDiameter::Toleranced(0.020, -30 * kUm, -10 * kUm, "definition BRG-6202 rev 1")}, diagnostic);
        // A second, unrelated seat on a 30 mm bearing.
        added = added && store.AddDefinition(
            {"HSG-6306", 1, "Housing bore 6306", SeatRole::HousingBore,
             SeatDiameter::Toleranced(0.030, 0.0, 21 * kUm, "definition HSG-6306 rev 1")}, diagnostic);
        added = added && store.AddDefinition(
            {"BRG-6306", 1, "Bearing 6306 outer ring", SeatRole::BearingOuterRing,
             SeatDiameter::Toleranced(0.030, -20 * kUm, -7 * kUm, "definition BRG-6306 rev 1")}, diagnostic);
        added = added && store.AddOccurrence({11, "occ-bore-6202", "HSG-6202", 1}, diagnostic);
        added = added && store.AddOccurrence({12, "occ-brg-6202", "BRG-6202", 1}, diagnostic);
        added = added && store.AddOccurrence({21, "occ-bore-6306", "HSG-6306", 1}, diagnostic);
        added = added && store.AddOccurrence({22, "occ-brg-6306", "BRG-6306", 1}, diagnostic);
        ok = added;
    }
};

void TestDefinitionsAndOccurrences() {
    std::printf("Definitions, occurrences and revision staleness\n");
    SeatFixture fixture;
    Check(fixture.ok, "the synthetic definition/occurrence fixture is registered");
    Check(fixture.store.DefinitionCount() == 4, "four definition revisions are stored");
    Check(fixture.store.OccurrenceCount() == 4, "four occurrences are placed");

    const SeatPairFit seat = EvaluateSeatPair(fixture.store, 11, 12);
    Check(!seat.fit.rejected && seat.fit.definite, "the 6202 seat fit is decided");
    Check(seat.fit.fit == SeatFitKind::Clearance, "the 6202 seat is a clearance fit");
    Check(seat.fit.minClearanceNm == 10000 && seat.fit.maxClearanceNm == 50000,
          "the 6202 seat reads 10..50 um from the definitions");
    Check(seat.fit.holeDefinitionId == "HSG-6202" && seat.fit.holeRevision == 1,
          "the report names the bore definition and revision it read");
    Check(seat.fit.shaftDefinitionId == "BRG-6202" && seat.fit.shaftRevision == 1,
          "the report names the shaft definition and revision it read");
    Check(Contains(seat.fit.InspectorLine(), "HSG-6202 rev 1"), "the inspector names the bore revision");
    Check(Contains(seat.fit.InspectorLine(), "BRG-6202 rev 1"), "the inspector names the shaft revision");
    Check(seat.snap.Allowed(), "the 6202 seat allows the snap");

    const SeatPairFit otherSeat = EvaluateSeatPair(fixture.store, 21, 22);
    Check(otherSeat.fit.fit == SeatFitKind::Clearance, "the 6306 seat is a clearance fit");
    Check(!SeatFitIsStale(fixture.store, seat.fit), "a fresh report is not stale");
    Check(!SeatFitIsStale(fixture.store, otherSeat.fit), "the unrelated seat is not stale");

    // One changed input: revise the 6202 housing bore limit. The occurrences
    // keep their pin, so only the report that read rev 1 is invalidated.
    std::string diagnostic;
    const bool revised = fixture.store.ReviseDefinition(
        "HSG-6202", SeatDiameter::Toleranced(0.020, 10 * kUm, 30 * kUm), diagnostic);
    Check(revised, "the housing bore definition is revised: " + diagnostic);
    Check(fixture.store.DefinitionCount() == 5, "the revision is a new definition record");
    const SeatPartDefinition* latest = fixture.store.FindLatest("HSG-6202");
    Check(latest != nullptr && latest->revision == 2, "the latest housing bore revision is 2");
    Check(fixture.store.FindOccurrence(11)->pinnedRevision == 1,
          "the placed occurrence keeps pinning revision 1");
    Check(SeatFitIsStale(fixture.store, seat.fit), "the 6202 report is invalidated by the revision");
    Check(!SeatFitIsStale(fixture.store, otherSeat.fit), "the 6306 report is untouched by the revision");

    const SeatPairFit repinned = EvaluateSeatPair(fixture.store, 11, 12);
    Check(repinned.fit.minClearanceNm == 10000 && repinned.fit.maxClearanceNm == 50000,
          "a re-evaluated pinned occurrence still reads the pinned revision");
    Check(repinned.fit.holeRevision == 1, "the re-evaluated report still records revision 1");

    // A newly placed occurrence can pin the new revision, and that fit differs.
    Check(fixture.store.AddOccurrence({13, "occ-bore-6202-rev2", "HSG-6202", 2}, diagnostic),
          "a new occurrence can pin revision 2: " + diagnostic);
    const SeatPairFit revisedSeat = EvaluateSeatPair(fixture.store, 13, 12);
    // bore 20.010–20.030 against shaft 19.970–19.990:
    //   min = 20.010 − 19.990 = 0.020 mm   max = 20.030 − 19.970 = 0.060 mm
    Check(revisedSeat.fit.minClearanceNm == 20000 && revisedSeat.fit.maxClearanceNm == 60000,
          "the revised limits move the interval to 20..60 um");
    Check(revisedSeat.fit.holeRevision == 2, "the new report records revision 2");
}

void TestDefinitionAndOccurrenceRefusals() {
    std::printf("Definition and occurrence refusals retain the last good state\n");
    SeatFixture fixture;
    if (!fixture.ok) {
        Check(false, "fixture must register before refusals are tested");
        return;
    }
    std::string diagnostic;
    const std::size_t definitionsBefore = fixture.store.DefinitionCount();
    const std::size_t occurrencesBefore = fixture.store.OccurrenceCount();

    Check(!fixture.store.AddDefinition(
              {"HSG-6202", 1, "duplicate", SeatRole::HousingBore,
               SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm)},
              diagnostic),
          "a duplicate definition revision is refused");
    Check(Contains(diagnostic, "E_SEAT_DEFINITION_DUPLICATE"), "the duplicate names its code");
    Check(fixture.store.DefinitionCount() == definitionsBefore, "the duplicate left the catalog unchanged");

    Check(!fixture.store.AddDefinition(
              {"HSG-6202", 3, "skipped", SeatRole::HousingBore,
               SeatDiameter::Toleranced(0.020, 0.0, 20 * kUm)},
              diagnostic),
          "a revision that skips ahead of the latest is refused");
    Check(Contains(diagnostic, "E_SEAT_DEFINITION_REVISION"), "the skipped revision names its code");

    Check(!fixture.store.AddOccurrence({31, "occ-unknown", "HSG-9999", 1}, diagnostic),
          "an occurrence pinning an unknown definition is refused");
    Check(Contains(diagnostic, "E_SEAT_DEFINITION_UNKNOWN"), "the unknown definition names its code");
    Check(!fixture.store.AddOccurrence({11, "occ-duplicate", "HSG-6202", 1}, diagnostic),
          "a duplicate instance id is refused");
    Check(fixture.store.OccurrenceCount() == occurrencesBefore,
          "refused occurrences left the placement list unchanged");

    const SeatPairFit unknown = EvaluateSeatPair(fixture.store, 11, 99);
    Check(unknown.fit.rejected, "an unplaced instance cannot form a seat");
    Check(unknown.fit.HasCode("E_SEAT_OCCURRENCE_UNKNOWN"), "the unknown occurrence names its code");
    Check(unknown.snap.eligibility == SeatSnapEligibility::Blocked, "the unknown occurrence blocks the snap");

    const SeatPairFit selfMate = EvaluateSeatPair(fixture.store, 11, 11);
    Check(selfMate.fit.rejected && selfMate.fit.HasCode("E_SEAT_SELF_MATE"),
          "an occurrence cannot mate with itself");

    const SeatPairFit wrongRoles = EvaluateSeatPair(fixture.store, 11, 21);
    Check(wrongRoles.fit.rejected && wrongRoles.fit.HasCode("E_SEAT_ROLE"),
          "two bores are refused as a seat");

    // The refusals above must not disturb the good seat that was already classified.
    const SeatPairFit good = EvaluateSeatPair(fixture.store, 11, 12);
    Check(good.fit.fit == SeatFitKind::Clearance && good.fit.minClearanceNm == 10000,
          "the valid seat still classifies after every refusal");
}

}  // namespace

int main() {
    TestSyntheticTable();
    TestAcceptanceClearanceInMicrometres();
    TestSnapEligibility();
    TestUndeclaredIsNotExact();
    TestInvalidLimitsAreRejected();
    TestDefinitionsAndOccurrences();
    TestDefinitionAndOccurrenceRefusals();

    std::printf("%d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
