#pragma once

/**
 * @file Kinematics.hpp
 * @brief Gear-train kinematics: direction, ratio and power transmission
 *        (Roadmap Plan 03, batch 03C).
 *
 * What this file is, and is not
 * -----------------------------
 * These are *kinematic* relations only: tooth counts, rotational direction and
 * the ideal (geometric) ratio. Power transmission is computed with an
 * **explicit, caller-supplied efficiency**, never a default that looks like a
 * measurement. There is no rating calculation here — allowable torque, bending
 * stress and wear are ISO 6336 / AGMA territory and are deliberately out of
 * scope for this batch (see docs/reports/ROADMAP_2026-12-07_PLAN_03_03C.md).
 *
 * Sign convention
 * ---------------
 * Rotation is signed about the +Z axis of the gear's own reference frame,
 * positive counter-clockwise seen from +Z. Under that convention two **external**
 * gears in mesh turn in opposite directions, so an external mesh contributes a
 * factor of -1 to the direction. An internal (ring) mesh contributes +1.
 *
 * Ratio convention
 * ----------------
 * `ratio` is the *magnitude* of the speed reduction from input to output:
 *
 *     ratio = omega_output / omega_input
 *
 * so a ratio < 1 is a speed reduction (a "6:1 reducer" has ratio 1/6). This is
 * recorded explicitly because the opposite convention is common in industry and
 * a silent mismatch would invert every result downstream. The 03D acceptance
 * gate ("48 -> 32 teeth changes 6:1 to 4:1") is expressed as a *reduction*; see
 * `ReductionRatio()` and the fixture for the mapping.
 */

#include <cstdint>
#include <string>
#include <vector>

namespace SZM::Mechanical {

/// How two members of a mesh interact geometrically.
enum class MeshType : std::uint8_t {
    External,  ///< two external spur/helical gears: direction reverses
    Internal,  ///< external pinion inside a ring gear: direction preserved
};

[[nodiscard]] std::string ToString(MeshType type);

/**
 * @brief Efficiency of one mesh, with its provenance stated by the caller.
 *
 * There is deliberately **no default value** that implies a measurement. The
 * struct is value-initialised to `Available = false` so an unfilled efficiency
 * cannot silently contribute 1.0 to a power calculation.
 */
struct MeshEfficiency {
    bool available = false;
    double value = 0.0;       ///< dimensionless, 0 < value <= 1
    std::string basis;        ///< where the number came from, e.g. "per ISO/TR 14179-2 figure 12"
    std::string notes;

    [[nodiscard]] static MeshEfficiency Unavailable(const std::string& why);

    /// True only when present and physically plausible (0 < eta <= 1).
    [[nodiscard]] bool IsUsable() const;
};

/// One gear in a train.
struct GearStage {
    std::string partId;   ///< catalogue id, e.g. "GEAR-M2-Z48"
    int teeth = 0;        ///< must be >= 3 for a sensible involute gear
    MeshType mesh = MeshType::External;
    MeshEfficiency efficiency;

    [[nodiscard]] bool IsValid() const { return teeth >= 3; }
};

/// Result of evaluating a train. Every derived number is reported, including
/// the ones that are "just" the input echo, so a caller never has to reconstruct
/// what the calculator actually used.
struct TrainResult {
    bool valid = false;
    std::string error;              ///< non-empty only when valid == false

    int stageCount = 0;             ///< number of meshes (gears - 1)

    /// Ideal geometric ratio omega_out / omega_in (magnitude, no efficiency).
    double idealRatio = 1.0;

    /// Signed ideal ratio including direction: negative = output turns opposite
    /// to input. magnitude == idealRatio.
    double signedRatio = 1.0;

    /// Signed speed ratio including an optional efficiency-aware torque chain.
    /// Equal to signedRatio when every mesh efficiency is usable; otherwise the
    /// ideal value is still reported and `efficiencyComplete` is false.
    bool efficiencyComplete = false;

    /// Product of mesh efficiencies, or 0 when incomplete *and* unusable.
    double overallEfficiency = 0.0;

    /// Input -> output torque ratio, i.e. tau_out / tau_in.
    /// Ideal is 1 / idealRatio. With efficiency eta: 1 / (idealRatio * eta).
    double torqueRatioIdeal = 1.0;
    double torqueRatioWithEfficiency = 0.0;

    /// Human-readable chain, e.g. "z48 (ext) -> z32 (ext) | -1 | eta n/a".
    std::string chain;

    std::vector<std::string> notes;
};

/**
 * @brief Evaluate a gear train from its stages (input gear first).
 *
 * `stages` must contain at least two gears. Every consecutive pair forms one
 * mesh; the mesh type and efficiency are taken from the *driven* gear
 * (`stages[i]` for i >= 1), which is how gearbox data sheets usually record a
 * stage.
 *
 * Returns an invalid result (never throws, never guesses) when:
 *  - fewer than two stages are supplied;
 *  - a stage has teeth < 3;
 *  - a tooth count would produce a non-finite or zero ratio.
 */
[[nodiscard]] TrainResult EvaluateGearTrain(const std::vector<GearStage>& stages);

/**
 * @brief Magnitude of the reduction, i.e. `1 / idealRatio`.
 *
 * A "6:1" reducer therefore returns 6.0. Provided as a named helper so the
 * convention cannot be misread at a call site.
 */
[[nodiscard]] double ReductionRatio(double idealRatio);

/**
 * @brief Two-stage train from four gears: A -> B on one shaft, C -> D on another.
 *
 * Shafts: A and C share the input shaft, B and C share the intermediate shaft,
 * B and D are the meshing pairs. Concretely the chain is A -> B, C -> D with B
 * and C fixed to the same shaft, so
 *
 *     ratio = (B/A) * (D/C)   and the reduction is A*C / (B*D).
 *
 * Why four gears and not three
 * ----------------------------
 * The obvious three-gear helper (A -> B -> C) is useless for change studies:
 * the middle gear cancels, so the ratio is exactly A/C **whatever B is**. The
 * 03D acceptance gate ("48 -> 32 teeth changes 6:1 to 4:1") is *impossible* in
 * a three-gear chain for an output-gear change (it would need A/48 = 6 and
 * A/32 = 4, i.e. A = 288 and A = 128 simultaneously). With a real two-stage
 * train the gate is satisfiable, and the 48 -> 32 change is on the **input**
 * gear A, not the output -- verified: A(48) B(24) C(36) D(12) is exactly 6:1,
 * and A = 32 gives exactly 4:1.
 *
 * Pure arithmetic on tooth counts: it does not re-validate centre distances,
 * which a real tooth change alters and 03D must check separately.
 */
[[nodiscard]] TrainResult EvaluateTwoStageReduction(int teethA, int teethB, int teethC,
                                                    int teethD);

/// Direction sign of an ideal train with the given mesh sequence.
[[nodiscard]] int DirectionSign(const std::vector<MeshType>& meshes);

/// Belt/chain drives: ratio from pitch diameters, with the explicit assumption
/// that there is no slip. Returns 0 for a non-positive driver diameter.
[[nodiscard]] double BeltRatio(double driverPitchDiameter, double drivenPitchDiameter);

}  // namespace SZM::Mechanical
