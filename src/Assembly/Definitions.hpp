#pragma once

// SZM Forge · Assembly · bearing-seat definitions and the cylindrical-fit
// decision (assignment 14.002)
//
// A bearing seat is a *pair of occurrences*, not a pair of shapes: a housing
// bore (or bearing bore) and a shaft journal (or bearing outer ring). Each
// occurrence pins one revision of a part definition, and the definition owns
// the authored diameter limits. Definitions are revisioned independently of
// the occurrences that use them, so revising a definition invalidates only the
// fit reports that read the old revision (`SeatFitIsStale`).
//
// Units: every limit is authored and held in **SI metres**. Signed deviations
// are converted exactly once into one integer resolution (1 nanometre) and the
// opposing bore/shaft endpoints are subtracted on that integer grid, so a
// "0.010 mm to 0.050 mm clearance" answer does not depend on binary rounding.
// The inspector displays micrometres; the stored and returned values stay SI.
//
// Classification mirrors `SZM::Mechanical::ClassifyCylindricalFit`
// (src/Mechanical/Compatibility.cpp, same repository, MIT) with two deliberate
// differences required by a bearing seat:
//   1. "no tolerance authored" (Undeclared) is kept distinct from "authored as
//      an exact design dimension" (Exact, deviation zero on purpose). The
//      mechanical port record cannot express the second one: it treats
//      `upper == lower == 0` as undeclared.
//   2. An inverted (lower > upper) or sub-nanometre limit is a *rejection*
//      (`rejected`), not an "undetermined" answer, and no fit numbers are
//      published for it.
//
// No CAD kernel, Eigen, ECS or solver dependency: this header is pure data and
// integer arithmetic so the acceptance checks build on a bare C++20 compiler.

#include <cmath>
#include <cstdint>
#include <iomanip>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace SZM::Assembly {

// ============================================================================
// LIMITS ON ONE INTEGER RESOLUTION
// ============================================================================

/// The single authored step. Deviations are converted to integer nanometres.
inline constexpr double kNanometresPerMetre = 1.0e9;
inline constexpr double kMetresPerNanometre = 1.0e-9;

/// An authored limit must land on the grid to within this residual (1 pm).
/// Anything finer is refused (`E_FIT_LIMIT_RESOLUTION`) instead of rounded: a
/// silent 0.4 nm shift is the kind of thing a fit decision must not hide.
inline constexpr double kLimitGridResidualNm = 1.0e-3;

/// @brief How a diameter's limits were authored.
enum class LimitDeclaration : std::uint8_t {
    Undeclared,  ///< only a nominal exists: a fit cannot be asserted from it
    Exact,       ///< authored as a design dimension: deviation is exactly zero
    Toleranced,  ///< authored with signed lower/upper deviations
};

inline std::string ToString(LimitDeclaration declaration) {
    switch (declaration) {
        case LimitDeclaration::Undeclared: return "undeclared";
        case LimitDeclaration::Exact: return "exact";
        case LimitDeclaration::Toleranced: return "toleranced";
    }
    return "undeclared";
}

/// @brief One mating diameter, authored in SI metres.
struct SeatDiameter {
    double nominalM = 0.0;
    LimitDeclaration declaration = LimitDeclaration::Undeclared;
    /// Signed deviations from the nominal, in metres (lower is normally < 0).
    double lowerDeviationM = 0.0;
    double upperDeviationM = 0.0;
    /// Where the limits came from, e.g. `definition BRG-6202 rev 2`.
    std::string source;

    /// A nominal without any declared limits.
    static SeatDiameter Undeclared(double nominalMetres, std::string source = {}) {
        SeatDiameter diameter;
        diameter.nominalM = nominalMetres;
        diameter.declaration = LimitDeclaration::Undeclared;
        diameter.source = std::move(source);
        return diameter;
    }

    /// A design dimension that is deliberately exact (deviation zero).
    static SeatDiameter Exact(double nominalMetres, std::string source = {}) {
        SeatDiameter diameter;
        diameter.nominalM = nominalMetres;
        diameter.declaration = LimitDeclaration::Exact;
        diameter.source = std::move(source);
        return diameter;
    }

    /// A toleranced diameter: `lowerDeviationMetres <= upperDeviationMetres`.
    static SeatDiameter Toleranced(double nominalMetres, double lowerDeviationMetres,
                                   double upperDeviationMetres, std::string source = {}) {
        SeatDiameter diameter;
        diameter.nominalM = nominalMetres;
        diameter.declaration = LimitDeclaration::Toleranced;
        diameter.lowerDeviationM = lowerDeviationMetres;
        diameter.upperDeviationM = upperDeviationMetres;
        diameter.source = std::move(source);
        return diameter;
    }
};

