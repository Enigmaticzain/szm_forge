#include "NgspiceCircuitSolver.hpp"
#include "MNASolver.hpp"
#include <fstream>
#include <sstream>
#include <iostream>
#include <cmath>
#include <algorithm>
#include <complex>
#include <cstdlib>
#include <filesystem>
#include <vector>
#include <limits>
#include <unistd.h>

namespace SZM::Electrical {

namespace {
std::string FindOnPath(const std::vector<std::string>& candidates) {
    const char* pathEnv = std::getenv("PATH");
    if (!pathEnv) return {};
    std::istringstream paths(pathEnv);
    std::string dir;
    while (std::getline(paths, dir, ':')) {
        if (dir.empty()) continue;
        for (const auto& bin : candidates) {
            const std::string full = (std::filesystem::path(dir) / bin).string();
            if (::access(full.c_str(), X_OK) == 0 && std::filesystem::is_regular_file(full)) {
                return full;
            }
        }
    }
    return {};
}

CircuitAnalysisResult UnsupportedResult(AnalysisType type, const std::string& msg) {
    CircuitAnalysisResult r;
    r.analysisType = type;
    r.success = false;
    r.engineUsed = "none";
    r.message = msg;
    return r;
}
} // namespace

std::string NgspiceCircuitSolver::BuildNetlist(const CircuitNetlist& circuit, const NgspiceConfig& config) {
    std::ostringstream netlist;
    netlist << (circuit.title.empty() ? "SZM Circuit" : circuit.title) << "\n";
    netlist << "* SZM Circuit Analysis\n";
    netlist << ".temp " << config.temperature_C << "\n";

    for (const auto& [param_name, param_value] : circuit.parameters) {
        netlist << ".param " << param_name << "=" << param_value << "\n";
    }

    for (const auto& comp : circuit.components) {
        switch (comp.type) {
            case ComponentType::RESISTOR:
            case ComponentType::CAPACITOR:
            case ComponentType::INDUCTOR:
                netlist << comp.name << " " << comp.node1 << " " << comp.node2 << " " << comp.value << "\n";
                break;
            case ComponentType::VOLTAGE_SOURCE:
            case ComponentType::CURRENT_SOURCE:
                netlist << comp.name << " " << comp.node1 << " " << comp.node2 << " DC " << comp.value << "\n";
                break;
            case ComponentType::DIODE:
                netlist << comp.name << " " << comp.node1 << " " << comp.node2 << " " << comp.model << "\n";
                break;
            case ComponentType::TRANSISTOR_BJT:
                netlist << comp.name << " " << comp.node1 << " " << comp.node2 << " 0 " << comp.model << "\n";
                break;
            case ComponentType::TRANSISTOR_FET:
                netlist << comp.name << " " << comp.node1 << " " << comp.node2 << " 0 " << comp.model << "\n";
                break;
            default:
                break;
        }
    }

    for (const auto& [model_name, model_def] : circuit.models) {
        netlist << ".model " << model_name << " " << model_def << "\n";
    }

    switch (config.analysisType) {
        case AnalysisType::DC:
            netlist << ".op\n";
            break;
        case AnalysisType::AC:
            netlist << ".ac dec " << config.pointsPerDecade << " "
                    << config.startFrequency_Hz << " " << config.stopFrequency_Hz << "\n";
            break;
        case AnalysisType::TRANSIENT: {
            const double step = config.duration_s / std::max(1, config.timeSteps);
            netlist << ".tran " << step << " " << config.duration_s << "\n";
            break;
        }
        case AnalysisType::SWEEP:
            netlist << ".dc " << config.sweepParameter << " " << config.sweepStart << " "
                    << config.sweepStop << " "
                    << ((config.sweepStop - config.sweepStart) / std::max(1, config.sweepPoints)) << "\n";
            break;
        case AnalysisType::NOISE:
            netlist << ".noise V(1) " << config.frequency_Hz << " dec 100\n";
            break;
    }

    netlist << ".control\nrun\nprint all\nquit\n.endc\n.end\n";
    return netlist.str();
}

CircuitAnalysisResult NgspiceCircuitSolver::RunSimulation(const CircuitNetlist& circuit,
                                                        const NgspiceConfig& config) {
    if (circuit.components.empty()) {
        return UnsupportedResult(config.analysisType,
            "INVALID_INPUT: Empty circuit netlist. Former silent default RC synthesis has been removed.");
    }

    if (!ProbeNgspice()) {
        // Only linear DC R/V/I has a validated internal solver (Plan 04 MNASolver).
        // AC/transient/nonlinear analyses fail closed instead of returning topology-blind sums.
        auto result = SolveAnalytical(circuit, config);
        if (result.success) {
            result.warnings.push_back("ngspice binary not found on PATH; solved via validated linear DC MNASolver");
        }
        return result;
    }

    const std::filesystem::path tmplPath =
        std::filesystem::temp_directory_path() / "szm_circuit_XXXXXX";
    std::string tmplStr = tmplPath.string();
    std::vector<char> temp_template(tmplStr.begin(), tmplStr.end());
    temp_template.push_back('\0');
    char* created_dir = ::mkdtemp(temp_template.data());
    if (!created_dir) {
        return UnsupportedResult(config.analysisType, "Failed to create temporary directory");
    }

    const std::string temp_dir(created_dir);
    const std::string cir_path = temp_dir + "/circuit.cir";
    const std::string out_path = temp_dir + "/circuit.out";
    auto cleanup = [&]() {
        std::error_code ec;
        std::filesystem::remove_all(temp_dir, ec);
    };

    {
        std::ofstream cir_file(cir_path);
        if (!cir_file.is_open()) {
            cleanup();
            return UnsupportedResult(config.analysisType, "Failed to write circuit file");
        }
        cir_file << BuildNetlist(circuit, config);
    }

    // m_NgspiceBinary comes from PATH probing; temp_dir is mkdtemp alphanumeric. Quote paths defensively.
    const std::string cmd = "\"" + m_NgspiceBinary + "\" -b \"" + cir_path + "\" -o \"" + out_path + "\" > /dev/null 2>&1";
    const int ret = std::system(cmd.c_str());
    if (ret != 0) {
        cleanup();
        if (config.analysisType == AnalysisType::DC) {
            auto fallback = ComputeDC_Analytical(circuit);
            if (fallback.success) {
                fallback.warnings.push_back("ngspice exited non-zero; verified linear DC MNA solution substituted");
                return fallback;
            }
        }
        return UnsupportedResult(config.analysisType,
            "ngspice execution failed (exit code " + std::to_string(ret) + "); no unvalidated analytical fallback permitted");
    }

    auto result = ParseResults(out_path, config);
    cleanup();
    if (!result.success) {
        if (config.analysisType == AnalysisType::DC) {
            auto fallback = ComputeDC_Analytical(circuit);
            if (fallback.success) {
                fallback.warnings.push_back("ngspice text output unverified by parser (" + result.message + "); used validated linear DC MNASolver");
                return fallback;
            }
        }
        result.message = "ngspice output parsing failed verification: " + result.message;
        return result;
    }
    result.engineUsed = m_NgspiceBinary + " (adapter output not yet fixture-validated in Plan 04)";
    result.warnings.push_back("ngspice text-table adapter lacks golden-file fixtures in Plan 04; cross-check critical results");
    return result;
}

CircuitAnalysisResult NgspiceCircuitSolver::ParseResults(const std::string& outputFile,
                                                       const NgspiceConfig& config) {
    CircuitAnalysisResult result;
    result.analysisType = config.analysisType;

    std::ifstream file(outputFile);
    if (!file.is_open()) {
        result.message = "Could not open results file";
        return result;
    }

    std::string line;
    if (config.analysisType == AnalysisType::DC) {
        while (std::getline(file, line)) {
            const size_t eq_pos = line.find('=');
            if (eq_pos == std::string::npos) continue;
            size_t v_pos = line.find("v(");
            if (v_pos == std::string::npos) v_pos = line.find("V(");
            if (v_pos == std::string::npos || v_pos > eq_pos) continue;
            const size_t close_paren = line.find(')', v_pos);
            if (close_paren == std::string::npos || close_paren > eq_pos) continue;
            try {
                const int node_num = std::stoi(line.substr(v_pos + 2, close_paren - (v_pos + 2)));
                const double voltage = std::stod(line.substr(eq_pos + 1));
                if (std::isfinite(voltage)) result.nodeVoltages[node_num] = voltage;
            } catch (...) {
            }
        }
        result.success = !result.nodeVoltages.empty();
    } else if (config.analysisType == AnalysisType::AC) {
        while (std::getline(file, line)) {
            std::istringstream iss(line);
            double f = 0.0, re = 0.0, im = 0.0;
            if (iss >> f >> re) {
                iss >> im;
                result.frequency_Hz = f;
                result.frequencyResponse[f] = std::complex<double>(re, im);
                result.acImpedances[1] = std::complex<double>(re, im);
            }
        }
        result.success = !result.frequencyResponse.empty();
    } else if (config.analysisType == AnalysisType::TRANSIENT) {
        while (std::getline(file, line)) {
            std::istringstream iss(line);
            double t = 0.0, v = 0.0;
            if (iss >> t >> v) {
                result.timePoints.push_back(t);
                result.voltageWaveforms[1].push_back(v);
            }
        }
        result.success = !result.timePoints.empty();
    } else {
        result.message = "Parser not implemented for SWEEP/NOISE analysis";
        return result;
    }

    if (!result.success) {
        result.message = "No parseable simulation values found in ngspice output";
    }
    return result;
}

CircuitAnalysisResult NgspiceCircuitSolver::SolveAnalytical(const CircuitNetlist& circuit,
                                                          const NgspiceConfig& config) {
    switch (config.analysisType) {
        case AnalysisType::DC:
            return ComputeDC_Analytical(circuit);
        case AnalysisType::AC:
            return ComputeAC_Analytical(circuit, config);
        case AnalysisType::TRANSIENT:
            return ComputeTransient_Analytical(circuit, config);
        default:
            return UnsupportedResult(config.analysisType,
                "UNSUPPORTED_CAPABILITY: SWEEP/NOISE require a validated ngspice adapter with golden fixtures");
    }
}

CircuitAnalysisResult NgspiceCircuitSolver::ComputeDC_Analytical(const CircuitNetlist& circuit) {
    MNASolver mna;
    for (const auto& c : circuit.components) {
        switch (c.type) {
        case ComponentType::RESISTOR:
            mna.AddComponent(c.name, Component::Type::Resistor, c.node1, c.node2, c.value);
            break;
        case ComponentType::VOLTAGE_SOURCE:
            mna.AddComponent(c.name, Component::Type::VoltageSource, c.node1, c.node2, c.value);
            break;
        case ComponentType::CURRENT_SOURCE:
            mna.AddComponent(c.name, Component::Type::CurrentSource, c.node1, c.node2, c.value);
            break;
        default:
            return UnsupportedResult(AnalysisType::DC,
                "UNSUPPORTED_CAPABILITY: Component " + c.name +
                " is reactive/nonlinear. Former topology-blind sum(V)/sum(R) midpoint=V/2 fabrication has been removed.");
        }
    }

    CircuitAnalysisResult result;
    result.analysisType = AnalysisType::DC;
    if (!mna.Solve()) {
        result.success = false;
        result.engineUsed = "SZM::Electrical::MNASolver";
        result.message = mna.GetDiagnostics().errorCode + ": " + mna.GetDiagnostics().message;
        return result;
    }

    result.success = true;
    result.engineUsed = "SZM::Electrical::MNASolver (Plan 04 validated linear DC)";
    result.nodeVoltages[0] = 0.0;
    int maxNode = 0;
    for (const auto& c : circuit.components) {
        maxNode = std::max({maxNode, c.node1, c.node2});
    }
    for (int n = 1; n <= maxNode; ++n) {
        double v = 0.0;
        if (mna.TryGetNodeVoltage(n, v)) result.nodeVoltages[n] = v;
    }
    for (const auto& c : circuit.components) {
        double i = 0.0;
        if (!mna.TryGetComponentCurrent(c.name, i)) continue;
        const double v1 = result.nodeVoltages[c.node1];
        const double v2 = result.nodeVoltages[c.node2];
        result.componentCurrents[c.name] = i; // internal n1 -> n2 [A]
        result.componentPowers[c.name] = (v1 - v2) * i; // passive absorbed power [W] (<0 = delivering)
    }
    return result;
}

CircuitAnalysisResult NgspiceCircuitSolver::ComputeAC_Analytical(const CircuitNetlist& /*circuit*/,
                                                               const NgspiceConfig& /*config*/) {
    return UnsupportedResult(AnalysisType::AC,
        "UNSUPPORTED_CAPABILITY: Former topology-blind AC fallback summed all R, L and C values "
        "(ignoring series/parallel topology and summing capacitances directly) and has been removed. "
        "Install ngspice and validate adapter fixtures before running AC analysis.");
}

CircuitAnalysisResult NgspiceCircuitSolver::ComputeTransient_Analytical(const CircuitNetlist& /*circuit*/,
                                                                      const NgspiceConfig& /*config*/) {
    return UnsupportedResult(AnalysisType::TRANSIENT,
        "UNSUPPORTED_CAPABILITY: Former transient fallback clamped R>=1 Ohm, C>=1 nF and evaluated a "
        "single-pole RC curve at node 1 regardless of circuit topology; it has been removed. "
        "Install ngspice and validate adapter fixtures before running transient analysis.");
}

std::vector<std::string> NgspiceCircuitSolver::DetectFaults(const CircuitNetlist& circuit,
                                                          const CircuitAnalysisResult& results) {
    std::vector<std::string> faults;
    if (!results.success) {
        faults.push_back("Simulation did not succeed: " + results.message);
        return faults;
    }
    for (const auto& comp : circuit.components) {
        if (comp.isFaulty) {
            faults.push_back(comp.name + " is marked as faulty");
        }
    }
    for (const auto& [node, voltage] : results.nodeVoltages) {
        if (!std::isfinite(voltage)) {
            faults.push_back("Non-finite voltage at node " + std::to_string(node));
        }
    }
    for (const auto& [comp_name, current] : results.componentCurrents) {
        if (!std::isfinite(current)) {
            faults.push_back("Non-finite current in " + comp_name);
        }
    }
    // Note: arbitrary universal 1000 V / 10 A limits were removed — overvoltage/overcurrent
    // must be evaluated against explicit per-component ratings, not hardcoded household values.
    return faults;
}

bool NgspiceCircuitSolver::ProbeNgspice() {
    m_NgspiceBinary = FindOnPath({"ngspice", "ngspice-32", "ngspice-31"});
    return !m_NgspiceBinary.empty();
}

double NgspiceCircuitSolver::ComputeReactance_L(double frequency_Hz, double inductance_H) {
    return 2.0 * M_PI * frequency_Hz * inductance_H;
}

double NgspiceCircuitSolver::ComputeReactance_C(double frequency_Hz, double capacitance_F) {
    if (frequency_Hz <= 0.0 || capacitance_F <= 0.0) {
        return std::numeric_limits<double>::infinity();
    }
    return 1.0 / (2.0 * M_PI * frequency_Hz * capacitance_F);
}

double NgspiceCircuitSolver::ComputeImpedance(double resistance, double reactance) {
    return std::hypot(resistance, reactance);
}

} // namespace SZM::Electrical
