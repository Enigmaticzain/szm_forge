#include "Mechanical/Compatibility.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>

namespace SZM::Mechanical {

namespace {

constexpr double kTiny = 1e-12;

std::string FormatValue(double value) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(6);
    out << value;
    return out.str();
}

std::string FormatLengthMm(double metres) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(4);
    out << (metres * 1000.0);
    return out.str();
}

void AddIssue(CompatibilityResult& result, const std::string& code, const std::string& detail) {
    result.issues.push_back({code, detail});
}

void AddNote(CompatibilityResult& result, const std::string& note) {
    result.notes.push_back(note);
}

CompatibilityResult Undetermined(const std::string& code, const std::string& detail) {
    CompatibilityResult result;
    result.verdict = CompatibilityVerdict::Undetermined;
    AddIssue(result, code, detail);
    return result;
}

CompatibilityResult Incompatible(const std::string& code, const std::string& detail) {
    CompatibilityResult result;
    result.verdict = CompatibilityVerdict::Incompatible;
    AddIssue(result, code, detail);
    return result;
}

/// Apply a fit classification to the shared result object.
void ApplyFit(CompatibilityResult& result, const Tolerance& hole, const Tolerance& shaft,
              const CompatibilityOptions& options) {
    const FitResult fit = ClassifyCylindricalFit(hole, shaft);
    result.fitClass = fit.fitClass;
    result.minClearance = fit.minClearance;
    result.maxClearance = fit.maxClearance;

    switch (fit.fitClass) {
        case FitClass::Undetermined:
            // Limits are undeclared, so a *fit* cannot be asserted. However a
            // nominal oversize is a physical conflict regardless of tolerance:
            // report it rather than hiding it behind "undetermined".
            if (shaft.nominal > hole.nominal + kTiny) {
                result.verdict = CompatibilityVerdict::Incompatible;
                AddIssue(result, "E_FIT_INTERFERENCE",
                         "shaft nominal " + FormatLengthMm(shaft.nominal) +
                             " mm exceeds bore nominal " + FormatLengthMm(hole.nominal) +
                             " mm before any tolerance is applied");
            } else {
                result.verdict = CompatibilityVerdict::Undetermined;
                AddIssue(result, "E_FIT_LIMITS_UNDECLARED",
                         "bore and/or shaft declare no limit deviations; a fit cannot be "
                         "asserted without guessing");
            }
            break;
        case FitClass::Interference:
            result.verdict = CompatibilityVerdict::Incompatible;
            AddIssue(result, "E_FIT_INTERFERENCE",
                     "interference of " + FormatLengthMm(-fit.maxClearance) +
                         " mm to " + FormatLengthMm(-fit.minClearance) +
                         " mm: parts cannot be assembled without press/shrink process");
            break;
        case FitClass::Transition:
            result.verdict = options.acceptTransitionFit ? CompatibilityVerdict::Compatible
                                                         : CompatibilityVerdict::Marginal;
            AddNote(result, std::string("transition fit (clearance ") +
                                FormatLengthMm(fit.minClearance) + " mm to " +
                                FormatLengthMm(fit.maxClearance) + " mm)" +
                                (options.acceptTransitionFit ? "; accepted by policy"
                                                             : "; not accepted by policy"));
            if (!options.acceptTransitionFit) {
                AddIssue(result, "W_FIT_TRANSITION",
                         "transition fit: sometimes clearance, sometimes press depending on "
                         "actual sizes");
            }
            break;
        case FitClass::SizeMismatch:
            result.verdict = CompatibilityVerdict::Incompatible;
            AddIssue(result, "E_FIT_SIZE_MISMATCH",
                     "nominal sizes differ by " + FormatLengthMm(std::abs(hole.nominal - shaft.nominal)) +
                         " mm: these are different size bands, not a fit");
            break;
        case FitClass::Clearance:
            result.verdict = CompatibilityVerdict::Compatible;
            break;
    }
}

/// Seat-length rule shared by shaft/bore and mounting-face mates.
bool SeatWidthAccepts(const Port& a, const Port& b, double slack, double& difference) {
    const auto widthA = a.Attribute("width_m");
    const auto widthB = b.Attribute("width_m");
    if (!widthA.has_value() || !widthB.has_value()) return true;  // nothing declared
    difference = std::abs(*widthA - *widthB);
    return difference <= slack + kTiny;
}

