#pragma once

#include "../Geometry/MathTypes.hpp"
#include <vector>
#include <string>
#include <cstdint>

namespace SZM::Thermal {

enum class BoundaryConditionType {
    FixedTemperature,    ///< Dirichlet: T = value [K]
    HeatFlux,            ///< Neumann: inward flux value [W/m^2] over area [m^2]
    Convection,          ///< Robin: q_out = h * area * (T - ambientTemp) [W]
    Radiation            ///< Surface-to-ambient: q_out = emissivity * sigma * area * (T^4 - ambientTemp^4) [W]
};

struct ThermalNode {
    uint32_t id;
    Geometry::Vector3 position;             ///< [m]
    double temperature = 293.15f;            ///< Initial temperature [K]
    double heatCapacity = 0.0f;              ///< Specific heat c_p [J/(kg*K)] — must be > 0 for transient
    double density = 0.0f;                   ///< [kg/m^3] — must be > 0 for transient
    double thermalConductivity = 0.0f;       ///< [W/(m*K)] (element conductivity governs links)
    double volume = 0.0f;                    ///< [m^3]; if 0, lumped from attached elements for transient
};

/**
 * 2-node conductance link (exact 1D bar g = k*A/L), or 3/4-node lumped edge network
 * (pairwise edge conductances k*A/L_ij; declared lumped approximation, NOT 3D tetrahedral FEM).
 */
struct ThermalElement {
    uint32_t id;
    std::vector<uint32_t> nodeIds;          ///< 2 (bar link), 3 (tri shell), or 4 (tet lumped network)
    double area = 0.0f;                      ///< [m^2] — REQUIRED > 0 (silent 0.01 m^2 default removed)
    double thickness = 0.01f;                ///< [m] (shell volume estimate when node volumes are 0)
    double thermalConductivity = 0.0f;       ///< [W/(m*K)] — REQUIRED > 0 (silent 50 W/(m*K) default removed)
};

struct ThermalBoundaryCondition {
    uint32_t nodeId;
    BoundaryConditionType type;
    double value = 293.15f;                  ///< FixedTemperature [K] or inward HeatFlux [W/m^2]
    double convectionCoeff = 0.0f;           ///< h [W/(m^2*K)] — REQUIRED > 0 for Convection
    double ambientTemp = 293.15f;            ///< T_inf [K] for Convection / Radiation
    double emissivity = 0.0f;                ///< [-] in (0, 1] for Radiation
    double area = 0.0f;                      ///< [m^2] — REQUIRED > 0 for HeatFlux / Convection / Radiation
};

struct ThermalHeatSource {
    uint32_t nodeId;
    double powerDensity = 0.0f;              ///< [W/m^3] (multiplied by effective nodal volume)
    double power = 0.0f;                     ///< [W] total inward nodal power
};

struct ThermalResults {
    std::vector<float> nodeTemperatures;     ///< [K]
    std::vector<float> elementHeatFlux;      ///< [W/m^2] magnitude |q|
    std::vector<float> elementTemperatureGradient; ///< [K/m] signed (T_last - T_first)/L
    float maxTemperature = 0.0f;             ///< [K]
    float minTemperature = 0.0f;             ///< [K]
    float totalHeatFlow = 0.0f;              ///< [W] sum of |external boundary heat rates|
};

struct ThermalSolveStatus {
    bool   converged = false;
    std::string errorCode;   ///< Empty on success; INVALID_INPUT / OUT_OF_RANGE / SINGULAR_SYSTEM / NOT_CONVERGED / OUTPUT_VALIDATION_FAILED
    std::string message;
    std::vector<std::string> warnings;
    int    iterations = 0;   ///< Newton iterations (steady) or explicit sub-steps (transient)
    double energyImbalanceW = 0.0;  ///< Global steady energy imbalance [W]
    double dirichletHeatInW = 0.0;  ///< Net heat injected by fixed-temperature reservoirs [W]
    double sourceHeatInW = 0.0;     ///< Net heat injected by sources + flux BCs [W]
    double convectionOutW = 0.0;    ///< Net heat convected out [W]
    double radiationOutW = 0.0;     ///< Net heat radiated out [W]
    double minTemperatureK = 0.0;
    double maxTemperatureK = 0.0;
};

// Exact 2019 SI Stefan-Boltzmann constant [W/(m^2*K^4)]
constexpr double STEFAN_BOLTZMANN_SI = 5.670374419e-8;
constexpr float  STEFAN_BOLTZMANN = static_cast<float>(STEFAN_BOLTZMANN_SI);
constexpr float  ABSOLUTE_ZERO = 0.0f;  ///< K
constexpr float  ROOM_TEMP = 293.15f;   ///< K (20 degC)

} // namespace SZM::Thermal
