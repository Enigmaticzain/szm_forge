/**
 * @file test_assembly_family_occurrence.cpp
 * @brief Assignment 13.001 — family definitions vs individual occurrences.
 *
 * The C++ assembly graph is the runtime owner of the same record the project
 * codec persists: one reusable family definition (identity, definition
 * revision, parameters with their source unit, material reference) and one
 * record per placed occurrence (persisted UUID, pinned revision, transform,
 * instance overrides).
 *
 * Every assertion below is a discrete comparison or an exact double equality:
 * the values are transcriptions, never derived numbers, so no tolerance is
 * claimed or needed. The mass of a fastener is deliberately unavailable in the
 * PR #19 library and therefore stays unavailable here too.
 *
 * Build and run (no CMake/Eigen needed for this translation unit):
 *   g++ -std=c++20 -Wall -Wextra -I src \
 *       src/Assembly/AssemblyGraph.cpp src/Data/SceneGraph.cpp \
 *       src/Mechanical/Library.cpp tests/test_assembly_family_occurrence.cpp \
 *       -o /tmp/test_assembly_family_occurrence
 *   /tmp/test_assembly_family_occurrence
 */

#include <cmath>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "Assembly/AssemblyGraph.hpp"
#include "Mechanical/Library.hpp"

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

constexpr const char* kBoltPartId = "FST-ISO4017-M8x30";
constexpr const char* kBoltLeft = "8f14e45f-ceaa-4c5c-9a1d-2f8e5b1c7a10";
constexpr const char* kBoltRight = "1b4e28ba-2fa1-4f2b-9a5b-6f0e3b7d9c21";

SZM::Transform Translate(float x, float y, float z) {
    SZM::Transform t{};
    t.matrix[12] = x;
    t.matrix[13] = y;
    t.matrix[14] = z;
    return t;
}

/// Adapt the PR #19 mechanical-library record to one family definition.
FamilyDefinition FamilyFromLibraryPart(const SZM::Mechanical::PartDefinition& part,
                                       const std::string& familyId) {
    FamilyDefinition family;
    family.FamilyID           = familyId;
    family.DefinitionRevision = 2;
    family.Name               = part.name;
    family.SourceKind         = "mechanical-library";
    family.SourceID           = part.partId;
    family.SourceRevision     = part.revision;
    family.SourceUnit         = "m";  // the C++ library stores SI metres
    family.Parameters.insert(part.parameters.begin(), part.parameters.end());
    family.MaterialID         = "";   // product class/material not modelled
    family.MaterialRevision   = 1;
    return family;
}

struct Fixture {
    std::shared_ptr<SZM::Entity> root = std::make_shared<SZM::Entity>("root");
    AssemblyGraphManager manager{root};
    std::shared_ptr<BasePart> part = std::make_shared<BasePart>();

    Fixture() {
        const auto* libraryPart = SZM::Mechanical::FindPart(kBoltPartId);
        if (!libraryPart) {
            Check(false, "PR #19 library must provide FST-ISO4017-M8x30");
            return;
        }
        part->PartID   = UUIDGenerator::Generate();
        part->PartName = libraryPart->name;
        // Mass stays 0/unavailable: the library record has no product class.
        manager.RegisterBasePart(part);

        FamilyDefinition family = FamilyFromLibraryPart(*libraryPart, kBoltPartId);
        family.BasePartUUID = part->PartID;
        manager.RegisterFamilyDefinition(family);
    }
};

void TestTwoOccurrencesShareOneDefinition() {
    Fixture fixture;
    auto left = fixture.manager.PlaceFamilyOccurrence(
        fixture.root, kBoltLeft, kBoltPartId, Translate(0.020f, 0.0f, 0.0f), "Bolt left");
    auto right = fixture.manager.PlaceFamilyOccurrence(
        fixture.root, kBoltRight, kBoltPartId, Translate(0.140f, 0.0f, 0.0f), "Bolt right");

    Check(left && right, "both occurrences are placed");
    Check(fixture.manager.OccurrenceCount(kBoltPartId) == 2, "one family, two occurrences");
    Check(left->GetUUID() != right->GetUUID(), "each occurrence owns a distinct runtime handle");
    Check(std::string(kBoltLeft) != std::string(kBoltRight), "each occurrence owns a distinct persisted ID");

    const auto* leftRecord = fixture.manager.FindOccurrence(kBoltLeft);
    const auto* rightRecord = fixture.manager.FindOccurrence(kBoltRight);
    Check(leftRecord && rightRecord, "both persisted occurrences are recorded");
    Check(leftRecord->DefinitionRevision == 2 && rightRecord->DefinitionRevision == 2,
          "both occurrences pin the same definition revision");
    Check(leftRecord->Transform.matrix[12] == 0.020f, "left pose preserved");
    Check(rightRecord->Transform.matrix[12] == 0.140f, "right pose preserved");

    // Handles are not persisted identities: a reopen creates new handles and
    // rebinds the same persisted occurrence IDs.
    const UUID newHandleLeft = UUIDGenerator::Generate();
    fixture.manager.RebindOccurrenceEntity(kBoltLeft, newHandleLeft);
    Check(fixture.manager.OccurrenceIDForEntity(newHandleLeft) == kBoltLeft,
          "rebound handle resolves to the persisted occurrence ID");
    Check(fixture.manager.OccurrenceIDForEntity(left->GetUUID()).empty(),
          "the replaced handle is no longer mapped");
    Check(fixture.manager.FindOccurrence(kBoltLeft)->DefinitionRevision == 2,
          "rebinding a handle does not change the pinned revision");
}

