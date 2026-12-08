/**
 * @file test_mechanical_library.cpp
 * @brief CTest fixtures for the Plan 03A mechanical component library.
 *
 * Every check below is either:
 *   - an exact discrete assertion (ids, verdict codes, enum strings), or
 *   - a numeric assertion with an explicitly justified tolerance.
 *
 * Catalogue dimensions are asserted exactly in SI (they are transcriptions of
 * integer / one-decimal millimetre values, converted once by the loader).
 * Derived geometry uses 1e-12 m relative tolerance; that is arithmetic
 * regression only and does NOT certify physical gear accuracy (see
 * VALIDATION_FRAMEWORK.md tolerance policy).
 */

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>

#include "Mechanical/Compatibility.hpp"
#include "Mechanical/Json.hpp"
#include "Mechanical/Library.hpp"
#include "Mechanical/Ports.hpp"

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

void CheckNear(double actual, double expected, double absTolerance, const std::string& what) {
    ++g_checks;
    const double diff = std::abs(actual - expected);
    if (!(diff <= absTolerance)) {
        ++g_failures;
        std::printf("  FAIL: %s (actual=%.12g expected=%.12g diff=%.3g > tol=%.3g)\n", what.c_str(),
                    actual, expected, diff, absTolerance);
    }
}

void CheckExactNear(double actual, double expected, const std::string& what) {
    // Catalogue transcription: exact in SI after a single /1000 conversion.
    CheckNear(actual, expected, 1e-12, what);
}

bool HasIssueCode(const std::vector<std::string>& issues, const std::string& needle) {
    for (const auto& issue : issues) {
        if (issue.find(needle) != std::string::npos) return true;
    }
    return false;
}

// ---------------------------------------------------------------------------
//  1. Catalogue transcription fixtures (independent of the library code path)
// ---------------------------------------------------------------------------

void TestBearingBoundaryDimensions() {
    std::printf("[1] ISO 15 bearing boundary dimensions\n");
    struct Expect {
        const char* id;
        double d, D, B;  // mm
    };
    const Expect expectations[] = {
        {"BRG-6000", 10, 26, 8}, {"BRG-6001", 12, 28, 8}, {"BRG-6002", 15, 32, 9},
        {"BRG-6003", 17, 35, 10}, {"BRG-6004", 20, 42, 12}, {"BRG-6200", 10, 30, 9},
        {"BRG-6201", 12, 32, 10}, {"BRG-6202", 15, 35, 11}, {"BRG-6203", 17, 40, 12},
        {"BRG-6204", 20, 47, 14}, {"BRG-6300", 10, 35, 11}, {"BRG-6301", 12, 37, 12},
        {"BRG-6302", 15, 42, 13}, {"BRG-6303", 17, 47, 14}, {"BRG-6304", 20, 52, 15},
    };
    for (const auto& exp : expectations) {
        const PartDefinition* part = FindPart(exp.id);
        Check(part != nullptr, std::string("part exists: ") + exp.id);
        if (part == nullptr) continue;
        CheckExactNear(part->parameters.at("bore_d_m"), exp.d * 1e-3,
                       std::string(exp.id) + " bore d");
        CheckExactNear(part->parameters.at("outside_D_m"), exp.D * 1e-3,
                       std::string(exp.id) + " outside D");
        CheckExactNear(part->parameters.at("width_B_m"), exp.B * 1e-3,
                       std::string(exp.id) + " width B");
        Check(part->standard == "ISO 15:2017", std::string(exp.id) + " cites ISO 15");
        Check(!part->mass.has_value(), std::string(exp.id) + " must not invent a mass");
    }
}

