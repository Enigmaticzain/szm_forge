#pragma once

#include "ThermalDataTypes.hpp"
#include <Eigen/Dense>
#include <memory>
#include <unordered_map>

namespace SZM::Thermal {

/**
 * @class ThermalSolver
 * @brief Double-precision nodal thermal resistance/capacitance network solver.
 *
 * SI units: position [m], area [m^2], k [W/(m*K)], h [W/(m^2*K)], T [K],
 *           power [W], flux [W/m^2], rho [kg/m^3], c_p [J/(kg*K)], dt [s].
 *
 * Plan 04 hardening:
 *   - Steady state solves the true algebraic conductance system G*T = rhs via LDLT
 *     (with damped Newton-Raphson when radiation is present), NOT 100 arbitrary
 *     explicit dt=0.001 s pseudo-time steps that silently stopped unconverged.
 *   - Convection and radiation include surface area A (previously omitted -> W/m^2 treated as W).
 *   - Two-pass Dirichlet elimination + global steady energy-conservation gate.
 *   - Transient explicit Euler enforces the diffusive/convective/radiative CFL stability
 *     limit via automatic sub-stepping; zero nodal volumes are lumped from elements
 *     with an explicit warning rather than freezing interior nodes silently.
 */
class ThermalSolver {
public:
    static ThermalSolver& GetInstance() {
        static ThermalSolver instance;
        return instance;
    }

    ThermalSolver(const ThermalSolver&) = delete;
    ThermalSolver& operator=(const ThermalSolver&) = delete;

    void Init();
    void Shutdown();

    uint32_t AddNode(const Geometry::Vector3& pos, double temp = 293.15);
    /// Set lumped nodal capacitance properties (density [kg/m^3], c_p [J/(kg*K)], volume [m^3]).
    bool SetNodeThermalProperties(uint32_t nodeId, double densityKgM3, double specificHeatJkgK, double volumeM3);
    uint32_t AddElement(const std::vector<uint32_t>& nodeIds);
    /// Add 2/3/4-node element with explicit conductivity [W/(m*K)] and area [m^2]; returns 0 on invalid input.
    uint32_t AddElement(const std::vector<uint32_t>& nodeIds, double conductivityWmK, double areaM2, double thicknessM = 0.01);
    void AddBoundaryCondition(const ThermalBoundaryCondition& bc);
    void AddHeatSource(const ThermalHeatSource& source);

    void AssembleSystem();
    void ApplyBoundaryConditions();
    void SolveSteadyState();
    void SolveTransient(double timeStep);

    float GetNodeTemperature(uint32_t nodeId) const;
    float GetElementHeatFlux(uint32_t elemId) const;
    const ThermalResults& GetResults() const { return m_Results; }
    const ThermalSolveStatus& GetStatus() const { return m_Status; }

    const std::vector<ThermalNode>& GetNodes() const { return m_Nodes; }
    const std::vector<ThermalElement>& GetElements() const { return m_Elements; }
    size_t GetNodeCount() const { return m_Nodes.size(); }
    size_t GetElementCount() const { return m_Elements.size(); }

private:
    ThermalSolver() = default;
    ~ThermalSolver() = default;

    struct LinearNetwork {
        Eigen::MatrixXd G;             ///< [W/K] symmetric conductance matrix
        Eigen::VectorXd rhs;           ///< [W] inward source + convective ambient terms
        Eigen::VectorXd radCoeff;      ///< eps * sigma * A [W/K^4] per node
        Eigen::VectorXd radAmbientK;   ///< T_sur [K] per node (valid where radCoeff > 0)
        Eigen::VectorXd convCoeff;     ///< h * A [W/K] per node
        Eigen::VectorXd convAmbientK;  ///< T_inf [K] per node
        std::vector<int> isDirichlet;  ///< 1 if fixed T
        Eigen::VectorXd dirichletK;    ///< Prescribed T [K]
        Eigen::VectorXd sourceW;       ///< Pure inward source + heat-flux BC [W]
    };

    bool BuildNetwork(LinearNetwork& net, std::vector<double>& outVolumes);
    void CalculateHeatFlux();

    std::vector<ThermalNode> m_Nodes;
    std::vector<ThermalElement> m_Elements;
    std::vector<ThermalBoundaryCondition> m_BoundaryConditions;
    std::vector<ThermalHeatSource> m_HeatSources;
    std::unordered_map<uint32_t, size_t> m_IdToIndex;
    ThermalResults m_Results;
    ThermalSolveStatus m_Status;

    uint32_t m_NextNodeId = 1;
    uint32_t m_NextElementId = 1;

    std::vector<double> m_TemperatureField; ///< [K]
    std::vector<double> m_HeatFlowField;    ///< [W] net nodal residual
};

} // namespace SZM::Thermal
