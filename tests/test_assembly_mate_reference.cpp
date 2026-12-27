/**
 * @file test_assembly_mate_reference.cpp
 * @brief Assignment 17.001 — stable mate references through parametric edits.
 *
 * A mate record pins each side to an authored feature port by persisted
 * occurrence ID + feature ID + port ID. After a thickness edit the adapter
 * supplies regenerated candidates in the occurrence-local frame; the
 * resolver matches the authored feature first, reports ambiguous matches
 * instead of picking the nearest candidate, and keeps a deleted target
 * unresolved with the original record preserved.
 *
 * Build and run (AssemblyGraph.cpp includes the solver diagnostics header
 * since 24.001, so Eigen headers are needed for this translation unit):
 *   g++ -std=c++20 -Wall -Wextra -I src -I <eigen-include> \
 *       src/Assembly/AssemblyGraph.cpp src/Assembly/KinematicSolver.cpp \
 *       src/Data/SceneGraph.cpp tests/test_assembly_mate_reference.cpp \
 *       -o /tmp/test_assembly_mate_reference
 *   /tmp/test_assembly_mate_reference
 */

#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "Assembly/AssemblyGraph.hpp"

using namespace SZM;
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

bool Near(double a, double b, double tolerance = 1e-9) {
    return std::abs(a - b) <= tolerance;
}

SZM::Transform Translate(float x, float y, float z) {
    SZM::Transform t{};
    t.matrix[12] = x;
    t.matrix[13] = y;
    t.matrix[14] = z;
    return t;
}

RegeneratedPortCandidate Candidate(const std::string& occurrenceID,
                                   const std::string& featureID,
                                   const std::string& portID,
                                   double z,
                                   double diameter) {
    RegeneratedPortCandidate candidate;
    candidate.OccurrenceID = occurrenceID;
    candidate.FeatureID = featureID;
    candidate.PortID = portID;
    candidate.DatumID = "mid-4";
    candidate.FaceRef = featureID + "/wall";
    candidate.Origin = {0.050, 0.030, z};   // plate-local bore centre [m]
    candidate.Axis = {0.0, 0.0, 1.0};
    candidate.HasDiameter = true;
    candidate.Diameter = diameter;
    return candidate;
}

struct Fixture {
    std::shared_ptr<SZM::Entity> root = std::make_shared<SZM::Entity>("root");
    AssemblyGraphManager manager{root};

    Fixture() {
        manager.RecordStaticOccurrence("plate-1", "Plate", Translate(0.100f, 0.200f, 0.010f));
        manager.RecordStaticOccurrence("bolt-1", "Bolt", Translate(0.150f, 0.230f, 0.010f));
        manager.RecordStaticOccurrence("witness-1", "Witness", Translate(0.300f, 0.0f, 0.0f));

        MateReferenceRecord mate;
        mate.MateID = "hole-axis-1";
        mate.OccurrenceA = "plate-1";
        mate.OccurrenceB = "bolt-1";
        mate.HasReferenceA = true;
        mate.ReferenceA = {"plate-1", "bore-A", "axis", "mid-4", "", true, {0.0, 0.0, 1.0}, true, 0.009};
        mate.HasReferenceB = true;
        mate.ReferenceB = {"bolt-1", "", "axis", "", "", false, {0.0, 0.0, 1.0}, true, 0.008};
        manager.RegisterMateReference(mate);

        MateReferenceRecord legacy;
        legacy.MateID = "witness-pair";
        legacy.OccurrenceA = "bolt-1";
        legacy.OccurrenceB = "witness-1";
        manager.RegisterMateReference(legacy);

        SetPlateCandidates(0.003, 0.009);  // 6 mm plate, 9 mm bore
        RegeneratedPortCandidate bolt;
        bolt.OccurrenceID = "bolt-1";
        bolt.PortID = "axis";
        bolt.Origin = {0.0, 0.0, 0.0};
        bolt.Axis = {0.0, 0.0, 1.0};
        bolt.HasDiameter = true;
        bolt.Diameter = 0.008;
        manager.SetRegeneratedPortCandidates("bolt-1", {bolt});
    }