/// @brief Both limit endpoints on the shared integer grid (nanometres, signed).
struct SeatLimits {
    std::int64_t nominalNm = 0;
    std::int64_t minNm = 0;
    std::int64_t maxNm = 0;
};

enum class SeatLimitStatus : std::uint8_t {
    Ok,
    Undeclared,          ///< a nominal only; nothing to classify
    Inconsistent,        ///< e.g. `Exact` carrying non-zero deviations
    NonFinite,
    NominalNotPositive,
    Reversed,            ///< lower > upper
    BelowResolution,     ///< not representable on the 1 nm grid
};

/// @brief Result of normalizing one authored diameter onto the integer grid.
struct SeatLimitCheck {
    SeatLimitStatus status = SeatLimitStatus::Ok;
    SeatLimits limits;
    std::string code;    ///< stable reason code (E_FIT_*), empty when Ok
    std::string detail;  ///< human text naming the offending input

    [[nodiscard]] bool Ok() const { return status == SeatLimitStatus::Ok; }
};

namespace seat_text {

inline std::string Millimetres(double metres) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(6);
    out << (metres * 1000.0);
    return out.str();
}

/// Signed micrometres from the integer nanometre value (3 decimals = 1 nm).
inline std::string Micrometres(std::int64_t nanometres) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(3);
    out << (static_cast<double>(nanometres) / 1000.0);
    return out.str();
}

/// `20.000000 mm +0.020000/+0.000000 mm [toleranced]`, from SI metres.
inline std::string DeviationText(const SeatDiameter& diameter) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(6);
    out << Millimetres(diameter.nominalM);
    if (diameter.declaration == LimitDeclaration::Toleranced) {
        out << " mm " << (diameter.upperDeviationM >= 0.0 ? "+" : "")
            << (diameter.upperDeviationM * 1000.0) << "/"
            << (diameter.lowerDeviationM >= 0.0 ? "+" : "")
            << (diameter.lowerDeviationM * 1000.0) << " mm";
    } else if (diameter.declaration == LimitDeclaration::Exact) {
        out << " mm +0.000000/+0.000000 mm (exact design dimension)";
    } else {
        out << " mm (no limits declared)";
    }
    return out.str();
}

} // namespace seat_text

/// @brief Normalize one authored diameter onto the 1 nm integer grid.
inline SeatLimitCheck CheckSeatLimits(const SeatDiameter& diameter) {
    SeatLimitCheck check;
    const auto fail = [&check](SeatLimitStatus status, std::string code, std::string detail) {
        check.status = status;
        check.code = std::move(code);
        check.detail = std::move(detail);
        return check;
    };

    if (diameter.declaration == LimitDeclaration::Undeclared) {
        return fail(SeatLimitStatus::Undeclared, "E_FIT_LIMITS_UNDECLARED",
                    "no limit deviations were declared for this diameter; only a nominal is known");
    }
    if (!std::isfinite(diameter.nominalM) || !std::isfinite(diameter.lowerDeviationM)
        || !std::isfinite(diameter.upperDeviationM)) {
        return fail(SeatLimitStatus::NonFinite, "E_FIT_LIMIT_NONFINITE",
                    "nominal or deviation is not a finite number");
    }
    if (diameter.nominalM <= 0.0) {
        return fail(SeatLimitStatus::NominalNotPositive, "E_FIT_LIMIT_NOMINAL",
                    "the nominal diameter must be greater than zero");
    }
    if (diameter.declaration == LimitDeclaration::Exact
        && (diameter.lowerDeviationM != 0.0 || diameter.upperDeviationM != 0.0)) {
        return fail(SeatLimitStatus::Inconsistent, "E_FIT_LIMIT_DECLARATION",
                    "a diameter declared exact cannot also carry deviations");
    }
    if (diameter.lowerDeviationM > diameter.upperDeviationM) {
        return fail(SeatLimitStatus::Reversed, "E_FIT_LIMIT_REVERSED",
                    "the lower limit is above the upper limit (" +
                        seat_text::Millimetres(diameter.lowerDeviationM) + " mm > " +
                        seat_text::Millimetres(diameter.upperDeviationM) + " mm)");
    }

    const auto toNm = [](double metres, std::int64_t& out) {
        const double scaled = metres * kNanometresPerMetre;
        if (!std::isfinite(scaled) || std::abs(scaled) > 9.0e18) return false;
        const double rounded = std::round(scaled);
        if (std::abs(scaled - rounded) > kLimitGridResidualNm) return false;
        out = static_cast<std::int64_t>(rounded);
        return true;
    };

    std::int64_t nominalNm = 0;
    std::int64_t lowerNm = 0;
    std::int64_t upperNm = 0;
    if (!toNm(diameter.nominalM, nominalNm) || !toNm(diameter.lowerDeviationM, lowerNm)
        || !toNm(diameter.upperDeviationM, upperNm)) {
        return fail(SeatLimitStatus::BelowResolution, "E_FIT_LIMIT_RESOLUTION",
                    "a limit is finer than the 1 nm grid shared by both members "
                    "(use a whole number of nanometres)");
    }

    check.limits.nominalNm = nominalNm;
    check.limits.minNm = nominalNm + lowerNm;
    check.limits.maxNm = nominalNm + upperNm;
    return check;
}

