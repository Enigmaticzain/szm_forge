#include "MNASolver.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <unordered_set>

namespace SZM {
namespace Electrical {

MNASolver::MNASolver() : m_NumNodes(0), m_NumVoltageSources(0) {}

void MNASolver::AddComponent(const std::string& name, Component::Type type, int n1, int n2, double value) {
    m_Diagnostics.solved = false;
    m_Components.push_back({name, type, n1, n2, value});
}

void MNASolver::Clear() {
    m_Components.clear();
    m_NumNodes = 0;
    m_NumVoltageSources = 0;
    m_A.resize(0, 0);
    m_z.resize(0);
    m_x.resize(0);
    m_Diagnostics = MNADiagnostics{};
}

void MNASolver::DetermineSystemSize() {
    m_NumNodes = 0;
    m_NumVoltageSources = 0;
    for (const auto& comp : m_Components) {
        m_NumNodes = std::max({m_NumNodes, comp.node1, comp.node2});
        if (comp.type == Component::Type::VoltageSource) {
            ++m_NumVoltageSources;
        }
    }
}

void MNASolver::StampMatrix() {
    const int dim = m_NumNodes + m_NumVoltageSources;
    m_A = Eigen::MatrixXd::Zero(dim, dim);
    m_z = Eigen::VectorXd::Zero(dim);
    if (dim == 0) {
        return;
    }

    int vSrcIndex = m_NumNodes;
    for (const auto& comp : m_Components) {
        const int n1 = comp.node1 - 1; // node 0 (ground) -> -1 (omitted)
        const int n2 = comp.node2 - 1;

        switch (comp.type) {
        case Component::Type::Resistor: {
            const double g = 1.0 / comp.value;
            if (n1 >= 0) m_A(n1, n1) += g;
            if (n2 >= 0) m_A(n2, n2) += g;
            if (n1 >= 0 && n2 >= 0) {
                m_A(n1, n2) -= g;
                m_A(n2, n1) -= g;
            }
            break;
        }
        case Component::Type::CurrentSource:
            // SPICE: current flows internally from node1 to node2 (injected into node2).
            if (n1 >= 0) m_z(n1) -= comp.value;
            if (n2 >= 0) m_z(n2) += comp.value;
            break;
        case Component::Type::VoltageSource:
            if (n1 >= 0) {
                m_A(n1, vSrcIndex) += 1.0;
                m_A(vSrcIndex, n1) += 1.0;
            }
            if (n2 >= 0) {
                m_A(n2, vSrcIndex) -= 1.0;
                m_A(vSrcIndex, n2) -= 1.0;
            }
            m_z(vSrcIndex) = comp.value;
            ++vSrcIndex;
            break;
        }
    }
}

bool MNASolver::Solve() {
    m_Diagnostics = MNADiagnostics{};
    auto fail = [this](const std::string& code, const std::string& msg) {
        m_Diagnostics.solved = false;
        m_Diagnostics.errorCode = code;
        m_Diagnostics.message = msg;
        m_x.resize(0);
        return false;
    };

    if (m_Components.empty()) {
        return fail("INVALID_INPUT", "Circuit has no components");
    }

    std::unordered_set<std::string> names;
    for (const auto& c : m_Components) {
        if (c.name.empty()) {
            return fail("INVALID_INPUT", "Component name must not be empty");
        }
        if (!names.insert(c.name).second) {
            return fail("INVALID_INPUT", "Duplicate component name: " + c.name);
        }
        if (c.node1 < 0 || c.node2 < 0) {
            return fail("INVALID_INPUT", "Negative node index on component " + c.name);
        }
        if (!std::isfinite(c.value)) {
            return fail("INVALID_INPUT", "Non-finite value on component " + c.name);
        }
        if (c.type == Component::Type::Resistor && c.value <= 0.0) {
            return fail("INVALID_INPUT", "Resistor " + c.name + " must have resistance > 0 Ohm (got " + std::to_string(c.value) + ")");
        }
        if (c.node1 == c.node2 && c.type == Component::Type::VoltageSource && c.value != 0.0) {
            return fail("SINGULAR_SYSTEM", "Nonzero voltage source " + c.name + " shorted between identical nodes");
        }
    }

    DetermineSystemSize();
    StampMatrix();
    const int dim = static_cast<int>(m_A.rows());
    m_Diagnostics.dimension = dim;
    if (dim == 0) {
        return fail("INVALID_INPUT", "Circuit references only ground node (no non-ground unknowns)");
    }

    // Pre-check for completely floating nodes (no attached element on row & column).
    for (int n = 0; n < m_NumNodes; ++n) {
        if (m_A.row(n).cwiseAbs().maxCoeff() == 0.0 && m_A.col(n).cwiseAbs().maxCoeff() == 0.0) {
            return fail("SINGULAR_SYSTEM", "Floating node " + std::to_string(n + 1) + " has no connected components");
        }
    }

    // Scale-aware rank test: threshold relative to largest pivot, never an absolute
    // 1e-12 conductance cutoff (which falsely rejected R > 1e12 Ohm leakage paths).
    Eigen::FullPivLU<Eigen::MatrixXd> lu(m_A);
    const double maxPivot = lu.maxPivot();
    if (!(maxPivot > 0.0) || !std::isfinite(maxPivot)) {
        return fail("SINGULAR_SYSTEM", "MNA matrix is zero or non-finite");
    }
    lu.setThreshold(1e-14);
    m_Diagnostics.rank = static_cast<int>(lu.rank());
    if (!lu.isInvertible()) {
        return fail("SINGULAR_SYSTEM",
                    "MNA matrix is rank-deficient (" + std::to_string(m_Diagnostics.rank) + "/" +
                    std::to_string(dim) + "): check for floating subcircuits or conflicting voltage-source loops");
    }

    m_x = lu.solve(m_z);
    if (!m_x.allFinite()) {
        return fail("NOT_CONVERGED", "MNA solve produced non-finite solution");
    }

    const double denom = m_A.cwiseAbs().rowwise().sum().maxCoeff() * m_x.cwiseAbs().maxCoeff()
                       + m_z.cwiseAbs().maxCoeff();
    m_Diagnostics.relativeResidual = (denom > 0.0)
        ? (m_A * m_x - m_z).cwiseAbs().maxCoeff() / denom
        : 0.0;
    if (!(m_Diagnostics.relativeResidual <= 1e-9)) {
        return fail("NOT_CONVERGED",
                    "MNA relative backward error " + std::to_string(m_Diagnostics.relativeResidual) + " exceeds 1e-9");
    }

    // Physical verification: independent KCL at every non-ground node & Tellegen power balance.
    double maxKcl = 0.0;
    double pRes = 0.0;
    double pSrcDelivered = 0.0;
    std::vector<double> kcl(m_NumNodes, 0.0);
    auto vOf = [this](int node) -> double { return node <= 0 ? 0.0 : m_x(node - 1); };

    int vsIdx = m_NumNodes;
    for (const auto& c : m_Components) {
        const double v1 = vOf(c.node1);
        const double v2 = vOf(c.node2);
        if (c.type == Component::Type::Resistor) {
            const double i = (v1 - v2) / c.value; // leaving node1 -> node2
            if (c.node1 > 0) kcl[c.node1 - 1] += i;
            if (c.node2 > 0) kcl[c.node2 - 1] -= i;
            pRes += i * i * c.value;
        } else if (c.type == Component::Type::CurrentSource) {
            if (c.node1 > 0) kcl[c.node1 - 1] += c.value; // leaving node1
            if (c.node2 > 0) kcl[c.node2 - 1] -= c.value; // entering node2 == -leaving
            pSrcDelivered += (v2 - v1) * c.value;       // passive absorbed = (v1-v2)*I => delivered = (v2-v1)*I
        } else if (c.type == Component::Type::VoltageSource) {
            const double i = m_x(vsIdx++); // internal n1 -> n2
            if (c.node1 > 0) kcl[c.node1 - 1] += i;
            if (c.node2 > 0) kcl[c.node2 - 1] -= i;
            pSrcDelivered += -(v1 - v2) * i; // current leaving n1 into external circuit is -i
        }
    }
    for (double r : kcl) maxKcl = std::max(maxKcl, std::abs(r));

    const double injectedScale = m_z.head(m_NumNodes).cwiseAbs().maxCoeff();
    const double branchScale = (m_NumVoltageSources > 0)
        ? m_x.tail(m_NumVoltageSources).cwiseAbs().maxCoeff()
        : 0.0;
    double resistorCurrentScale = 0.0;
    for (const auto& c : m_Components) {
        if (c.type == Component::Type::Resistor) {
            resistorCurrentScale = std::max(resistorCurrentScale, std::abs(vOf(c.node1) - vOf(c.node2)) / c.value);
        }
    }
    const double kclBound = 1e-9 * std::max({1e-30, injectedScale, branchScale, resistorCurrentScale});
    m_Diagnostics.maxKclResidualA = maxKcl;
    m_Diagnostics.resistorDissipationW = pRes;
    m_Diagnostics.sourceDeliveredW = pSrcDelivered;
    m_Diagnostics.powerImbalanceW = std::abs(pRes - pSrcDelivered);

    if (!(maxKcl <= kclBound)) {
        return fail("OUTPUT_VALIDATION_FAILED",
                    "Post-solve KCL residual " + std::to_string(maxKcl) + " A exceeds bound " + std::to_string(kclBound) + " A");
    }
    const double powerBound = 1e-9 * std::max(1e-30, std::max(pRes, std::abs(pSrcDelivered)));
    if (!(m_Diagnostics.powerImbalanceW <= powerBound)) {
        return fail("OUTPUT_VALIDATION_FAILED",
                    "Tellegen power imbalance " + std::to_string(m_Diagnostics.powerImbalanceW) + " W exceeds bound");
    }

    m_Diagnostics.solved = true;
    return true;
}

bool MNASolver::TryGetNodeVoltage(int node, double& outVoltage) const {
    if (!m_Diagnostics.solved || node < 0 || node > m_NumNodes) return false;
    outVoltage = (node == 0) ? 0.0 : m_x(node - 1);
    return true;
}

bool MNASolver::TryGetVoltageSourceCurrent(const std::string& vsrcName, double& outCurrent) const {
    if (!m_Diagnostics.solved) return false;
    int vSrcIndex = m_NumNodes;
    for (const auto& comp : m_Components) {
        if (comp.type == Component::Type::VoltageSource) {
            if (comp.name == vsrcName) {
                outCurrent = m_x(vSrcIndex);
                return true;
            }
            ++vSrcIndex;
        }
    }
    return false;
}

bool MNASolver::TryGetComponentCurrent(const std::string& name, double& outCurrent) const {
    if (!m_Diagnostics.solved) return false;
    int vSrcIndex = m_NumNodes;
    for (const auto& comp : m_Components) {
        if (comp.name != name) {
            if (comp.type == Component::Type::VoltageSource) ++vSrcIndex;
            continue;
        }
        const double v1 = comp.node1 == 0 ? 0.0 : m_x(comp.node1 - 1);
        const double v2 = comp.node2 == 0 ? 0.0 : m_x(comp.node2 - 1);
        if (comp.type == Component::Type::Resistor) outCurrent = (v1 - v2) / comp.value;
        else if (comp.type == Component::Type::CurrentSource) outCurrent = comp.value;
        else outCurrent = m_x(vSrcIndex);
        return true;
    }
    return false;
}

double MNASolver::GetNodeVoltage(int node) const {
    double v = 0.0;
    return TryGetNodeVoltage(node, v) ? v : std::numeric_limits<double>::quiet_NaN();
}

double MNASolver::GetVoltageSourceCurrent(const std::string& vsrcName) const {
    double i = 0.0;
    return TryGetVoltageSourceCurrent(vsrcName, i) ? i : std::numeric_limits<double>::quiet_NaN();
}

} // namespace Electrical
} // namespace SZM