void TestResolutionAndPropagation() {
    Fixture fixture;
    fixture.manager.PlaceFamilyOccurrence(fixture.root, kBoltLeft, kBoltPartId,
                                          Translate(0.020f, 0.0f, 0.0f), "Bolt left");
    fixture.manager.PlaceFamilyOccurrence(fixture.root, kBoltRight, kBoltPartId,
                                          Translate(0.140f, 0.0f, 0.0f), "Bolt right");

    // Detach the right bolt's length: 40 mm authored in the library's metres.
    fixture.manager.SetOccurrenceParameterOverride(kBoltRight, "length_m", 0.040);
    MaterialOverride paint{};
    paint.IsActive = true;
    paint.RGBA[0] = 0.2f;
    fixture.manager.SetOccurrencePaint(kBoltRight, paint);
    // Material identity is detached separately: a different product class.
    fixture.manager.SetOccurrenceMaterialIdentityOverride(kBoltRight, "ISO4017-10.9");

    ResolvedOccurrence left = fixture.manager.ResolveOccurrence(kBoltLeft);
    ResolvedOccurrence right = fixture.manager.ResolveOccurrence(kBoltRight);
    Check(left.OverriddenParameters.empty(), "left bolt inherits every value");
    Check(right.OverriddenParameters == std::vector<std::string>{"length_m"},
          "right bolt overrides exactly one value");
    Check(left.EffectiveParameters.at("length_m") == 0.030, "left bolt keeps the family length");
    Check(right.EffectiveParameters.at("length_m") == 0.040, "right bolt keeps its own length");
    Check(left.EffectiveParameters.at("nominal_diameter_m") == right.EffectiveParameters.at("nominal_diameter_m"),
          "inherited values are identical across the two instances");
    Check(left.MaterialInherited, "the left bolt inherits the family material");
    Check(!right.MaterialInherited, "the right bolt detached its material identity");
    Check(right.MaterialID == "ISO4017-10.9", "the detached material identity is preserved");
    Check(left.MaterialID.empty(), "the family has no material assigned, so nothing is invented");

    // Change the parent: only inherited values move.
    FamilyEditResult edit = fixture.manager.ReviseFamilyParameter(kBoltPartId, "length_m", 0.035);
    Check(edit.DefinitionRevision == 3, "the definition revision advances exactly once");
    Check(edit.Propagated == std::vector<std::string>{kBoltLeft}, "only the inheriting occurrence changed");
    Check(edit.Detached == std::vector<std::string>{kBoltRight}, "the detached occurrence is reported separately");

    left = fixture.manager.ResolveOccurrence(kBoltLeft);
    right = fixture.manager.ResolveOccurrence(kBoltRight);
    Check(left.EffectiveParameters.at("length_m") == 0.035, "inherited length propagated to the parent value");
    Check(right.EffectiveParameters.at("length_m") == 0.040, "detached length survived the parent change");
    Check(left.DefinitionRevision == 3 && right.DefinitionRevision == 3,
          "both occurrences resolve to the current definition revision");
    Check(left.Transform.matrix[12] == 0.020f && right.Transform.matrix[12] == 0.140f,
          "family edits never move a pose");
    Check(fixture.manager.FindOccurrence(kBoltRight)->DefinitionRevision == 2,
          "the detached occurrence keeps its pinned revision");

    // Re-attach: the next edit reaches it again.
    fixture.manager.ClearOccurrenceParameterOverride(kBoltRight, "length_m");
    ResolvedOccurrence reattached = fixture.manager.ResolveOccurrence(kBoltRight);
    Check(reattached.EffectiveParameters.at("length_m") == 0.035, "re-attached value inherits again");
    Check(reattached.PreviewKey != right.PreviewKey, "the derived-preview key follows the effective content");
}

