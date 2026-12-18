#include "InterferenceCheck.hpp"
#include "../Geometry/operations/BooleanOp.hpp"
#include "../Geometry/BRepQueries.hpp"
#include "../Geometry/AABB.hpp"
#include <thread>
#include <cmath>
#include <algorithm>
#include <iostream>
#include <limits>

namespace SZM::Assembly {

// ------------------------------------------------- IsOverlapAllowed --
bool InterferenceChecker::IsOverlapAllowed(MaterialType a, MaterialType b) const {
    // Rubber gaskets are allowed to compress into adjacent metal faces
    if ((a == MaterialType::Rubber_Compressible && b == MaterialType::Metal) ||
        (b == MaterialType::Rubber_Compressible && a == MaterialType::Metal))
        return true;

    // Fluid volumes conform to their containers — overlap is by design
    if (a == MaterialType::Fluid_Volume || b == MaterialType::Fluid_Volume)
        return true;

    return false;
}

// ----------------------------------------------- NarrowPhaseBoolean --
std::optional<ClashVolume> InterferenceChecker::NarrowPhaseBoolean(
    const PartInstance& pA, const PartInstance& pB)
{
    if (!pA.Geometry || !pB.Geometry) {
        return std::nullopt;
    }

    try {
        auto intersection = SZM::Geometry::BooleanCSG::Execute(
            pA.Geometry,
            pB.Geometry,
            SZM::Geometry::BooleanOpType::Intersect
        );

        if (!intersection || !intersection->IsClosed()) {
            return std::nullopt;
        }

        const double volume = intersection->CalculateVolume();
        if (volume <= 0.0) {
            return std::nullopt;
        }

        return ClashVolume{
            pA.InstanceID,
            pB.InstanceID,
            volume,
            intersection
        };
    } catch (const std::exception&) {
        // Degenerate or non-manifold inputs are treated as no clash in this pass.
        return std::nullopt;
    }
}

// -------------------------------------------------- RunStaticCheck ---
std::vector<ClashVolume> InterferenceChecker::RunStaticCheck(
    const std::vector<PartInstance>& nodes, double tol)
{
    std::vector<ClashVolume> globalClashes;
    std::mutex               mutex;

    const size_t N = nodes.size();
    if (N < 2) return globalClashes;

    unsigned int hwThreads  = std::thread::hardware_concurrency();
    unsigned int numThreads = (hwThreads == 0) ? 4 : hwThreads;

    // Divide the outer loop across threads
    auto workerTask = [&](size_t start, size_t end) {
        std::vector<ClashVolume> local;
        for (size_t i = start; i < end; ++i) {
            for (size_t j = i + 1; j < N; ++j) {
                const auto& pA = nodes[i];
                const auto& pB = nodes[j];

                // 1. Material rule (fastest escape)
                if (IsOverlapAllowed(pA.Material, pB.Material)) continue;

                // 2. AABB broad phase
                if (!pA.BoundingBox.Intersects(pB.BoundingBox, tol)) continue;

                // 3. Narrow phase Boolean
                auto clash = NarrowPhaseBoolean(pA, pB);
                if (clash.has_value())
                    local.push_back(std::move(clash.value()));
            }
        }
        if (!local.empty()) {
            std::scoped_lock lock(mutex);
            globalClashes.insert(globalClashes.end(),
                std::make_move_iterator(local.begin()),
                std::make_move_iterator(local.end()));
        }
    };

    size_t chunk = static_cast<size_t>(
        std::ceil(static_cast<double>(N) / numThreads));

    {
        std::vector<std::jthread> workers;
        workers.reserve(numThreads);
        for (unsigned int t = 0; t < numThreads; ++t) {
            size_t s = t * chunk;
            size_t e = std::min(s + chunk, N);
            if (s >= N) break;
            workers.emplace_back(workerTask, s, e);
        }
        // std::jthread joins all workers at scope exit
    }

    std::cout << "[SZM Interference] Check complete: "
              << globalClashes.size() << " clash(es) detected.\n";
    return globalClashes;
}

// ===========================================================================
//  Contact classification (job 10.013) — see ClassifyContacts in the header.
//  Geometry helpers below are implemented here from the standard closest-
//  point formulations; no external source was copied.
// ===========================================================================
namespace {

using SZM::Geometry::Vector3;
using SZM::Geometry::SolidBody;
using SZM::Geometry::AABB;
using SZM::Geometry::BRepQueries;

struct Tri {
    Vector3 v[3];
};

// --- closest point between primitive pairs ---------------------------------
double SquaredDistancePointSegment(const Vector3& p,
                                   const Vector3& a,
                                   const Vector3& b) {
    const Vector3 ab = b - a;
    const double denom = ab.Dot(ab);
    double t = denom > 0.0 ? (p - a).Dot(ab) / denom : 0.0;
    t = std::clamp(t, 0.0, 1.0);
    const Vector3 closest = a + ab * t;
    return (p - closest).MagnitudeSq();
}

// Closest distance from a point to a triangle (barycentric region tests).
double DistancePointTriangle(const Vector3& p,
                             const Vector3& a,
                             const Vector3& b,
                             const Vector3& c) {
    const Vector3 ab = b - a;
    const Vector3 ac = c - a;
    const Vector3 ap = p - a;
    const double d1 = ab.Dot(ap);
    const double d2 = ac.Dot(ap);
    if (d1 <= 0.0 && d2 <= 0.0) return (p - a).Magnitude();

    const Vector3 bp = p - b;
    const double d3 = ab.Dot(bp);
    const double d4 = ac.Dot(bp);
    if (d3 >= 0.0 && d4 <= d3) return (p - b).Magnitude();

    const double vc = d1 * d4 - d3 * d2;
    if (vc <= 0.0 && d1 >= 0.0 && d3 <= 0.0) {
        const double v = d1 / (d1 - d3);
        return (p - (a + ab * v)).Magnitude();
    }

    const Vector3 cp = p - c;
    const double d5 = ab.Dot(cp);
    const double d6 = ac.Dot(cp);
    if (d6 >= 0.0 && d5 <= d6) return (p - c).Magnitude();

    const double vb = d5 * d2 - d1 * d6;
    if (vb <= 0.0 && d2 >= 0.0 && d6 <= 0.0) {
        const double w = d2 / (d2 - d6);
        return (p - (a + ac * w)).Magnitude();
    }

    const double va = d3 * d6 - d5 * d4;
    if (va <= 0.0 && (d4 - d3) >= 0.0 && (d5 - d6) >= 0.0) {
        const double w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
        return (p - (b + (c - b) * w)).Magnitude();
    }

    const double denom = 1.0 / (va + vb + vc);
    const double v = vb * denom;
    const double w = vc * denom;
    return (p - (a + ab * v + ac * w)).Magnitude();
}

double DistanceSegmentSegment(const Vector3& p1, const Vector3& q1,
                              const Vector3& p2, const Vector3& q2) {
    const Vector3 d1 = q1 - p1;
    const Vector3 d2 = q2 - p2;
    const Vector3 r = p1 - p2;
    const double a = d1.Dot(d1);
    const double e = d2.Dot(d2);
    const double f = d2.Dot(r);
    constexpr double eps = 1e-12;
    double s = 0.0;
    double t = 0.0;
    if (a <= eps && e <= eps) return (p1 - p2).Magnitude();
    if (a <= eps) {
        t = std::clamp(f / e, 0.0, 1.0);
    } else {
        const double c = d1.Dot(r);
        if (e <= eps) {
            s = std::clamp(-c / a, 0.0, 1.0);
        } else {
            const double b = d1.Dot(d2);
            const double denom = a * e - b * b;
            s = denom > eps ? std::clamp((b * f - c * e) / denom, 0.0, 1.0) : 0.0;
            t = (b * s + f) / e;
            if (t < 0.0) {
                t = 0.0;
                s = std::clamp(-c / a, 0.0, 1.0);
            } else if (t > 1.0) {
                t = 1.0;
                s = std::clamp((b - c) / a, 0.0, 1.0);
            }
        }
    }
    const Vector3 c1 = p1 + d1 * s;
    const Vector3 c2 = p2 + d2 * t;
    return (c1 - c2).Magnitude();
}

// Exact minimum distance between two triangles: the minimum over the six
// point/triangle regions and the nine edge/edge pairs.
double DistanceTriangleTriangle(const Tri& t1, const Tri& t2) {
    double best = std::numeric_limits<double>::max();
    for (int i = 0; i < 3; ++i) {
        best = std::min(best, DistancePointTriangle(t1.v[i], t2.v[0], t2.v[1], t2.v[2]));
        best = std::min(best, DistancePointTriangle(t2.v[i], t1.v[0], t1.v[1], t1.v[2]));
    }
    for (int i = 0; i < 3; ++i) {
        const Vector3& a1 = t1.v[i];
        const Vector3& b1 = t1.v[(i + 1) % 3];
        for (int j = 0; j < 3; ++j) {
            const Vector3& a2 = t2.v[j];
            const Vector3& b2 = t2.v[(j + 1) % 3];
            best = std::min(best, DistanceSegmentSegment(a1, b1, a2, b2));
        }
    }
    return best;
}

std::vector<Tri> FaceTriangles(const SolidBody& body) {
    std::vector<Tri> triangles;
    const size_t faceCount = body.GetFaceCount();
    triangles.reserve(faceCount * 2);
    for (uint32_t fi = 0; fi < faceCount; ++fi) {
        const std::vector<Vector3> verts = body.GetFaceVertices(fi);
        for (size_t k = 1; k + 1 < verts.size(); ++k) {
            triangles.push_back({verts[0], verts[k], verts[k + 1]});
        }
    }
    return triangles;
}

AABB TriangleBox(const Tri& t) {
    AABB box;
    for (const Vector3& v : t.v) box.Expand(v);
    return box;
}

double BoxGapSquared(const AABB& a, const AABB& b) {
    const double gx = std::max(0.0, std::max(a.Min.x - b.Max.x, b.Min.x - a.Max.x));
    const double gy = std::max(0.0, std::max(a.Min.y - b.Max.y, b.Min.y - a.Max.y));
    const double gz = std::max(0.0, std::max(a.Min.z - b.Max.z, b.Min.z - a.Max.z));
    return gx * gx + gy * gy + gz * gz;
}

// Exact triangle-mesh surface distance (m); nullopt when either mesh has no
// faces to measure.
std::optional<double> MeshMinDistance(const SolidBody& a, const SolidBody& b) {
    const std::vector<Tri> trisA = FaceTriangles(a);
    const std::vector<Tri> trisB = FaceTriangles(b);
    if (trisA.empty() || trisB.empty()) return std::nullopt;

    std::vector<AABB> boxesA;
    std::vector<AABB> boxesB;
    boxesA.reserve(trisA.size());
    boxesB.reserve(trisB.size());
    for (const Tri& t : trisA) boxesA.push_back(TriangleBox(t));
    for (const Tri& t : trisB) boxesB.push_back(TriangleBox(t));

    double bestSquared = std::numeric_limits<double>::max();
    for (size_t i = 0; i < trisA.size(); ++i) {
        for (size_t j = 0; j < trisB.size(); ++j) {
            if (BoxGapSquared(boxesA[i], boxesB[j]) >= bestSquared) continue;
            const double d = DistanceTriangleTriangle(trisA[i], trisB[j]);
            bestSquared = std::min(bestSquared, d * d);
        }
    }
    if (!std::isfinite(bestSquared)) return std::nullopt;
    return std::sqrt(bestSquared);
}

// Intersection volume (m³) when the boolean yields a closed solid; nullopt
// when it fails. Operates on copies so caller geometry is never mutated.
std::optional<double> BooleanCommonVolume(
    const std::shared_ptr<SolidBody>& a,
    const std::shared_ptr<SolidBody>& b)
{
    try {
        auto target = std::make_shared<SolidBody>(*a);
        auto tool = std::make_shared<SolidBody>(*b);
        auto intersection = SZM::Geometry::BooleanCSG::Execute(
            target, tool, SZM::Geometry::BooleanOpType::Intersect);
        if (!intersection || !intersection->IsClosed()) return std::nullopt;
        const double volume = intersection->CalculateVolume();
        if (!std::isfinite(volume) || volume < 0.0) return std::nullopt;
        return volume;
    } catch (const std::exception&) {
        return std::nullopt;
    }
}

Vector3 FaceCentroid(const std::vector<Vector3>& verts) {
    Vector3 c(0.0, 0.0, 0.0);
    for (const Vector3& v : verts) c = c + v;
    return c * (1.0 / static_cast<double>(verts.size()));
}

// Newell normal of the face polygon (direction not yet trusted).
Vector3 FaceNormal(const std::vector<Vector3>& verts) {
    Vector3 n(0.0, 0.0, 0.0);
    for (size_t i = 0; i < verts.size(); ++i) {
        const Vector3& curr = verts[i];
        const Vector3& next = verts[(i + 1) % verts.size()];
        n.x += (curr.y - next.y) * (curr.z + next.z);
        n.y += (curr.z - next.z) * (curr.x + next.x);
        n.z += (curr.x - next.x) * (curr.y + next.y);
    }
    return n.Normalize();
}

// Probe whether any face of `source`, stepped `delta` into the solid, lands
// strictly inside `target`. nullopt when either body cannot answer (open
// shell, ray-cast failure) — the caller keeps that visible.
std::optional<bool> ProbeInward(const SolidBody& source,
                                const SolidBody& target,
                                double delta) {
    try {
        const size_t faceCount = source.GetFaceCount();
        for (uint32_t fi = 0; fi < faceCount; ++fi) {
            const std::vector<Vector3> verts = source.GetFaceVertices(fi);
            if (verts.size() < 3) continue;
            const Vector3 centroid = FaceCentroid(verts);
            Vector3 normal = FaceNormal(verts);
            if (normal.MagnitudeSq() <= 0.0) continue;
            // Orient the normal outward before stepping inward.
            if (BRepQueries::IsPointInside(source, centroid + normal * delta)) {
                normal = normal * -1.0;
            }
            if (BRepQueries::IsPointInside(target, centroid - normal * delta)) {
                return true;
            }
        }
        return false;
    } catch (const std::exception&) {
        return std::nullopt;
    }
}

std::optional<bool> PenetrationProbe(const SolidBody& a,
                                     const SolidBody& b,
                                     double delta) {
    const std::optional<bool> aIntoB = ProbeInward(a, b, delta);
    if (aIntoB.has_value() && *aIntoB) return true;
    const std::optional<bool> bIntoA = ProbeInward(b, a, delta);
    if (bIntoA.has_value() && *bIntoA) return true;
    if (aIntoB.has_value() && bIntoA.has_value()) return false;
    return std::nullopt;
}

double AabbGap(const SZM::Assembly::AABB& a, const SZM::Assembly::AABB& b) {
    const double gx = std::max(0.0, std::max(a.MinX - b.MaxX, b.MinX - a.MaxX));
    const double gy = std::max(0.0, std::max(a.MinY - b.MaxY, b.MinY - a.MaxY));
    const double gz = std::max(0.0, std::max(a.MinZ - b.MaxZ, b.MinZ - a.MaxZ));
    return std::sqrt(gx * gx + gy * gy + gz * gz);
}

} // namespace

// -------------------------------------------------- ClassifyContacts ---
ContactReport InterferenceChecker::ClassifyContacts(
    const std::vector<PartInstance>& nodes,
    double tolerance_m,
    double searchLength_m)
{
    if (!std::isfinite(tolerance_m) || tolerance_m <= 0.0) {
        throw std::invalid_argument(
            "[SZM Interference] ClassifyContacts: tolerance_m must be > 0");
    }
    if (!std::isfinite(searchLength_m) || searchLength_m <= 0.0) {
        throw std::invalid_argument(
            "[SZM Interference] ClassifyContacts: searchLength_m must be > 0");
    }

    ContactReport report;
    report.Representation = "triangle_mesh_solid";
    report.LengthUnit = "m";
    report.VolumeUnit = "m3";
    report.Tolerance_m = tolerance_m;

    const double volumeEps_m3 =
        std::max(1e-18, tolerance_m * tolerance_m * tolerance_m * 1e-6);

    const size_t N = nodes.size();
    for (size_t i = 0; i < N; ++i) {
        for (size_t j = i + 1; j < N; ++j) {
            const PartInstance& a = nodes[i];
            const PartInstance& b = nodes[j];

            // 1. Material rule (same escape as RunStaticCheck).
            if (IsOverlapAllowed(a.Material, b.Material)) continue;

            // 2. AABB broad phase with the declared search length.
            const double aabbGap = AabbGap(a.BoundingBox, b.BoundingBox);
            if (aabbGap > searchLength_m) continue;

            ContactRow row;
            row.PartA_ID = a.InstanceID;
            row.PartB_ID = b.InstanceID;
            row.Tolerance_m = tolerance_m;

            const bool haveGeometry =
                a.Geometry && b.Geometry &&
                a.Geometry->GetFaceCount() > 0 &&
                b.Geometry->GetFaceCount() > 0;

            if (!haveGeometry) {
                // Without geometry only the bounding-box bound is available;
                // contact within tolerance cannot be confirmed.
                row.Method = DistanceMethod::AABBBounds;
                row.DistanceApproximate = true;
                row.MinDistance_m = aabbGap;
                row.VolumeNote = "geometry unavailable for this instance";
                row.State = (aabbGap > tolerance_m)
                                ? ContactState::Separated
                                : ContactState::Indeterminate;
                report.Rows.push_back(std::move(row));
                continue;
            }

            // 3. Exact minimum distance over the tessellated representation.
            const std::optional<double> distance =
                MeshMinDistance(*a.Geometry, *b.Geometry);
            if (!distance.has_value()) {
                row.Method = DistanceMethod::AABBBounds;
                row.DistanceApproximate = true;
                row.MinDistance_m = aabbGap;
                row.VolumeNote = "triangle mesh distance unavailable";
                row.State = ContactState::Indeterminate;
                report.Rows.push_back(std::move(row));
                continue;
            }
            row.Method = DistanceMethod::TriangleMesh;
            row.DistanceApproximate = false;
            row.MinDistance_m = *distance;

            if (*distance > tolerance_m) {
                // No contact and no penetration possible beyond tolerance.
                row.State = ContactState::Separated;
                row.VolumeNote = "not evaluated: minimum distance exceeds tolerance";
                report.Rows.push_back(std::move(row));
                continue;
            }

            // 4. Contact candidate: intersection volume when available.
            const std::optional<double> volume =
                BooleanCommonVolume(a.Geometry, b.Geometry);
            if (volume.has_value()) {
                row.InterferenceVolume_m3 = *volume;
                row.State = (*volume > volumeEps_m3)
                                ? ContactState::Intersecting
                                : ContactState::Touching;
                report.Rows.push_back(std::move(row));
                continue;
            }

            // 5. Boolean common solid unavailable (open/non-manifold result):
            //    decide touching vs intersecting with the interior probe and
            //    keep the missing volume visible in the row.
            row.VolumeNote =
                "boolean common solid unavailable (open or non-manifold result)";
            const std::optional<bool> penetrating =
                PenetrationProbe(*a.Geometry, *b.Geometry, tolerance_m);
            if (penetrating.has_value()) {
                row.State = *penetrating ? ContactState::Intersecting
                                         : ContactState::Touching;
            } else {
                row.State = ContactState::Indeterminate;
                row.VolumeNote += "; interior probe unavailable";
            }
            report.Rows.push_back(std::move(row));
        }
    }
    return report;
}

} // namespace SZM::Assembly
