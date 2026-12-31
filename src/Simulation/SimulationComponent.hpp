#pragma once

#include "../Geometry/MathTypes.hpp"
#include <string>
#include <cstdint>
#include <vector>
#include <array>

namespace SZM {

/**
 * @struct SimulationComponent
 * @brief Minimal component with material properties and simulation state.
 */
struct SimulationComponent {
    uint32_t    id;
    uint64_t    generation; // distinguishes reused component IDs from stale async solver results
    std::string name;
    std::string materialId;
    std::string materialName;
    
    // Geometry
    Geometry::Vector3 position;
    float       area;           // m²
    float       thickness;      // m
    
    // Material properties
    float       density;        // kg/m³
    float       youngsModulus;  // Pa
    float       yieldStrength;  // Pa
    float       thermalConductivity; // W/(m·K)
    
    // Simulation state
    float       appliedForce;   // N
    float       stress;         // Pa (calculated)
    float       maxDisplacement; // m (latest external FEA result)
    std::vector<Geometry::Vector3> feaNodePositions; // m; same ordering as the returned FEA fields
    std::vector<std::array<uint32_t, 4>> feaTet4Elements; // zero-based node indices
    std::vector<std::array<uint32_t, 3>> feaSurfaceTriangles; // boundary faces, zero-based
    std::vector<float> nodalStressField; // Pa; aligned with the FEA result mesh node order
    std::vector<Geometry::Vector3> nodalDisplacementField; // m; aligned with FEA result mesh node order
    // Scoped to generation. Advance on accepted payloads and FEA input edits,
    // including changes that later revert to the same scalar values.
    uint64_t    feaInputRevision = 0;
    bool        explicitTet4 = false;
    bool        feaResultAvailable;
    std::string feaSolver;
    std::string feaMeshSource; // "cad_gmsh" | "client_mesh" | "rectangular_beam_proxy"
    float       temperature;    // K
    float       heatInput;      // W

    // Phase 5 integration state (physics coupling)
    Geometry::Vector3 linearVelocity;
    float       massEstimate;   // kg (derived from rigid-body proxy)
    std::string physicsBackend;
    uint32_t    activeContactCount;
    float       maxContactPenetration;
    float       kineticEnergy;
    bool        isGrounded;

    // Danger state
    float       stressRatio;    // stress / yieldStrength [-]; >1 means nominal yield exceeded
    float       tempRatio;      // (temp - 273) / maxTemp [0..1]
    bool        isDangerous;    // true if either ratio > 0.8
    
    SimulationComponent()
        : id(0), generation(0), name("Component"),
          materialId("MAT-STEEL-STRUCT"), materialName("Structural Steel"),
          position(0.0, 0.0, 0.0),
          area(0.01f), thickness(0.01f),
          density(7850.0f), youngsModulus(210e9f), yieldStrength(250e6f),
          thermalConductivity(50.0f), appliedForce(0.0f), stress(0.0f),
          maxDisplacement(0.0f), feaResultAvailable(false), feaSolver(), feaMeshSource(),
          temperature(293.15f), heatInput(0.0f),
          linearVelocity(0.0, 0.0, 0.0), massEstimate(0.0f),
          physicsBackend("Built-in Proxy"), activeContactCount(0),
          maxContactPenetration(0.0f), kineticEnergy(0.0f), isGrounded(false),
          stressRatio(0.0f),
          tempRatio(0.0f), isDangerous(false) {}
};

} // namespace SZM