void TestUnknownFutureRevisionIsRefused() {
    Fixture fixture;
    fixture.manager.PlaceFamilyOccurrence(fixture.root, kBoltRight, kBoltPartId,
                                          Translate(0.0f, 0.0f, 0.0f), "Bolt right");
    // A newer build wrote revision 9; this build only knows revision 2.
    const_cast<FamilyOccurrenceRecord*>(fixture.manager.FindOccurrence(kBoltRight))
        ->DefinitionRevision = 9;

    bool threw = false;
    std::string occurrenceId;
    try {
        fixture.manager.ResolveOccurrence(kBoltRight);
    } catch (const UnsupportedFamilyRevision& error) {
        threw = true;
        occurrenceId = error.OccurrenceID;
        Check(error.CurrentRevision == 2, "the error reports this build's known revision");
    }
    Check(threw, "an unknown future family revision is refused");
    Check(occurrenceId == kBoltRight, "the refusal names the affected occurrence ID");
}

void TestStaticGeometryAndUnresolvedFamilies() {
    Fixture fixture;
    fixture.manager.RecordStaticOccurrence("legacy-plate", "Imported plate",
                                           Translate(0.0f, 0.0f, 0.0f));
    const auto* record = fixture.manager.FindOccurrence("legacy-plate");
    Check(record && record->HasStaticGeometry, "static geometry is preserved as an occurrence");
    Check(record->FamilyID.empty() && record->DefinitionRevision == 0,
          "no family is invented for a migrated row");
    const ResolvedOccurrence resolved = fixture.manager.ResolveOccurrence("legacy-plate");
    Check(resolved.EffectiveParameters.empty(), "an unresolved row resolves to no family values");

    bool threw = false;
    try {
        fixture.manager.PlaceFamilyOccurrence(fixture.root, "occ-unknown", "FAMILY-NOT-IN-THIS-BUILD",
                                              Translate(0.0f, 0.0f, 0.0f), "Unknown");
    } catch (const std::runtime_error&) {
        threw = true;
    }
    Check(threw, "placing an unregistered family is refused, not guessed");

    // Duplicate persisted IDs are refused: identity is unique.
    bool duplicate = false;
    try {
        fixture.manager.RecordStaticOccurrence("legacy-plate", "Imported plate",
                                               Translate(0.0f, 0.0f, 0.0f));
    } catch (const std::runtime_error&) {
        duplicate = true;
    }
    Check(duplicate, "a duplicate persisted occurrence ID is refused");
}

void TestInvalidFamilyRecordsAreRefused() {
    auto root = std::make_shared<SZM::Entity>("root");
    AssemblyGraphManager manager(root);

    FamilyDefinition family;
    family.FamilyID = "FST-TEST";
    family.SourceUnit = "inch";  // unsupported: refuse rather than rescale silently
    bool unitRefused = false;
    try {
        manager.RegisterFamilyDefinition(family);
    } catch (const std::invalid_argument&) {
        unitRefused = true;
    }
    Check(unitRefused, "an unsupported source unit is refused");

    FamilyDefinition noRevision;
    noRevision.FamilyID = "FST-TEST";
    noRevision.DefinitionRevision = 0;
    bool revisionRefused = false;
    try {
        manager.RegisterFamilyDefinition(noRevision);
    } catch (const std::invalid_argument&) {
        revisionRefused = true;
    }
    Check(revisionRefused, "definition revision 0 is refused");

    FamilyDefinition noPart;
    noPart.FamilyID = "FST-NO-PART";
    noPart.SourceUnit = "m";
    manager.RegisterFamilyDefinition(noPart);
    bool partRefused = false;
    try {
        manager.PlaceFamilyOccurrence(root, "occ-1", "FST-NO-PART", Translate(0, 0, 0), "x");
    } catch (const std::runtime_error&) {
        partRefused = true;
    }
    Check(partRefused, "a family without a registered BasePart cannot report a mass");
}

}  // namespace

int main() {
    TestTwoOccurrencesShareOneDefinition();
    TestResolutionAndPropagation();
    TestUnknownFutureRevisionIsRefused();
    TestStaticGeometryAndUnresolvedFamilies();
    TestInvalidFamilyRecordsAreRefused();

    std::printf("%d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
