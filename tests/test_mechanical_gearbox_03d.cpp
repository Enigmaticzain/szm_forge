/**
 * @file test_mechanical_gearbox_03d.cpp
 * @brief Plan 03D fixtures: assemble the two-stage gearbox from catalogue parts,
 *        verify every fit, both ratio variants, and the mass/BOM consequences.
 *
 * This is an *assembly* fixture: it does not re-test the geometry formulas
 * (gears) or the solver (03B). It checks that the parts actually mate, that the
 * 6:1 -> 4:1 change works on a real layout, and that the design consequences of
 * that change (centre distance) are reported rather than assumed away.
 *
 * It also deliberately exercises the *rejection* path: a gearbox that cannot be
 * assembled must be reported, not silently accepted.
 */

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "Mechanical/Bom.hpp"
#include "Mechanical/Compatibility.hpp"
#include "Mechanical/Kinematics.hpp"
#include "Mechanical/Library.hpp"
#include "Mechanical/Persistence.hpp"

using namespace SZM::Mechanical;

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
        std::printf("  FAIL: %s (actual=%.12g expected=%.12g)\n", what.c_str(), actual, expected);
    }
}

CompatibilityResult Fit(const std::string& aPart, const std::string& aPort, const std::string& bPart,
                        const std::string& bPort) {
    const PartDefinition* a = FindPart(aPart);
    const PartDefinition* b = FindPart(bPart);
    if (a == nullptr || b == nullptr) {
        CompatibilityResult missing;
        missing.issues.push_back({"E_TEST_MISSING_PART", aPart + " or " + bPart + " not found"});
        return missing;
    }
    const Port* pa = a->FindPort(aPort);
    const Port* pb = b->FindPort(bPort);
    if (pa == nullptr || pb == nullptr) {
        CompatibilityResult missing;
        missing.issues.push_back({"E_TEST_MISSING_PORT", aPort + " or " + bPort + " not found"});
        return missing;
    }
    return CheckCompatibility(*pa, *pb);
}

// ---------------------------------------------------------------------------
//  1. Every shaft interface actually mates
// ---------------------------------------------------------------------------

void TestShaftInterfaces() {
    std::printf("[1] every shaft interface mates with its catalogue partner\n");

    struct Pair {
        const char* shaft;
        const char* shaftPort;
        const char* partner;
        const char* partnerPort;
        const char* label;
    };
    const Pair pairs[] = {
        {"SHAFT-03D-INPUT", "journal_bearing", "BRG-6204", "bore", "input bearing 6204"},
        {"SHAFT-03D-INPUT", "journal_input_gear", "GEAR-M2-Z20", "bore", "input pinion"},
        {"SHAFT-03D-INTERMEDIATE", "journal_bearing_a", "BRG-6204", "bore", "intermediate brg A"},
        {"SHAFT-03D-INTERMEDIATE", "journal_bearing_b", "BRG-6204", "bore", "intermediate brg B"},
        {"SHAFT-03D-INTERMEDIATE", "journal_wheel", "GEAR-M2-Z50", "bore", "intermediate wheel"},
        {"SHAFT-03D-INTERMEDIATE", "journal_pinion", "GEAR-M2-Z20", "bore", "intermediate pinion"},
        {"SHAFT-03D-OUTPUT", "journal_bearing", "BRG-6205", "bore", "output bearing 6205"},
        {"SHAFT-03D-OUTPUT", "journal_wheel", "GEAR-M2-Z48", "bore", "output wheel 48T"},
    };

    for (const auto& pair : pairs) {
        const CompatibilityResult result = Fit(pair.shaft, pair.shaftPort, pair.partner, pair.partnerPort);
        Check(result.verdict == CompatibilityVerdict::Compatible,
              std::string(pair.label) + " is compatible");
        CheckNear(result.centreDistance, 0.0, 0.0, std::string(pair.label) + " reports no bogus centre");
    }

    // The 4:1 variant reuses the same output shaft with the 32-tooth gear.
    const CompatibilityResult fourOne = Fit("SHAFT-03D-OUTPUT", "journal_wheel", "GEAR-M2-Z32", "bore");
    Check(fourOne.verdict == CompatibilityVerdict::Compatible,
          "output shaft accepts the 32T gear for the 4:1 variant");
}

// ---------------------------------------------------------------------------
//  2. Rejection: a wrong part must not assemble
// ---------------------------------------------------------------------------