void TestFastenerDimensions() {
    std::printf("[2] ISO 4017 / ISO 4762 / ISO 273 fastener dimensions\n");
    const PartDefinition* bolt = FindPart("FST-ISO4017-M10x40");
    Check(bolt != nullptr, "ISO 4017 M10x40 exists");
    if (bolt != nullptr) {
        CheckExactNear(bolt->parameters.at("nominal_diameter_m"), 10e-3, "M10 nominal");
        CheckExactNear(bolt->parameters.at("pitch_m"), 1.5e-3, "M10 coarse pitch 1.5");
        CheckExactNear(bolt->parameters.at("head_across_flats_s_m"), 16e-3, "M10 s = 16");
        CheckExactNear(bolt->parameters.at("head_height_k_m"), 6.4e-3, "M10 k = 6.4");
        CheckExactNear(bolt->parameters.at("length_m"), 40e-3, "M10x40 length");
        const Port* pattern = bolt->FindPort("clearance_pattern");
        Check(pattern != nullptr, "M10 has a clearance pattern port");
        if (pattern != nullptr) {
            CheckExactNear(pattern->attributes.at("clearance_hole_m"), 11.0e-3,
                           "ISO 273 medium clearance hole M10 = 11.0 mm");
        }
    }
    const PartDefinition* cap = FindPart("FST-ISO4762-M8x30");
    Check(cap != nullptr, "ISO 4762 M8x30 exists");
    if (cap != nullptr) {
        CheckExactNear(cap->parameters.at("head_height_k_m"), 8e-3, "M8 SHCS k = 8 (k = d)");
        CheckExactNear(cap->parameters.at("socket_size_m"), 6e-3, "M8 SHCS socket 6 mm");
        CheckExactNear(cap->parameters.at("head_across_flats_s_m"), 13e-3,
                       "M8 SHCS head diameter dk = 13");
    }
    const PartDefinition* large = FindPart("FST-ISO4017-M20x60");
    Check(large != nullptr, "ISO 4017 M20x60 exists");
    if (large != nullptr) {
        const Port* pattern = large->FindPort("clearance_pattern");
        Check(pattern != nullptr && pattern->attributes.count("clearance_hole_m") == 1,
              "M20 pattern present");
        if (pattern != nullptr) {
            CheckExactNear(pattern->attributes.at("clearance_hole_m"), 22.0e-3,
                           "ISO 273 medium clearance hole M20 = 22.0 mm");
        }
    }
}

void TestKeySections() {
    std::printf("[3] DIN 6885-1 parallel key sections\n");
    const PartDefinition* key = FindPart("KEY-DIN6885-8x7x40");
    Check(key != nullptr, "8x7x40 key exists");
    if (key != nullptr) {
        CheckExactNear(key->parameters.at("width_b_m"), 8e-3, "key width b = 8");
        CheckExactNear(key->parameters.at("height_h_m"), 7e-3, "key height h = 7");
        CheckExactNear(key->parameters.at("shaft_depth_t1_m"), 4.0e-3, "shaft depth t1 = 4.0");
        CheckExactNear(key->parameters.at("hub_depth_t2_m"), 3.3e-3, "hub depth t2 = 3.3");
        CheckExactNear(key->parameters.at("shaft_range_min_m"), 22e-3, "band starts above 22");
        CheckExactNear(key->parameters.at("shaft_range_max_m"), 30e-3, "band ends at 30");
    }
    const PartDefinition* small = FindPart("KEY-DIN6885-5x5x32");
    Check(small != nullptr, "5x5x32 key exists");
    if (small != nullptr) {
        CheckExactNear(small->parameters.at("shaft_depth_t1_m"), 3.0e-3, "t1 = 3.0");
        CheckExactNear(small->parameters.at("hub_depth_t2_m"), 2.3e-3, "t2 = 2.3");
    }
}

void TestChainData() {
    std::printf("[4] ISO 606 roller chain data\n");
    const PartDefinition* chain = FindPart("CHN-ISO606-08B");
    Check(chain != nullptr, "08B exists");
    if (chain != nullptr) {
        CheckExactNear(chain->parameters.at("pitch_m"), 12.7e-3, "08B pitch 12.700");
        CheckExactNear(chain->parameters.at("roller_diameter_m"), 8.51e-3, "08B roller 8.51");
        CheckExactNear(chain->parameters.at("inner_width_m"), 7.75e-3, "08B inner width 7.75");
    }
    const PartDefinition* twelve = FindPart("CHN-ISO606-12B");
    Check(twelve != nullptr, "12B exists");
    if (twelve != nullptr) {
        CheckExactNear(twelve->parameters.at("pitch_m"), 19.05e-3, "12B pitch 19.050");
    }
}

// ---------------------------------------------------------------------------
//  5. ISO 286 fits
// ---------------------------------------------------------------------------

