#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <vector>

namespace SZM::Workshop3D {

// CPU depth buffer for the ImGui canvas. Projected coordinates are local to
// the canvas, with positive view depth. Color 0 denotes transparent background.
class WorkshopRasterizer {
public:
    struct Vertex { double x, y, depth; };
    WorkshopRasterizer(int width, int height)
        : m_Width(width), m_Height(height), m_Colors(static_cast<size_t>(width) * height, 0),
          m_Depth(static_cast<size_t>(width) * height, 0.0) {}

    void DrawTriangle(Vertex a, Vertex b, Vertex c, uint32_t color) {
        if (color == 0 || a.depth <= 0 || b.depth <= 0 || c.depth <= 0 ||
            !std::isfinite(a.depth) || !std::isfinite(b.depth) || !std::isfinite(c.depth) ||
            !std::isfinite(a.x) || !std::isfinite(a.y) || !std::isfinite(b.x) ||
            !std::isfinite(b.y) || !std::isfinite(c.x) || !std::isfinite(c.y)) return;
        auto edge = [](const Vertex& p, const Vertex& q, double x, double y) {
            return (q.x - p.x) * (y - p.y) - (q.y - p.y) * (x - p.x);
        };
        double area = edge(a, b, c.x, c.y);
        if (std::abs(area) < 1e-12) return;
        if (area < 0) { std::swap(b, c); area = -area; }
        const double minX = std::max(0.0, std::floor(std::min({a.x, b.x, c.x})));
        const double maxX = std::min(static_cast<double>(m_Width - 1), std::ceil(std::max({a.x, b.x, c.x})));
        const double minY = std::max(0.0, std::floor(std::min({a.y, b.y, c.y})));
        const double maxY = std::min(static_cast<double>(m_Height - 1), std::ceil(std::max({a.y, b.y, c.y})));
        if (minX > maxX || minY > maxY) return;
        for (int y = static_cast<int>(minY); y <= static_cast<int>(maxY); ++y) {
            for (int x = static_cast<int>(minX); x <= static_cast<int>(maxX); ++x) {
                const double px = x + 0.5, py = y + 0.5;
                const double wa = edge(b, c, px, py), wb = edge(c, a, px, py), wc = edge(a, b, px, py);
                if (wa < 0 || wb < 0 || wc < 0) continue;
                // Reciprocal depth is linear in screen space under perspective projection.
                const double depth = (wa / a.depth + wb / b.depth + wc / c.depth) / area;
                const size_t index = static_cast<size_t>(y) * m_Width + x;
                if (depth > m_Depth[index]) {
                    m_Depth[index] = depth;
                    m_Colors[index] = color;
                }
            }
        }
    }
    int Width() const { return m_Width; }
    int Height() const { return m_Height; }
    uint32_t ColorAt(int x, int y) const { return m_Colors[static_cast<size_t>(y) * m_Width + x]; }

private:
    int m_Width, m_Height;
    std::vector<uint32_t> m_Colors;
    std::vector<double> m_Depth;
};
}