void CheckShaftBore(const Port& a, const Port& b, CompatibilityResult& result,
                    const CompatibilityOptions& options) {
    const Port& shaft = (a.kind == PortKind::Shaft) ? a : b;
    const Port& bore = (a.kind == PortKind::Shaft) ? b : a;

    if (shaft.gender == Gender::Female) {
        AddIssue(result, "E_PORT_GENDER", "shaft port '" + shaft.id + "' is declared female");
        result.verdict = CompatibilityVerdict::Incompatible;
    }
    if (bore.gender == Gender::Male) {
        AddIssue(result, "E_PORT_GENDER", "bore port '" + bore.id + "' is declared male");
        result.verdict = CompatibilityVerdict::Incompatible;
    }
    if (result.verdict == CompatibilityVerdict::Incompatible) return;

    ApplyFit(result, bore.size, shaft.size, options);

    double widthDelta = 0.0;
    if (!SeatWidthAccepts(shaft, bore, options.axialSeatSlack, widthDelta)) {
        AddIssue(result, "W_SEAT_WIDTH_MISMATCH",
                 "seat widths differ by " + FormatLengthMm(widthDelta) + " mm (slack " +
                     FormatLengthMm(options.axialSeatSlack) + " mm)");
        result.verdict = CompatibilityVerdict::Incompatible;
    } else if (widthDelta > 0.0) {
        AddNote(result, "seat width difference " + FormatLengthMm(widthDelta) +
                            " mm absorbed by axial seat slack");
    }
}

void CheckKeyway(const Port& a, const Port& b, CompatibilityResult& result) {
    const Port& key = (a.kind == PortKind::Key) ? a : b;
    const Port& keyway = (a.kind == PortKind::Key) ? b : a;

    if (key.reference.empty() && keyway.reference.empty()) {
        AddNote(result, "key/keyway declared without standard reference");
    }

    // Width fit is a real tolerance pair only when both sides declare limits.
    ApplyFit(result, keyway.size, key.size, {});

    const auto keyHeight = key.Attribute("height_m");
    const auto shaftDepth = keyway.Attribute("keyway_depth_m");
    const auto hubDepth = keyway.Attribute("hub_depth_m");
    if (keyHeight.has_value() && shaftDepth.has_value() && hubDepth.has_value()) {
        const double available = *shaftDepth + *hubDepth;
        if (*keyHeight > available + 1e-9) {
            AddIssue(result, "E_KEY_CONFLICT",
                     "key height " + FormatLengthMm(*keyHeight) +
                         " mm exceeds combined keyway depth " + FormatLengthMm(available) + " mm");
            result.verdict = CompatibilityVerdict::Incompatible;
        } else if (result.verdict == CompatibilityVerdict::Compatible &&
                   available - *keyHeight > 0.5e-3) {
            AddNote(result, "key has " + FormatLengthMm(available - *keyHeight) +
                                " mm top clearance (expected for parallel keys)");
        }
    }
}

void CheckGearMesh(const Port& a, const Port& b, CompatibilityResult& result,
                   const CompatibilityOptions& options) {
    if (!(a.module > 0.0) || !(b.module > 0.0)) {
        AddIssue(result, "E_GEAR_MODULE_MISSING", "both gear ports must declare a module");
        result.verdict = CompatibilityVerdict::Undetermined;
        return;
    }
    if (std::abs(a.module - b.module) > options.moduleTolerance) {
        AddIssue(result, "E_GEAR_MODULE_MISMATCH",
                 "modules " + FormatLengthMm(a.module) + " mm and " + FormatLengthMm(b.module) +
                     " mm do not mesh");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }
    if (std::abs(a.pressureAngleRad - b.pressureAngleRad) > 1e-6) {
        AddIssue(result, "E_GEAR_PRESSURE_ANGLE_MISMATCH",
                 "pressure angles differ: " + FormatValue(a.pressureAngleRad) + " vs " +
                     FormatValue(b.pressureAngleRad) + " rad");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }
    // Parallel-axis gear pair: equal handedness is invalid, opposite is invalid
    // for spur pairs at beta = 0 only if one is helical. Handedness convention:
    // signed helix angle; mesh requires beta_A = -beta_B for crossed-axis pairs,
    // or beta_A = beta_B for the standard parallel-shaft helical pair (same hand
    // on a common axis direction). We accept the parallel-shaft convention and
    // reject a spur/helical mix.
    const bool aSpur = std::abs(a.helixAngleRad) < 1e-9;
    const bool bSpur = std::abs(b.helixAngleRad) < 1e-9;
    if (aSpur != bSpur) {
        AddIssue(result, "E_GEAR_HELIX_MISMATCH", "spur gear cannot mesh with a helical gear");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }
    if (!aSpur && std::abs(a.helixAngleRad - b.helixAngleRad) > 1e-6) {
        AddIssue(result, "E_GEAR_HELIX_ANGLE_MISMATCH",
                 "helix angles differ: " + FormatValue(a.helixAngleRad) + " vs " +
                     FormatValue(b.helixAngleRad) + " rad");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }

    result.verdict = CompatibilityVerdict::Compatible;
    result.centreDistance = 0.5 * (a.size.nominal + b.size.nominal);
    AddNote(result, "centre distance " + FormatLengthMm(result.centreDistance) + " mm");
}