void TestIso286Fits() {
    std::printf("[5] ISO 286-2 fits\n");

    // 15 mm bore: H7 = +0.018/0, k6 shaft = +0.012/+0.001 -> transition.
    {
        Tolerance hole{15e-3, 18e-6, 0.0};
        Tolerance shaft{15e-3, 12e-6, 1e-6};
        const FitResult fit = ClassifyCylindricalFit(hole, shaft);
        Check(fit.fitClass == FitClass::Transition, "H7/k6 @15 -> transition");
        // min clearance = hole min (15.000) - shaft max (15.012) = -12 um
        CheckNear(fit.minClearance, -12e-6, 1e-15, "H7/k6 @15 min clearance = -12 um");
        // max clearance = hole max (15.018) - shaft min (15.001) = +17 um
        CheckNear(fit.maxClearance, 17e-6, 1e-15, "H7/k6 @15 max clearance = +17 um");
    }
    // 15 mm fits H7/h6 (h6 = 0/-0.011) -> clearance.
    {
        Tolerance hole{15e-3, 18e-6, 0.0};
        Tolerance shaft{15e-3, 0.0, -11e-6};
        const FitResult fit = ClassifyCylindricalFit(hole, shaft);
        Check(fit.fitClass == FitClass::Clearance, "H7/h6 @15 -> clearance");
        CheckNear(fit.minClearance, 0.0, 1e-15, "H7/h6 @15 min clearance = 0");
        CheckNear(fit.maxClearance, 29e-6, 1e-15, "H7/h6 @15 max clearance = 29 um");
    }
    // 15 mm H7/p6 (p6 = +0.029/+0.018) -> interference.
    {
        Tolerance hole{15e-3, 18e-6, 0.0};
        Tolerance shaft{15e-3, 29e-6, 18e-6};
        const FitResult fit = ClassifyCylindricalFit(hole, shaft);
        Check(fit.fitClass == FitClass::Interference, "H7/p6 @15 -> interference");
    }
    // Undeclared limits must not be guessed.
    {
        Tolerance hole{15e-3, 0.0, 0.0};
        Tolerance shaft{15e-3, 12e-6, 1e-6};
        const FitResult fit = ClassifyCylindricalFit(hole, shaft);
        Check(fit.fitClass == FitClass::Undetermined, "undeclared hole limits -> undetermined");
    }
}

// ---------------------------------------------------------------------------
//  6. Compatibility rules (incl. deliberate incompatibility reporting)
// ---------------------------------------------------------------------------

void TestShaftBoreCompatibility() {
    std::printf("[6] shaft/bore compatibility\n");
    const PartDefinition* bearing = FindPart("BRG-6202");
    Check(bearing != nullptr, "6202 present");
    if (bearing == nullptr) return;
    const Port* bore = bearing->FindPort("bore");
    Check(bore != nullptr, "6202 bore port");
    if (bore == nullptr) return;

    // Nominal 15 mm shaft, no declared limits -> Undetermined, not "OK".
    Port plainShaft;
    plainShaft.id = "shaft_15";
    plainShaft.kind = PortKind::Shaft;
    plainShaft.gender = Gender::Male;
    plainShaft.frame.axis = {0.0, 0.0, 1.0};
    plainShaft.size = Tolerance::Exact(15e-3);
    plainShaft.attributes["width_m"] = 11e-3;
    {
        const auto result = CheckCompatibility(*bore, plainShaft);
        Check(result.verdict == CompatibilityVerdict::Undetermined,
              "undeclared shaft limits -> undetermined verdict");
        Check(result.HasCode("E_FIT_LIMITS_UNDECLARED"), "reason code E_FIT_LIMITS_UNDECLARED");
    }
    // k6 shaft 15 mm against H7 bore -> Marginal transition (not accepted by default).
    Port k6Shaft = plainShaft;
    k6Shaft.size = {15e-3, 12e-6, 1e-6};
    k6Shaft.id = "shaft_15_k6";
    {
        const auto result = CheckCompatibility(*bore, k6Shaft);
        Check(result.verdict == CompatibilityVerdict::Marginal, "H7/k6 -> marginal by default");
        Check(result.HasCode("W_FIT_TRANSITION"), "transition warning code");
        CompatibilityOptions accept;
        accept.acceptTransitionFit = true;
        const auto accepted = CheckCompatibility(*bore, k6Shaft, accept);
        Check(accepted.verdict == CompatibilityVerdict::Compatible,
              "transition accepted by explicit policy");
    }
    // h6 shaft 15 mm -> clearance.
    Port h6Shaft = plainShaft;
    h6Shaft.size = {15e-3, 0.0, -11e-6};
    h6Shaft.id = "shaft_15_h6";
    {
        const auto result = CheckCompatibility(*bore, h6Shaft);
        Check(result.verdict == CompatibilityVerdict::Compatible, "H7/h6 -> compatible");
        CheckNear(result.minClearance, 0.0, 1e-15, "H7/h6 min clearance");
        CheckNear(result.maxClearance, 29e-6, 1e-15, "H7/h6 max clearance");
    }
    // A 17 mm shaft cannot enter a 15 mm bore -> interference with reason.
    Port oversized = plainShaft;
    oversized.size = Tolerance::Exact(17e-3);
    oversized.id = "shaft_17";
    {
        const auto result = CheckCompatibility(*bore, oversized);
        Check(result.verdict == CompatibilityVerdict::Incompatible, "17 mm shaft vs 15 mm bore");
        Check(result.HasCode("E_FIT_INTERFERENCE"), "interference reason code");
    }
    // Wrong port kind pairing is refused, never guessed.
    Port gearLike;
    gearLike.id = "g";
    gearLike.kind = PortKind::GearMesh;
    gearLike.module = 2e-3;
    gearLike.count = 24;
    gearLike.pressureAngleRad = 0.3490658503988659;  // 20 deg
    gearLike.size = Tolerance::Exact(48e-3);
    gearLike.frame.axis = {0.0, 0.0, 1.0};
    gearLike.attributes["face_width_m"] = 20e-3;
    {
        const auto result = CheckCompatibility(*bore, gearLike);
        Check(result.verdict == CompatibilityVerdict::Incompatible, "bore vs gear -> incompatible");
        Check(result.HasCode("E_PORT_KIND_MISMATCH"), "kind mismatch code");
    }
}