// ============================================================================
// FIT CLASSIFICATION
// ============================================================================

enum class SeatFitKind : std::uint8_t {
    Undetermined,  ///< no usable limit pair: nothing may be asserted
    Clearance,     ///< min clearance >= 0 (a zero minimum is flagged)
    Transition,    ///< the interval straddles zero
    Interference,  ///< max clearance <= 0 (a zero maximum is flagged)
};

inline std::string ToString(SeatFitKind kind) {
    switch (kind) {
        case SeatFitKind::Undetermined: return "undetermined";
        case SeatFitKind::Clearance: return "clearance";
        case SeatFitKind::Transition: return "transition";
        case SeatFitKind::Interference: return "interference";
    }
    return "undetermined";
}

/// @brief The fit decision for one bore/shaft pair, with its source limits.
struct SeatFitReport {
    SeatFitKind fit = SeatFitKind::Undetermined;
    /// The limit pair was malformed; nothing was classified.
    bool rejected = false;
    /// Both sides declared usable limits and a class was decided.
    bool definite = false;

    /// Signed clearance interval on the integer grid: negative is interference.
    std::int64_t minClearanceNm = 0;
    std::int64_t maxClearanceNm = 0;

    SeatDiameter hole;   ///< bore limits exactly as authored (SI metres)
    SeatDiameter shaft;  ///< shaft limits exactly as authored (SI metres)
    SeatLimits holeLimits;
    SeatLimits shaftLimits;

    /// Definitions and revisions the numbers were read from (empty when a bare
    /// diameter pair was classified without a store).
    std::string holeDefinitionId;
    std::uint32_t holeRevision = 0;
    std::string shaftDefinitionId;
    std::uint32_t shaftRevision = 0;

    std::vector<std::string> codes;  ///< stable E_/W_/N_ reason codes
    std::vector<std::string> notes;  ///< human text, in the order it was added

    [[nodiscard]] bool HasCode(const std::string& code) const {
        for (const std::string& candidate : codes) {
            if (candidate == code) return true;
        }
        return false;
    }

    // SI is authoritative; micrometres are a display convenience.
    [[nodiscard]] double MinClearanceM() const {
        return static_cast<double>(minClearanceNm) * kMetresPerNanometre;
    }
    [[nodiscard]] double MaxClearanceM() const {
        return static_cast<double>(maxClearanceNm) * kMetresPerNanometre;
    }
    [[nodiscard]] double MinClearanceUm() const {
        return static_cast<double>(minClearanceNm) / 1000.0;
    }
    [[nodiscard]] double MaxClearanceUm() const {
        return static_cast<double>(maxClearanceNm) / 1000.0;
    }

    /// `10.000 um to 50.000 um (0.010000 mm to 0.050000 mm)`
    [[nodiscard]] std::string ClearanceText() const {
        std::string text = seat_text::Micrometres(minClearanceNm) + " um to " +
                           seat_text::Micrometres(maxClearanceNm) + " um (" +
                           seat_text::Millimetres(MinClearanceM()) + " mm to " +
                           seat_text::Millimetres(MaxClearanceM()) + " mm)";
        if (definite && fit == SeatFitKind::Interference) {
            text = "press " + seat_text::Micrometres(-maxClearanceNm) + " um to " +
                   seat_text::Micrometres(-minClearanceNm) + " um (" +
                   seat_text::Millimetres(-MaxClearanceM()) + " mm to " +
                   seat_text::Millimetres(-MinClearanceM()) + " mm)";
        }
        return text;
    }

