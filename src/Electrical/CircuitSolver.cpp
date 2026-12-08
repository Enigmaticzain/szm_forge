#include "CircuitSolver.hpp"
#include "MNASolver.hpp"
#include <cmath>
#include <algorithm>
#include <unordered_map>

namespace SZM::Electrical {

    void CircuitSolver::Init() {
        m_Nodes.clear();
        m_Components.clear();
        m_Connections.clear();
        m_DCResults = CircuitAnalysisResults{};
        m_ACResults = ACAnalysisResults{};
        m_NextNodeId = 1;
        m_NextComponentId = 1;
    }

    void CircuitSolver::Shutdown() {
        m_Nodes.clear();
        m_Components.clear();
        m_Connections.clear();
        m_DCResults = CircuitAnalysisResults{};
        m_ACResults = ACAnalysisResults{};
    }

    uint32_t CircuitSolver::AddNode(const std::string& name) {
        ElectricalNode node;
        node.id = m_NextNodeId++;
        node.name = name;
        m_Nodes.push_back(node);
        return node.id;
    }

    uint32_t CircuitSolver::AddComponent(ComponentType type, float value, const std::string& name) {
        ElectricalComponent comp;
        comp.id = m_NextComponentId++;
        comp.type = type;
        comp.value = value;
        comp.name = name.empty() ? ("Component_" + std::to_string(comp.id)) : name;
        m_Components.push_back(comp);
        return comp.id;
    }

    void CircuitSolver::Connect(uint32_t nodeAId, uint32_t nodeBId, uint32_t componentId) {
        ElectricalConnection conn;
        conn.nodeAId = nodeAId;
        conn.nodeBId = nodeBId;
        conn.componentId = componentId;
        m_Connections.push_back(conn);
    }