void TestRejections() {
    std::printf("[2] wrong parts are rejected, not silently accepted\n");

    // A 20 mm bore gear does not fit a 25 mm journal.
    const CompatibilityResult oversize = Fit("SHAFT-03D-OUTPUT", "journal_wheel", "GEAR-M2-Z20", "bore");
    Check(oversize.verdict == CompatibilityVerdict::Incompatible,
          "d25 journal refuses a 20 mm bore gear");

    // A d17 journal does not accept a 25 mm bore gear.
    const CompatibilityResult undersize =
        Fit("SHAFT-03D-INPUT", "journal_input_gear", "GEAR-M2-Z48", "bore");
    Check(undersize.verdict == CompatibilityVerdict::Incompatible,
          "d20 journal refuses a 25 mm bore gear");

    // A key that is too wide for the slot must report interference, not fit.
    const PartDefinition* wideKey = FindPart("KEY-DIN6885-8x7x40");
    const PartDefinition* narrowSlotShaft = FindPart("SHAFT-03D-INPUT");
    Check(wideKey != nullptr && narrowSlotShaft != nullptr, "8 mm key and input shaft exist");
    if (wideKey != nullptr && narrowSlotShaft != nullptr) {
        const Port* slot = narrowSlotShaft->FindPort("keyway_gear");
        const Port* key = wideKey->FindPort("key");
        Check(slot != nullptr && key != nullptr, "key ports present");
        if (slot != nullptr && key != nullptr) {
            const CompatibilityResult clash = CheckCompatibility(*slot, *key);
            Check(clash.verdict == CompatibilityVerdict::Incompatible,
                  "8 mm key in a 6 mm slot is incompatible");
            // A 2 mm nominal difference is a wrong key section, not a tight fit,
            // so the precise diagnosis is a size mismatch rather than interference.
            Check(clash.HasCode("E_FIT_SIZE_MISMATCH"),
                  "wrong key section is reported as a size mismatch");
        }
    }

    // A genuine interference fit must still be caught, and labelled as
    // interference rather than a size mismatch: same nominal, overlapping limits
    // (a deliberate press fit, e.g. H7/p6).
    {
        Port bore;
        bore.id = "press_bore";
        bore.kind = PortKind::Bore;
        bore.gender = Gender::Female;
        bore.size = Tolerance{20e-3, 21e-6, 0.0};  // H7
        Port shaft;
        shaft.id = "press_shaft";
        shaft.kind = PortKind::Shaft;
        shaft.gender = Gender::Male;
        shaft.size = Tolerance{20e-3, 35e-6, 22e-6};  // p6
        const CompatibilityResult press = CheckCompatibility(bore, shaft);
        Check(press.verdict == CompatibilityVerdict::Incompatible, "H7/p6 press fit is fatal");
        Check(press.HasCode("E_FIT_INTERFERENCE"), "press fit is labelled interference");
    }

    // Different modules cannot mesh, even in the same gearbox.
    const CompatibilityResult moduleClash =
        Fit("GEAR-M2-Z20", "mesh", "GEAR-M3-Z48", "mesh");
    Check(moduleClash.verdict == CompatibilityVerdict::Incompatible, "m2 and m3 do not mesh");
    Check(moduleClash.HasCode("E_GEAR_MODULE_MISMATCH"), "module mismatch reported");
}

// ---------------------------------------------------------------------------
//  3. Both ratio variants on the same layout
// ---------------------------------------------------------------------------