    /// One inspector line: the result first, then the source limits beside it.
    [[nodiscard]] std::string InspectorLine() const {
        std::ostringstream out;
        out << ToString(fit) << " fit: ";
        if (definite) {
            out << ClearanceText();
        } else if (rejected) {
            out << "rejected (" << (codes.empty() ? std::string("E_FIT_LIMITS_INVALID") : codes.front())
                << ")";
        } else {
            out << "undetermined (" << (codes.empty() ? std::string("E_FIT_LIMITS_UNDECLARED") : codes.front())
                << ")";
        }
        const auto side = [](const std::string& definitionId, std::uint32_t revision,
                             const SeatDiameter& diameter) {
            std::string text =
                (definitionId.empty() ? std::string("input")
                                      : definitionId + " rev " + std::to_string(revision)) +
                ": " + seat_text::DeviationText(diameter);
            if (!diameter.source.empty()) text += " [" + diameter.source + "]";
            return text;
        };
        out << "; bore " << side(holeDefinitionId, holeRevision, hole);
        out << "; shaft " << side(shaftDefinitionId, shaftRevision, shaft);
        return out.str();
    }
};

/// @brief Classify a bore/shaft limit pair. Never throws; failures are reason-coded.
inline SeatFitReport ClassifySeatFit(const SeatDiameter& hole, const SeatDiameter& shaft) {
    SeatFitReport report;
    report.hole = hole;
    report.shaft = shaft;

    const SeatLimitCheck holeCheck = CheckSeatLimits(hole);
    const SeatLimitCheck shaftCheck = CheckSeatLimits(shaft);
    report.holeLimits = holeCheck.limits;
    report.shaftLimits = shaftCheck.limits;

    const auto reject = [&report](const SeatLimitCheck& check, const char* side) {
        report.fit = SeatFitKind::Undetermined;
        report.rejected = true;
        report.definite = false;
        report.codes.push_back(check.code);
        report.notes.push_back(std::string(side) + ": " + check.detail);
    };
    if (holeCheck.status != SeatLimitStatus::Ok && holeCheck.status != SeatLimitStatus::Undeclared) {
        reject(holeCheck, "bore");
        return report;
    }
    if (shaftCheck.status != SeatLimitStatus::Ok && shaftCheck.status != SeatLimitStatus::Undeclared) {
        reject(shaftCheck, "shaft");
        return report;
    }

    // Undeclared is not the same as exact: an exact dimension carries limits
    // (zero deviation) and is classified below; an undeclared one cannot be.
    if (holeCheck.status == SeatLimitStatus::Undeclared
        || shaftCheck.status == SeatLimitStatus::Undeclared) {
        report.fit = SeatFitKind::Undetermined;
        report.codes.push_back("E_FIT_LIMITS_UNDECLARED");
        if (holeCheck.status == SeatLimitStatus::Undeclared) {
            report.notes.push_back("bore: only a nominal is known; a fit cannot be asserted without guessing");
        }
        if (shaftCheck.status == SeatLimitStatus::Undeclared) {
            report.notes.push_back("shaft: only a nominal is known; a fit cannot be asserted without guessing");
        }
        if (std::isfinite(hole.nominalM) && std::isfinite(shaft.nominalM)
            && hole.nominalM != shaft.nominalM) {
            report.notes.push_back("bore and shaft nominals also differ (" +
                                   seat_text::Millimetres(hole.nominalM) + " mm vs " +
                                   seat_text::Millimetres(shaft.nominalM) +
                                   " mm), so this pair is not a seat fit at all");
        }
        return report;
    }

    // A seat fit needs one common basic size. The tolerance arithmetic alone
    // cannot catch a wrong pairing: a d25 shaft in a d30 bore would otherwise
    // read as a generous clearance fit and the shaft would fall through.
    if (holeCheck.limits.nominalNm != shaftCheck.limits.nominalNm) {
        report.fit = SeatFitKind::Undetermined;
        report.codes.push_back("E_FIT_SIZE_MISMATCH");
        report.notes.push_back("basic sizes differ (" + seat_text::Millimetres(hole.nominalM) +
                               " mm vs " + seat_text::Millimetres(shaft.nominalM) +
                               " mm); a fit needs one shared nominal");
        return report;
    }

    if (hole.declaration == LimitDeclaration::Exact && shaft.declaration == LimitDeclaration::Exact) {
        report.notes.push_back("both members are authored as exact design dimensions "
                               "(deviation zero on purpose), not as undeclared tolerances");
    }

    report.minClearanceNm = holeCheck.limits.minNm - shaftCheck.limits.maxNm;
    report.maxClearanceNm = holeCheck.limits.maxNm - shaftCheck.limits.minNm;
    report.definite = true;

    if (report.minClearanceNm > 0) {
        report.fit = SeatFitKind::Clearance;
    } else if (report.minClearanceNm == 0) {
        // Guaranteed non-interference, but the tightest permissible pair is
        // line-to-line: not a silent "snap it" answer.
        report.fit = SeatFitKind::Clearance;
        report.codes.push_back("W_FIT_ZERO_ENDPOINT");
        report.notes.push_back("minimum clearance is exactly zero: the tightest permissible "
                               "sizes touch line-to-line");
    } else if (report.maxClearanceNm > 0) {
        report.fit = SeatFitKind::Transition;
        report.codes.push_back("W_FIT_TRANSITION");
        report.notes.push_back("the clearance interval straddles zero (" + report.ClearanceText() +
                               "): sometimes clearance, sometimes press");
    } else if (report.maxClearanceNm == 0) {
        report.fit = SeatFitKind::Interference;
        report.codes.push_back("E_FIT_INTERFERENCE");
        report.codes.push_back("W_FIT_ZERO_ENDPOINT");
        report.notes.push_back("no size combination clears: the loosest permissible pair is "
                               "line-to-line, every other pair presses");
    } else {
        report.fit = SeatFitKind::Interference;
        report.codes.push_back("E_FIT_INTERFERENCE");
        report.notes.push_back("interference " + seat_text::Micrometres(-report.maxClearanceNm) +
                               " um to " + seat_text::Micrometres(-report.minClearanceNm) +
                               " um: assembly needs a press or shrink process");
    }
    return report;
}

