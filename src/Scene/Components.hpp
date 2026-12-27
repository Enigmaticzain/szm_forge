#pragma once

#include "../Geometry/MathTypes.hpp"
#include "Entity.hpp"
#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace SZM::SceneGraph {

    /**
     * @brief Hierarchical transform component (USD compatible mapping)
     */
    struct TransformComponent {
        Geometry::Vector3 position{0.0f, 0.0f, 0.0f};
        Geometry::Vector3 rotation{0.0f, 0.0f, 0.0f}; // Euler angles for now
        Geometry::Vector3 scale{1.0f, 1.0f, 1.0f};

        // Hierarchy
        Entity parentEntity = NullEntity; // NullEntity means no parent (root)
    };

    /**
     * @brief Identifier and metadata
     */
    struct TagComponent {
        std::string name = "Entity";
        std::string usdPath = "/Root/Entity"; // Mapping for Omniverse/USD
    };

    /**
     * @brief Geometry/Mesh reference
     */
    struct MeshComponent {
        std::string meshId; // Reference to a loaded asset
        float area = 0.0f;
        float thickness = 0.0f;
        // Local-space triangle mesh in metres. Normals, if present, match vertices.
        std::vector<Geometry::Vector3> vertices;
        std::vector<Geometry::Vector3> normals;
        std::vector<uint32_t> indices;
    };

    /**
     * @brief Material mapping (MaterialX / USD Preview Surface)
     */
    struct MaterialComponent {
        std::string materialId = "MAT-DEFAULT";
        float density = 1000.0f;
        float yieldStrength = 250e6f;
        float thermalConductivity = 50.0f;
    };

    /**
     * @brief Runtime simulation state
     */
    struct PhysicsStateComponent {
        Geometry::Vector3 linearVelocity{0.0f, 0.0f, 0.0f};
        float appliedForce = 0.0f;
        float stress = 0.0f;
        float temperature = 293.15f; // Ambient K
        float heatInput = 0.0f;
        float yieldStrength = 250e6f; // Default 250 MPa
        float stressRatio = 0.0f;
        float tempRatio = 0.0f;
        
        bool isDangerous = false;
    };

    // ================================================================
    //  EnTT scaffolding components (Plan 06)
    // ================================================================

    /**
     * @brief Stable, serialization-friendly identity for an entity.
     *
     * EnTT handles are recycled with a generation counter, so they are only
     * valid for the lifetime of the registry. `IdComponent` carries a
     * monotonically increasing 64-bit id that survives serialization,
     * network transport and undo/redo (plans 07/09) without ambiguity.
     */
    struct IdComponent {
        uint64_t id = 0;
    };

    /**
     * @brief Child links, maintained by Scene::SetParent / DestroyEntity.
     *
     * The parent link itself lives on TransformComponent::parentEntity so
     * existing scene-graph code keeps working. Keeping the reverse links in
     * a separate component means hierarchy walks never touch transform data.
     */
    struct HierarchyComponent {
        std::vector<Entity> children;
    };

    /**
     * @brief Cached world-space transform produced by TransformHierarchySystem.
     *
     * `dirty` is set whenever the local transform or the parent link changes.
     */
    struct WorldTransformComponent {
        Geometry::Vector3 position{0.0, 0.0, 0.0};
        Geometry::Vector3 rotation{0.0, 0.0, 0.0};
        Geometry::Vector3 scale{1.0, 1.0, 1.0};
        bool dirty = true;

        // Column vectors. The linear basis also carries shear from rotated,
        // non-uniformly scaled ancestors. Euler and scale remain display fields.
        using Basis = std::array<Geometry::Vector3, 3>;
        Basis linear{{{1,0,0}, {0,1,0}, {0,0,1}}};
        Basis orientation = linear;

        Geometry::Vector3 TransformPoint(const Geometry::Vector3& p) const {
            return position + linear[0] * p.x + linear[1] * p.y + linear[2] * p.z;
        }
    };

    /**
     * @brief Render/streaming visibility flag used by viewport systems.
     */
    struct VisibilityComponent {
        bool visible = true;
    };

    /**
     * @brief Editor selection flag shared by the ImGui and React frontends.
     */
    struct SelectionComponent {
        bool selected = false;
    };

    /**
     * @brief Links an ECS entity to a legacy SimulationComponent id.
     *
     * @ref SZM::SimulationEngine keeps its flat component array for backwards
     * compatibility; this bridge maps ids to entities so both worlds stay in
     * sync during a tick.
     */
    struct SimulationLinkComponent {
        uint32_t componentId = 0;
    };

} // namespace SZM::SceneGraph
