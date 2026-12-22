#pragma once

/**
 * @file Snap.hpp
 * @brief Deterministic port-to-port snap placement (Roadmap Plan 03, batch 03B).
 *
 * Snapping answers: *given two ports and a mating convention, what rigid
 * transform moves the moving part so the ports engage?* It is pure geometry on
 * the part-local port frames from 03A — no meshes, no picking, no solver.
 *
 * The result is a **proposal**, never a commit. `PreviewSnap` pairs the
 * transform with the 03A compatibility verdict so the caller must show the
 * user both the motion and the reason it may or may not be allowed.
 */

#include <string>
#include <vector>

#include "Mechanical/Compatibility.hpp"
#include "Mechanical/Ports.hpp"

namespace SZM::Mechanical {

/// Rigid transform: p_parent = rotation * p_local + translation.
struct Transform3 {
    double rotation[9] = {1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0};
    Vec3 translation;

    [[nodiscard]] Vec3 Apply(const Vec3& point) const;
    [[nodiscard]] Vec3 ApplyVector(const Vec3& vector) const;  ///< rotation only
    [[nodiscard]] static Transform3 Identity();
};

/// Compose: result = a * b (apply b first, then a).
[[nodiscard]] Transform3 Compose(const Transform3& a, const Transform3& b);
[[nodiscard]] Transform3 Inverse(const Transform3& transform);
[[nodiscard]] double RotationAngleBetween(const Transform3& transform);
[[nodiscard]] double NormalizeAngle(double radians);

enum class SnapIssue : std::uint8_t {
    None,
    DegeneratePortFrame,   ///< axis or reference direction is zero / parallel
    MissingReference,      ///< refDir unusable; twist left unconstrained (reported)
};

[[nodiscard]] std::string ToString(SnapIssue issue);

struct SnapOptions {
    /**
     * @brief Mate axes anti-parallel (default) or parallel.
     *
     * Anti-parallel is the normal engagement convention: a shaft axis points
     * along +Z of the part and enters a bore whose outward normal points -Z.
     * Parallel is used for co-directional datums (e.g. two gear axes).
     */
    bool parallelAxes = false;

    /**
     * @brief Rotate about the axis so the ports' reference directions align.
     *
     * When false the twist is left at zero (minimum rotation from the current
     * pose), which is what a "free rotate" preview wants.
     */
    bool alignReferenceDirections = true;
};

struct SnapResult {
    bool valid = false;
    SnapIssue issue = SnapIssue::None;
    Transform3 transform;          ///< move the moving part by this
    double residualAxisAngle = 0.0;    ///< radians, axis misalignment after snap
    double residualOriginDistance = 0.0;  ///< metres
    double twistApplied = 0.0;     ///< radians rotated about the axis
    std::vector<std::string> notes;
};

/**
 * @brief Compute the transform that mates `moving` onto `base`.
 *
 * Post-condition when valid: the moving port's origin lands on the base port's
 * origin, its axis is anti-parallel (or parallel) to the base axis, and its
 * reference direction is aligned when requested. Residuals are reported, not
 * assumed: the caller can assert them against a placement tolerance.
 */
[[nodiscard]] SnapResult ComputeSnap(const Port& base, const Port& moving,
                                     const SnapOptions& options = {});

/// A preview record: propose motion + reason. Nothing is committed.
struct SnapPreview {
    SnapResult snap;
    CompatibilityResult compatibility;
    std::string basePartId;
    std::string basePortId;
    std::string movingPartId;
    std::string movingPortId;

    /**
     * @brief True only when the geometry is exact *and* the fit is a declared
     *        clearance.
     *
     * Deliberately stricter than `CompatibilityResult::IsCompatible()`, which
     * also accepts Marginal because a transition fit *can* physically seat.
     * A transition fit may also require a press, so it is never committed
     * silently: see `NeedsAcknowledgement()`.
     */
    [[nodiscard]] bool CanCommit() const;

    /// Marginal fit: physically possible, but the caller must ask the user.
    [[nodiscard]] bool NeedsAcknowledgement() const;

    /// Commit gate for an explicit acknowledgement flow.
    [[nodiscard]] bool CanCommitWithAcknowledgement(bool acknowledged) const;
    /// Human-readable reason, first blocking issue or the fit summary.
    [[nodiscard]] std::string Summary() const;
};

[[nodiscard]] SnapPreview PreviewSnap(const PartDefinition& basePart, const std::string& basePortId,
                                      const PartDefinition& movingPart, const std::string& movingPortId,
                                      const SnapOptions& options = {},
                                      const CompatibilityOptions& compatibilityOptions = {});

}  // namespace SZM::Mechanical