// ============================================================================
// SNAP ELIGIBILITY
// ============================================================================

enum class SeatSnapEligibility : std::uint8_t {
    /// No seat verdict has been recorded for this occurrence; the caller's
    /// previous behaviour applies. Never returned by EvaluateSeatSnap.
    Unchecked,
    Allowed,
    NeedsConfirmation,
    Blocked,
};

inline std::string ToString(SeatSnapEligibility eligibility) {
    switch (eligibility) {
        case SeatSnapEligibility::Unchecked: return "unchecked";
        case SeatSnapEligibility::Allowed: return "allowed";
        case SeatSnapEligibility::NeedsConfirmation: return "needs-confirmation";
        case SeatSnapEligibility::Blocked: return "blocked";
    }
    return "blocked";
}

/// Policy a caller uses to turn a fit class into a snap decision.
struct SeatSnapPolicy {
    /// Accept a transition fit as snappable. Default false: it is Marginal, so
    /// the user has to confirm (PART_PORT_CONTRACT §5).
    bool acceptTransitionFit = false;
    /// Accept a clearance fit whose minimum is exactly zero.
    bool acceptZeroMinimumClearance = false;
};

struct SeatSnapDecision {
    SeatSnapEligibility eligibility = SeatSnapEligibility::Blocked;
    std::string code;
    std::string detail;

    [[nodiscard]] bool Allowed() const { return eligibility == SeatSnapEligibility::Allowed; }
};

inline SeatSnapDecision EvaluateSeatSnap(const SeatFitReport& fit,
                                         const SeatSnapPolicy& policy = {}) {
    SeatSnapDecision decision;
    if (fit.rejected) {
        decision.eligibility = SeatSnapEligibility::Blocked;
        decision.code = fit.codes.empty() ? "E_FIT_LIMITS_INVALID" : fit.codes.front();
        decision.detail = "the limit pair is malformed (" + decision.code + "); nothing was classified";
        return decision;
    }
    if (!fit.definite) {
        decision.eligibility = SeatSnapEligibility::Blocked;
        decision.code = fit.HasCode("E_FIT_SIZE_MISMATCH") ? "E_FIT_SIZE_MISMATCH"
                                                           : "E_FIT_LIMITS_UNDECLARED";
        decision.detail = "the fit is undetermined; declare limits for both members before snapping";
        return decision;
    }
    switch (fit.fit) {
        case SeatFitKind::Clearance:
            if (fit.minClearanceNm == 0 && !policy.acceptZeroMinimumClearance) {
                decision.eligibility = SeatSnapEligibility::NeedsConfirmation;
                decision.code = "W_FIT_ZERO_ENDPOINT";
                decision.detail = "minimum clearance is exactly zero; confirm the line-to-line seat";
            } else {
                decision.eligibility = SeatSnapEligibility::Allowed;
                decision.code = "N_FIT_CLEARANCE";
                decision.detail = "guaranteed clearance " + fit.ClearanceText();
            }
            return decision;
        case SeatFitKind::Transition:
            decision.code = "W_FIT_TRANSITION";
            decision.detail = "transition fit " + fit.ClearanceText();
            decision.eligibility = policy.acceptTransitionFit ? SeatSnapEligibility::Allowed
                                                             : SeatSnapEligibility::NeedsConfirmation;
            if (policy.acceptTransitionFit) {
                decision.code = "N_FIT_TRANSITION_ACCEPTED";
                decision.detail = "transition fit accepted by policy: " + fit.ClearanceText();
            }
            return decision;
        case SeatFitKind::Interference:
            decision.eligibility = SeatSnapEligibility::Blocked;
            decision.code = "E_FIT_INTERFERENCE";
            decision.detail = "interference fit " + fit.ClearanceText() +
                              "; the parts cannot be assembled by snapping";
            return decision;
        case SeatFitKind::Undetermined:
        default:
            decision.eligibility = SeatSnapEligibility::Blocked;
            decision.code = "E_FIT_LIMITS_UNDECLARED";
            decision.detail = "no fit class was decided";
            return decision;
    }
}

