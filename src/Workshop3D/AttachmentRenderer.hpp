#pragma once

#include "Assembly/FastenerDataTypes.hpp"
#include "Data/UUID.hpp"
#include <array>
#include <vector>

namespace SZM::Workshop3D {

struct AttachmentColor4 {
    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    float a = 1.0f;
    constexpr AttachmentColor4() = default;
    constexpr AttachmentColor4(float r, float g, float b, float a)
        : r(r), g(g), b(b), a(a) {}
};

struct AttachmentMat4 {
    std::array<float, 16> m{
        1, 0, 0, 0,
        0, 1, 0, 0,
        0, 0, 1, 0,
        0, 0, 0, 1
    };

    void Identity() {
        m = {1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1};
    }

    void SetTranslation(const Geometry::Vector3& t) {
        m[12] = static_cast<float>(t.x);
        m[13] = static_cast<float>(t.y);
        m[14] = static_cast<float>(t.z);
    }

    Geometry::Vector3 GetTranslation() const {
        return Geometry::Vector3(m[12], m[13], m[14]);
    }

    static AttachmentMat4 Translation(const Geometry::Vector3& t) {
        AttachmentMat4 mat;
        mat.SetTranslation(t);
        return mat;
    }

    void SetRotation(const Geometry::Vector3& axis, float angleRad);

    AttachmentMat4 operator*(const AttachmentMat4& rhs) const;
};

/**
 * AttachmentRenderer - Renders mechanical attachments in the viewport
 */
class AttachmentRenderer {
public:
    using Color4 = AttachmentColor4;
    using Matrix4x4 = AttachmentMat4;

    AttachmentRenderer();
    ~AttachmentRenderer() = default;

    // BOLT RENDERING
    void RenderBolt(const SZM::Assembly::BoltInstance& bolt);
    void RenderBoltPreview(
        const Geometry::Vector3& position,
        const Geometry::Vector3& normal,
        const SZM::Assembly::BoltSpec& spec
    );
    void RenderAllBolts(const std::vector<SZM::Assembly::BoltInstance>& bolts);

    // HINGE RENDERING
    void RenderHinge(const SZM::Assembly::HingeInstance& hinge);
    void RenderHingePreview(
        const Geometry::Vector3& pivot,
        const Geometry::Vector3& axis,
        float length,
        float width
    );
    void RenderAllHinges(const std::vector<SZM::Assembly::HingeInstance>& hinges);

    // WELD RENDERING
    void RenderWeld(const SZM::Assembly::WeldInstance& weld);
    void RenderWeldPreview(
        const Geometry::Vector3& start,
        const Geometry::Vector3& end,
        const SZM::Assembly::WeldSpec& spec
    );
    void RenderAllWelds(const std::vector<SZM::Assembly::WeldInstance>& welds);

    // SETTINGS
    void SetSelectedId(const SZM::UUID& id) { m_SelectedId = id; }
    void SetHoveredId(const SZM::UUID& id) { m_HoveredId = id; }

    void SetRenderScale(float scale) { m_RenderScale = scale; }
    float GetRenderScale() const { return m_RenderScale; }

    void SetShowLabels(bool show) { m_ShowLabels = show; }
    void SetShowPreview(bool show) { m_ShowPreview = show; }

    struct Colors {
        Color4 boltHead = Color4(0.4f, 0.4f, 0.45f, 1.0f);
        Color4 boltShaft = Color4(0.35f, 0.35f, 0.4f, 1.0f);
        Color4 selected = Color4(1.0f, 0.8f, 0.2f, 1.0f);
        Color4 hovered = Color4(0.8f, 0.8f, 0.4f, 1.0f);
        Color4 preview = Color4(0.5f, 0.7f, 1.0f, 0.7f);
        Color4 hingeBarrel = Color4(0.45f, 0.45f, 0.5f, 1.0f);
        Color4 hingeLeaf = Color4(0.5f, 0.5f, 0.55f, 1.0f);
        Color4 weldBead = Color4(1.0f, 0.6f, 0.2f, 0.9f);
        Color4 weldSeam = Color4(0.9f, 0.5f, 0.1f, 1.0f);
    };

    Colors& GetColors() { return m_Colors; }
    const Colors& GetColors() const { return m_Colors; }

private:
    SZM::UUID m_SelectedId = SZM::UUID::Null();
    SZM::UUID m_HoveredId = SZM::UUID::Null();
    float m_RenderScale = 1.0f;
    bool m_ShowLabels = true;
    bool m_ShowPreview = true;
    Colors m_Colors;

    Color4 GetColorForBolt(const SZM::Assembly::BoltInstance& bolt);
    Color4 GetColorForHinge(const SZM::Assembly::HingeInstance& hinge);
    Color4 GetColorForWeld(const SZM::Assembly::WeldInstance& weld);

    Color4 GetEffectiveColor(
        const Color4& base,
        const SZM::UUID& itemId,
        const SZM::UUID& selectedId,
        const SZM::UUID& hoveredId
    );

    void DrawHexHead(const Matrix4x4& transform, float radius, float height, const Color4& color);
    void DrawCylinder(const Matrix4x4& transform, float radius, float height, const Color4& color);
    void DrawCylinderAt(const Geometry::Vector3& center, const Geometry::Vector3& axis, float radius, float height, const Color4& color);
    void DrawThreadLines(const Matrix4x4& transform, float radius, float length, float pitch);
    void DrawFilletWeld(const Geometry::Vector3& start, const Geometry::Vector3& end, float legSize);
    void DrawButtWeld(const Geometry::Vector3& start, const Geometry::Vector3& end, float height);
    void DrawSpotWeld(const Geometry::Vector3& position, float diameter);
    void DrawSeamWeld(const Geometry::Vector3& start, const Geometry::Vector3& end, float height);
    void DrawWeldBead(const Geometry::Vector3& start, const Geometry::Vector3& end, float thickness);

    void DrawBoxAt(const Geometry::Vector3& center, const Geometry::Vector3& size, const Color4& color);
    void DrawCircleAt(const Geometry::Vector3& center, const Geometry::Vector3& normal, float radius, const Color4& color);
    void DrawCircle(const Geometry::Vector3& center, float radius, const Color4& color);
    void DrawCircle(const Matrix4x4& transform, float radius, const Color4& color);
    void DrawHexagon(const Geometry::Vector3& center, float radius, const Color4& color);
    void DrawRing(const Geometry::Vector3& center, float radius, const Color4& color);
    void DrawQuad(const Geometry::Vector3& p1, const Geometry::Vector3& p2, const Geometry::Vector3& p3, const Geometry::Vector3& p4, const Color4& color);
    void DrawTriangle(const Geometry::Vector3& p1, const Geometry::Vector3& p2, const Geometry::Vector3& p3, const Color4& color);
    void DrawLine(const Geometry::Vector3& start, const Geometry::Vector3& end, const Color4& color);
    void DrawLabel(const Geometry::Vector3& position, const char* text);
};

} // namespace SZM::Workshop3D
