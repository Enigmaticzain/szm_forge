#pragma once

// World-frame bounds for placed assembly occurrences.
//
// Lengths are millimetres and angles are degrees. The frame authority is the
// assembly world frame: origin at the assembly root, +X/+Y/+Z right-handed, no
// implicit scale. A placement is
//
//     world = T(x,y,z) · Rz(rz) · Ry(ry) · Rx(rx) · local
//
// which matches the CAD service (`cad_service/bounds.py`). The clash broad
// phase in InterferenceCheck works on `PartInstance::BoundingBox`; that box
// must therefore be the *world* box produced here, never the local box of the
// source geometry.

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <limits>
#include <span>
#include <string>
#include <vector>

#include "Geometry/AABB.hpp"
#include "Geometry/MathTypes.hpp"

namespace SZM::Assembly {

    /// Rigid placement of one occurrence, in the assembly world frame.
    struct Placement {
        double x = 0.0, y = 0.0, z = 0.0;  ///< translation [mm]
        double rx = 0.0, ry = 0.0, rz = 0.0; ///< rotation [deg], applied X then Y then Z
    };

    /// Column-major-free 3x3 rotation + translation, built from a Placement.
    struct RigidTransform {
        double m[3][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
        double t[3] = {0, 0, 0};

        [[nodiscard]] Geometry::Vector3 Apply(const Geometry::Vector3& p) const {
            return Geometry::Vector3(
                m[0][0] * p.x + m[0][1] * p.y + m[0][2] * p.z + t[0],
                m[1][0] * p.x + m[1][1] * p.y + m[1][2] * p.z + t[1],
                m[2][0] * p.x + m[2][1] * p.y + m[2][2] * p.z + t[2]);
        }
    };

    /// Build Rz·Ry·Rx and the translation for a placement (degrees).
    [[nodiscard]] inline RigidTransform MakeRigidTransform(const Placement& p) {
        const double ax = p.rx * M_PI / 180.0;
        const double ay = p.ry * M_PI / 180.0;
        const double az = p.rz * M_PI / 180.0;
        const double cx = std::cos(ax), sx = std::sin(ax);
        const double cy = std::cos(ay), sy = std::sin(ay);
        const double cz = std::cos(az), sz = std::sin(az);

        // Rx
        const double rx[3][3] = {{1, 0, 0}, {0, cx, -sx}, {0, sx, cx}};
        // Ry
        const double ry[3][3] = {{cy, 0, sy}, {0, 1, 0}, {-sy, 0, cy}};
        // Rz
        const double rz[3][3] = {{cz, -sz, 0}, {sz, cz, 0}, {0, 0, 1}};

        auto mul = [](const double a[3][3], const double b[3][3], double out[3][3]) {
            for (int i = 0; i < 3; ++i)
                for (int j = 0; j < 3; ++j)
                    out[i][j] = a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j];
        };

        double rzy[3][3];
        mul(rz, ry, rzy);
        RigidTransform out;
        mul(rzy, rx, out.m);
        out.t[0] = p.x;
        out.t[1] = p.y;
        out.t[2] = p.z;
        return out;
    }

    /// Exact world AABB of a point set after placement.
    [[nodiscard]] inline Geometry::AABB BoundsOfTransformedPoints(
        std::span<const Geometry::Vector3> points, const RigidTransform& tf) {
        Geometry::AABB box;
        for (const auto& p : points) {
            box.Expand(tf.Apply(p));
        }
        return box;
    }

    /// The 8 corners of an axis-aligned local box.
    [[nodiscard]] inline std::array<Geometry::Vector3, 8> BoxCorners(const Geometry::AABB& local) {
        std::array<Geometry::Vector3, 8> corners{};
        for (int i = 0; i < 8; ++i) {
            corners[static_cast<size_t>(i)] = Geometry::Vector3(
                (i & 1) ? local.Max.x : local.Min.x,
                (i & 2) ? local.Max.y : local.Min.y,
                (i & 4) ? local.Max.z : local.Min.z);
        }
        return corners;
    }

    /// Exact world AABB of a local box after placement (analytic reference).
    [[nodiscard]] inline Geometry::AABB BoundsOfTransformedBox(
        const Geometry::AABB& local, const RigidTransform& tf) {
        const auto corners = BoxCorners(local);
        return BoundsOfTransformedPoints(std::span<const Geometry::Vector3>(corners.data(), corners.size()), tf);
    }

    /// Envelope of two world boxes (order independent).
    [[nodiscard]] inline Geometry::AABB MergeBounds(const Geometry::AABB& a, const Geometry::AABB& b) {
        Geometry::AABB out = a;
        if (!a.IsValid()) return b;
        if (!b.IsValid()) return a;
        out.Expand(b);
        return out;
    }

    /// One placed occurrence measured in the assembly world frame.
    struct OccurrenceBounds {
        std::string        Label;
        Placement          Transform;
        Geometry::AABB     LocalBounds;   ///< authored, untransformed
        Geometry::AABB     WorldBounds;   ///< measured after placement
    };

    /// Measure every occurrence and return the assembly envelope.
    ///
    /// `localVertices[i]` holds the untransformed vertices of occurrence `i`
    /// (empty means "measure the transformed local box instead").
    [[nodiscard]] inline Geometry::AABB MeasureOccurrences(
        const std::vector<Placement>& placements,
        const std::vector<Geometry::AABB>& localBoxes,
        const std::vector<std::vector<Geometry::Vector3>>& localVertices,
        std::vector<OccurrenceBounds>& out) {
        Geometry::AABB total;
        const size_t count = std::min(placements.size(), localBoxes.size());
        for (size_t i = 0; i < count; ++i) {
            const RigidTransform tf = MakeRigidTransform(placements[i]);
            Geometry::AABB world;
            const bool haveVertices = i < localVertices.size() && !localVertices[i].empty();
            if (haveVertices) {
                world = BoundsOfTransformedPoints(
                    std::span<const Geometry::Vector3>(localVertices[i].data(), localVertices[i].size()), tf);
            } else {
                world = BoundsOfTransformedBox(localBoxes[i], tf);
            }
            out.push_back(OccurrenceBounds{
                "occurrence-" + std::to_string(i), placements[i], localBoxes[i], world});
            total = MergeBounds(total, world);
        }
        return total;
    }

} // namespace SZM::Assembly
