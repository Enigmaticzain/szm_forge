#include "RigidBody.hpp"
#include "../Core/ErrorHandling.hpp"
#include "../Core/ConfigConstants.hpp"
#include <cmath>
#include <algorithm>
#include <array>
#include <limits>
#include <map>
#include <tuple>

namespace SZM::Physics {

// ---- PhysMat3 helpers -----------------------------------------------
PhysMat3 PhysMat3::operator*(const PhysMat3& o) const {
    PhysMat3 r = PhysMat3::Zero();
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j)
            for (int k = 0; k < 3; ++k)
                r.m[i][j] += m[i][k] * o.m[k][j];
    return r;
}
PhysVec3 PhysMat3::operator*(const PhysVec3& v) const {
    return PhysVec3{
        m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z,
        m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z,
        m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z
    };
}
PhysMat3 PhysMat3::Transpose() const {
    PhysMat3 result;
    result.m[0][0] = m[0][0]; result.m[0][1] = m[1][0]; result.m[0][2] = m[2][0];
    result.m[1][0] = m[0][1]; result.m[1][1] = m[1][1]; result.m[1][2] = m[2][1];
    result.m[2][0] = m[0][2]; result.m[2][1] = m[1][2]; result.m[2][2] = m[2][2];
    return result;
}

bool PhysMat3::TryInverse(PhysMat3& out) const {
    out = PhysMat3::Zero();
    double a[3][3];
    double maxAbs = 0.0;
    for (int i = 0; i < 3; ++i) {
        for (int j = 0; j < 3; ++j) {
            a[i][j] = static_cast<double>(m[i][j]);
            maxAbs = std::max(maxAbs, std::abs(a[i][j]));
        }
    }
    if (!(maxAbs > 0.0) || !std::isfinite(maxAbs)) return false;

    // Normalize by maxAbs so the determinant test is dimensionless and scale-invariant.
    // (The previous absolute 1e-6 cutoff declared every small part's inertia singular!)
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j) a[i][j] /= maxAbs;

    const double det = a[0][0] * (a[1][1] * a[2][2] - a[2][1] * a[1][2])
                     - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
                     + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0]);
    if (!std::isfinite(det) || std::abs(det) <= 1e-12) return false;

    const double invScaleDet = 1.0 / (det * maxAbs);
    PhysMat3 r;
    r.m[0][0] = static_cast<float>((a[1][1] * a[2][2] - a[2][1] * a[1][2]) * invScaleDet);
    r.m[0][1] = static_cast<float>((a[0][2] * a[2][1] - a[0][1] * a[2][2]) * invScaleDet);
    r.m[0][2] = static_cast<float>((a[0][1] * a[1][2] - a[0][2] * a[1][1]) * invScaleDet);
    r.m[1][0] = static_cast<float>((a[1][2] * a[2][0] - a[1][0] * a[2][2]) * invScaleDet);
    r.m[1][1] = static_cast<float>((a[0][0] * a[2][2] - a[0][2] * a[2][0]) * invScaleDet);
    r.m[1][2] = static_cast<float>((a[1][0] * a[0][2] - a[0][0] * a[1][2]) * invScaleDet);
    r.m[2][0] = static_cast<float>((a[1][0] * a[2][1] - a[2][0] * a[1][1]) * invScaleDet);
    r.m[2][1] = static_cast<float>((a[2][0] * a[0][1] - a[0][0] * a[2][1]) * invScaleDet);
    r.m[2][2] = static_cast<float>((a[0][0] * a[1][1] - a[1][0] * a[0][1]) * invScaleDet);

    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j)
            if (!std::isfinite(r.m[i][j])) return false;
    out = r;
    return true;
}

PhysMat3 PhysMat3::Inverse() const {
    PhysMat3 out;
    TryInverse(out);
    return out;
}

// ---- Constructor ----------------------------------------------------
RigidBody::RigidBody(KinematicState state)
    : m_State(state) {}