// ============================================================================
// DEFINITIONS AND OCCURRENCES
// ============================================================================

enum class SeatRole : std::uint8_t {
    HousingBore,
    BearingBore,
    ShaftJournal,
    BearingOuterRing,
};

inline std::string ToString(SeatRole role) {
    switch (role) {
        case SeatRole::HousingBore: return "housing-bore";
        case SeatRole::BearingBore: return "bearing-bore";
        case SeatRole::ShaftJournal: return "shaft-journal";
        case SeatRole::BearingOuterRing: return "bearing-outer-ring";
    }
    return "housing-bore";
}

inline bool SeatRoleIsBore(SeatRole role) {
    return role == SeatRole::HousingBore || role == SeatRole::BearingBore;
}
inline bool SeatRoleIsShaft(SeatRole role) {
    return role == SeatRole::ShaftJournal || role == SeatRole::BearingOuterRing;
}

/// @brief One reusable part definition (identity + revision + diameter limits).
struct SeatPartDefinition {
    std::string definitionId;  ///< stable part identity, e.g. `BRG-6202`
    std::uint32_t revision = 1;
    std::string name;
    SeatRole role = SeatRole::HousingBore;
    SeatDiameter diameter;
};

/// @brief One occurrence placed in the assembly; pins an exact revision.
struct SeatOccurrence {
    std::uint32_t instanceId = 0;  ///< assembly occurrence id used by AttachmentManager
    std::string occurrenceId;      ///< persisted occurrence identity (assignment 13.001)
    std::string definitionId;
    std::uint32_t pinnedRevision = 1;
};

/// @brief Definition catalog and placed occurrences, kept separately.
///
/// Revising a definition never rewrites an occurrence: the occurrence keeps
/// pinning the revision it was placed with, and `SeatFitIsStale` reports which
/// cached reports the revision invalidated.
class SeatDefinitionStore {
public:
    bool AddDefinition(SeatPartDefinition definition, std::string& diagnostic) {
        diagnostic.clear();
        if (definition.definitionId.empty()) {
            diagnostic = "E_SEAT_DEFINITION_ID: a definition needs a stable, non-empty id";
            return false;
        }
        if (definition.revision == 0) {
            diagnostic = "E_SEAT_DEFINITION_REVISION: a definition revision starts at 1";
            return false;
        }
        const SeatLimitCheck check = CheckSeatLimits(definition.diameter);
        if (check.status != SeatLimitStatus::Ok && check.status != SeatLimitStatus::Undeclared) {
            diagnostic = check.code + ": " + check.detail;
            return false;
        }
        if (FindDefinition(definition.definitionId, definition.revision) != nullptr) {
            diagnostic = "E_SEAT_DEFINITION_DUPLICATE: " + definition.definitionId + " rev " +
                         std::to_string(definition.revision) + " is already registered";
            return false;
        }
        if (const SeatPartDefinition* latest = FindLatest(definition.definitionId);
            latest != nullptr && definition.revision != latest->revision + 1) {
            diagnostic = "E_SEAT_DEFINITION_REVISION: " + definition.definitionId + " rev " +
                         std::to_string(definition.revision) + " does not follow the registered rev " +
                         std::to_string(latest->revision) + " (the next revision is " +
                         std::to_string(latest->revision + 1) + ")";
            return false;
        }
        m_definitions.push_back(std::move(definition));
        return true;
    }