    void CircuitSolver::SolveDC() {
        m_DCResults = CircuitAnalysisResults{};
        m_DCResults.nodeVoltages.assign(m_Nodes.size(), 0.0f);
        m_DCResults.componentCurrents.assign(m_Components.size(), 0.0f);
        m_DCResults.componentPowers.assign(m_Components.size(), 0.0f);
        m_DCResults.faultyComponents.assign(m_Components.size(), false);

        if (m_Nodes.empty() || m_Components.empty() || m_Connections.empty()) {
            return;
        }

        // Map CircuitSolver node IDs to dense MNA indices (ground node 0 for GND/"0", or first node).
        std::unordered_map<uint32_t, int> nodeIdToMna;
        std::unordered_map<uint32_t, size_t> nodeIdToIndex;
        int groundNodeIndex = -1;
        for (size_t i = 0; i < m_Nodes.size(); ++i) {
            nodeIdToIndex[m_Nodes[i].id] = i;
            if (groundNodeIndex < 0 &&
                (m_Nodes[i].name == "0" || m_Nodes[i].name == "GND" || m_Nodes[i].name == "gnd")) {
                groundNodeIndex = static_cast<int>(i);
            }
        }
        if (groundNodeIndex < 0) {
            groundNodeIndex = 0;
        }

        int nextMnaNode = 1;
        for (size_t i = 0; i < m_Nodes.size(); ++i) {
            if (static_cast<int>(i) == groundNodeIndex) {
                nodeIdToMna[m_Nodes[i].id] = 0;
            } else {
                nodeIdToMna[m_Nodes[i].id] = nextMnaNode++;
            }
        }

        std::unordered_map<uint32_t, size_t> compIdToIndex;
        for (size_t i = 0; i < m_Components.size(); ++i) {
            compIdToIndex[m_Components[i].id] = i;
        }

        MNASolver mna;
        struct StampedEntry {
            size_t compIdx;
            size_t idxA;
            size_t idxB;
            std::string mnaName;
        };
        std::vector<StampedEntry> stamped;
        stamped.reserve(m_Connections.size());

        for (size_t cIdx = 0; cIdx < m_Connections.size(); ++cIdx) {
            const auto& conn = m_Connections[cIdx];
            auto itNodeA = nodeIdToMna.find(conn.nodeAId);
            auto itNodeB = nodeIdToMna.find(conn.nodeBId);
            auto itComp = compIdToIndex.find(conn.componentId);
            if (itNodeA == nodeIdToMna.end() || itNodeB == nodeIdToMna.end() || itComp == compIdToIndex.end()) {
                return; // Invalid topology: do not publish partial/unverified results
            }

            const size_t idxComp = itComp->second;
            const auto& comp = m_Components[idxComp];
            const std::string mnaName = comp.name + "#" + std::to_string(cIdx);

            switch (comp.type) {
                case ComponentType::Resistor:
                    mna.AddComponent(mnaName, Component::Type::Resistor,
                                     itNodeA->second, itNodeB->second, static_cast<double>(comp.value));
                    break;
                case ComponentType::VoltageSource:
                    mna.AddComponent(mnaName, Component::Type::VoltageSource,
                                     itNodeA->second, itNodeB->second, static_cast<double>(comp.value));
                    break;
                case ComponentType::CurrentSource:
                    mna.AddComponent(mnaName, Component::Type::CurrentSource,
                                     itNodeA->second, itNodeB->second, static_cast<double>(comp.value));
                    break;
                default:
                    // Reactive / nonlinear elements are not supported by linear DC MNA: fail closed.
                    return;
            }

            stamped.push_back({idxComp, nodeIdToIndex[conn.nodeAId], nodeIdToIndex[conn.nodeBId], mnaName});
        }

        if (!mna.Solve()) {
            return; // Singular or non-convergent circuit: leave outputs zeroed/unsolved
        }

        for (size_t i = 0; i < m_Nodes.size(); ++i) {
            double v = 0.0;
            if (mna.TryGetNodeVoltage(nodeIdToMna[m_Nodes[i].id], v)) {
                m_DCResults.nodeVoltages[i] = static_cast<float>(v);
                m_Nodes[i].voltage = m_DCResults.nodeVoltages[i];
            }
        }

        for (const auto& entry : stamped) {
            double current = 0.0;
            if (mna.TryGetComponentCurrent(entry.mnaName, current)) {
                const float vDiff = m_DCResults.nodeVoltages[entry.idxA] - m_DCResults.nodeVoltages[entry.idxB];
                m_DCResults.componentCurrents[entry.compIdx] = static_cast<float>(current);
                m_DCResults.componentPowers[entry.compIdx] = vDiff * static_cast<float>(current);
            }
        }

        CalculatePower();
        CheckThermalStress();
    }

    void CircuitSolver::SolveAC(float frequency) {
        // AC phasor impedance magnitude/angle calculation per component
        m_ACResults.frequency = frequency;
        m_ACResults.nodeVoltages.resize(m_Nodes.size(), std::complex<float>(0.0f, 0.0f));
        m_ACResults.componentCurrents.resize(m_Components.size(), std::complex<float>(0.0f, 0.0f));
        m_ACResults.componentImpedances.resize(m_Components.size(), 0.0f);
        m_ACResults.componentPhaseAngles.resize(m_Components.size(), 0.0f);

        if (frequency <= 0.0f || !std::isfinite(frequency)) {
            return;
        }

        const float omega = 2.0f * 3.14159265f * frequency;

        for (size_t i = 0; i < m_Components.size(); ++i) {
            std::complex<float> Z(0.0f, 0.0f);

            if (m_Components[i].type == ComponentType::Resistor) {
                Z = std::complex<float>(m_Components[i].value, 0.0f);
            } else if (m_Components[i].type == ComponentType::Inductor) {
                Z = std::complex<float>(0.0f, omega * m_Components[i].value);
            } else if (m_Components[i].type == ComponentType::Capacitor) {
                const float denom = omega * m_Components[i].value;
                if (std::abs(denom) > 1e-12f) {
                    Z = std::complex<float>(0.0f, -1.0f / denom);
                } else {
                    Z = std::complex<float>(0.0f, 0.0f);
                }
            }

            m_ACResults.componentImpedances[i] = std::abs(Z);
            m_ACResults.componentPhaseAngles[i] = std::arg(Z);
        }
    }