    void SetPlateCandidates(double centreZ, double diameter) {
        manager.SetRegeneratedPortCandidates(
            "plate-1", {Candidate("plate-1", "bore-A", "axis", centreZ, diameter),
                        Candidate("plate-1", "bore-A", "wall", centreZ, diameter)});
    }
};

void TestThicknessEditPreservesMateAndUpdatesWorld() {
    std::printf("Thickness edit preserves the hole-axis mate\n");
    Fixture fixture;

    const ResolvedMate before = fixture.manager.ResolveMateReference("hole-axis-1");
    Check(before.Status == MateReferenceStatus::Resolved, "the mate resolves before the edit");
    Check(before.SideA.HasCandidate, "the plate side carries regenerated evidence");
    Check(Near(before.SideA.WorldOrigin[0], 0.150, 1e-6) && Near(before.SideA.WorldOrigin[1], 0.230, 1e-6) &&
          Near(before.SideA.WorldOrigin[2], 0.013, 1e-6),
          "world bore centre is placement + local centre (z=3 mm local)");

    // Thickness 6 -> 8 mm: the adapter supplies the regenerated candidate
    // with the new centre. Order is also reversed to prove semantic matching.
    fixture.manager.SetRegeneratedPortCandidates(
        "plate-1", {Candidate("plate-1", "bore-A", "wall", 0.004, 0.009),
                    Candidate("plate-1", "bore-A", "axis", 0.004, 0.009)});

    const ResolvedMate after = fixture.manager.ResolveMateReference("hole-axis-1");
    Check(after.Status == MateReferenceStatus::Resolved, "the mate survives the thickness edit");
    Check(after.SideA.HasCandidate && Near(after.SideA.Candidate.Origin[2], 0.004),
          "the resolved evidence follows the regenerated centre (z=4 mm local)");
    Check(Near(after.SideA.WorldOrigin[2], 0.014, 1e-6), "the world location updates to z=14 mm");
    Check(!after.SideA.DiameterChanged, "the diameter did not change in a thickness edit");

    const MateReferenceRecord* stored = fixture.manager.FindMateReference("hole-axis-1");
    Check(stored && stored->ReferenceA.FeatureID == "bore-A" &&
          stored->ReferenceA.PortID == "axis" && stored->ReferenceA.DatumID == "mid-4",
          "the authored record is preserved verbatim (instance IDs survive)");

    // Diameter edit: the semantic feature still resolves, flagged as changed.
    fixture.SetPlateCandidates(0.004, 0.011);
    const ResolvedMate wider = fixture.manager.ResolveMateReference("hole-axis-1");
    Check(wider.Status == MateReferenceStatus::Resolved, "a diameter edit keeps the semantic mate");
    Check(wider.SideA.DiameterChanged, "the diameter change is reported on the resolved side");
}

void TestDeletedFeatureMarksOnlyDependentMate() {
    std::printf("Deleted hole marks only the dependent mate unresolved\n");
    Fixture fixture;

    // Delete the hole: no regenerated plate candidates at all.
    fixture.manager.SetRegeneratedPortCandidates("plate-1", {});
    const ResolvedMate deleted = fixture.manager.ResolveMateReference("hole-axis-1");
    Check(deleted.Status == MateReferenceStatus::Unresolved, "the dependent mate is unresolved");
    Check(deleted.Reason == "feature_deleted", "the reason names the deleted feature");
    Check(!deleted.SideA.HasCandidate, "no nearest candidate is attached for a deleted feature");

    const MateReferenceRecord* stored = fixture.manager.FindMateReference("hole-axis-1");
    Check(stored && stored->MateID == "hole-axis-1" &&
          stored->ReferenceA.FeatureID == "bore-A" && stored->ReferenceA.DatumID == "mid-4",
          "the original selection is preserved for explicit repair");

    const ResolvedMate unrelated = fixture.manager.ResolveMateReference("witness-pair");
    Check(unrelated.Status == MateReferenceStatus::LegacyValid && unrelated.IsValid(),
          "the unrelated legacy mate stays valid");

    // Undo: restoring the candidate restores the original resolution.
    fixture.SetPlateCandidates(0.003, 0.009);
    const ResolvedMate restored = fixture.manager.ResolveMateReference("hole-axis-1");
    Check(restored.Status == MateReferenceStatus::Resolved,
          "undo (a restored candidate) resolves the original reference again");
    Check(Near(restored.SideA.WorldOrigin[2], 0.013, 1e-6), "the restored world centre matches the original");
}