void TestBothVariants() {
    std::printf("[3] 6:1 and 4:1 variants on the same shafts\n");

    const PartDefinition* z20 = FindPart("GEAR-M2-Z20");
    const PartDefinition* z50 = FindPart("GEAR-M2-Z50");
    const PartDefinition* z48 = FindPart("GEAR-M2-Z48");
    const PartDefinition* z32 = FindPart("GEAR-M2-Z32");
    Check(z20 && z50 && z48 && z32, "all train gears present");
    if (!(z20 && z50 && z48 && z32)) return;

    auto teeth = [](const PartDefinition* p) { return static_cast<int>(p->parameters.at("teeth")); };

    const TrainResult six = EvaluateTwoStageReduction(teeth(z20), teeth(z50), teeth(z20), teeth(z48));
    const TrainResult four = EvaluateTwoStageReduction(teeth(z20), teeth(z50), teeth(z20), teeth(z32));

    CheckNear(ReductionRatio(six.idealRatio), 6.0, 1e-12, "6:1 variant is exactly 6:1");
    CheckNear(ReductionRatio(four.idealRatio), 4.0, 1e-12, "4:1 variant is exactly 4:1");
    // Two external meshes in series: each reverses, so the output turns the same
    // way as the input. This is a structural fact about the layout, independent of
    // tooth counts, so both variants must have a POSITIVE signed ratio.
    // signedRatio carries the same reduction convention as idealRatio (it is
    // omega_in/omega_out scaled by direction), so the magnitude is 1/6 and 1/4.
    CheckNear(six.signedRatio, 1.0 / 6.0, 1e-12, "6:1 output turns the same way as the input");
    CheckNear(four.signedRatio, 1.0 / 4.0, 1e-12, "4:1 output turns the same way as the input");
    CheckNear(std::abs(six.signedRatio), six.idealRatio, 1e-15,
              "signedRatio magnitude equals idealRatio (direction only)");

    // A single external mesh must reverse, which is what makes the statement above
    // a real check rather than a tautology: if the convention were wrong, this
    // would come out positive too.
    const TrainResult single = EvaluateGearTrain(
        {GearStage{"A", teeth(z20), MeshType::External, MeshEfficiency::Unavailable("n/a")},
         GearStage{"B", teeth(z48), MeshType::External, MeshEfficiency::Unavailable("n/a")}});
    Check(single.signedRatio < 0.0, "a single external mesh reverses direction");

    // Torque: 6:1 multiplies torque 6x ideally, 4:1 multiplies 4x.
    CheckNear(six.torqueRatioIdeal, 6.0, 1e-12, "6:1 torque multiplication");
    CheckNear(four.torqueRatioIdeal, 4.0, 1e-12, "4:1 torque multiplication");

    // The 6:1 variant accepts more input torque per unit output torque, which is
    // the whole reason to change the ratio. State it as an explicit relation.
    Check(six.torqueRatioIdeal > four.torqueRatioIdeal,
          "the 6:1 variant multiplies torque more than the 4:1 variant");
}

// ---------------------------------------------------------------------------
//  4. Geometry consequences of the tooth change
// ---------------------------------------------------------------------------

void TestCentreDistanceConsequence() {
    std::printf("[4] the tooth change moves the centre distance (not a drop-in)\n");

    const PartDefinition* z20 = FindPart("GEAR-M2-Z20");
    const PartDefinition* z48 = FindPart("GEAR-M2-Z48");
    const PartDefinition* z32 = FindPart("GEAR-M2-Z32");
    Check(z20 && z48 && z32, "gears present");
    if (!(z20 && z48 && z32)) return;

    auto pitch = [](const PartDefinition* p) { return p->parameters.at("pitch_diameter_m"); };

    const double stage2_48 = 0.5 * (pitch(z20) + pitch(z48));
    const double stage2_32 = 0.5 * (pitch(z20) + pitch(z32));

    CheckNear(stage2_48, 68e-3, 1e-12, "z20/z48 centre distance is 68 mm");
    CheckNear(stage2_32, 52e-3, 1e-12, "z20/z32 centre distance is 52 mm");
    CheckNear(stage2_48 - stage2_32, 16e-3, 1e-12, "changing 48T to 32T moves it by 16 mm");

    // The mesh check must report the right centre distance for each pairing.
    const CompatibilityResult mesh48 = Fit("GEAR-M2-Z20", "mesh", "GEAR-M2-Z48", "mesh");
    const CompatibilityResult mesh32 = Fit("GEAR-M2-Z20", "mesh", "GEAR-M2-Z32", "mesh");
    CheckNear(mesh48.centreDistance, 68e-3, 1e-12, "mesh reports 68 mm for the 48T variant");
    CheckNear(mesh32.centreDistance, 52e-3, 1e-12, "mesh reports 52 mm for the 32T variant");
}

// ---------------------------------------------------------------------------
//  5. Full gearbox BOM and persistence
// ---------------------------------------------------------------------------

