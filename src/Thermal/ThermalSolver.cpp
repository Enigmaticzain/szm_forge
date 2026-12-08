#include "ThermalSolver.hpp"
#include <Eigen/Cholesky>
#include <cmath>
#include <algorithm>
#include <limits>

namespace SZM::Thermal {

namespace {
bool IsValidTempK(double t) { return std::isfinite(t) && t > 0.0; }
}

void ThermalSolver::Init() { Shutdown(); }

void ThermalSolver::Shutdown() {
    m_Nodes.clear();
    m_Elements.clear();
    m_BoundaryConditions.clear();
    m_HeatSources.clear();
    m_IdToIndex.clear();
    m_TemperatureField.clear();
    m_HeatFlowField.clear();
    m_Results = ThermalResults{};
    m_Status = ThermalSolveStatus{};
    m_NextNodeId = 1;
    m_NextElementId = 1;
}

uint32_t ThermalSolver::AddNode(const Geometry::Vector3& pos, double temp) {
    ThermalNode node;
    node.id = m_NextNodeId++;
    node.position = pos;
    node.temperature = temp;
    m_IdToIndex[node.id] = m_Nodes.size();
    m_Nodes.push_back(node);
    return node.id;
}

bool ThermalSolver::SetNodeThermalProperties(uint32_t nodeId, double densityKgM3,
                                             double specificHeatJkgK, double volumeM3) {
    auto it = m_IdToIndex.find(nodeId);
    if (it == m_IdToIndex.end()) return false;
    if (!(densityKgM3 > 0.0) || !(specificHeatJkgK > 0.0) || !(volumeM3 > 0.0)) return false;
    auto& n = m_Nodes[it->second];
    n.density = densityKgM3;
    n.heatCapacity = specificHeatJkgK;
    n.volume = volumeM3;
    return true;
}

uint32_t ThermalSolver::AddElement(const std::vector<uint32_t>& nodeIds) {
    if (nodeIds.size() < 2 || nodeIds.size() > 4) return 0;
    ThermalElement elem;
    elem.id = m_NextElementId++;
    elem.nodeIds = nodeIds;
    m_Elements.push_back(elem);
    return elem.id;
}

uint32_t ThermalSolver::AddElement(const std::vector<uint32_t>& nodeIds, double conductivityWmK,
                                   double areaM2, double thicknessM) {
    if (nodeIds.size() < 2 || nodeIds.size() > 4) return 0;
    if (!(conductivityWmK > 0.0) || !(areaM2 > 0.0) || !(thicknessM > 0.0)) return 0;
    ThermalElement elem;
    elem.id = m_NextElementId++;
    elem.nodeIds = nodeIds;
    elem.thermalConductivity = conductivityWmK;
    elem.area = areaM2;
    elem.thickness = thicknessM;
    m_Elements.push_back(elem);
    return elem.id;
}

void ThermalSolver::AddBoundaryCondition(const ThermalBoundaryCondition& bc) {
    m_BoundaryConditions.push_back(bc);
}

void ThermalSolver::AddHeatSource(const ThermalHeatSource& source) {
    m_HeatSources.push_back(source);
}

void ThermalSolver::AssembleSystem() {
    m_TemperatureField.resize(m_Nodes.size());
    for (size_t i = 0; i < m_Nodes.size(); ++i) {
        m_TemperatureField[i] = static_cast<double>(m_Nodes[i].temperature);
    }
    m_HeatFlowField.assign(m_Nodes.size(), 0.0);
}

void ThermalSolver::ApplyBoundaryConditions() {
    for (const auto& bc : m_BoundaryConditions) {
        if (bc.type != BoundaryConditionType::FixedTemperature) continue;
        auto it = m_IdToIndex.find(bc.nodeId);
        if (it != m_IdToIndex.end() && it->second < m_TemperatureField.size()) {
            m_TemperatureField[it->second] = static_cast<double>(bc.value);
        }
    }
}

bool ThermalSolver::BuildNetwork(LinearNetwork& net, std::vector<double>& outVolumes) {
    const size_t n = m_Nodes.size();
    auto fail = [this](const std::string& code, const std::string& msg) {
        m_Status.converged = false;
        m_Status.errorCode = code;
        m_Status.message = msg;
        return false;
    };
    if (n == 0) return fail("INVALID_INPUT", "Thermal network has no nodes");

    const auto N = static_cast<Eigen::Index>(n);
    net.G = Eigen::MatrixXd::Zero(N, N);
    net.rhs = Eigen::VectorXd::Zero(N);
    net.radCoeff = Eigen::VectorXd::Zero(N);
    net.radAmbientK = Eigen::VectorXd::Zero(N);
    net.convCoeff = Eigen::VectorXd::Zero(N);
    net.convAmbientK = Eigen::VectorXd::Zero(N);
    net.sourceW = Eigen::VectorXd::Zero(N);
    net.isDirichlet.assign(n, 0);
    net.dirichletK = Eigen::VectorXd::Zero(N);
    outVolumes.assign(n, 0.0);

    for (size_t i = 0; i < n; ++i) {
        if (!IsValidTempK(m_Nodes[i].temperature)) {
            return fail("OUT_OF_RANGE", "Initial temperature at node " + std::to_string(m_Nodes[i].id) + " must be > 0 K");
        }
        if (m_Nodes[i].volume < 0.0f) return fail("INVALID_INPUT", "Negative nodal volume");
        outVolumes[i] = static_cast<double>(m_Nodes[i].volume);
    }

    // Distribute element volumes to nodes that have volume == 0 (lumped capacitance).
    for (const auto& el : m_Elements) {
        if (el.nodeIds.size() < 2 || el.nodeIds.size() > 4) return fail("INVALID_INPUT", "Element node count must be 2..4");
        const double k = el.thermalConductivity;
        const double A = el.area;
        if (!(k > 0.0) || !std::isfinite(k)) return fail("INVALID_INPUT", "Element " + std::to_string(el.id) + " requires thermalConductivity > 0 W/(m*K)");
        if (!(A > 0.0) || !std::isfinite(A)) return fail("INVALID_INPUT", "Element " + std::to_string(el.id) + " requires explicit area > 0 m^2");

        std::vector<size_t> idx;
        for (uint32_t id : el.nodeIds) {
            auto it = m_IdToIndex.find(id);
            if (it == m_IdToIndex.end()) return fail("INVALID_INPUT", "Element references unknown node " + std::to_string(id));
            idx.push_back(it->second);
        }

        if (idx.size() >= 3) {
            m_Status.warnings.push_back("Element " + std::to_string(el.id) +
                " uses pairwise edge conductances (lumped network idealization, not 3D FEM shape gradients)");
        }

        double totalLen = 0.0;
        std::vector<double> lengths;
        for (size_t a = 0; a < idx.size(); ++a) {
            for (size_t b = a + 1; b < idx.size(); ++b) {
                const auto diff = m_Nodes[idx[b]].position - m_Nodes[idx[a]].position;
                const double L = static_cast<double>(diff.Magnitude());
                if (!(L > 1e-15) || !std::isfinite(L)) {
                    return fail("MESH_INVALID", "Coincident nodes in element " + std::to_string(el.id));
                }
                lengths.push_back(L);
                totalLen += L;
                const double g = k * A / L;
                const auto ia = static_cast<Eigen::Index>(idx[a]);
                const auto ib = static_cast<Eigen::Index>(idx[b]);
                net.G(ia, ia) += g;
                net.G(ib, ib) += g;
                net.G(ia, ib) -= g;
                net.G(ib, ia) -= g;
            }
        }
        const double elVol = (idx.size() == 2) ? A * lengths.front()
                                              : A * static_cast<double>(el.thickness);
        for (size_t i : idx) {
            if (m_Nodes[i].volume == 0.0f) outVolumes[i] += elVol / static_cast<double>(idx.size());
        }
        (void)totalLen;
    }

    for (const auto& bc : m_BoundaryConditions) {
        auto it = m_IdToIndex.find(bc.nodeId);
        if (it == m_IdToIndex.end()) return fail("INVALID_INPUT", "BC references unknown node " + std::to_string(bc.nodeId));
        const auto i = static_cast<Eigen::Index>(it->second);
        switch (bc.type) {
        case BoundaryConditionType::FixedTemperature:
            if (!IsValidTempK(bc.value)) return fail("OUT_OF_RANGE", "FixedTemperature must be > 0 K");
            net.isDirichlet[static_cast<size_t>(i)] = 1;
            net.dirichletK(i) = bc.value;
            break;
        case BoundaryConditionType::HeatFlux: {
            if (!(bc.area > 0.0f)) return fail("INVALID_INPUT", "HeatFlux BC requires area > 0 m^2");
            if (!std::isfinite(bc.value)) return fail("INVALID_INPUT", "Non-finite heat flux");
            const double q = static_cast<double>(bc.value) * static_cast<double>(bc.area);
            net.rhs(i) += q;
            net.sourceW(i) += q;
            break;
        }
        case BoundaryConditionType::Convection: {
            if (!(bc.convectionCoeff > 0.0f)) return fail("INVALID_INPUT", "Convection BC requires convectionCoeff > 0 W/(m^2*K)");
            if (!(bc.area > 0.0f)) return fail("INVALID_INPUT", "Convection BC requires area > 0 m^2 (missing area defect fixed)");
            if (!IsValidTempK(bc.ambientTemp)) return fail("OUT_OF_RANGE", "Convection ambientTemp must be > 0 K");
            const double hA = static_cast<double>(bc.convectionCoeff) * static_cast<double>(bc.area);
            net.G(i, i) += hA;
            net.rhs(i) += hA * static_cast<double>(bc.ambientTemp);
            net.convCoeff(i) += hA;
            net.convAmbientK(i) = bc.ambientTemp;
            break;
        }
        case BoundaryConditionType::Radiation: {
            if (!(bc.emissivity > 0.0f && bc.emissivity <= 1.0f)) return fail("OUT_OF_RANGE", "Radiation emissivity must be in (0, 1]");
            if (!(bc.area > 0.0f)) return fail("INVALID_INPUT", "Radiation BC requires area > 0 m^2 (missing area defect fixed)");
            if (!IsValidTempK(bc.ambientTemp)) return fail("OUT_OF_RANGE", "Radiation ambientTemp must be > 0 K");
            net.radCoeff(i) += static_cast<double>(bc.emissivity) * STEFAN_BOLTZMANN_SI * static_cast<double>(bc.area);
            net.radAmbientK(i) = bc.ambientTemp;
            break;
        }
        }
    }

    for (const auto& src : m_HeatSources) {
        auto it = m_IdToIndex.find(src.nodeId);
        if (it == m_IdToIndex.end()) return fail("INVALID_INPUT", "HeatSource references unknown node " + std::to_string(src.nodeId));
        const auto i = static_cast<Eigen::Index>(it->second);
        if (!std::isfinite(src.power) || !std::isfinite(src.powerDensity)) return fail("INVALID_INPUT", "Non-finite heat source");
        const double q = static_cast<double>(src.power) +
                         static_cast<double>(src.powerDensity) * outVolumes[static_cast<size_t>(i)];
        net.rhs(i) += q;
        net.sourceW(i) += q;
    }
    return true;
}

void ThermalSolver::SolveSteadyState() {
    m_Status = ThermalSolveStatus{};
    if (m_TemperatureField.size() != m_Nodes.size()) AssembleSystem();

    LinearNetwork net;
    std::vector<double> volumes;
    if (!BuildNetwork(net, volumes)) return;

    const size_t n = m_Nodes.size();
    std::vector<Eigen::Index> freeIdx;
    for (size_t i = 0; i < n; ++i) {
        const auto ei = static_cast<Eigen::Index>(i);
        if (net.isDirichlet[i]) m_TemperatureField[i] = net.dirichletK(ei);
        else freeIdx.push_back(ei);
    }

    const bool hasRadiation = (net.radCoeff.cwiseAbs().maxCoeff() > 0.0);
    Eigen::Map<Eigen::VectorXd> T(m_TemperatureField.data(), static_cast<Eigen::Index>(n));

    // Two-pass Dirichlet elimination: rhs_F = rhs_F - G_FD * T_D.
    const auto m = static_cast<Eigen::Index>(freeIdx.size());
    if (m > 0) {
    Eigen::MatrixXd Gff(m, m);
    Eigen::VectorXd rhsF(m);
    for (Eigen::Index a = 0; a < m; ++a) {
        const auto i = freeIdx[static_cast<size_t>(a)];
        double r = net.rhs(i);
        for (size_t j = 0; j < n; ++j) {
            if (net.isDirichlet[j]) r -= net.G(i, static_cast<Eigen::Index>(j)) * net.dirichletK(static_cast<Eigen::Index>(j));
        }
        rhsF(a) = r;
        for (Eigen::Index b = 0; b < m; ++b) Gff(a, b) = net.G(i, freeIdx[static_cast<size_t>(b)]);
        if (!(Gff(a, a) > 0.0) && !(net.radCoeff(i) > 0.0)) {
            m_Status.errorCode = "SINGULAR_SYSTEM";
            m_Status.message = "Isolated node " + std::to_string(m_Nodes[static_cast<size_t>(i)].id) + " has no thermal path or sink";
            return;
        }
    }

    Eigen::VectorXd Tf(m);
    for (Eigen::Index a = 0; a < m; ++a) Tf(a) = T(freeIdx[static_cast<size_t>(a)]);

    // Initial guess: average of ambient/Dirichlet temperatures, clamped strictly > 0 K.
    double guess = 0.0;
    int guessCount = 0;
    for (size_t i = 0; i < n; ++i) {
        if (net.isDirichlet[i]) { guess += net.dirichletK(static_cast<Eigen::Index>(i)); ++guessCount; }
        if (net.convCoeff(static_cast<Eigen::Index>(i)) > 0.0) { guess += net.convAmbientK(static_cast<Eigen::Index>(i)); ++guessCount; }
        if (net.radCoeff(static_cast<Eigen::Index>(i)) > 0.0) { guess += net.radAmbientK(static_cast<Eigen::Index>(i)); ++guessCount; }
    }
    if (hasRadiation && guessCount > 0) {
        for (Eigen::Index a = 0; a < m; ++a) Tf(a) = std::max(1.0, guess / guessCount);
    }

    const double scaleW = std::max(1.0, net.rhs.cwiseAbs().maxCoeff());
    bool converged = false;
    const int maxIter = hasRadiation ? 50 : 1;

    for (int iter = 0; iter < maxIter; ++iter) {
        Eigen::MatrixXd J = Gff;
        Eigen::VectorXd f = Gff * Tf - rhsF;
        if (hasRadiation) {
            for (Eigen::Index a = 0; a < m; ++a) {
                const auto i = freeIdx[static_cast<size_t>(a)];
                const double c = net.radCoeff(i);
                if (c > 0.0) {
                    const double ti = Tf(a);
                    const double ta = net.radAmbientK(i);
                    const double ti2 = ti * ti, ta2 = ta * ta;
                    f(a) += c * (ti2 * ti2 - ta2 * ta2);
                    J(a, a) += 4.0 * c * ti2 * ti;
                }
            }
        }
        m_Status.iterations = iter + 1;
        if (f.cwiseAbs().maxCoeff() <= 1e-11 * scaleW) { converged = true; break; }

        Eigen::LDLT<Eigen::MatrixXd> ldlt(J);
        if (ldlt.info() != Eigen::Success || (ldlt.vectorD().array() <= 0.0).any()) {
            m_Status.errorCode = "SINGULAR_SYSTEM";
            m_Status.message = "Thermal Jacobian is singular/indefinite: add a fixed-temperature, convective, or radiative heat sink";
            return;
        }
        Eigen::VectorXd dT = -ldlt.solve(f);
        if (!dT.allFinite()) {
            m_Status.errorCode = "NOT_CONVERGED";
            m_Status.message = "Non-finite Newton update";
            return;
        }
        // Backtracking line search enforcing T > 0 K and decreasing ||f||_inf.
        double alpha = 1.0;
        const double fNorm = f.cwiseAbs().maxCoeff();
        for (int ls = 0; ls < 30; ++ls) {
            const Eigen::VectorXd trial = Tf + alpha * dT;
            if ((trial.array() > 0.0).all()) {
                Eigen::VectorXd fTrial = Gff * trial - rhsF;
                if (hasRadiation) {
                    for (Eigen::Index a = 0; a < m; ++a) {
                        const auto i = freeIdx[static_cast<size_t>(a)];
                        const double c = net.radCoeff(i);
                        if (c > 0.0) {
                            const double t2 = trial(a) * trial(a), ta2 = net.radAmbientK(i) * net.radAmbientK(i);
                            fTrial(a) += c * (t2 * t2 - ta2 * ta2);
                        }
                    }
                }
                if (fTrial.cwiseAbs().maxCoeff() < fNorm * (1.0 - 1e-4 * alpha) || fTrial.cwiseAbs().maxCoeff() <= 1e-12 * scaleW) {
                    Tf = trial;
                    break;
                }
            }
            alpha *= 0.5;
            if (ls == 29) Tf = Tf + alpha * dT;
        }
        if ((Tf.array() <= 0.0).any() || !Tf.allFinite()) {
            m_Status.errorCode = "NOT_CONVERGED";
            m_Status.message = "Newton iteration left physical domain T > 0 K";
            return;
        }
        if (!hasRadiation) { converged = true; break; }
    }

    if (!converged) {
        Eigen::VectorXd fFinal = Gff * Tf - rhsF;
        if (hasRadiation) {
            for (Eigen::Index a = 0; a < m; ++a) {
                const auto i = freeIdx[static_cast<size_t>(a)];
                const double c = net.radCoeff(i);
                if (c > 0.0) {
                    const double t2 = Tf(a) * Tf(a), ta2 = net.radAmbientK(i) * net.radAmbientK(i);
                    fFinal(a) += c * (t2 * t2 - ta2 * ta2);
                }
            }
        }
        if (fFinal.cwiseAbs().maxCoeff() > 1e-9 * scaleW) {
            m_Status.errorCode = "NOT_CONVERGED";
            m_Status.message = "Radiative Newton solve did not converge within 50 iterations (residual " +
                               std::to_string(fFinal.cwiseAbs().maxCoeff()) + " W)";
            return;
        }
    }
    for (Eigen::Index a = 0; a < m; ++a) T(freeIdx[static_cast<size_t>(a)]) = Tf(a);
    } // end if (m > 0)

    // Global energy conservation audit over ALL nodes:
    // Summing (rhs - G*T - q_rad) over all nodes cancels G_cond*T identically:
    //   sum_{D} reservoir_in  ==  Q_sources - Q_convection_out - Q_radiation_out
    //   => Q_dirichlet_in + Q_convection_out + Q_radiation_out - Q_sources == 0
    const Eigen::VectorXd GT = net.G * T;
    double qDir = 0.0, qSrc = 0.0, qConv = 0.0, qRad = 0.0;
    for (size_t i = 0; i < n; ++i) {
        const auto ei = static_cast<Eigen::Index>(i);
        const double ti = T(ei);
        const double qc = net.convCoeff(ei) * (ti - net.convAmbientK(ei));
        const double t2 = ti * ti, ta2 = net.radAmbientK(ei) * net.radAmbientK(ei);
        const double qr = net.radCoeff(ei) * (t2 * t2 - ta2 * ta2);
        qConv += qc;
        qRad += qr;
        qSrc += net.sourceW(ei);
        // Full nodal imbalance (zero on free nodes; equals reservoir heat injection on Dirichlet nodes).
        m_HeatFlowField[i] = net.rhs(ei) - GT(ei) - qr;
        if (net.isDirichlet[i]) qDir += m_HeatFlowField[i];
    }
    const double imbalance = std::abs(qDir + qConv + qRad - qSrc);
    const double qScale = std::max({1e-30, std::abs(qDir), std::abs(qSrc), std::abs(qConv), std::abs(qRad)});
    m_Status.dirichletHeatInW = qDir;
    m_Status.sourceHeatInW = qSrc;
    m_Status.convectionOutW = qConv;
    m_Status.radiationOutW = qRad;
    m_Status.energyImbalanceW = imbalance;
    if (!(imbalance <= 1e-9 * qScale)) {
        m_Status.errorCode = "OUTPUT_VALIDATION_FAILED";
        m_Status.message = "Global energy imbalance " + std::to_string(imbalance) + " W exceeds 1e-9 relative bound";
        return;
    }

    CalculateHeatFlux();
    m_Status.converged = true;
    m_Status.message = hasRadiation ? "Steady nonlinear (radiative) network converged; energy balanced"
                                    : "Steady linear network solved exactly; energy balanced";
}

void ThermalSolver::SolveTransient(double timeStep) {
    m_Status = ThermalSolveStatus{};
    if (m_TemperatureField.size() != m_Nodes.size()) AssembleSystem();
    if (!(timeStep > 0.0) || !std::isfinite(timeStep)) {
        m_Status.errorCode = "OUT_OF_RANGE";
        m_Status.message = "Transient timeStep must be finite and > 0 s";
        return;
    }

    LinearNetwork net;
    std::vector<double> volumes;
    if (!BuildNetwork(net, volumes)) return;

    const size_t n = m_Nodes.size();
    Eigen::VectorXd C(static_cast<Eigen::Index>(n));
    bool autoLumped = false;
    for (size_t i = 0; i < n; ++i) {
        const auto ei = static_cast<Eigen::Index>(i);
        if (m_Nodes[i].volume == 0.0f && volumes[i] > 0.0) autoLumped = true;
        const double rho = m_Nodes[i].density;
        const double cp = m_Nodes[i].heatCapacity;
        if (!net.isDirichlet[i] && (!(rho > 0.0) || !(cp > 0.0) || !(volumes[i] > 0.0))) {
            m_Status.errorCode = "INVALID_INPUT";
            m_Status.message = "Transient node " + std::to_string(m_Nodes[i].id) +
                               " requires density > 0, heatCapacity > 0, and positive volume";
            return;
        }
        C(ei) = rho * volumes[i] * cp;
    }
    if (autoLumped) {
        m_Status.warnings.push_back("Nodes with volume == 0 received lumped element volumes for transient capacitance");
    }

    Eigen::Map<Eigen::VectorXd> T(m_TemperatureField.data(), static_cast<Eigen::Index>(n));
    for (size_t i = 0; i < n; ++i) if (net.isDirichlet[i]) T(static_cast<Eigen::Index>(i)) = net.dirichletK(static_cast<Eigen::Index>(i));

    // Explicit Euler stability bound: dt * (G_ii + 4*c_rad*T^3) / C_i <= 1.
    double dtCrit = std::numeric_limits<double>::infinity();
    for (size_t i = 0; i < n; ++i) {
        if (net.isDirichlet[i]) continue;
        const auto ei = static_cast<Eigen::Index>(i);
        const double ti = T(ei);
        const double rate = net.G(ei, ei) + 4.0 * net.radCoeff(ei) * ti * ti * ti;
        if (rate > 0.0) dtCrit = std::min(dtCrit, C(ei) / rate);
    }
    const double safeDt = 0.9 * dtCrit;
    const int substeps = (std::isfinite(safeDt) && safeDt > 0.0)
        ? std::max(1, static_cast<int>(std::ceil(timeStep / safeDt)))
        : 1;
    if (substeps > 1000000) {
        m_Status.errorCode = "RESOURCE_LIMIT";
        m_Status.message = "Requested timeStep requires > 1e6 explicit sub-steps for stability";
        return;
    }
    if (substeps > 1) {
        m_Status.warnings.push_back("timeStep exceeds explicit stability limit; internally sub-stepped into " +
                                    std::to_string(substeps) + " stable steps");
    }
    const double h = timeStep / static_cast<double>(substeps);
    const bool hasRadiation = (net.radCoeff.cwiseAbs().maxCoeff() > 0.0);

    for (int s = 0; s < substeps; ++s) {
        Eigen::VectorXd rhsEff = net.rhs;
        if (hasRadiation) {
            for (size_t i = 0; i < n; ++i) {
                const auto ei = static_cast<Eigen::Index>(i);
                const double c = net.radCoeff(ei);
                if (c > 0.0) {
                    const double t2 = T(ei) * T(ei), ta2 = net.radAmbientK(ei) * net.radAmbientK(ei);
                    rhsEff(ei) -= c * (t2 * t2 - ta2 * ta2);
                }
            }
        }
        const Eigen::VectorXd netW = rhsEff - net.G * T;
        for (size_t i = 0; i < n; ++i) {
            if (net.isDirichlet[i]) continue;
            const auto ei = static_cast<Eigen::Index>(i);
            T(ei) += h * netW(ei) / C(ei);
            if (!IsValidTempK(T(ei))) {
                m_Status.errorCode = "NOT_CONVERGED";
                m_Status.message = "Transient integration produced non-physical temperature at node " + std::to_string(m_Nodes[i].id);
                return;
            }
        }
    }
    m_Status.iterations = substeps;
    const Eigen::VectorXd netW = net.rhs - net.G * T;
    for (size_t i = 0; i < n; ++i) m_HeatFlowField[i] = netW(static_cast<Eigen::Index>(i));
    CalculateHeatFlux();
    m_Status.converged = true;
    m_Status.message = "Transient step completed (" + std::to_string(substeps) + " stable explicit sub-step(s))";
}

void ThermalSolver::CalculateHeatFlux() {
    const size_t n = m_Nodes.size();
    m_Results.nodeTemperatures.resize(n);
    double tMin = std::numeric_limits<double>::infinity();
    double tMax = -std::numeric_limits<double>::infinity();
    for (size_t i = 0; i < n; ++i) {
        const double t = m_TemperatureField[i];
        m_Results.nodeTemperatures[i] = static_cast<float>(t);
        tMin = std::min(tMin, t);
        tMax = std::max(tMax, t);
    }
    m_Status.minTemperatureK = tMin;
    m_Status.maxTemperatureK = tMax;
    m_Results.minTemperature = static_cast<float>(tMin);
    m_Results.maxTemperature = static_cast<float>(tMax);

    m_Results.elementHeatFlux.assign(m_Elements.size(), 0.0f);
    m_Results.elementTemperatureGradient.assign(m_Elements.size(), 0.0f);
    for (size_t e = 0; e < m_Elements.size(); ++e) {
        const auto& el = m_Elements[e];
        if (el.nodeIds.size() < 2) continue;
        const size_t i0 = m_IdToIndex[el.nodeIds.front()];
        const size_t i1 = m_IdToIndex[el.nodeIds[1]];
        const double L = static_cast<double>((m_Nodes[i1].position - m_Nodes[i0].position).Magnitude());
        if (L > 0.0) {
            const double grad = (m_TemperatureField[i1] - m_TemperatureField[i0]) / L;
            m_Results.elementTemperatureGradient[e] = static_cast<float>(grad);
            m_Results.elementHeatFlux[e] = static_cast<float>(std::abs(el.thermalConductivity * grad));
        }
    }
    double extFlow = 0.0;
    for (size_t i = 0; i < n; ++i) {
        if (m_Status.dirichletHeatInW != 0.0 || m_Status.convectionOutW != 0.0 || m_Status.radiationOutW != 0.0 || m_Status.sourceHeatInW != 0.0) {
            extFlow += std::abs(m_HeatFlowField[i]);
        }
    }
    m_Results.totalHeatFlow = static_cast<float>(extFlow);
}

float ThermalSolver::GetNodeTemperature(uint32_t nodeId) const {
    auto it = m_IdToIndex.find(nodeId);
    if (it == m_IdToIndex.end()) return std::numeric_limits<float>::quiet_NaN();
    const size_t i = it->second;
    return i < m_TemperatureField.size() ? static_cast<float>(m_TemperatureField[i]) : m_Nodes[i].temperature;
}

float ThermalSolver::GetElementHeatFlux(uint32_t elemId) const {
    for (size_t i = 0; i < m_Elements.size(); ++i) {
        if (m_Elements[i].id == elemId) {
            return i < m_Results.elementHeatFlux.size() ? m_Results.elementHeatFlux[i]
                                                        : std::numeric_limits<float>::quiet_NaN();
        }
    }
    return std::numeric_limits<float>::quiet_NaN();
}

} // namespace SZM::Thermal