    /// Append the next revision with new limits. Placements keep their pin.
    bool ReviseDefinition(const std::string& definitionId, const SeatDiameter& diameter,
                          std::string& diagnostic, std::string name = {}) {
        diagnostic.clear();
        const SeatPartDefinition* latest = FindLatest(definitionId);
        if (latest == nullptr) {
            diagnostic = "E_SEAT_DEFINITION_UNKNOWN: " + definitionId + " is not registered";
            return false;
        }
        SeatPartDefinition revised = *latest;
        revised.revision = latest->revision + 1;
        revised.diameter = diameter;
        if (!name.empty()) revised.name = std::move(name);
        if (revised.diameter.source.empty()) {
            revised.diameter.source = definitionId + " rev " + std::to_string(revised.revision);
        }
        std::string addDiagnostic;
        if (!AddDefinition(std::move(revised), addDiagnostic)) {
            diagnostic = addDiagnostic;
            return false;
        }
        return true;
    }

    [[nodiscard]] const SeatPartDefinition* FindDefinition(const std::string& definitionId,
                                                           std::uint32_t revision) const {
        for (auto it = m_definitions.rbegin(); it != m_definitions.rend(); ++it) {
            if (it->definitionId == definitionId && it->revision == revision) return &*it;
        }
        return nullptr;
    }

    [[nodiscard]] const SeatPartDefinition* FindLatest(const std::string& definitionId) const {
        const SeatPartDefinition* latest = nullptr;
        for (const SeatPartDefinition& definition : m_definitions) {
            if (definition.definitionId != definitionId) continue;
            if (latest == nullptr || definition.revision > latest->revision) latest = &definition;
        }
        return latest;
    }

    bool AddOccurrence(SeatOccurrence occurrence, std::string& diagnostic) {
        diagnostic.clear();
        if (occurrence.instanceId == 0) {
            diagnostic = "E_SEAT_OCCURRENCE_ID: an occurrence needs a non-zero instance id";
            return false;
        }
        if (FindOccurrence(occurrence.instanceId) != nullptr) {
            diagnostic = "E_SEAT_OCCURRENCE_DUPLICATE: instance " +
                         std::to_string(occurrence.instanceId) + " is already placed";
            return false;
        }
        if (FindDefinition(occurrence.definitionId, occurrence.pinnedRevision) == nullptr) {
            diagnostic = "E_SEAT_DEFINITION_UNKNOWN: occurrence " +
                         (occurrence.occurrenceId.empty() ? std::to_string(occurrence.instanceId)
                                                          : occurrence.occurrenceId) +
                         " pins " + occurrence.definitionId + " rev " +
                         std::to_string(occurrence.pinnedRevision) + ", which is not registered";
            return false;
        }
        m_occurrences.push_back(std::move(occurrence));
        return true;
    }

    [[nodiscard]] const SeatOccurrence* FindOccurrence(std::uint32_t instanceId) const {
        for (const SeatOccurrence& occurrence : m_occurrences) {
            if (occurrence.instanceId == instanceId) return &occurrence;
        }
        return nullptr;
    }

    [[nodiscard]] const SeatPartDefinition* DefinitionFor(std::uint32_t instanceId) const {
        const SeatOccurrence* occurrence = FindOccurrence(instanceId);
        if (occurrence == nullptr) return nullptr;
        return FindDefinition(occurrence->definitionId, occurrence->pinnedRevision);
    }

    [[nodiscard]] std::size_t DefinitionCount() const { return m_definitions.size(); }
    [[nodiscard]] std::size_t OccurrenceCount() const { return m_occurrences.size(); }

private:
    std::vector<SeatPartDefinition> m_definitions;
    std::vector<SeatOccurrence> m_occurrences;
};

/// @brief Fit report and snap decision for one bore/shaft occurrence pair.
struct SeatPairFit {
    SeatFitReport fit;
    SeatSnapDecision snap;
    std::uint32_t holeInstanceId = 0;
    std::uint32_t shaftInstanceId = 0;
};

inline std::string OccurrenceLabel(const SeatOccurrence& occurrence) {
    if (!occurrence.occurrenceId.empty()) return occurrence.occurrenceId;
    return "instance " + std::to_string(occurrence.instanceId);
}

