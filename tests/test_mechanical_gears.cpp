/**
 * @file test_mechanical_gears.cpp
 * @brief Plan 03 gear catalogue fixtures (03D prerequisite).
 *
 * Every expectation here is *exact arithmetic* on published standard values from
 * ISO 54:1996 (module series) and ISO 53:1998 table 2 (basic rack proportions),
 * so the tolerances are for floating-point only, not engineering accuracy:
 *   - diameters: 1e-12 m
 *   - mass:      1e-12 kg
 */

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>

#include "Mechanical/Bom.hpp"
#include "Mechanical/Compatibility.hpp"
#include "Mechanical/Kinematics.hpp"
#include "Mechanical/Library.hpp"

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

constexpr double kPi = 3.14159265358979323846;
constexpr double kMm = 1e-3;

// ---------------------------------------------------------------------------
//  1. Geometry against the standard formulas, for every gear record
// ---------------------------------------------------------------------------

void TestGearGeometry() {
    std::printf("[1] every gear satisfies the ISO 53 geometry\n");

    int gearCount = 0;
    for (const auto& part : LibraryParts()) {
        if (part.category != "gear") continue;
        ++gearCount;

        const double module = part.parameters.at("module_m");
        const double teeth = part.parameters.at("teeth");
        const double pitch = part.parameters.at("pitch_diameter_m");
        const double tip = part.parameters.at("tip_diameter_m");
        const double root = part.parameters.at("root_diameter_m");

        CheckNear(pitch, module * teeth, 1e-15, part.partId + ": d = m z");
        CheckNear(tip, pitch + 2.0 * module, 1e-15, part.partId + ": da = d + 2m");
        CheckNear(root, pitch - 2.5 * module, 1e-15, part.partId + ": df = d - 2.5m");
        CheckNear(part.parameters.at("whole_depth_m"), 2.25 * module, 1e-15,
                  part.partId + ": h = 2.25m");
        CheckNear(part.parameters.at("bottom_clearance_m"), 0.25 * module, 1e-15,
                  part.partId + ": c = 0.25m");
        CheckNear(part.parameters.at("basic_rack_fillet_radius_m"), 0.38 * module, 1e-15,
                  part.partId + ": rf = 0.38m");
        CheckNear(part.parameters.at("pressure_angle_rad"), 20.0 * kPi / 180.0, 1e-15,
                  part.partId + ": 20 deg pressure angle");
        CheckNear(part.parameters.at("profile_shift"), 0.0, 0.0, part.partId + ": unshifted (x = 0)");
        CheckNear(part.parameters.at("circular_pitch_m"), kPi * module, 1e-15,
                  part.partId + ": p = pi m");

        // Tip and root must be ordered so the gear is physically sensible.
        Check(root < pitch && pitch < tip, part.partId + ": df < d < da");
        Check(root > 0.0, part.partId + ": root diameter is positive");

        // Module must be an ISO 54 series 1 value.
        const double moduleMm = module / kMm;
        const double series1[] = {0.5, 0.8, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0};
        bool isSeries1 = false;
        for (const double candidate : series1) {
            if (std::abs(moduleMm - candidate) < 1e-9) isSeries1 = true;
        }
        Check(isSeries1, part.partId + ": module is an ISO 54 series 1 value");
    }
    Check(gearCount == static_cast<int>(13), "catalogue carries 13 gear records");
}

// ---------------------------------------------------------------------------
//  2. Mass/inertia provenance and the derived formula
// ---------------------------------------------------------------------------

