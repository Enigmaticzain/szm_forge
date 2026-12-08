#include "Mechanical/Snap.hpp"

#include <cmath>
#include <sstream>

namespace SZM::Mechanical {

namespace {

constexpr double kTiny = 1e-12;

struct Mat3 {
    double m[9];

    static Mat3 FromArray(const double (&values)[9]) {
        Mat3 out{};
        for (int i = 0; i < 9; ++i) out.m[i] = values[i];
        return out;
    }
};

Mat3 Mul(const Mat3& a, const Mat3& b) {
    Mat3 r{};
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            double sum = 0.0;
            for (int k = 0; k < 3; ++k) sum += a.m[row * 3 + k] * b.m[k * 3 + col];
            r.m[row * 3 + col] = sum;
        }
    }
    return r;
}

Vec3 MulVec(const Mat3& a, const Vec3& v) {
    return {a.m[0] * v.x + a.m[1] * v.y + a.m[2] * v.z,
            a.m[3] * v.x + a.m[4] * v.y + a.m[5] * v.z,
            a.m[6] * v.x + a.m[7] * v.y + a.m[8] * v.z};
}

Mat3 Transpose(const Mat3& a) {
    return Mat3{{a.m[0], a.m[3], a.m[6], a.m[1], a.m[4], a.m[7], a.m[2], a.m[5], a.m[8]}};
}

Mat3 Identity() { return Mat3{{1, 0, 0, 0, 1, 0, 0, 0, 1}}; }

/// Rotation of `angle` radians about unit `axis` (Rodrigues).
Mat3 AxisAngle(const Vec3& axis, double angle) {
    const double c = std::cos(angle);
    const double s = std::sin(angle);
    const double t = 1.0 - c;
    const double x = axis.x, y = axis.y, z = axis.z;
    return Mat3{{t * x * x + c,     t * x * y - s * z, t * x * z + s * y,
                 t * x * y + s * z, t * y * y + c,     t * y * z - s * x,
                 t * x * z - s * y, t * y * z + s * x, t * z * z + c}};
}

/// Rotation taking unit `from` onto unit `to` through the shortest arc.
Mat3 RotationBetween(const Vec3& from, const Vec3& to, bool* ok) {
    *ok = true;
    const double dot = from.Dot(to);
    // The aligned test must be bounded on BOTH sides. Written as
    // `dot > 1 - 1e-12` it also matches dot = -1, so the anti-parallel branch
    // below was unreachable and every 180 deg flip silently returned identity.
    if (dot > 1.0 - 1e-12) return Identity();
    if (dot < -1.0 + 1e-12) {
        // Anti-parallel: the axis must be perpendicular to `to` (equivalently to
        // `from`), otherwise the 180 deg turn sends the vector back where it
        // started. Using `from x X` is wrong for any axis-aligned vector --
        // from x X = -to for from = +Z, so the "flip" was a no-op and the
        // reported residuals said success. Build the frame from `to` instead.
        Vec3 candidate = to.Cross({1.0, 0.0, 0.0});
        if (candidate.Norm() < 1e-6) candidate = to.Cross({0.0, 1.0, 0.0});
        if (candidate.Norm() < 1e-6) {
            *ok = false;
            return Identity();
        }
        return AxisAngle(candidate.Normalized(), 3.14159265358979323846);
    }
    Vec3 axis = from.Cross(to);
    const double axisNorm = axis.Norm();
    if (axisNorm < kTiny) {
        *ok = false;
        return Identity();
    }
    axis = axis * (1.0 / axisNorm);
    const double angle = std::atan2(axisNorm, dot);
    return AxisAngle(axis, angle);
}

std::string FormatMm(double metres) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(4);
    out << metres * 1000.0;
    return out.str();
}

std::string FormatRad(double radians) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(6);
    out << radians;
    return out.str();
}

}  // namespace

// ---------------------------------------------------------------------------
//  Transform3
// ---------------------------------------------------------------------------

Vec3 Transform3::Apply(const Vec3& point) const {
    const Vec3 rotated{rotation[0] * point.x + rotation[1] * point.y + rotation[2] * point.z,
                       rotation[3] * point.x + rotation[4] * point.y + rotation[5] * point.z,
                       rotation[6] * point.x + rotation[7] * point.y + rotation[8] * point.z};
    return rotated + translation;
}