void TestAmbiguousEvidenceIsReportedNotPicked() {
    std::printf("Ambiguous evidence is reported, not picked\n");
    Fixture fixture;

    // A legacy wall reference (no feature ID) over two regenerated walls.
    MateReferenceRecord ambiguous;
    ambiguous.MateID = "tube-wall";
    ambiguous.OccurrenceA = "plate-1";
    ambiguous.OccurrenceB = "bolt-1";
    ambiguous.HasReferenceA = true;
    ambiguous.ReferenceA = {"plate-1", "", "wall", "", "", false, {0.0, 0.0, 1.0}, false, 0.0};
    fixture.manager.RegisterMateReference(ambiguous);

    RegeneratedPortCandidate inner = Candidate("plate-1", "", "wall", 0.003, 0.009);
    inner.FaceRef = "inner-wall";
    RegeneratedPortCandidate outer = Candidate("plate-1", "", "wall", 0.003, 0.020);
    outer.FaceRef = "outer-wall";
    fixture.manager.SetRegeneratedPortCandidates("plate-1", {inner, outer});

    const ResolvedMate resolved = fixture.manager.ResolveMateReference("tube-wall");
    Check(resolved.Status == MateReferenceStatus::Ambiguous, "two matching walls are ambiguous");
    Check(resolved.SideA.CandidateCount == 2 && !resolved.SideA.HasCandidate,
          "no wall is selected from an ambiguous pair");

    // The semantic mate still resolves by feature ID over the same candidates,
    // because "axis" filtering happens after the authored feature lookup.
    const ResolvedMate semantic = fixture.manager.ResolveMateReference("hole-axis-1");
    Check(semantic.Status == MateReferenceStatus::Unresolved,
          "without an axis candidate the semantic mate is unresolved, not nearest-matched");
}

void TestInvalidRecordsAreRefused() {
    std::printf("Invalid mate records are refused and the last good record survives\n");
    Fixture fixture;

    bool duplicate = false;
    try {
        MateReferenceRecord again;
        again.MateID = "hole-axis-1";
        again.OccurrenceA = "plate-1";
        again.OccurrenceB = "bolt-1";
        fixture.manager.RegisterMateReference(again);
    } catch (const std::runtime_error&) {
        duplicate = true;
    }
    Check(duplicate, "a duplicate mate ID is refused");

    bool zeroAxis = false;
    try {
        MateReferenceRecord bad;
        bad.MateID = "bad-axis";
        bad.OccurrenceA = "plate-1";
        bad.OccurrenceB = "bolt-1";
        bad.HasReferenceA = true;
        bad.ReferenceA = {"plate-1", "bore-A", "axis", "mid-4", "", true, {0.0, 0.0, 0.0}, false, 0.0};
        fixture.manager.RegisterMateReference(bad);
    } catch (const std::invalid_argument&) {
        zeroAxis = true;
    }
    Check(zeroAxis, "a zero expected axis is refused");
    Check(fixture.manager.FindMateReference("bad-axis") == nullptr,
          "the refused record was not stored");

    bool unknownOccurrence = false;
    try {
        fixture.manager.SetRegeneratedPortCandidates("no-such-occurrence", {});
    } catch (const std::runtime_error&) {
        unknownOccurrence = true;
    }
    Check(unknownOccurrence, "candidates for an unknown occurrence are refused");

    const ResolvedMate good = fixture.manager.ResolveMateReference("hole-axis-1");
    Check(good.Status == MateReferenceStatus::Resolved,
          "refusals left the last good mate resolution intact");
}

}  // namespace

int main() {
    TestThicknessEditPreservesMateAndUpdatesWorld();
    TestDeletedFeatureMarksOnlyDependentMate();
    TestAmbiguousEvidenceIsReportedNotPicked();
    TestInvalidRecordsAreRefused();

    std::printf("%d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