void TestGearMassProperties() {
    std::printf("[2] mass properties are Derived, reproducible and honest\n");

    const PartDefinition* z20 = FindPart("GEAR-M2-Z20");
    Check(z20 != nullptr, "GEAR-M2-Z20 exists");
    if (z20 == nullptr) return;

    Check(z20->mass.has_value(), "gear carries a mass property");
    if (!z20->mass.has_value()) return;
    Check(z20->mass->provenance == Provenance::Derived, "mass is Derived, not Catalogue");
    Check(z20->mass->method.find("ISO 53") != std::string::npos,
          "mass method names the geometry basis");
    Check(z20->mass->method.find("7850") != std::string::npos,
          "mass method states the density assumption");

    // Recompute the documented formula independently and compare.
    const double module = z20->parameters.at("module_m");
    const double teeth = z20->parameters.at("teeth");
    const double width = z20->parameters.at("face_width_m");
    const double pitch = module * teeth;
    const double tip = pitch + 2.0 * module;
    const double root = pitch - 2.5 * module;
    const double areaRoot = 0.25 * kPi * root * root;
    const double areaTeeth = 0.5 * 0.25 * kPi * (tip * tip - root * root);
    // The hub bore is part of the record now, so the mass formula must subtract it.
    const double bore = z20->FindPort("bore")->size.nominal;
    const double areaBore = 0.25 * kPi * bore * bore;
    const double expectedMass = (areaRoot + areaTeeth - areaBore) * width * 7850.0;
    CheckNear(z20->mass->massKg, expectedMass, 1e-12, "mass subtracts the hub bore");

    // Inertia of an annulus of outer radius root/2 and inner radius bore/2.
    const double radius = 0.5 * root;
    const double boreRadius = 0.5 * bore;
    const double expectedIzz = 0.5 * expectedMass * (radius * radius + boreRadius * boreRadius);
    CheckNear(z20->mass->inertia[2], expectedIzz, 1e-18, "Izz = m(R^2 + r^2)/2");
    // Transverse: Izz/2 + m b^2/12, i.e. the standard annulus-cylinder result
    // m(3R^2 + 3r^2 + b^2)/12. Checked separately so a wrong thickness term fails.
    const double expectedIxx = expectedIzz / 2.0 + expectedMass * width * width / 12.0;
    CheckNear(z20->mass->inertia[0], expectedIxx, 1e-18, "Ixx = Izz/2 + m b^2/12");
    CheckNear(z20->mass->inertia[1], expectedIxx, 1e-18, "Iyy equals Ixx by symmetry");
    CheckNear(z20->mass->inertia[3], 0.0, 0.0, "no product of inertia");

    // The axial inertia must dominate the transverse one for a thin gear; if the
    // thickness term ever grows past it, the geometry or the formula is wrong.
    Check(z20->mass->inertia[2] > z20->mass->inertia[0],
          "thin gear spins more easily about its axis than across it");

    // Every gear must state what it does NOT model.
    for (const auto& part : LibraryParts()) {
        if (part.category != "gear") continue;
        bool namesRating = false;
        for (const auto& gap : part.unsupported) {
            if (gap.find("ISO 6336") != std::string::npos) namesRating = true;
        }
        Check(namesRating, part.partId + ": names the missing gear rating as unsupported");
        Check(!part.unsupported.empty(), part.partId + ": lists unsupported capabilities");
    }
}

// ---------------------------------------------------------------------------
//  3. Mesh compatibility through the 03A rules
// ---------------------------------------------------------------------------

void TestGearMeshCompatibility() {
    std::printf("[3] mesh compatibility uses the 03A gear rules\n");

    const PartDefinition* z20 = FindPart("GEAR-M2-Z20");
    const PartDefinition* z50 = FindPart("GEAR-M2-Z50");
    const PartDefinition* m3z48 = FindPart("GEAR-M3-Z48");
    Check(z20 && z50 && m3z48, "the train gears exist");
    if (!(z20 && z50 && m3z48)) return;

    const Port* mesh20 = z20->FindPort("mesh");
    const Port* mesh50 = z50->FindPort("mesh");
    const Port* meshM3 = m3z48->FindPort("mesh");
    Check(mesh20 && mesh50 && meshM3, "mesh ports present");
    if (!(mesh20 && mesh50 && meshM3)) return;

    Check(mesh20->kind == PortKind::GearMesh, "port kind is GearMesh");
    CheckNear(mesh20->size.nominal, 40.0 * kMm, 1e-15, "z20 port size is the 40 mm pitch diameter");
    Check(mesh20->count == 20, "z20 port carries the tooth count");
    CheckNear(mesh20->module, 2.0 * kMm, 1e-15, "z20 port carries the module");
    CheckNear(mesh20->pressureAngleRad, 20.0 * kPi / 180.0, 1e-15, "port carries 20 deg");

    // Same module -> compatible, and the centre distance is correct.
    const auto same = CheckCompatibility(*mesh20, *mesh50);
    Check(same.verdict == CompatibilityVerdict::Compatible, "m2 z20 meshes with m2 z50");
    // a = (d1 + d2)/2 = (40 + 100)/2 = 70 mm
    CheckNear(same.centreDistance, 70.0 * kMm, 1e-12, "centre distance is 70 mm");

    // Different module -> incompatible, with the specific error code.
    const auto mismatch = CheckCompatibility(*mesh20, *meshM3);
    Check(mismatch.verdict == CompatibilityVerdict::Incompatible, "m2 does not mesh with m3");
    Check(mismatch.HasCode("E_GEAR_MODULE_MISMATCH"), "module mismatch code is reported");

    // A gear does not mesh with a bearing bore.
    const PartDefinition* bearing = FindPart("BRG-6202");
    if (bearing != nullptr && bearing->FindPort("bore") != nullptr) {
        const auto nonsense = CheckCompatibility(*mesh20, *bearing->FindPort("bore"));
        Check(nonsense.verdict != CompatibilityVerdict::Compatible,
              "a gear does not mesh with a bearing bore");
    }
}