void CheckChainFamily(const Port& a, const Port& b, CompatibilityResult& result) {
    const Port& sprocket =
        (a.kind == PortKind::Sprocket || a.kind == PortKind::TimingPulley) ? a : b;
    const Port& chain = (a.kind == PortKind::Chain) ? a : b;
    const bool isSprocket = sprocket.kind == PortKind::Sprocket;
    const bool chainIsRoller = (chain.id.find("roller") != std::string::npos) ||
                               chain.reference.find("roller") != std::string::npos;

    if (isSprocket && !chainIsRoller) {
        AddIssue(result, "E_CHAIN_TYPE_MISMATCH",
                 "chain port '" + chain.id + "' is not a roller chain");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }
    if (!isSprocket) {
        AddIssue(result, "E_UNSUPPORTED_PAIR",
                 "timing pulleys mate with toothed belts, which are not modelled in batch 03A");
        result.verdict = CompatibilityVerdict::Undetermined;
        return;
    }

    // Pitch match: sprocket attribute "chain_pitch_m" vs chain size (pitch).
    const auto sprocketPitch = sprocket.Attribute("chain_pitch_m");
    const double chainPitch = chain.size.nominal;
    if (!sprocketPitch.has_value()) {
        AddIssue(result, "E_SPROCKET_PITCH_UNDECLARED",
                 "sprocket '" + sprocket.id + "' must declare 'chain_pitch_m'");
        result.verdict = CompatibilityVerdict::Undetermined;
        return;
    }
    if (std::abs(*sprocketPitch - chainPitch) > 1e-9) {
        AddIssue(result, "E_CHAIN_PITCH_MISMATCH",
                 "sprocket pitch " + FormatLengthMm(*sprocketPitch) + " mm vs chain pitch " +
                     FormatLengthMm(chainPitch) + " mm");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }

    const auto sprocketRoller = sprocket.Attribute("roller_diameter_m");
    const auto chainRoller = chain.Attribute("roller_diameter_m");
    if (!sprocketRoller.has_value() || !chainRoller.has_value()) {
        AddIssue(result, "E_ROLLER_UNDECLARED", "roller diameter missing on one side");
        result.verdict = CompatibilityVerdict::Undetermined;
        return;
    }
    if (std::abs(*sprocketRoller - *chainRoller) > 1e-9) {
        AddIssue(result, "E_CHAIN_ROLLER_MISMATCH",
                 "sprocket roller " + FormatLengthMm(*sprocketRoller) + " mm vs chain roller " +
                     FormatLengthMm(*chainRoller) + " mm");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }

    result.verdict = CompatibilityVerdict::Compatible;
    AddNote(result, "roller chain " + chain.id + " accepted by sprocket " + sprocket.id);
}