namespace {
struct DVec3 {
    double x = 0.0, y = 0.0, z = 0.0;
    DVec3 operator+(const DVec3& o) const { return {x + o.x, y + o.y, z + o.z}; }
    DVec3 operator-(const DVec3& o) const { return {x - o.x, y - o.y, z - o.z}; }
    DVec3 operator*(double s) const { return {x * s, y * s, z * s}; }
    DVec3 operator/(double s) const { return {x / s, y / s, z / s}; }
    DVec3 cross(const DVec3& o) const {
        return {y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x};
    }
    double dot(const DVec3& o) const { return x * o.x + y * o.y + z * o.z; }
};

// Exact signed tetrahedron integrals (Mirtich 1996 / Eberly) in double precision
// relative to a local reference origin (eliminates world-origin cancellation).
void TetraIntegralsD(const DVec3& p1, const DVec3& p2, const DVec3& p3,
                     double& vol, DVec3& cg, std::array<double, 6>& inertia)
{
    const double det = p1.dot(p2.cross(p3));
    vol = det / 6.0;
    cg  = (p1 + p2 + p3) / 4.0;

    auto sq = [](double a, double b, double c) {
        return a * a + a * b + b * b + a * c + b * c + c * c;
    };
    auto pr = [](double ax, double bx, double cx, double ay, double by, double cy) {
        return 2 * ax * ay + bx * ay + cx * ay + ax * by + 2 * bx * by + cx * by
             + ax * cy + bx * cy + 2 * cx * cy;
    };

    const double intX2 = (det / 60.0) * sq(p1.x, p2.x, p3.x);
    const double intY2 = (det / 60.0) * sq(p1.y, p2.y, p3.y);
    const double intZ2 = (det / 60.0) * sq(p1.z, p2.z, p3.z);
    const double intXY = (det / 120.0) * pr(p1.x, p2.x, p3.x, p1.y, p2.y, p3.y);
    const double intYZ = (det / 120.0) * pr(p1.y, p2.y, p3.y, p1.z, p2.z, p3.z);
    const double intZX = (det / 120.0) * pr(p1.z, p2.z, p3.z, p1.x, p2.x, p3.x);

    inertia = {intY2 + intZ2, intX2 + intZ2, intX2 + intY2, -intXY, -intYZ, -intZX};
}

using QuantKey = std::tuple<long long, long long, long long>;

bool CheckWatertight(const std::vector<Triangle>& mesh, double extent) {
    const double quant = std::max(extent * 1e-5, 1e-9);
    auto keyOf = [quant](const PhysVec3& v) -> QuantKey {
        return {std::llround(static_cast<double>(v.x) / quant),
                std::llround(static_cast<double>(v.y) / quant),
                std::llround(static_cast<double>(v.z) / quant)};
    };
    std::map<std::pair<QuantKey, QuantKey>, int> edgeBalance;
    for (const auto& tri : mesh) {
        const QuantKey k[3] = {keyOf(tri.v0), keyOf(tri.v1), keyOf(tri.v2)};
        for (int e = 0; e < 3; ++e) {
            const QuantKey& a = k[e];
            const QuantKey& b = k[(e + 1) % 3];
            if (a == b) continue;
            if (a < b) edgeBalance[{a, b}] += 1;
            else       edgeBalance[{b, a}] -= 1;
        }
    }
    if (edgeBalance.empty()) return false;
    for (const auto& [edge, bal] : edgeBalance) {
        (void)edge;
        if (bal != 0) return false; // boundary edge (1 face) or same-orientation duplicate (+-2)
    }
    return true;
}
} // namespace