/// @brief Resolve two occurrences through the definitions they pin and classify the fit.
inline SeatPairFit EvaluateSeatPair(const SeatDefinitionStore& store, std::uint32_t holeInstanceId,
                                    std::uint32_t shaftInstanceId,
                                    const SeatSnapPolicy& policy = {}) {
    SeatPairFit pair;
    pair.holeInstanceId = holeInstanceId;
    pair.shaftInstanceId = shaftInstanceId;

    const SeatOccurrence* holeOccurrence = store.FindOccurrence(holeInstanceId);
    const SeatOccurrence* shaftOccurrence = store.FindOccurrence(shaftInstanceId);
    if (holeOccurrence == nullptr || shaftOccurrence == nullptr) {
        pair.fit.rejected = true;
        pair.fit.codes.push_back("E_SEAT_OCCURRENCE_UNKNOWN");
        pair.fit.notes.push_back(holeOccurrence == nullptr
                                     ? "bore: instance " + std::to_string(holeInstanceId) +
                                           " is not a placed occurrence"
                                     : "shaft: instance " + std::to_string(shaftInstanceId) +
                                           " is not a placed occurrence");
        pair.snap = EvaluateSeatSnap(pair.fit, policy);
        return pair;
    }
    if (holeInstanceId == shaftInstanceId) {
        pair.fit.rejected = true;
        pair.fit.codes.push_back("E_SEAT_SELF_MATE");
        pair.fit.notes.push_back("the bore and the shaft are the same occurrence");
        pair.snap = EvaluateSeatSnap(pair.fit, policy);
        return pair;
    }

    const SeatPartDefinition* holeDefinition =
        store.FindDefinition(holeOccurrence->definitionId, holeOccurrence->pinnedRevision);
    const SeatPartDefinition* shaftDefinition =
        store.FindDefinition(shaftOccurrence->definitionId, shaftOccurrence->pinnedRevision);
    if (holeDefinition == nullptr || shaftDefinition == nullptr) {
        pair.fit.rejected = true;
        pair.fit.codes.push_back("E_SEAT_DEFINITION_UNKNOWN");
        pair.fit.notes.push_back("an occurrence pins a definition revision that is no longer registered");
        pair.snap = EvaluateSeatSnap(pair.fit, policy);
        return pair;
    }
    if (!SeatRoleIsBore(holeDefinition->role) || !SeatRoleIsShaft(shaftDefinition->role)) {
        pair.fit.rejected = true;
        pair.fit.codes.push_back("E_SEAT_ROLE");
        pair.fit.notes.push_back("expected a bore occurrence (" + OccurrenceLabel(*holeOccurrence) +
                                 ", role " + ToString(holeDefinition->role) +
                                 ") and a shaft occurrence (" + OccurrenceLabel(*shaftOccurrence) +
                                 ", role " + ToString(shaftDefinition->role) + ")");
        pair.snap = EvaluateSeatSnap(pair.fit, policy);
        return pair;
    }

    pair.fit = ClassifySeatFit(holeDefinition->diameter, shaftDefinition->diameter);
    pair.fit.holeDefinitionId = holeDefinition->definitionId;
    pair.fit.holeRevision = holeDefinition->revision;
    pair.fit.shaftDefinitionId = shaftDefinition->definitionId;
    pair.fit.shaftRevision = shaftDefinition->revision;
    // Prefer the known source text over the caller's (possibly empty) one.
    if (pair.fit.hole.source.empty()) pair.fit.hole.source = holeDefinition->name;
    if (pair.fit.shaft.source.empty()) pair.fit.shaft.source = shaftDefinition->name;
    pair.snap = EvaluateSeatSnap(pair.fit, policy);
    return pair;
}

/// @brief True when a definition now holds a newer revision than the report read.
///
/// A cached report may only be shown while both revisions it read are still
/// current. Revising one definition therefore invalidates exactly the reports
/// that used the old limits.
inline bool SeatFitIsStale(const SeatDefinitionStore& store, const SeatFitReport& report) {
    if (report.holeDefinitionId.empty() || report.shaftDefinitionId.empty()) return false;
    const SeatPartDefinition* holeLatest = store.FindLatest(report.holeDefinitionId);
    const SeatPartDefinition* shaftLatest = store.FindLatest(report.shaftDefinitionId);
    if (holeLatest == nullptr || shaftLatest == nullptr) return true;
    return holeLatest->revision != report.holeRevision || shaftLatest->revision != report.shaftRevision;
}

// ============================================================================
// MANAGER-SIDE GATE (defined once in src/Assembly/AttachmentManager.cpp)
// ============================================================================

/// Record the verdict for the two occurrences of a seat. The manager consults
/// the latest registration when it offers a snap or places an attachment.
bool RegisterSeatPairFit(const SeatPairFit& pair);

/// The recorded verdict, or `Unchecked` when this occurrence is not a seat.
SeatSnapDecision SeatSnapDecisionForInstance(std::uint32_t instanceId);

/// Inspector line for this occurrence, or empty when it is not a seat.
std::string SeatInspectorLineForInstance(std::uint32_t instanceId);

bool HasRegisteredSeatFit(std::uint32_t instanceId);

void ClearSeatFitRegistry();

} // namespace SZM::Assembly
