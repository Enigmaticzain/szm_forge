#pragma once

#include <vector>
#include <string>
#include <memory>
#include <Eigen/Dense>

namespace SZM {
namespace Electrical {

/**
 * @brief Modified Nodal Analysis (MNA) for linear DC circuits (R, V, I).
 *
 * SI units throughout:
 *   - Resistance: Ohms [kg*m^2/(s^3*A^2)], strictly > 0
 *   - Voltage:    Volts [kg*m^2/(s^3*A)]
 *   - Current:    Amperes [A]
 *
 * Sign conventions (SPICE-compatible):
 *   - VoltageSource(n1, n2, V): enforces V(n1) - V(n2) = V.
 *     Branch current i(V) is positive when flowing internally from n1 to n2
 *     (so a source delivering power to a load has i(V) < 0).
 *   - CurrentSource(n1, n2, I): drives I internally from n1 to n2, i.e. draws I
 *     OUT of n1 and injects I INTO n2 (G*v row n1 gets -I, row n2 gets +I).
 *
 * Plan 04 hardening:
 *   - Scale-aware rank/singularity detection (no absolute 1e-12 pivot cutoff,
 *     which previously rejected valid high-impedance leakage networks).
 *   - Explicit rejection of R <= 0, non-finite values, duplicate names, and
 *     negative node IDs (never silently dropped).
 *   - Post-solve KCL residual and Tellegen power-conservation gates.
 */
struct Component {
    enum class Type { Resistor, VoltageSource, CurrentSource };
    std::string name;
    Type type;
    int node1; // positive node (0 = ground)
    int node2; // negative node (0 = ground)
    double value; // Resistance [Ohms], Voltage [V], or Current [A]
};

struct MNADiagnostics {
    bool   solved = false;
    std::string errorCode;   ///< Empty on success; INVALID_INPUT / SINGULAR_SYSTEM / NOT_CONVERGED / OUTPUT_VALIDATION_FAILED
    std::string message;
    std::vector<std::string> warnings;
    double relativeResidual = 0.0;      ///< ||A*x - z||_inf / (||A||_inf * ||x||_inf + ||z||_inf) [-]
    double maxKclResidualA = 0.0;       ///< Max nodal KCL imbalance [A]
    double powerImbalanceW = 0.0;       ///< |sum(P_resistors) - sum(P_sources_delivered)| [W]
    double resistorDissipationW = 0.0;  ///< Total I^2 * R dissipation [W]
    double sourceDeliveredW = 0.0;      ///< Total power delivered by V and I sources [W]
    int    rank = 0;
    int    dimension = 0;
};

class MNASolver {
public:
    MNASolver();
    ~MNASolver() = default;

    // Build circuit
    void AddComponent(const std::string& name, Component::Type type, int n1, int n2, double value);
    void Clear();

    // Run MNA formulation and solve; false => no valid results (check GetDiagnostics()).
    bool Solve();

    const MNADiagnostics& GetDiagnostics() const { return m_Diagnostics; }
    const std::vector<Component>& GetComponents() const { return m_Components; }

    // Checked accessors (return false when unsolved or unknown).
    bool TryGetNodeVoltage(int node, double& outVoltage) const;
    bool TryGetVoltageSourceCurrent(const std::string& vsrcName, double& outCurrent) const;
    bool TryGetComponentCurrent(const std::string& name, double& outCurrent) const;

    // Legacy accessors: return NaN (not 0.0) when unsolved or when the queried
    // node/source does not exist, so callers cannot mistake missing data for 0 V / 0 A.
    double GetNodeVoltage(int node) const;
    double GetVoltageSourceCurrent(const std::string& vsrcName) const;

private:
    std::vector<Component> m_Components;
    int m_NumNodes;
    int m_NumVoltageSources;
    MNADiagnostics m_Diagnostics;

    // MNA System: A * x = z
    Eigen::MatrixXd m_A;
    Eigen::VectorXd m_z;
    Eigen::VectorXd m_x;

    void DetermineSystemSize();
    void StampMatrix();
};

} // namespace Electrical
} // namespace SZM