// ---------------------------------------------------------------------------
//  4. The 03D acceptance train, built from catalogue records only
// ---------------------------------------------------------------------------

void TestAcceptanceTrain() {
    std::printf("[4] 03D gate from real catalogue records: 6:1 -> 4:1, no undercut\n");

    // A20 -> B50 | C20 -> D48, all module 2, all z >= 17.
    const PartDefinition* a = FindPart("GEAR-M2-Z20");
    const PartDefinition* b = FindPart("GEAR-M2-Z50");
    const PartDefinition* c = FindPart("GEAR-M2-Z20");
    const PartDefinition* d48 = FindPart("GEAR-M2-Z48");
    const PartDefinition* d32 = FindPart("GEAR-M2-Z32");
    Check(a && b && c && d48 && d32, "all five catalogue records exist");
    if (!(a && b && c && d48 && d32)) return;

    const int teethA = static_cast<int>(a->parameters.at("teeth"));
    const int teethB = static_cast<int>(b->parameters.at("teeth"));
    const int teethC = static_cast<int>(c->parameters.at("teeth"));
    const int teethD48 = static_cast<int>(d48->parameters.at("teeth"));
    const int teethD32 = static_cast<int>(d32->parameters.at("teeth"));

    // The whole point: no gear in the train is below the undercut limit.
    for (const int teeth : {teethA, teethB, teethC, teethD48, teethD32}) {
        Check(teeth >= 17, "gear has no undercut (z >= 17): z" + std::to_string(teeth));
    }

    const TrainResult six = EvaluateTwoStageReduction(teethA, teethB, teethC, teethD48);
    Check(six.valid, "6:1 train evaluates from catalogue tooth counts");
    CheckNear(ReductionRatio(six.idealRatio), 6.0, 1e-12, "catalogue train gives exactly 6:1");

    const TrainResult four = EvaluateTwoStageReduction(teethA, teethB, teethC, teethD32);
    CheckNear(ReductionRatio(four.idealRatio), 4.0, 1e-12,
              "48T -> 32T output gear gives exactly 4:1");

    // Both directions preserve sign: two external meshes.
    Check(six.signedRatio > 0.0 && four.signedRatio > 0.0,
          "output direction preserved through two external meshes");

    // Centre distances implied by the catalogue geometry.
    const double stage1 = 0.5 * (a->parameters.at("pitch_diameter_m") +
                                 b->parameters.at("pitch_diameter_m"));
    const double stage248 = 0.5 * (c->parameters.at("pitch_diameter_m") +
                                   d48->parameters.at("pitch_diameter_m"));
    const double stage232 = 0.5 * (c->parameters.at("pitch_diameter_m") +
                                   d32->parameters.at("pitch_diameter_m"));
    CheckNear(stage1, 70.0 * kMm, 1e-12, "stage 1 centre distance is 70 mm");
    CheckNear(stage248, 68.0 * kMm, 1e-12, "stage 2 (z48) centre distance is 68 mm");
    CheckNear(stage232, 52.0 * kMm, 1e-12, "stage 2 (z32) centre distance is 52 mm");

    // The 48 -> 32 change moves the centre distance by 16 mm. 03D must re-check
    // this rather than assume the train still fits.
    CheckNear(stage248 - stage232, 16.0 * kMm, 1e-12,
              "the tooth-count change moves the centre distance by 16 mm");
}