void CheckBoltToThread(const Port& a, const Port& b, CompatibilityResult& result) {
    const Port& pattern = (a.kind == PortKind::BoltPattern) ? a : b;
    const Port& thread = (a.kind == PortKind::Thread) ? a : b;

    // The fastener's nominal diameter must match the pattern's thread nominal.
    const double patternNominal = pattern.size.nominal;
    const double threadNominal = thread.size.nominal;
    if (std::abs(patternNominal - threadNominal) > 1e-9) {
        AddIssue(result, "E_FASTENER_SIZE_MISMATCH",
                 "pattern expects M" + FormatLengthMm(patternNominal) + " but fastener is M" +
                     FormatLengthMm(threadNominal));
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }

    const auto patternPitch = pattern.Attribute("pitch_m");
    const auto threadPitch = thread.Attribute("pitch_m");
    if (patternPitch.has_value() && threadPitch.has_value() &&
        std::abs(*patternPitch - *threadPitch) > 1e-9) {
        AddIssue(result, "E_THREAD_PITCH_MISMATCH",
                 "pattern pitch " + FormatLengthMm(*patternPitch) + " mm vs fastener pitch " +
                     FormatLengthMm(*threadPitch) + " mm");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }
    if (!threadPitch.has_value()) {
        AddIssue(result, "E_THREAD_PITCH_UNDECLARED", "fastener '" + thread.id + "' has no pitch");
        result.verdict = CompatibilityVerdict::Undetermined;
        return;
    }

    const auto clearance = pattern.Attribute("clearance_hole_m");
    if (!clearance.has_value()) {
        AddIssue(result, "E_CLEARANCE_HOLE_UNDECLARED",
                 "pattern '" + pattern.id + "' must declare 'clearance_hole_m'");
        result.verdict = CompatibilityVerdict::Undetermined;
        return;
    }
    if (*clearance <= threadNominal) {
        AddIssue(result, "E_CLEARANCE_HOLE_TOO_SMALL",
                 "clearance hole " + FormatLengthMm(*clearance) +
                     " mm is not larger than the thread nominal " + FormatLengthMm(threadNominal) +
                     " mm");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }

    result.verdict = CompatibilityVerdict::Compatible;
    AddNote(result, "clearance " + FormatLengthMm(*clearance - threadNominal) +
                        " mm between hole and fastener nominal");
}

void CheckMountingFace(const Port& a, const Port& b, CompatibilityResult& result) {
    const auto widthA = a.Attribute("face_width_m");
    const auto heightA = a.Attribute("face_height_m");
    const auto widthB = b.Attribute("face_width_m");
    const auto heightB = b.Attribute("face_height_m");
    if (!widthA.has_value() || !heightA.has_value() || !widthB.has_value() ||
        !heightB.has_value()) {
        AddIssue(result, "E_FACE_SIZE_UNDECLARED", "mounting face size attributes are incomplete");
        result.verdict = CompatibilityVerdict::Undetermined;
        return;
    }
    if (std::abs(*widthA - *widthB) > 1e-9 || std::abs(*heightA - *heightB) > 1e-9) {
        AddIssue(result, "E_FACE_SIZE_MISMATCH",
                 "faces are " + FormatLengthMm(*widthA) + "x" + FormatLengthMm(*heightA) +
                     " mm vs " + FormatLengthMm(*widthB) + "x" + FormatLengthMm(*heightB) + " mm");
        result.verdict = CompatibilityVerdict::Incompatible;
        return;
    }
    // Face normals must be anti-parallel for a typical face-to-face mounting.
    const double dot = a.frame.axis.Normalized().Dot(b.frame.axis.Normalized());
    if (dot > -0.999) {
        AddNote(result, "mounting face normals are not anti-parallel (dot = " + FormatValue(dot) +
                            "); orientation must be resolved by the assembly layer");
    }
    result.verdict = CompatibilityVerdict::Compatible;
}

}  // namespace

// ---------------------------------------------------------------------------
//  Public helpers
// ---------------------------------------------------------------------------

std::string ToString(FitClass fitClass) {
    switch (fitClass) {
        case FitClass::Clearance: return "clearance";
        case FitClass::SizeMismatch: return "size_mismatch";
        case FitClass::Transition: return "transition";
        case FitClass::Interference: return "interference";
        case FitClass::Undetermined: return "undetermined";
    }
    return "undetermined";
}

std::optional<FitClass> FitClassFromString(const std::string& text) {
    if (text == "clearance") return FitClass::Clearance;
    if (text == "transition") return FitClass::Transition;
    if (text == "interference") return FitClass::Interference;
    if (text == "undetermined") return FitClass::Undetermined;
    return std::nullopt;
}

std::string ToString(CompatibilityVerdict verdict) {
    switch (verdict) {
        case CompatibilityVerdict::Compatible: return "compatible";
        case CompatibilityVerdict::Marginal: return "marginal";
        case CompatibilityVerdict::Incompatible: return "incompatible";
        case CompatibilityVerdict::Undetermined: return "undetermined";
    }
    return "undetermined";
}

std::optional<CompatibilityVerdict> CompatibilityVerdictFromString(const std::string& text) {
    if (text == "compatible") return CompatibilityVerdict::Compatible;
    if (text == "marginal") return CompatibilityVerdict::Marginal;
    if (text == "incompatible") return CompatibilityVerdict::Incompatible;
    if (text == "undetermined") return CompatibilityVerdict::Undetermined;
    return std::nullopt;
}

