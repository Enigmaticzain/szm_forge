#pragma once

#include "WorkshopRasterizer.hpp"
#include "Scene/Components.hpp"
#include <array>
#include <cmath>

namespace SZM::Workshop3D {
using Geometry::Vector3;

inline Vector3 RotateMeshPoint(Vector3 p, const Vector3& degrees) {
    constexpr double rad = 3.14159265358979323846 / 180.0;
    const double cx = std::cos(degrees.x*rad), sx = std::sin(degrees.x*rad);
    const double cy = std::cos(degrees.y*rad), sy = std::sin(degrees.y*rad);
    const double cz = std::cos(degrees.z*rad), sz = std::sin(degrees.z*rad);
    p = {p.x, p.y*cx-p.z*sx, p.y*sx+p.z*cx};
    p = {p.x*cy+p.z*sy, p.y, -p.x*sy+p.z*cy};
    return {p.x*cz-p.y*sz, p.x*sz+p.y*cz, p.z};
}

inline Vector3 MeshViewPoint(const Vector3& p, const Vector3& target, double yaw, double pitch) {
    const auto shifted = p - target;
    const double cy = std::cos(yaw), sy = std::sin(yaw);
    const double cp = std::cos(pitch), sp = std::sin(pitch);
    const Vector3 r(shifted.x*cy+shifted.z*sy, shifted.y, -shifted.x*sy+shifted.z*cy);
    return {r.x, r.y*cp-r.z*sp, r.y*sp+r.z*cp};
}

struct WorkshopMeshCamera {
    Vector3 target;
    double yaw = 0, pitch = 0, zoom = 1, centerX = 0, centerY = 0;
};

// Rasterize the same scene mesh and transform used by the native viewport.
// Channel shifts support ImGui's optional BGRA packing configuration.
inline void RasterizeSceneMesh(WorkshopRasterizer& raster, const SceneGraph::MeshComponent& mesh,
                               const SceneGraph::TransformComponent& transform, const WorkshopMeshCamera& camera,
                               uint32_t base, int rShift, int gShift, int bShift, int aShift) {
    auto world = [&](uint32_t i) {
        const auto& v = mesh.vertices[i];
        return RotateMeshPoint({v.x*transform.scale.x, v.y*transform.scale.y, v.z*transform.scale.z}, transform.rotation) + transform.position;
    };
    auto depth = [&](const Vector3& p) { return MeshViewPoint(p, camera.target, camera.yaw, camera.pitch).z + 6.0; };
    auto vertex = [&](const Vector3& p) {
        const Vector3 view = MeshViewPoint(p, camera.target, camera.yaw, camera.pitch);
        const double d = std::max(1.0, view.z + 6.0);
        return WorkshopRasterizer::Vertex{camera.centerX + view.x*camera.zoom/d, camera.centerY - view.y*camera.zoom/d, d};
    };
    for (size_t i = 0; i + 2 < mesh.indices.size(); i += 3) {
        const auto ia = mesh.indices[i], ib = mesh.indices[i+1], ic = mesh.indices[i+2];
        if (ia >= mesh.vertices.size() || ib >= mesh.vertices.size() || ic >= mesh.vertices.size()) continue;
        const Vector3 a = world(ia), b = world(ib), c = world(ic);
        const Vector3 normal = (b-a).Cross(c-a).Normalize();
        const double light = 0.45 + 0.55 * std::abs(normal.Dot(Vector3(0.35,0.8,-0.49).Normalize()));
        const uint32_t color = (static_cast<uint32_t>(((base >> rShift)&255) * light) << rShift) |
                               (static_cast<uint32_t>(((base >> gShift)&255) * light) << gShift) |
                               (static_cast<uint32_t>(((base >> bShift)&255) * light) << bShift) |
                               (255u << aShift);
        // Clip in world space against the near plane before dividing by depth.
        std::array<Vector3, 4> clipped{};
        size_t clippedCount = 0;
        const std::array<Vector3, 3> points{a,b,c};
        for (size_t edge = 0; edge < 3; ++edge) {
            const auto& p = points[edge];
            const auto& q = points[(edge + 1) % 3];
            const double dp = depth(p), dq = depth(q);
            const bool pin = dp >= 1.0, qin = dq >= 1.0;
            if (pin) clipped[clippedCount++] = p;
            if (pin != qin) clipped[clippedCount++] = p + (q-p)*((1.0-dp)/(dq-dp));
        }
        for (size_t k = 1; k+1 < clippedCount; ++k)
            raster.DrawTriangle(vertex(clipped[0]), vertex(clipped[k]), vertex(clipped[k+1]), color);
    }
}
}