void TestGearMeshRules() {
    std::printf("[7] gear mesh rules (module/pressure angle/helix)\n");
    Port pinion;
    pinion.id = "pinion_24";
    pinion.kind = PortKind::GearMesh;
    pinion.module = 2e-3;
    pinion.count = 24;
    pinion.pressureAngleRad = 20.0 * 3.14159265358979323846 / 180.0;
    pinion.size = Tolerance::Exact(geometry::GearReferenceDiameter(pinion.module, pinion.count, 0.0));
    pinion.attributes["face_width_m"] = 20e-3;

    Port gear = pinion;
    gear.id = "gear_48";
    gear.count = 48;
    gear.size = Tolerance::Exact(geometry::GearReferenceDiameter(gear.module, gear.count, 0.0));

    {
        const auto result = CheckCompatibility(pinion, gear);
        Check(result.verdict == CompatibilityVerdict::Compatible, "m2 z24/z48 mesh compatible");
        // centre distance = m (z1 + z2) / 2 = 2 mm * 72 / 2 = 72 mm
        CheckNear(result.centreDistance, 72e-3, 1e-12, "centre distance 72 mm");
    }
    Port moduleMismatch = gear;
    moduleMismatch.module = 2.5e-3;
    {
        const auto result = CheckCompatibility(pinion, moduleMismatch);
        Check(result.verdict == CompatibilityVerdict::Incompatible, "module mismatch rejected");
        Check(result.HasCode("E_GEAR_MODULE_MISMATCH"), "module mismatch code");
    }
    Port angleMismatch = gear;
    angleMismatch.pressureAngleRad = 25.0 * 3.14159265358979323846 / 180.0;
    {
        const auto result = CheckCompatibility(pinion, angleMismatch);
        Check(result.HasCode("E_GEAR_PRESSURE_ANGLE_MISMATCH"), "pressure angle mismatch code");
    }
    Port helical = gear;
    helical.helixAngleRad = 15.0 * 3.14159265358979323846 / 180.0;
    {
        const auto result = CheckCompatibility(pinion, helical);
        Check(result.verdict == CompatibilityVerdict::Incompatible, "spur vs helical rejected");
        Check(result.HasCode("E_GEAR_HELIX_MISMATCH"), "spur/helical mix code");
    }
    Port helicalPair = helical;
    helicalPair.id = "gear_48_helical";
    {
        const auto result = CheckCompatibility(helical, helicalPair);
        Check(result.verdict == CompatibilityVerdict::Compatible,
              "equal helix angles mesh (parallel-shaft helical pair)");
    }
}

