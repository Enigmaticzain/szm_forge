#include "AttachmentRenderer.hpp"
#include <algorithm>
#include <cmath>

namespace SZM::Workshop3D {

using namespace SZM::Assembly;

namespace {
Geometry::Vector3 OrthogonalVector(const Geometry::Vector3& v) {
    const Geometry::Vector3 n = v.Normalize();
    const Geometry::Vector3 ref = (std::abs(n.x) < 0.9)
        ? Geometry::Vector3(1.0, 0.0, 0.0)
        : Geometry::Vector3(0.0, 1.0, 0.0);
    return n.Cross(ref).Normalize();
}
} // namespace

void AttachmentMat4::SetRotation(const Geometry::Vector3& axis, float angleRad) {
    const Geometry::Vector3 n = axis.Normalize();
    const float c = std::cos(angleRad);
    const float s = std::sin(angleRad);
    const float t = 1.0f - c;
    const float x = static_cast<float>(n.x);
    const float y = static_cast<float>(n.y);
    const float z = static_cast<float>(n.z);

    m[0] = t * x * x + c;     m[4] = t * x * y - s * z; m[8]  = t * x * z + s * y;
    m[1] = t * x * y + s * z; m[5] = t * y * y + c;     m[9]  = t * y * z - s * x;
    m[2] = t * x * z - s * y; m[6] = t * y * z + s * x; m[10] = t * z * z + c;
}

AttachmentMat4 AttachmentMat4::operator*(const AttachmentMat4& rhs) const {
    AttachmentMat4 out{};
    for (int col = 0; col < 4; ++col) {
        for (int row = 0; row < 4; ++row) {
            float sum = 0.0f;
            for (int k = 0; k < 4; ++k) {
                sum += m[k * 4 + row] * rhs.m[col * 4 + k];
            }
            out.m[col * 4 + row] = sum;
        }
    }
    return out;
}

AttachmentRenderer::AttachmentRenderer() = default;

void AttachmentRenderer::RenderBolt(const BoltInstance& bolt) {
    (void)GetColorForBolt(bolt);
    RenderBoltPreview(bolt.GetWorldPosition(), bolt.surfaceRef.surfaceNormal, bolt.spec);
}

void AttachmentRenderer::RenderBoltPreview(
    const Geometry::Vector3& position,
    const Geometry::Vector3& normal,
    const BoltSpec& spec
) {
    const Geometry::Vector3 axis = normal.Normalize() * -1.0;

    const Geometry::Vector3 yAxis(0, 1, 0);
    Geometry::Vector3 cross = yAxis.Cross(axis);
    const double dot = yAxis.Dot(axis);
    const float angle = static_cast<float>(std::acos(std::clamp(dot, -1.0, 1.0)));

    Matrix4x4 transform;
    transform.Identity();

    if (cross.Magnitude() > 0.001) {
        cross = cross.Normalize();
        transform.SetRotation(cross, angle);
    }

    transform.SetTranslation(position);

    const float headRadius = spec.headDiameter / 2.0f * m_RenderScale;
    const float headHeight = spec.headHeight * m_RenderScale;
    DrawHexHead(transform, headRadius, headHeight, Color4(0.4f, 0.4f, 0.45f, 1.0f));

    const float shaftRadius = spec.thread.nominalDiameter / 2.0f * m_RenderScale * 0.9f;
    const float shaftLength = spec.length * m_RenderScale;
    DrawCylinder(transform * Matrix4x4::Translation(Geometry::Vector3(0, -shaftLength / 2.0, 0)),
                 shaftRadius, shaftLength, Color4(0.35f, 0.35f, 0.4f, 1.0f));

    const float pitch = spec.thread.pitch * m_RenderScale;
    DrawThreadLines(transform, shaftRadius, shaftLength, pitch);
    DrawCircle(transform, shaftRadius * 1.2f, Color4(0.5f, 0.5f, 0.55f, 1.0f));
}

void AttachmentRenderer::RenderAllBolts(const std::vector<BoltInstance>& bolts) {
    for (const auto& bolt : bolts) {
        if (bolt.isVisible) {
            RenderBolt(bolt);
        }
    }
}

void AttachmentRenderer::RenderHinge(const HingeInstance& hinge) {
    (void)GetColorForHinge(hinge);
    RenderHingePreview(hinge.pivotPoint, hinge.axis, hinge.spec.length, hinge.spec.width);
}

void AttachmentRenderer::RenderHingePreview(
    const Geometry::Vector3& pivot,
    const Geometry::Vector3& axis,
    float length,
    float width
) {
    length *= m_RenderScale;
    width *= m_RenderScale;
    const float thickness = 3.0f * m_RenderScale;
    const float pinRadius = 3.0f * m_RenderScale;

    const Geometry::Vector3 perpAxis1 = OrthogonalVector(axis);
    const Geometry::Vector3 perpAxis2 = axis.Cross(perpAxis1).Normalize();

    DrawCylinderAt(pivot, axis, pinRadius * 1.5f, width, m_Colors.hingeBarrel);
    DrawCylinderAt(pivot + perpAxis2 * (width / 2.0), axis, pinRadius, width * 0.9f, Color4(0.6f, 0.6f, 0.65f, 1.0f));

    const float leafLength = length / 2.0f;
    DrawBoxAt(pivot - perpAxis2 * (width / 2.0 + thickness / 2.0),
              Geometry::Vector3(leafLength, width * 0.8f, thickness), m_Colors.hingeLeaf);
    DrawBoxAt(pivot + perpAxis2 * (width / 2.0 + thickness / 2.0),
              Geometry::Vector3(leafLength, width * 0.8f, thickness), m_Colors.hingeLeaf);

    for (int i = 0; i < 3; ++i) {
        const float holeOffset = -leafLength / 2.0f + leafLength * static_cast<float>(i + 1) / 4.0f;
        DrawCircleAt(pivot - perpAxis2 * (width / 2.0 + thickness / 2.0) + perpAxis1 * holeOffset,
                     perpAxis2, 2.0f * m_RenderScale, Color4(0.2f, 0.2f, 0.25f, 1.0f));
    }

    DrawLine(pivot - axis * 20.0, pivot + axis * 20.0, Color4(1.0f, 0.0f, 0.0f, 0.5f));
}

void AttachmentRenderer::RenderAllHinges(const std::vector<HingeInstance>& hinges) {
    for (const auto& hinge : hinges) {
        if (hinge.isVisible) {
            RenderHinge(hinge);
        }
    }
}

void AttachmentRenderer::RenderWeld(const WeldInstance& weld) {
    (void)GetColorForWeld(weld);
    for (const auto& bead : weld.beads) {
        RenderWeldPreview(bead.start, bead.end, weld.spec);
    }
}

void AttachmentRenderer::RenderWeldPreview(
    const Geometry::Vector3& start,
    const Geometry::Vector3& end,
    const WeldSpec& spec
) {
    const float legSize = spec.size * m_RenderScale;

    switch (spec.type) {
        case WeldType::Fillet:
        case WeldType::FilletAllAround:
            DrawFilletWeld(start, end, legSize);
            break;
        case WeldType::Butt:
            DrawButtWeld(start, end, spec.throat * m_RenderScale);
            break;
        case WeldType::Spot:
            DrawSpotWeld(start, legSize * 2.0f);
            break;
        case WeldType::Seam:
            DrawSeamWeld(start, end, spec.throat * m_RenderScale);
            break;
        default:
            DrawWeldBead(start, end, legSize);
            break;
    }

    if (m_ShowLabels) {
        const Geometry::Vector3 midpoint = (start + end) * 0.5;
        DrawLabel(midpoint, "W");
    }
}

void AttachmentRenderer::RenderAllWelds(const std::vector<WeldInstance>& welds) {
    for (const auto& weld : welds) {
        if (weld.isVisible) {
            RenderWeld(weld);
        }
    }
}

AttachmentRenderer::Color4 AttachmentRenderer::GetColorForBolt(const BoltInstance& bolt) {
    return GetEffectiveColor(m_Colors.boltHead, bolt.id, m_SelectedId, m_HoveredId);
}

AttachmentRenderer::Color4 AttachmentRenderer::GetColorForHinge(const HingeInstance& hinge) {
    return GetEffectiveColor(m_Colors.hingeBarrel, hinge.id, m_SelectedId, m_HoveredId);
}

AttachmentRenderer::Color4 AttachmentRenderer::GetColorForWeld(const WeldInstance& weld) {
    return GetEffectiveColor(m_Colors.weldBead, weld.id, m_SelectedId, m_HoveredId);
}

AttachmentRenderer::Color4 AttachmentRenderer::GetEffectiveColor(
    const Color4& base,
    const SZM::UUID& itemId,
    const SZM::UUID& selectedId,
    const SZM::UUID& hoveredId
) {
    if (itemId == selectedId) return m_Colors.selected;
    if (itemId == hoveredId) return m_Colors.hovered;
    return base;
}

void AttachmentRenderer::DrawHexHead(
    const Matrix4x4& transform,
    float radius,
    float height,
    const Color4& color
) {
    const Geometry::Vector3 center = transform.GetTranslation();
    for (int i = 0; i < 6; ++i) {
        const float angle1 = static_cast<float>(i) * 3.14159f / 3.0f;
        const float angle2 = static_cast<float>(i + 1) * 3.14159f / 3.0f;

        const Geometry::Vector3 p1(center.x + radius * std::cos(angle1), center.y, center.z + radius * std::sin(angle1));
        const Geometry::Vector3 p2(center.x + radius * std::cos(angle2), center.y, center.z + radius * std::sin(angle2));
        const Geometry::Vector3 p3(p2.x, p2.y - height, p2.z);
        const Geometry::Vector3 p4(p1.x, p1.y - height, p1.z);
        DrawQuad(p1, p2, p3, p4, color);
    }
    DrawHexagon(center, radius, color);
}

void AttachmentRenderer::DrawCylinder(
    const Matrix4x4& transform,
    float radius,
    float height,
    const Color4& color
) {
    const Geometry::Vector3 center = transform.GetTranslation();
    constexpr int segments = 16;
    for (int i = 0; i < segments; ++i) {
        const float angle1 = static_cast<float>(i) * 2.0f * 3.14159f / segments;
        const float angle2 = static_cast<float>(i + 1) * 2.0f * 3.14159f / segments;
        const float x1 = static_cast<float>(center.x) + radius * std::cos(angle1);
        const float z1 = static_cast<float>(center.z) + radius * std::sin(angle1);
        const float x2 = static_cast<float>(center.x) + radius * std::cos(angle2);
        const float z2 = static_cast<float>(center.z) + radius * std::sin(angle2);

        DrawQuad(
            Geometry::Vector3(x1, center.y, z1),
            Geometry::Vector3(x2, center.y, z2),
            Geometry::Vector3(x2, center.y + height, z2),
            Geometry::Vector3(x1, center.y + height, z1),
            color);
    }
}

void AttachmentRenderer::DrawCylinderAt(
    const Geometry::Vector3& center,
    const Geometry::Vector3& axis,
    float radius,
    float height,
    const Color4& color
) {
    (void)axis;
    Matrix4x4 transform;
    transform.Identity();
    transform.SetTranslation(center);
    DrawCylinder(transform, radius, height, color);
}

void AttachmentRenderer::DrawThreadLines(
    const Matrix4x4& transform,
    float radius,
    float length,
    float pitch
) {
    if (pitch <= 0.0f) return;
    const int numRings = static_cast<int>(length / pitch);
    for (int i = 0; i < numRings; ++i) {
        const float y = -static_cast<float>(i) * pitch;
        DrawRing(transform.GetTranslation() + Geometry::Vector3(0, y, 0), radius, m_Colors.boltShaft);
    }
}

void AttachmentRenderer::DrawFilletWeld(
    const Geometry::Vector3& start,
    const Geometry::Vector3& end,
    float legSize
) {
    const Geometry::Vector3 direction = (end - start).Normalize();
    const Geometry::Vector3 perpendicular(0, 1, 0);
    const Geometry::Vector3 v3 = start + perpendicular * legSize;
    const Geometry::Vector3 v4 = end + perpendicular * legSize;

    DrawQuad(start, end, v4, v3, m_Colors.weldBead);
    DrawTriangle(start, start + direction * legSize, v3, m_Colors.weldBead);
    DrawTriangle(end - direction * legSize, end, v4, m_Colors.weldBead);
}

void AttachmentRenderer::DrawButtWeld(
    const Geometry::Vector3& start,
    const Geometry::Vector3& end,
    float height
) {
    const Geometry::Vector3 perpendicular(0, 1, 0);
    DrawQuad(
        start + perpendicular * height,
        end + perpendicular * height,
        end - perpendicular * height,
        start - perpendicular * height,
        m_Colors.weldBead);
}

void AttachmentRenderer::DrawSpotWeld(const Geometry::Vector3& position, float diameter) {
    DrawCircle(position, diameter / 2.0f, m_Colors.weldBead);
}

void AttachmentRenderer::DrawSeamWeld(const Geometry::Vector3& start, const Geometry::Vector3& end, float height) {
    DrawButtWeld(start, end, height);
}

void AttachmentRenderer::DrawWeldBead(const Geometry::Vector3& start, const Geometry::Vector3& end, float thickness) {
    (void)thickness;
    DrawLine(start, end, m_Colors.weldBead);
}

void AttachmentRenderer::DrawBoxAt(const Geometry::Vector3&, const Geometry::Vector3&, const Color4&) {}
void AttachmentRenderer::DrawCircleAt(const Geometry::Vector3&, const Geometry::Vector3&, float, const Color4&) {}
void AttachmentRenderer::DrawCircle(const Geometry::Vector3&, float, const Color4&) {}
void AttachmentRenderer::DrawCircle(const Matrix4x4& transform, float radius, const Color4& color) {
    DrawCircle(transform.GetTranslation(), radius, color);
}
void AttachmentRenderer::DrawHexagon(const Geometry::Vector3&, float, const Color4&) {}
void AttachmentRenderer::DrawRing(const Geometry::Vector3&, float, const Color4&) {}
void AttachmentRenderer::DrawQuad(const Geometry::Vector3&, const Geometry::Vector3&, const Geometry::Vector3&, const Geometry::Vector3&, const Color4&) {}
void AttachmentRenderer::DrawTriangle(const Geometry::Vector3&, const Geometry::Vector3&, const Geometry::Vector3&, const Color4&) {}
void AttachmentRenderer::DrawLine(const Geometry::Vector3&, const Geometry::Vector3&, const Color4&) {}
void AttachmentRenderer::DrawLabel(const Geometry::Vector3&, const char*) {}

} // namespace SZM::Workshop3D