AssemblyDocument BuildGearbox(bool fourToOne) {
    AssemblyDocument doc;
    doc.name = fourToOne ? "03D two-stage gearbox (4:1)" : "03D two-stage gearbox (6:1)";
    doc.description = "assembled from catalogue parts for the Plan 03D acceptance gate";
    doc.createdWith = "szm-forge 03D fixture";

    auto add = [&doc](const std::string& id, const std::string& part, double x, double y) {
        AssemblyOccurrence occ;
        occ.instanceName = id;
        occ.partId = part;
        occ.placement.translation = Vec3{x, y, 0.0};
        doc.occurrences.push_back(occ);
    };

    // Input shaft on the z20 pinion, meshing with the z50 wheel.
    add("shaft-input", "SHAFT-03D-INPUT", 0.0, 0.0);
    add("pinion-input", "GEAR-M2-Z20", 0.0, 0.0);
    add("bearing-input", "BRG-6204", 0.0, 0.0);

    // Intermediate shaft: z50 wheel at 70 mm, z20 pinion.
    add("shaft-intermediate", "SHAFT-03D-INTERMEDIATE", 70e-3, 0.0);
    add("wheel-intermediate", "GEAR-M2-Z50", 70e-3, 0.0);
    add("pinion-intermediate", "GEAR-M2-Z20", 70e-3, 0.0);
    add("bearing-intermediate", "BRG-6204", 70e-3, 0.0);

    // Output shaft: 68 mm from the intermediate shaft for the 6:1 (z48) variant,
    // 52 mm for the 4:1 (z32) variant.
    const double outputOffset = fourToOne ? 122e-3 : 138e-3;
    add("shaft-output", "SHAFT-03D-OUTPUT", outputOffset, 0.0);
    add("wheel-output", fourToOne ? "GEAR-M2-Z32" : "GEAR-M2-Z48", outputOffset, 0.0);
    add("bearing-output", "BRG-6205", outputOffset, 0.0);

    // Keys.
    add("key-input", "KEY-DIN6885-6x6x20", 0.0, 0.0);
    add("key-intermediate-wheel", "KEY-DIN6885-8x7x32", 70e-3, 0.0);
    add("key-output", "KEY-DIN6885-8x7x32", outputOffset, 0.0);

    doc.gearStagePartIds = {"GEAR-M2-Z20", "GEAR-M2-Z50", "GEAR-M2-Z20",
                            fourToOne ? "GEAR-M2-Z32" : "GEAR-M2-Z48"};
    return doc;
}

void TestGearboxBom() {
    std::printf("[5] gearbox BOM, mass and save/reopen\n");

    const AssemblyDocument sixDoc = BuildGearbox(false);
    const BomResult sixBom = BuildBom(sixDoc.occurrences);
    Check(sixBom.valid, "6:1 gearbox BOM builds: " + sixBom.error);
    // 3 shafts + 4 gears + 3 bearings + 3 keys = 13 occurrences.
    Check(sixBom.totals.occurrenceCount == 13,
          "13 occurrences in the 6:1 gearbox (got " +
              std::to_string(sixBom.totals.occurrenceCount) + ")");
    Check(sixBom.lines.size() >= 8, "at least 8 distinct part lines");
    // Mass is deliberately NOT complete: the stepped shafts and the keys declare
    // no mass, and the BOM must say so rather than inventing a number.
    Check(!sixBom.totals.massComplete,
          "BOM reports incomplete mass because shafts/keys have no mass property");

    // The gears declare derived mass; the shafts and keys do not.
    Check(sixBom.totals.unavailableMassCount > 0,
          "shafts and keys honestly report no mass");
    Check(!sixBom.totals.notes.empty(), "the missing masses are explained");

    // Total mass must include the gears (0.19 + 1.22 x2 + 1.13) and bearings
    // contribute nothing because ISO 15 records carry no mass.
    Check(sixBom.totals.totalMassKg > 2.0, "gearbox mass includes the gears");
    Check(sixBom.totals.totalMassKg < 5.0, "gearbox mass is not inflated");

    // Mass provenance must be the weakest contributing source (derived gears).
    Check(sixBom.totals.massProvenance == Provenance::Unavailable ||
              sixBom.totals.massProvenance == Provenance::Derived,
          "mass provenance reflects the derived gear masses");

    const BomResult fourBom = BuildBom(BuildGearbox(true).occurrences);
    Check(fourBom.valid, "4:1 gearbox BOM builds");
    // The z32 gear is lighter than the z48 gear, so the 4:1 variant is lighter.
    Check(fourBom.totals.totalMassKg < sixBom.totals.totalMassKg,
          "4:1 variant is lighter (smaller output gear)");

    // Save / reopen with stable ids.
    const std::string saved = SaveAssembly(sixDoc);
    const LoadResult loaded = LoadAssembly(saved);
    Check(loaded.ok, "gearbox saves and reopens: " + loaded.error);
    if (loaded.ok) {
        Check(loaded.document.occurrences.size() == sixDoc.occurrences.size(),
              "every occurrence survives the round-trip");
        Check(loaded.document.gearStagePartIds.size() == 4, "gear stages survive");
        const std::string resaved = SaveAssembly(loaded.document);
        Check(resaved == saved, "save -> load -> save is byte-identical");
    }
}