void TestKeyKeywayAndChain() {
    std::printf("[8] key/keyway and chain/sprocket compatibility\n");

    // A fit only exists within one nominal size. Both members of an ISO 286 fit
    // share a nominal and differ only in deviations, so a nominal difference means
    // the parts are simply different sizes -- even when the tolerances overlap.
    {
        Port bore;
        bore.id = "si_bore";
        bore.kind = PortKind::Bore;
        bore.gender = Gender::Female;
        bore.size = Tolerance{25e-3, 21e-6, 0.0};  // H7 on 25
        Port shaft;
        shaft.id = "si_shaft";
        shaft.kind = PortKind::Shaft;
        shaft.gender = Gender::Male;
        shaft.size = Tolerance{20e-3, 0.0, -13e-6};  // h6 on 20 -- wrong size
        const auto wrong = CheckCompatibility(bore, shaft);
        Check(wrong.verdict == CompatibilityVerdict::Incompatible,
              "d20 shaft in a d25 bore is rejected, not called a clearance fit");
        Check(wrong.HasCode("E_FIT_SIZE_MISMATCH"), "wrong nominal reported as size mismatch");
        Check(!wrong.HasCode("E_FIT_INTERFERENCE"), "wrong nominal is not mislabelled interference");

        // Matching nominals with the same deviations must still pass, so the guard
        // cannot be satisfying the check by rejecting everything.
        shaft.size = Tolerance{25e-3, 0.0, -13e-6};
        const auto right = CheckCompatibility(bore, shaft);
        Check(right.verdict != CompatibilityVerdict::Incompatible,
              "matching nominals still classify as a fit");
    }

    Port key;
    key.id = "key";
    key.kind = PortKind::Key;
    key.size = Tolerance::Exact(8e-3);
    key.attributes["height_m"] = 7e-3;

    Port keyway;
    keyway.id = "keyway";
    keyway.kind = PortKind::Keyway;
    keyway.size = Tolerance::Exact(8e-3);  // width only -> width fit undetermined
    keyway.attributes["height_m"] = 7e-3;
    keyway.attributes["keyway_depth_m"] = 4.0e-3;
    keyway.attributes["hub_depth_m"] = 3.3e-3;
    {
        const auto result = CheckCompatibility(key, keyway);
        // 4.0 + 3.3 = 7.3 > 7.0: key fits with 0.3 mm top clearance.
        Check(!result.HasCode("E_KEY_CONFLICT"), "7 mm key fits 7.3 mm combined depth");
        Check(result.verdict == CompatibilityVerdict::Undetermined,
              "undeclared width limits stay undetermined");
    }
    Port shallow = keyway;
    shallow.attributes["keyway_depth_m"] = 3.0e-3;
    shallow.attributes["hub_depth_m"] = 2.3e-3;  // 5.3 < 7 -> conflict
    {
        const auto result = CheckCompatibility(key, shallow);
        Check(result.verdict == CompatibilityVerdict::Incompatible, "conflicting key depth");
        Check(result.HasCode("E_KEY_CONFLICT"), "key conflict code");
    }

    const PartDefinition* chain = FindPart("CHN-ISO606-08B");
    Check(chain != nullptr, "08B chain present");
    if (chain != nullptr) {
        Port sprocket;
        sprocket.id = "sprocket_18";
        sprocket.kind = PortKind::Sprocket;
        sprocket.count = 18;
        sprocket.size = Tolerance::Exact(geometry::SprocketPitchDiameter(12.7e-3, 18));
        sprocket.attributes["chain_pitch_m"] = 12.7e-3;
        sprocket.attributes["roller_diameter_m"] = 8.51e-3;
        const auto result = CheckCompatibility(sprocket, chain->ports.front());
        Check(result.verdict == CompatibilityVerdict::Compatible, "08B chain on 08B sprocket");

        sprocket.attributes["chain_pitch_m"] = 15.875e-3;
        const auto wrongPitch = CheckCompatibility(sprocket, chain->ports.front());
        Check(wrongPitch.verdict == CompatibilityVerdict::Incompatible, "10B pitch rejected");
        Check(wrongPitch.HasCode("E_CHAIN_PITCH_MISMATCH"), "chain pitch mismatch code");
    }
}