// ---- CreateFromMesh -------------------------------------------------
std::shared_ptr<RigidBody> RigidBody::CreateFromMesh(
    const std::vector<Triangle>& mesh, float density, KinematicState state)
{
    SZM_CHECK(!mesh.empty(), "Cannot create rigid body from empty mesh", "Physics");
    SZM_CHECK(std::isfinite(density) && density > 0.0f,
        "Material density must be finite and positive (provided: " + std::to_string(density) + ")", "Physics");

    auto body = std::make_shared<RigidBody>(state);

    DVec3 ref{};
    double count = 0.0;
    PhysVec3 mn{std::numeric_limits<float>::max(), std::numeric_limits<float>::max(), std::numeric_limits<float>::max()};
    PhysVec3 mx{-std::numeric_limits<float>::max(), -std::numeric_limits<float>::max(), -std::numeric_limits<float>::max()};
    for (const auto& tri : mesh) {
        for (const PhysVec3* v : {&tri.v0, &tri.v1, &tri.v2}) {
            if (!std::isfinite(v->x) || !std::isfinite(v->y) || !std::isfinite(v->z)) {
                body->m_State = KinematicState::Static;
                body->m_ValidationWarnings.push_back("Non-finite vertex coordinate in mesh; body created with zero mass");
                return body;
            }
            ref = ref + DVec3{v->x, v->y, v->z};
            count += 1.0;
            mn.x = std::min(mn.x, v->x); mx.x = std::max(mx.x, v->x);
            mn.y = std::min(mn.y, v->y); mx.y = std::max(mx.y, v->y);
            mn.z = std::min(mn.z, v->z); mx.z = std::max(mx.z, v->z);
        }
    }
    ref = ref / count;
    const double extent = std::max({static_cast<double>(mx.x - mn.x),
                                    static_cast<double>(mx.y - mn.y),
                                    static_cast<double>(mx.z - mn.z)});
    if (!(extent > 0.0)) {
        body->m_State = KinematicState::Static;
        body->m_ValidationWarnings.push_back("Degenerate point mesh (zero extent); zero mass");
        return body;
    }

    body->m_Watertight = CheckWatertight(mesh, extent);
    if (!body->m_Watertight) {
        body->m_ValidationWarnings.push_back(
            "Mesh is NOT closed/manifold: signed-volume mass, CoM and inertia are origin-dependent "
            "and unverified for an open surface. Close the solid mesh before relying on dynamics.");
    }

    // Closed meshes satisfy sum(n dA) = 0, so shifting the integration origin to the
    // vertex centroid 'ref' is exact and eliminates world-origin cancellation.
    // Open meshes have origin-dependent signed volume: preserve legacy world-origin
    // tetrahedron convention there (already flagged via IsWatertight()==false).
    const DVec3 origin = body->m_Watertight ? ref : DVec3{};

    double totalVol = 0.0;
    DVec3 totalCGVol{};
    std::array<double, 6> I{};

    for (const auto& tri : mesh) {
        const DVec3 p1 = DVec3{tri.v0.x, tri.v0.y, tri.v0.z} - origin;
        const DVec3 p2 = DVec3{tri.v1.x, tri.v1.y, tri.v1.z} - origin;
        const DVec3 p3 = DVec3{tri.v2.x, tri.v2.y, tri.v2.z} - origin;
        double vol = 0.0;
        DVec3 cg{};
        std::array<double, 6> iEl{};
        TetraIntegralsD(p1, p2, p3, vol, cg, iEl);
        totalVol += vol;
        totalCGVol = totalCGVol + cg * vol;
        for (int k = 0; k < 6; ++k) I[k] += iEl[k];
    }

    // Scale-relative volume check (replaces absolute 1e-6 m^3 = 1 cm^3 cutoff that
    // silently zeroed every mechanical part smaller than 1 cm^3).
    const double bboxVol = std::max(extent * extent * extent, 1e-300);
    if (!std::isfinite(totalVol) || totalVol <= 1e-9 * bboxVol) {
        body->m_State = KinematicState::Static;
        body->m_ValidationWarnings.push_back(
            "Non-positive or negligible signed volume (" + std::to_string(totalVol) +
            " m^3 vs bbox " + std::to_string(bboxVol) + " m^3): check closed outward triangle winding");
        return body;
    }

    const DVec3 comShift = totalCGVol / totalVol;
    const DVec3 com = origin + comShift;
    body->m_CenterOfMassLocal = {static_cast<float>(com.x), static_cast<float>(com.y), static_cast<float>(com.z)};
    const double mass = totalVol * static_cast<double>(density);
    body->m_Mass = static_cast<float>(mass);

    if (state != KinematicState::Dynamic) {
        body->m_InvMass = 0.0f;
        // Inverse inertia remains ZERO (infinite rotational inertia), not identity!
        return body;
    }
    body->m_InvMass = static_cast<float>(1.0 / mass);

    // Parallel-axis shift about comShift (part-scale, NOT world-origin scale).
    const double rho = static_cast<double>(density);
    double Ixx = I[0] * rho - mass * (comShift.y * comShift.y + comShift.z * comShift.z);
    double Iyy = I[1] * rho - mass * (comShift.x * comShift.x + comShift.z * comShift.z);
    double Izz = I[2] * rho - mass * (comShift.x * comShift.x + comShift.y * comShift.y);
    double Ixy = I[3] * rho + mass * comShift.x * comShift.y;
    double Iyz = I[4] * rho + mass * comShift.y * comShift.z;
    double Izx = I[5] * rho + mass * comShift.x * comShift.z;

    const double trace = Ixx + Iyy + Izz;
    const double tol = 1e-5 * std::max(trace, 1e-300);
    const bool triangleOk = (Ixx + Iyy >= Izz - tol) && (Iyy + Izz >= Ixx - tol) && (Izz + Ixx >= Iyy - tol);
    const double detI = Ixx * (Iyy * Izz - Iyz * Iyz) - Ixy * (Ixy * Izz - Iyz * Izx) + Izx * (Ixy * Iyz - Iyy * Izx);
    const bool psdOk = (Ixx >= -tol) && (Iyy >= -tol) && (Izz >= -tol) &&
                       (Ixx * Iyy - Ixy * Ixy >= -tol * std::max(Ixx, Iyy)) && (detI >= -tol * trace * trace);

    if (!(trace > 0.0) || !triangleOk || !psdOk) {
        body->m_ValidationWarnings.push_back(
            "Computed CoM inertia violates positivity/triangle inequalities (inconsistent winding or open mesh); "
            "inverse inertia set to zero");
        return body;
    }

    // Clamp tiny negative roundoff on diagonal to zero.
    Ixx = std::max(0.0, Ixx); Iyy = std::max(0.0, Iyy); Izz = std::max(0.0, Izz);
    auto& Il = body->m_InertiaTensorLocal;
    Il.m[0][0] = static_cast<float>(Ixx); Il.m[0][1] = static_cast<float>(Ixy); Il.m[0][2] = static_cast<float>(Izx);
    Il.m[1][0] = static_cast<float>(Ixy); Il.m[1][1] = static_cast<float>(Iyy); Il.m[1][2] = static_cast<float>(Iyz);
    Il.m[2][0] = static_cast<float>(Izx); Il.m[2][1] = static_cast<float>(Iyz); Il.m[2][2] = static_cast<float>(Izz);

    if (!Il.TryInverse(body->m_InvInertiaTensorLocal)) {
        body->m_ValidationWarnings.push_back("CoM inertia tensor is singular (planar/linear mass distribution); inverse inertia set to zero");
        return body;
    }
    body->m_InertiaValid = true;
    body->m_InvInertiaTensorWorld = body->m_InvInertiaTensorLocal;
    return body;
}

// ---- UpdateWorldInertia ---------------------------------------------
void RigidBody::UpdateWorldInertia(const PhysMat3& R) {
    if (m_State != KinematicState::Dynamic || !m_InertiaValid) return;
    const PhysMat3 Rt = R.Transpose();
    m_InvInertiaTensorWorld = (R * m_InvInertiaTensorLocal) * Rt;
}

} // namespace SZM::Physics
