#pragma once

/**
 * @file Compatibility.hpp
 * @brief Explicit, tolerance-aware interface compatibility rules (Plan 03, ported from PR 19).
 *
 * A compatibility check answers one question: *may these two ports be mated,
 * and under which declared conditions?* It never moves geometry and never
 * invents a fit. Every verdict is one of:
 *
 *   Compatible   – every declared condition holds with margin
 *   Marginal     – fits only at the extreme of declared tolerances
 *                   (e.g. H7/k6 transition: sometimes clearance, sometimes press)
 *   Incompatible – a declared condition fails; `reasons` says exactly which
 *   Undetermined – one or both sides did not declare enough data
 *
 * The "Undetermined" verdict exists because the Plan 03 contract forbids
 * silently snapping to assumed geometry: if a bore does not carry limit
 * deviations, the result must be visible to the user, not guessed.
 */

#include <string>
#include <vector>

#include "Mechanical/Ports.hpp"

namespace SZM::Mechanical {

enum class FitClass : std::uint8_t {
    Clearance,
    Transition,
    Interference,
    /// The nominals are in different size bands (e.g. a d20 shaft against a d25
    /// bore). Not a fit at all: the parts are simply different sizes.
    SizeMismatch,
    Undetermined,
};
[[nodiscard]] std::string ToString(FitClass fitClass);
[[nodiscard]] std::optional<FitClass> FitClassFromString(const std::string& text);

/// Signed diametral clearance range between a hole (female) and a shaft (male).
struct FitResult {
    FitClass fitClass = FitClass::Undetermined;
    double minClearance = 0.0;  ///< hole min - shaft max [m] (negative = interference)
    double maxClearance = 0.0;  ///< hole max - shaft min [m]
};

/// Compute the clearance range of a hole/shaft pair from declared deviations.
[[nodiscard]] FitResult ClassifyCylindricalFit(const Tolerance& hole, const Tolerance& shaft);

enum class CompatibilityVerdict : std::uint8_t { Compatible, Marginal, Incompatible, Undetermined };
[[nodiscard]] std::string ToString(CompatibilityVerdict verdict);
[[nodiscard]] std::optional<CompatibilityVerdict> CompatibilityVerdictFromString(
    const std::string& text);

/// One machine-readable reason. `code` is stable; `detail` is human text.
struct CompatibilityIssue {
    std::string code;
    std::string detail;
};

struct CompatibilityOptions {
    /**
     * @brief Absolute axial/radial seating clearance treated as "no contact".
     *
     * Bearing width and bore length rarely match exactly. A joint is accepted
     * when the declared widths differ by no more than this value. It is a
     * placement policy (default 1 mm) and is always reported in `notes` so a
     * reviewer can see that a tolerance was applied.
     */
    double axialSeatSlack = 1e-3;

    /// Gear pairs must share module within this absolute tolerance [m].
    double moduleTolerance = 1e-9;

    /**
     * @brief When true, a Transition fit is reported Compatible.
     *
     * Default false: a transition fit is a real engineering choice, but the
     * caller has to acknowledge it (Plan 03: "deliberate incompatibility ...
     * reported without silently snapping"). H7/k6 is deliberately Marginal.
     */
    bool acceptTransitionFit = false;
};

struct CompatibilityResult {
    CompatibilityVerdict verdict = CompatibilityVerdict::Undetermined;
    FitClass fitClass = FitClass::Undetermined;
    std::vector<CompatibilityIssue> issues;  ///< failures and warnings in order
    std::vector<std::string> notes;          ///< assumptions actually applied
    double minClearance = 0.0;
    double maxClearance = 0.0;
    double centreDistance = 0.0;  ///< gear/sprocket pairs only [m]

    [[nodiscard]] bool IsCompatible() const {
        return verdict == CompatibilityVerdict::Compatible ||
               verdict == CompatibilityVerdict::Marginal;
    }
    [[nodiscard]] bool HasCode(const std::string& code) const;
};

/**
 * @brief Check whether two ports may be mated.
 *
 * Implemented rules (each has a dedicated regression test):
 *  - Shaft <-> Bore: ISO-style clearance classification; undeclared limits are
 *    Undetermined, never a silent press fit.
 *  - Key <-> Keyway: width fit plus key height vs combined keyway depth.
 *  - GearMesh <-> GearMesh: module, pressure angle, handedness of helix.
 *  - Sprocket <-> Chain and TimingPulley <-> Chain: pitch family and roller/belt
 *    width compatibility from declared attributes.
 *  - BoltPattern <-> Thread: nominal thread diameter and pitch match, and the
 *    clearance hole must be larger than the thread nominal diameter.
 *  - MountingFace <-> MountingFace: face size with axial seat slack.
 *  - Any other pair: Incompatible with E_PORT_KIND_MISMATCH (we do not guess).
 */
[[nodiscard]] CompatibilityResult CheckCompatibility(
    const Port& a, const Port& b, const CompatibilityOptions& options = {});

}  // namespace SZM::Mechanical