void TestBoltPatternToThread() {
    std::printf("[9] bolt-pattern to fastener compatibility\n");
    const PartDefinition* bolt = FindPart("FST-ISO4017-M8x25");
    Check(bolt != nullptr, "ISO 4017 M8x25 present");
    if (bolt == nullptr) return;
    const Port* thread = bolt->FindPort("thread");
    Check(thread != nullptr, "fastener thread port");
    if (thread == nullptr) return;

    Port pattern;
    pattern.id = "flange_pattern";
    pattern.kind = PortKind::BoltPattern;
    pattern.count = 4;
    pattern.size = Tolerance::Exact(8e-3);
    pattern.attributes["clearance_hole_m"] = 9.0e-3;
    pattern.attributes["pitch_m"] = 1.25e-3;
    {
        const auto result = CheckCompatibility(pattern, *thread);
        Check(result.verdict == CompatibilityVerdict::Compatible, "M8 bolt in 9 mm hole");
    }
    pattern.attributes["clearance_hole_m"] = 8.0e-3;
    {
        const auto result = CheckCompatibility(pattern, *thread);
        Check(result.verdict == CompatibilityVerdict::Incompatible, "8 mm hole rejects M8");
        Check(result.HasCode("E_CLEARANCE_HOLE_TOO_SMALL"), "clearance hole code");
    }
    pattern.size = Tolerance::Exact(10e-3);
    pattern.attributes["clearance_hole_m"] = 11e-3;
    {
        const auto result = CheckCompatibility(pattern, *thread);
        Check(result.verdict == CompatibilityVerdict::Incompatible, "M10 pattern vs M8 bolt");
        Check(result.HasCode("E_FASTENER_SIZE_MISMATCH"), "fastener size code");
    }
}

// ---------------------------------------------------------------------------
//  10. Derived geometry fixtures
// ---------------------------------------------------------------------------

void TestDerivedGeometry() {
    std::printf("[10] derived geometry\n");
    constexpr double kPI = 3.14159265358979323846;
    // m = 2 mm, z = 24, s = 48 mm
    CheckNear(geometry::GearReferenceDiameter(2e-3, 24, 0.0), 48e-3, 1e-12, "m2 z24 -> d 48 mm");
    // m = 2 mm, z = 48 -> 96 mm; centre distance with 24T pinion = 72 mm
    CheckNear(geometry::GearCentreDistance(2e-3, 24, 48), 72e-3, 1e-12, "z24/z48 c = 72 mm");
    // tip d = d + 2m -> 52 mm; root d = d - 2.5m -> 43 mm
    CheckNear(geometry::GearTipDiameter(2e-3, 24, 0.0), 52e-3, 1e-12, "tip diameter 52 mm");
    CheckNear(geometry::GearRootDiameter(2e-3, 24, 0.0), 43e-3, 1e-12, "root diameter 43 mm");
    // base diameter at 20 deg: 48 cos20 = 45.1052375... mm
    const double base = geometry::GearBaseDiameter(48e-3, 20.0 * kPI / 180.0);
    CheckNear(base, 48e-3 * std::cos(20.0 * kPI / 180.0), 1e-15, "base diameter at 20 deg");
    // helical transverse module: m_t = m_n / cos(beta)
    CheckNear(geometry::GearTransverseModule(2e-3, 30.0 * kPI / 180.0), 2e-3 / std::cos(kPI / 6.0),
              1e-18, "transverse module beta 30");
    // 08B sprocket 18T: d = p / sin(pi/z)
    CheckNear(geometry::SprocketPitchDiameter(12.7e-3, 18),
              12.7e-3 / std::sin(kPI / 18.0), 1e-15, "18T 08B sprocket pitch diameter");
    // Cylinder mass: r 10 mm, h 20 mm, steel 7850 kg/m3 -> pi*1e-4*0.02*7850
    const auto cylinder = geometry::SolidCylinder(10e-3, 20e-3, 7850.0);
    CheckNear(cylinder.massKg, kPI * 1e-4 * 0.02 * 7850.0, 1e-12, "steel cylinder mass");
    // Solid cylinder: Izz = 1/2 m r^2 about the symmetry axis (NOT the
    // perpendicular-axis theorem, which applies to laminas only).
    CheckNear(cylinder.inertia[2], 0.5 * cylinder.massKg * 10e-3 * 10e-3, 1e-18,
              "solid cylinder Izz = m r^2 / 2");
    // ... and Ixx = Iyy = m (3 r^2 + h^2) / 12.
    CheckNear(cylinder.inertia[0],
              cylinder.massKg * (3.0 * 1e-4 + 4e-4) / 12.0, 1e-18,
              "solid cylinder Ixx = m (3r^2 + h^2) / 12");
}