Vec3 Transform3::ApplyVector(const Vec3& vector) const {
    return {rotation[0] * vector.x + rotation[1] * vector.y + rotation[2] * vector.z,
            rotation[3] * vector.x + rotation[4] * vector.y + rotation[5] * vector.z,
            rotation[6] * vector.x + rotation[7] * vector.y + rotation[8] * vector.z};
}

Transform3 Transform3::Identity() { return Transform3{}; }

Transform3 Compose(const Transform3& a, const Transform3& b) {
    const Mat3 ma = Mat3::FromArray(a.rotation);
    const Mat3 mb = Mat3::FromArray(b.rotation);
    const Mat3 mr = Mul(ma, mb);
    Transform3 out;
    for (int i = 0; i < 9; ++i) out.rotation[i] = mr.m[i];
    out.translation = a.Apply(b.translation);
    return out;
}

Transform3 Inverse(const Transform3& transform) {
    const Mat3 m = Mat3::FromArray(transform.rotation);
    const Mat3 mt = Transpose(m);
    Transform3 out;
    for (int i = 0; i < 9; ++i) out.rotation[i] = mt.m[i];
    out.translation = MulVec(mt, transform.translation) * -1.0;
    return out;
}

double RotationAngleBetween(const Transform3& transform) {
    const double trace =
        transform.rotation[0] + transform.rotation[4] + transform.rotation[8];
    double cosine = (trace - 1.0) * 0.5;
    if (cosine > 1.0) cosine = 1.0;
    if (cosine < -1.0) cosine = -1.0;
    return std::acos(cosine);
}

double NormalizeAngle(double radians) {
    const double twoPi = 2.0 * 3.14159265358979323846;
    double value = std::fmod(radians + 3.14159265358979323846, twoPi);
    if (value < 0.0) value += twoPi;
    return value - 3.14159265358979323846;
}

std::string ToString(SnapIssue issue) {
    switch (issue) {
        case SnapIssue::None: return "none";
        case SnapIssue::DegeneratePortFrame: return "degenerate_port_frame";
        case SnapIssue::MissingReference: return "missing_reference";
    }
    return "none";
}

// ---------------------------------------------------------------------------
//  ComputeSnap
// ---------------------------------------------------------------------------

SnapResult ComputeSnap(const Port& base, const Port& moving, const SnapOptions& options) {
    SnapResult result;

    const Vec3 baseAxis = base.frame.axis;
    const Vec3 movingAxis = moving.frame.axis;
    if (baseAxis.Norm() < 1e-9 || movingAxis.Norm() < 1e-9) {
        result.valid = false;
        result.issue = SnapIssue::DegeneratePortFrame;
        result.notes.push_back("port axis is zero-length; cannot derive an engagement direction");
        return result;
    }
    const Vec3 uBase = baseAxis.Normalized();
    const Vec3 uMoving = movingAxis.Normalized();

    // 1. Rotation: bring the moving axis onto the required engagement direction.
    const Vec3 targetDirection = options.parallelAxes ? uBase : uBase * -1.0;
    bool axisOk = true;
    const Mat3 r1 = RotationBetween(uMoving, targetDirection, &axisOk);
    if (!axisOk) {
        result.valid = false;
        result.issue = SnapIssue::DegeneratePortFrame;
        result.notes.push_back("rotation between axes is undefined");
        return result;
    }

    // 2. Twist about the axis: align reference directions when both exist.
    Mat3 total = r1;
    if (options.alignReferenceDirections) {
        const Vec3 refBase = base.frame.refDir;
        const Vec3 refMoving = moving.frame.refDir;
        if (refBase.Norm() > 1e-9 && refMoving.Norm() > 1e-9) {
            const Vec3 refMovingRotated = MulVec(r1, refMoving.Normalized());
            // Project both reference directions into the plane orthogonal to
            // the target axis, then measure the signed angle between them.
            const Vec3 refBaseProjected = (refBase - uBase * refBase.Dot(uBase)).Normalized();
            const Vec3 refMovingProjected =
                (refMovingRotated - targetDirection * refMovingRotated.Dot(targetDirection)).Normalized();
            if (refBaseProjected.Norm() > 1e-9 && refMovingProjected.Norm() > 1e-9) {
                const double cosine = refBaseProjected.Dot(refMovingProjected);
                const Vec3 cross = refMovingProjected.Cross(refBaseProjected);
                const double sine = cross.Dot(targetDirection);
                const double twist = std::atan2(sine, cosine);
                // The reference alignment must respect the anti-parallel axis
                // convention: with anti-parallel axes the visible twist flips.
                const double applied = options.parallelAxes ? twist : -twist;
                total = Mul(AxisAngle(targetDirection, applied), r1);
                result.twistApplied = applied;
            } else {
                result.issue = SnapIssue::MissingReference;
                result.notes.push_back(
                    "reference direction is parallel to the axis; twist left at zero");
            }
        } else {
            result.issue = SnapIssue::MissingReference;
            result.notes.push_back("a port has no reference direction; twist left at zero");
        }
    }

    // 3. Translation: coincide the origins after rotation.
    //    t = base.origin - R * moving.origin
    const Vec3 rotatedMovingOrigin = MulVec(total, moving.frame.origin);
    result.transform.rotation[0] = total.m[0];
    result.transform.rotation[1] = total.m[1];
    result.transform.rotation[2] = total.m[2];
    result.transform.rotation[3] = total.m[3];
    result.transform.rotation[4] = total.m[4];
    result.transform.rotation[5] = total.m[5];
    result.transform.rotation[6] = total.m[6];
    result.transform.rotation[7] = total.m[7];
    result.transform.rotation[8] = total.m[8];
    result.transform.translation = base.frame.origin - rotatedMovingOrigin;

    // 4. Report residuals honestly (do not assume they are zero).
    const Vec3 movedAxis = MulVec(total, uMoving);
    // Residual against the *intended* direction, signed. Using fabs() would
    // report a perfect snap even when the axes ended up on the wrong side,
    // which is exactly the failure this number exists to catch.
    double dot = movedAxis.Dot(targetDirection);
    if (dot > 1.0) dot = 1.0;
    if (dot < -1.0) dot = -1.0;
    result.residualAxisAngle = std::acos(dot);
    const Vec3 movedOrigin = result.transform.Apply(moving.frame.origin);
    result.residualOriginDistance = (movedOrigin - base.frame.origin).Norm();

    result.valid = true;
    if (result.issue == SnapIssue::MissingReference) {
        result.notes.push_back("snap is valid but rotation about the axis is unconstrained");
    }
    result.notes.push_back("residual axis angle " + FormatRad(result.residualAxisAngle) +
                           " rad, origin offset " + FormatMm(result.residualOriginDistance) +
                           " mm");
    return result;
}

