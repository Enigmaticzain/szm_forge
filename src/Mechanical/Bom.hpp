#pragma once

/**
 * @file Bom.hpp
 * @brief Canonical bill of materials, mass, centre of mass and inertia tensor
 *        (Roadmap Plan 03, batch 03C).
 *
 * Why this exists next to `Assembly/AssemblyGraph.hpp`
 * ---------------------------------------------------
 * The shipped `AssemblyGraphManager` already aggregates quantity and total mass
 * (`GenerateBOM`, `CalculateMassProperties`), but it cannot support a
 * defensible BOM for this plan because:
 *
 *   1. `BOMEntry` has no provenance, source key or unit — all required by the
 *      plan's acceptance gates and by 03A's contract;
 *   2. mass is a bare `float` with no `Provenance` flag, so "unavailable" is
 *      indistinguishable from "zero";
 *   3. there is **no inertias aggregation at all** — only translation moments
 *      for the centre of mass, which is the easy half;
 *   4. entries are returned in `unordered_map` iteration order, so two runs can
 *      produce different BOM rows (no stable ordering for persistence/diffing).
 *
 * This module reuses the 03A catalogue records (`PartDefinition`, which carries
 * `MassProperty` + `Provenance`) and 03B's placement transforms, and leaves the
 * legacy class untouched so existing callers keep working. See
 * docs/mechanical/BOM_AND_MASS_CONTRACT.md.
 *
 * Honesty rules
 * -------------
 * - A missing mass property is **never** treated as 0 kg. It is reported as
 *   unavailable and excluded from the totals, with a note.
 * - A missing inertia tensor is never estimated. The aggregate tensor is
 *   reported as `Unavailable` while mass and COM remain valid.
 * - Every derived number carries the weakest provenance it depends on.
 */

#include <array>
#include <string>
#include <vector>

#include "Mechanical/Ports.hpp"
#include "Mechanical/Snap.hpp"

namespace SZM::Mechanical {

/// One placed occurrence of a catalogue part in an assembly.
struct AssemblyOccurrence {
    std::string instanceName;   ///< unique-ish label for this occurrence
    std::string partId;         ///< must resolve in the 03A catalogue
    Transform3 placement;       ///< part-local -> assembly coordinates
    int quantity = 1;           ///< >1 only for genuinely identical placements
    std::string materialOverride;  ///< empty = use the catalogue material facts
    std::string notes;
};

/// One aggregated BOM line (stable, sortable).
struct BomLine {
    std::string partId;
    std::string name;
    std::string category;
    std::string standard;
    std::string sourceKey;      ///< 03A provenance key, e.g. "ISO15-2017"
    int quantity = 0;

    bool massAvailable = false;
    double unitMassKg = 0.0;
    double totalMassKg = 0.0;
    Provenance massProvenance = Provenance::Unavailable;
    std::string massMethod;

    bool inertiaAvailable = false;
    std::array<double, 6> unitInertia{};  ///< Ixx Iyy Izz Ixy Iyz Ixz about the unit COM
    std::string inertiaMethod;

    std::vector<std::string> instances;   ///< occurrence names, sorted
    std::vector<std::string> notes;
};

struct BomTotals {
    int occurrenceCount = 0;      ///< placed instances
    int lineCount = 0;            ///< distinct part ids
    int unavailableMassCount = 0; ///< occurrences with no mass property

    bool massComplete = false;
    double totalMassKg = 0.0;
    bool centreOfMassValid = false;
    Vec3 centreOfMass;

    bool inertiaComplete = false;
    /// Aggregate inertia about the assembly centre of mass, axes parallel to the
    /// assembly frame. Row-major symmetric components: Ixx Iyy Izz Ixy Iyz Ixz.
    std::array<double, 6> inertia{};
    Provenance inertiaProvenance = Provenance::Unavailable;
    std::string inertiaMethod;

    /// Weakest provenance of any contributing mass.
    Provenance massProvenance = Provenance::Unavailable;
    std::vector<std::string> notes;
};

struct BomResult {
    bool valid = false;
    std::string error;
    std::vector<BomLine> lines;   ///< sorted by partId
    BomTotals totals;
};

/**
 * @brief Build the canonical BOM for a set of occurrences.
 *
 * Parts that do not resolve in the catalogue make the whole result invalid:
 * a BOM that silently drops a component is worse than no BOM.
 */
[[nodiscard]] BomResult BuildBom(const std::vector<AssemblyOccurrence>& occurrences);

/**
 * @brief Rotate a symmetric 3x3 inertia tensor and translate it to a new origin.
 *
 * `inertia` is about `fromPoint`, in the frame of `referenceRotation`.
 * The result is about `toPoint`, in the frame obtained by `rotation`.
 * Uses the parallel-axis theorem with the full tensor form
 * (I' = R I R^T + m (|d|^2 E - d d^T)).
 */
[[nodiscard]] std::array<double, 6> TransportInertia(const std::array<double, 6>& inertia,
                                                     double mass,
                                                     const Transform3& referenceRotation,
                                                     const Vec3& fromPoint, const Vec3& toPoint);

/// Principal moments (eigenvalues) of a symmetric tensor, sorted ascending.
[[nodiscard]] std::array<double, 3> PrincipalMoments(const std::array<double, 6>& inertia);

/// Determinant of the symmetric tensor (product of principal moments).
[[nodiscard]] double TensorDeterminant(const std::array<double, 6>& inertia);

}  // namespace SZM::Mechanical