// ---------------------------------------------------------------------------
//  11. Contract validation, source traceability and JSON
// ---------------------------------------------------------------------------

void TestLibraryIntegrity() {
    std::printf("[11] library integrity and traceability\n");
    const auto issues = ValidateLibrary();
    for (const auto& issue : issues) std::printf("  library issue: %s\n", issue.c_str());
    Check(issues.empty(), "ValidateLibrary() returns no issues");

    Check(LibraryParts().size() >= 60, "library ships at least 60 records");
    Check(LibrarySources().count("ISO15-2017") == 1, "ISO 15 source present");
    Check(LibrarySources().count("DIN6885-1") == 1, "DIN 6885-1 source present");
    for (const auto& [key, source] : LibrarySources()) {
        Check(!source.title.empty() && !source.checkedDate.empty(),
              "source '" + key + "' carries a title and a check date");
    }
    // Every record must cite a source that actually exists in the source table.
    // This used to be a hardcoded allow-list, which silently rejected every new
    // standard added to the library; a lookup cannot drift that way.
    for (const auto& part : LibraryParts()) {
        Check(LibrarySources().count(part.sourceKey) == 1,
              part.partId + " cites a known source ('" + part.sourceKey + "')");
        Check(!part.unsupported.empty(), part.partId + " lists unsupported fields");
    }

    // An un-cited part must fail validation (provenance gate).
    PartDefinition orphan;
    orphan.partId = "ORPHAN-1";
    orphan.name = "Orphan";
    orphan.standard = "none";
    orphan.sourceKey = "";
    Port p;
    p.id = "k";
    p.kind = PortKind::Key;
    p.gender = Gender::Male;
    p.size = Tolerance::Exact(5e-3);
    p.attributes["height_m"] = 5e-3;
    p.frame.axis = {0, 1, 0};
    orphan.ports = {p};
    const auto orphanIssues = ValidatePart(orphan, LibrarySources());
    Check(HasIssueCode(orphanIssues, "E_PART_SOURCE_EMPTY"), "uncited part is rejected");

    // JSON must round-trip the essential identity and units.
    const auto catalogue = json_io::CatalogueToJson();
    Check(catalogue["schema"] == "1.0.0", "schema version");
    Check(catalogue["unitSystem"] == "SI", "unit system is SI");
    Check(catalogue["parts"].size() == LibraryParts().size(), "all parts serialised");
    Check(catalogue["sources"].is_array() && !catalogue["sources"].empty(), "sources serialised");
    const auto* bearing = FindPart("BRG-6202");
    if (bearing != nullptr) {
        const auto payload = json_io::ToJson(*bearing);
        Check(payload["partId"] == "BRG-6202", "bearing id serialised");
        CheckNear(payload["parameters"]["bore_d_m"].get<double>(), 15e-3, 1e-15,
                  "bore serialised in metres");
        Check(payload["ports"].size() == 2, "bearing has bore + outer serialised");
        Check(payload["mass"].is_null(), "bearing mass stays null (Unavailable)");
    }
    // Compatibility payload is machine readable.
    const auto compat = json_io::CatalogueToJson();
    Check(compat["categories"].size() >= 4, "categories serialised");
}

}  // namespace

int main(int argc, char** argv) {
    // Machine-readable mode for the Python parity test:
    //   test_mechanical_library --emit-json
    if (argc > 1 && std::string(argv[1]) == "--emit-json") {
        std::printf("%s\n", json_io::CatalogueToJson().dump(2).c_str());
        return EXIT_SUCCESS;
    }

    std::printf("=== Plan 03A — Mechanical Library & Attachment Contract fixtures ===\n");
    TestBearingBoundaryDimensions();
    TestFastenerDimensions();
    TestKeySections();
    TestChainData();
    TestIso286Fits();
    TestShaftBoreCompatibility();
    TestGearMeshRules();
    TestKeyKeywayAndChain();
    TestBoltPatternToThread();
    TestDerivedGeometry();
    TestLibraryIntegrity();

    std::printf("=== %d checks, %d failures ===\n", g_checks, g_failures);
    return g_failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