    void CircuitSolver::SolveTransient(double /*timeStep*/) {
        // Transient ODE stepping requires implicit integration of full MNA dynamic system;
        // keep last verified DC operating point intact rather than running uncoupled node[0] Euler steps.
    }

    void CircuitSolver::AssembleAdmittanceMatrix() {
        // Delegated to SZM::Electrical::MNASolver::StampMatrix inside SolveDC().
    }

    void CircuitSolver::ApplyKirchhoffLaws() {
        // Delegated to SZM::Electrical::MNASolver KCL/KVL formulation inside SolveDC().
    }

    void CircuitSolver::CheckThermalStress() {
        // Evaluate explicit power rating violation only; junction temperature requires a thermal model.
        if (m_DCResults.faultyComponents.size() < m_Components.size()) {
            m_DCResults.faultyComponents.resize(m_Components.size(), false);
        }
        for (size_t i = 0; i < m_Components.size(); ++i) {
            if (i >= m_DCResults.componentPowers.size()) {
                continue;
            }
            const float P = std::abs(m_DCResults.componentPowers[i]);
            const bool overPower = (m_Components[i].powerRating > 0.0f) &&
                                   (P > m_Components[i].powerRating * OVERCURRENT_THRESHOLD);
            const bool overTemp = (m_Components[i].temperature > OVERTEMP_THRESHOLD);
            if (overPower || overTemp) {
                m_Components[i].isFaulty = true;
                m_DCResults.faultyComponents[i] = true;
            }
        }
    }

    void CircuitSolver::CalculatePower() {
        m_DCResults.totalPower = 0.0f;
        m_DCResults.totalCurrent = 0.0f;

        for (float P : m_DCResults.componentPowers) {
            m_DCResults.totalPower += std::abs(P);
        }

        for (float I : m_DCResults.componentCurrents) {
            m_DCResults.totalCurrent += std::abs(I);
        }
    }

    bool CircuitSolver::DetectFault(uint32_t componentId) {
        for (size_t i = 0; i < m_Components.size(); ++i) {
            if (m_Components[i].id == componentId) {
                return m_Components[i].isFaulty;
            }
        }
        return false;
    }

    std::vector<uint32_t> CircuitSolver::GetFaultyComponents() const {
        std::vector<uint32_t> faultyIds;
        for (const auto& comp : m_Components) {
            if (comp.isFaulty) {
                faultyIds.push_back(comp.id);
            }
        }
        return faultyIds;
    }

    float CircuitSolver::GetNodeVoltage(uint32_t nodeId) const {
        for (size_t i = 0; i < m_Nodes.size(); ++i) {
            if (m_Nodes[i].id == nodeId && i < m_DCResults.nodeVoltages.size()) {
                return m_DCResults.nodeVoltages[i];
            }
        }
        return 0.0f;
    }

    float CircuitSolver::GetComponentCurrent(uint32_t componentId) const {
        for (size_t i = 0; i < m_Components.size(); ++i) {
            if (m_Components[i].id == componentId && i < m_DCResults.componentCurrents.size()) {
                return m_DCResults.componentCurrents[i];
            }
        }
        return 0.0f;
    }

    float CircuitSolver::GetComponentPower(uint32_t componentId) const {
        for (size_t i = 0; i < m_Components.size(); ++i) {
            if (m_Components[i].id == componentId && i < m_DCResults.componentPowers.size()) {
                return m_DCResults.componentPowers[i];
            }
        }
        return 0.0f;
    }

} // namespace SZM::Electrical