// ---------------------------------------------------------------------------
//  Preview
// ---------------------------------------------------------------------------

bool SnapPreview::CanCommit() const {
    return snap.valid && snap.issue == SnapIssue::None &&
           compatibility.verdict == CompatibilityVerdict::Compatible;
}

bool SnapPreview::NeedsAcknowledgement() const {
    return snap.valid && snap.issue == SnapIssue::None &&
           compatibility.verdict == CompatibilityVerdict::Marginal;
}

bool SnapPreview::CanCommitWithAcknowledgement(bool acknowledged) const {
    return CanCommit() || (acknowledged && NeedsAcknowledgement());
}

std::string SnapPreview::Summary() const {
    if (!snap.valid) {
        return "cannot snap: " + ToString(snap.issue);
    }
    std::ostringstream out;
    out << movingPartId << "." << movingPortId << " -> " << basePartId << "." << basePortId
        << ": " << ToString(compatibility.verdict);
    if (!compatibility.issues.empty()) {
        out << " (" << compatibility.issues.front().code << ": "
            << compatibility.issues.front().detail << ")";
    }
    if (snap.issue == SnapIssue::MissingReference) {
        out << " [twist unconstrained]";
    }
    return out.str();
}

SnapPreview PreviewSnap(const PartDefinition& basePart, const std::string& basePortId,
                        const PartDefinition& movingPart, const std::string& movingPortId,
                        const SnapOptions& options,
                        const CompatibilityOptions& compatibilityOptions) {
    SnapPreview preview;
    preview.basePartId = basePart.partId;
    preview.basePortId = basePortId;
    preview.movingPartId = movingPart.partId;
    preview.movingPortId = movingPortId;

    const Port* base = basePart.FindPort(basePortId);
    const Port* moving = movingPart.FindPort(movingPortId);
    if (base == nullptr || moving == nullptr) {
        preview.snap.valid = false;
        preview.snap.issue = SnapIssue::DegeneratePortFrame;
        preview.snap.notes.push_back(base == nullptr ? "base port not found"
                                                     : "moving port not found");
        return preview;
    }

    preview.snap = ComputeSnap(*base, *moving, options);
    preview.compatibility = CheckCompatibility(*base, *moving, compatibilityOptions);
    return preview;
}

}  // namespace SZM::Mechanical