bool CompatibilityResult::HasCode(const std::string& code) const {
    return std::any_of(issues.begin(), issues.end(),
                       [&code](const CompatibilityIssue& issue) { return issue.code == code; });
}

FitResult ClassifyCylindricalFit(const Tolerance& hole, const Tolerance& shaft) {
    FitResult result;
    if (!hole.HasDeclaredLimits() || !shaft.HasDeclaredLimits()) {
        result.fitClass = FitClass::Undetermined;
        return result;
    }
    result.minClearance = hole.Min() - shaft.Max();
    result.maxClearance = hole.Max() - shaft.Min();

    // A fit is only meaningful for parts that share a nominal size. In ISO 286
    // both members of a fit always have the *same* nominal (an H7 hole and an h6
    // shaft on 20 mm are both 20.000 mm); the deviations carry the play. Even the
    // loosest ordinary fit, H11/c11, has zero nominal difference.
    //
    // Without this guard a d20 h6 shaft in a d25 H7 bore computes 5 mm of
    // "clearance" and is reported as a valid clearance fit -- physically the
    // shaft would fall straight through. The tolerance arithmetic cannot catch it
    // because both limit sets are individually well formed.
    //
    // 0.5 mm is far wider than any real fit's nominal difference and far tighter
    // than a wrong-size part, so it separates the two cases cleanly.
    if (std::abs(hole.nominal - shaft.nominal) > 0.5e-3) {
        result.fitClass = FitClass::SizeMismatch;
        result.minClearance = hole.Min() - shaft.Max();
        result.maxClearance = hole.Max() - shaft.Min();
        return result;
    }

    if (result.minClearance >= -kTiny) {
        result.fitClass = FitClass::Clearance;
    } else if (result.maxClearance <= kTiny) {
        result.fitClass = FitClass::Interference;
    } else {
        result.fitClass = FitClass::Transition;
    }
    return result;
}

CompatibilityResult CheckCompatibility(const Port& a, const Port& b,
                                       const CompatibilityOptions& options) {
    CompatibilityResult result;

    // Normalise the unordered pair so each rule reads "specialist, generic".
    const bool shaftBorePair = (a.kind == PortKind::Shaft && b.kind == PortKind::Bore) ||
                               (a.kind == PortKind::Bore && b.kind == PortKind::Shaft);
    const bool keyPair = (a.kind == PortKind::Key && b.kind == PortKind::Keyway) ||
                         (a.kind == PortKind::Keyway && b.kind == PortKind::Key);
    const bool gearPair = a.kind == PortKind::GearMesh && b.kind == PortKind::GearMesh;
    const bool chainPair =
        ((a.kind == PortKind::Sprocket || a.kind == PortKind::TimingPulley) &&
         b.kind == PortKind::Chain) ||
        (a.kind == PortKind::Chain &&
         (b.kind == PortKind::Sprocket || b.kind == PortKind::TimingPulley));
    const bool boltPair = (a.kind == PortKind::BoltPattern && b.kind == PortKind::Thread) ||
                          (a.kind == PortKind::Thread && b.kind == PortKind::BoltPattern);
    const bool facePair = a.kind == PortKind::MountingFace && b.kind == PortKind::MountingFace;

    if (shaftBorePair) {
        CheckShaftBore(a, b, result, options);
    } else if (keyPair) {
        CheckKeyway(a, b, result);
    } else if (gearPair) {
        CheckGearMesh(a, b, result, options);
    } else if (chainPair) {
        CheckChainFamily(a, b, result);
    } else if (boltPair) {
        CheckBoltToThread(a, b, result);
    } else if (facePair) {
        CheckMountingFace(a, b, result);
    } else if (a.kind == b.kind) {
        // Same-kind pairs that have no rule are deliberately undetermined:
        // two shafts do not mate, but the caller may have paired the wrong ids.
        result = Undetermined("E_COMPAT_RULE_MISSING",
                              "no compatibility rule for two '" + ToString(a.kind) + "' ports");
        return result;
    } else {
        result = Incompatible("E_PORT_KIND_MISMATCH",
                              "'" + ToString(a.kind) + "' cannot mate with '" + ToString(b.kind) +
                                  "'");
        return result;
    }

    if (result.issues.empty()) {
        result.verdict = CompatibilityVerdict::Compatible;
    }
    return result;
}

}  // namespace SZM::Mechanical