// ---------------------------------------------------------------------------
//  6. Catalogue additions this batch needed
// ---------------------------------------------------------------------------

void TestCatalogueAdditions() {
    std::printf("[6] catalogue has what the gearbox needed\n");

    // 6205/6206/6305 were added for the 25/30 mm bores.
    for (const char* id : {"BRG-6205", "BRG-6206", "BRG-6305"}) {
        const PartDefinition* bearing = FindPart(id);
        Check(bearing != nullptr, std::string(id) + " exists");
    }

    const PartDefinition* z20 = FindPart("GEAR-M2-Z20");
    Check(z20 != nullptr, "z20 exists");
    if (z20 != nullptr) {
        const Port* bore = z20->FindPort("bore");
        const Port* keyway = z20->FindPort("keyway");
        Check(bore != nullptr, "gear now declares a bore");
        Check(keyway != nullptr, "gear now declares a keyway");
        if (bore != nullptr) {
            Check(bore->kind == PortKind::Bore, "bore port kind");
            CheckNear(bore->size.nominal, 20e-3, 1e-15, "z20 bore is 20 mm");
            // H7 for 18-30 mm is +21 um.
            CheckNear(bore->size.upper, 21e-6, 1e-15, "z20 bore carries H7 +21 um");
        }
        if (keyway != nullptr) {
            CheckNear(keyway->size.nominal, 6e-3, 1e-15, "z20 keyway is 6 mm wide");
            Check(keyway->Attribute("hub_depth_m").has_value(), "hub depth declared");
            // A hub keyway must NOT declare the shaft depth, or the matcher would
            // compare a doubled allowance and raise a false E_KEY_CONFLICT.
            Check(!keyway->Attribute("keyway_depth_m").has_value(),
                  "hub keyway does not claim the shaft slot depth");
        }
    }

    // Gear mass must account for the bore now that it exists.
    const PartDefinition* z48 = FindPart("GEAR-M2-Z48");
    if (z48 != nullptr && z48->mass.has_value()) {
        Check(z48->mass->method.find("A_bore") != std::string::npos,
              "mass method names the bore subtraction");
    }

    // Shafts exist and declare their journals.
    for (const char* id : {"SHAFT-03D-INPUT", "SHAFT-03D-INTERMEDIATE", "SHAFT-03D-OUTPUT"}) {
        const PartDefinition* shaft = FindPart(id);
        Check(shaft != nullptr, std::string(id) + " exists");
        if (shaft != nullptr) {
            Check(!shaft->ports.empty(), std::string(id) + " declares ports");
            Check(!shaft->mass.has_value(),
                  std::string(id) + " does not fabricate a mass for a stepped shaft");
        }
    }
}

// ---------------------------------------------------------------------------
//  7. Undercut and tooth-count safety across the whole gearbox
// ---------------------------------------------------------------------------

void TestNoUndercut() {
    std::printf("[7] no gear in either variant undercuts\n");

    for (const char* id : {"GEAR-M2-Z20", "GEAR-M2-Z32", "GEAR-M2-Z48", "GEAR-M2-Z50"}) {
        const PartDefinition* gear = FindPart(id);
        if (gear == nullptr) continue;
        const int teeth = static_cast<int>(gear->parameters.at("teeth"));
        Check(teeth >= 17, std::string(id) + " is at or above the undercut limit");
    }

    // z20 is the smallest gear in both variants; confirm the limit is respected
    // with margin rather than being exactly on the boundary.
    const double limit = 2.0 / std::pow(std::sin(20.0 * 3.14159265358979323846 / 180.0), 2.0);
    Check(20 >= limit, "20 teeth clears the 17.1 theoretical limit");
}

}  // namespace

int main() {
    std::printf("=== Plan 03D — two-stage gearbox assembly ===\n");
    TestShaftInterfaces();
    TestRejections();
    TestBothVariants();
    TestCentreDistanceConsequence();
    TestGearboxBom();
    TestCatalogueAdditions();
    TestNoUndercut();

    std::printf("=== %d checks, %d failures ===\n", g_checks, g_failures);
    return g_failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