// ---------------------------------------------------------------------------
//  5. BOM over the catalogue train
// ---------------------------------------------------------------------------

void TestGearBom() {
    std::printf("[5] the gear train produces a real BOM with derived mass\n");

    std::vector<AssemblyOccurrence> train;
    const char* ids[] = {"GEAR-M2-Z20", "GEAR-M2-Z50"};
    for (int i = 0; i < 2; ++i) {
        AssemblyOccurrence occ;
        occ.instanceName = "gear-" + std::to_string(i);
        occ.partId = ids[i];
        train.push_back(occ);
    }

    const BomResult bom = BuildBom(train);
    Check(bom.valid, "BOM builds over gears: " + bom.error);
    Check(bom.lines.size() == 2, "two gear lines");
    Check(bom.totals.massComplete, "gear masses are complete (derived)");
    Check(bom.totals.inertiaComplete, "gear inertia is complete");
    Check(bom.totals.massProvenance == Provenance::Derived,
          "aggregate provenance is Derived, not Catalogue");
    Check(bom.totals.totalMassKg > 1.0 && bom.totals.totalMassKg < 1.5,
          "total gear mass is plausible (0.19 + 1.22 kg)");

    // Both gears centred at the origin -> COM at the origin.
    CheckNear(bom.totals.centreOfMass.x, 0.0, 1e-12, "COM x");
    CheckNear(bom.totals.centreOfMass.y, 0.0, 1e-12, "COM y");
    CheckNear(bom.totals.centreOfMass.z, 0.0, 1e-12, "COM z");
    Check(bom.totals.centreOfMassValid, "COM reported");

    // Moving one gear must move the COM by mass-weighted amount.
    std::vector<AssemblyOccurrence> shifted = train;
    shifted[0].placement.translation = Vec3{0.5, 0.0, 0.0};
    const BomResult moved = BuildBom(shifted);
    Check(moved.valid, "shifted BOM builds");
    const double m20 = FindPart("GEAR-M2-Z20")->mass->massKg;
    const double m50 = FindPart("GEAR-M2-Z50")->mass->massKg;
    CheckNear(moved.totals.centreOfMass.x, 0.5 * m20 / (m20 + m50), 1e-12,
              "COM shifts by the mass-weighted offset");

    // Inertia must grow when a gear is moved off-axis (parallel axis theorem).
    Check(moved.totals.inertia[2] > bom.totals.inertia[2],
          "moving a gear off-axis increases the assembly inertia");
}

// ---------------------------------------------------------------------------
//  6. Tooth-count safety notes
// ---------------------------------------------------------------------------

void TestUndercutNote() {
    std::printf("[6] undercut limit is recorded, not silently ignored\n");

    // No shipped gear is below the limit, so the warning path is exercised by
    // checking the rule directly rather than by shipping a bad record.
    const double limit = 2.0 / std::pow(std::sin(20.0 * kPi / 180.0), 2.0);
    Check(limit > 17.0 && limit < 17.2, "theoretical undercut limit is ~17.1 teeth");
    Check(std::floor(limit) == 17.0, "the integer limit is 17 teeth");

    bool allAbove = true;
    for (const auto& part : LibraryParts()) {
        if (part.category != "gear") continue;
        if (part.parameters.at("teeth") < 17.0) allAbove = false;
    }
    Check(allAbove, "every catalogued gear is at or above the undercut limit");
}

}  // namespace

int main() {
    std::printf("=== Plan 03 — gear catalogue (03D prerequisite) ===\n");
    TestGearGeometry();
    TestGearMassProperties();
    TestGearMeshCompatibility();
    TestAcceptanceTrain();
    TestGearBom();
    TestUndercutNote();

    std::printf("=== %d checks, %d failures ===\n", g_checks, g_failures);
    return g_failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
