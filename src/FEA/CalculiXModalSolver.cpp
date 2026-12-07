#include "CalculiXModalSolver.hpp"
#include <fstream>
#include <sstream>
#include <iostream>
#include <iomanip>
#include <cmath>
#include <algorithm>
#include <numeric>
#include <filesystem>
#include <cstdlib>
#include <unistd.h>

namespace SZM::FEA {

namespace {
constexpr double kTwoPi = 6.283185307179586476925286766559;

std::string FindCalculiXOnPath() {
    const char* pathEnv = std::getenv("PATH");
    if (!pathEnv) return {};
    std::istringstream paths(pathEnv);
    std::string dir;
    while (std::getline(paths, dir, ':')) {
        if (dir.empty()) continue;
        for (const char* bin : {"ccx", "ccx_2.22", "ccx_2.21", "ccx_2.20", "ccx_2.17", "calculix"}) {
            const std::string full = (std::filesystem::path(dir) / bin).string();
            if (::access(full.c_str(), X_OK) == 0 && std::filesystem::is_regular_file(full)) {
                return full;
            }
        }
    }
    return {};
}
} // namespace

double CalculiXModalSolver::CantileverRoot(int modeNumber) {
    if (modeNumber < 1) return 0.0;
    // Blevins (1979) Table 8.1: cos(beta)*cosh(beta) + 1 = 0.
    const double pi = kTwoPi * 0.5;
    double b = (modeNumber == 1) ? 1.875104068711961 : (static_cast<double>(modeNumber) - 0.5) * pi;
    for (int iter = 0; iter < 30; ++iter) {
        const double cb = std::cos(b), sb = std::sin(b);
        const double chb = std::cosh(b), shb = std::sinh(b);
        const double f = cb * chb + 1.0;
        const double fp = cb * shb - sb * chb;
        const double step = f / fp;
        b -= step;
        if (std::abs(step) < 1e-15 * std::max(1.0, b)) break;
    }
    return b;
}

std::string CalculiXModalSolver::GenerateModalInputFile(const CalculiXModalConfig& config) {
    std::ostringstream inp;
    inp << std::setprecision(17);
    const double L = (config.length_m > 0.0) ? config.length_m : 0.1;
    const double W = (config.width_m > 0.0) ? config.width_m : 0.05;
    const double H = (config.height_m > 0.0) ? config.height_m : 0.05;

    inp << "*NODE, NSET=NALL\n";
    inp << " 1, 0.0, 0.0, 0.0\n";
    inp << " 2, " << L << ", 0.0, 0.0\n";
    inp << " 3, " << L << ", " << W << ", 0.0\n";
    inp << " 4, 0.0, " << W << ", 0.0\n";
    inp << " 5, 0.0, 0.0, " << H << "\n";
    inp << " 6, " << L << ", 0.0, " << H << "\n";
    inp << " 7, " << L << ", " << W << ", " << H << "\n";
    inp << " 8, 0.0, " << W << ", " << H << "\n";

    inp << "*ELEMENT, TYPE=C3D8, ELSET=EALL\n";
    inp << " 1, 1,2,3,4,5,6,7,8\n";

    inp << "*MATERIAL, NAME=MODAL_MAT\n";
    inp << "*ELASTIC\n " << config.youngsModulus << ", " << config.poissonRatio << "\n";
    inp << "*DENSITY\n " << config.density << "\n";
    inp << "*SOLID SECTION, ELSET=EALL, MATERIAL=MODAL_MAT\n";

    inp << "*BOUNDARY\n";
    if (!config.fixedNodes.empty()) {
        for (int nid : config.fixedNodes) inp << " " << nid << ", 1, 3\n";
    } else {
        for (int nid : {1, 4, 5, 8}) inp << " " << nid << ", 1, 3\n";
    }

    // Note: a single C3D8 hex cannot resolve bending modes accurately; a refined
    // mesh from actual project geometry (WP7) is required for engineering 3D modal FEA.
    inp << "*STEP\n*FREQUENCY, STORAGE=NO\n " << config.numModes << "\n";
    inp << "*NODE PRINT, NSET=NALL\n U\n";
    inp << "*END STEP\n";
    return inp.str();
}

ModalAnalysisResult CalculiXModalSolver::RunModalAnalysis(const CalculiXModalConfig& config) {
    if (config.youngsModulus <= 0.0 || config.density <= 0.0 ||
        !std::isfinite(config.youngsModulus) || !std::isfinite(config.density) ||
        !std::isfinite(config.poissonRatio) || config.poissonRatio <= -1.0 || config.poissonRatio >= 0.5) {
        ModalAnalysisResult bad;
        bad.errorCode = "INVALID_INPUT";
        bad.message = "Invalid material properties (require E > 0, rho > 0, -1 < nu < 0.5)";
        return bad;
    }

    if (!ProbeCalculiX()) {
        if (config.useCantileverIdealization) {
            auto r = SolveAnalytical(config);
            r.assumptions.push_back("CalculiX not installed: explicit 1D Euler-Bernoulli cantilever idealization used");
            return r;
        }
        ModalAnalysisResult r;
        r.errorCode = "SOLVER_UNAVAILABLE";
        r.message = "CalculiX not found on PATH and useCantileverIdealization=false. "
                    "Refusing to substitute hardcoded 0.1 m block frequencies for an arbitrary component.";
        return r;
    }

    const std::filesystem::path tempDirPath =
        std::filesystem::temp_directory_path() / "szm_modal_analysis";
    std::error_code ec;
    std::filesystem::create_directories(tempDirPath, ec);
    const std::string inputPath = (tempDirPath / "modal_job.inp").string();
    {
        std::ofstream inputFile(inputPath);
        if (!inputFile.is_open()) {
            ModalAnalysisResult r;
            r.errorCode = "ADAPTER_PROTOCOL_ERROR";
            r.message = "Failed to create modal input file";
            return r;
        }
        inputFile << GenerateModalInputFile(config);
    }

    const std::string cmd = "cd \"" + tempDirPath.string() + "\" && \"" + m_CalculiXBinary +
                            "\" -i modal_job > modal_job.log 2>&1";
    if (std::system(cmd.c_str()) != 0) {
        if (config.useCantileverIdealization) {
            auto r = SolveAnalytical(config);
            r.assumptions.push_back("CalculiX run failed: explicit 1D Euler-Bernoulli cantilever idealization used");
            return r;
        }
        ModalAnalysisResult r;
        r.errorCode = "NOT_CONVERGED";
        r.message = "CalculiX execution failed; see modal_job.log";
        return r;
    }

    auto result = ParseModalResults((tempDirPath / "modal_job.dat").string(), config.numModes);
    if (!result.success) {
        if (config.useCantileverIdealization) {
            auto r = SolveAnalytical(config);
            r.assumptions.push_back("CalculiX .dat parse failed (" + result.message + "): explicit 1D idealization used");
            return r;
        }
        result.errorCode = "ADAPTER_PROTOCOL_ERROR";
        result.message = "CalculiX .dat parse failed: " + result.message +
                         " (.frd is not parsed as .dat; no silent analytical substitution)";
        return result;
    }
    result.engineUsed = m_CalculiXBinary + " (adapter lacks Plan 04 golden fixtures)";
    result.assumptions.push_back("Undamped real eigenvalue extraction; damping is NOT predicted");
    return result;
}

ModalAnalysisResult CalculiXModalSolver::ParseModalResults(const std::string& outputPath, int numModes) {
    ModalAnalysisResult result;
    std::ifstream file(outputPath);
    if (!file.is_open()) {
        result.errorCode = "ADAPTER_PROTOCOL_ERROR";
        result.message = "Could not open result file";
        return result;
    }

    std::vector<double> frequencies;
    std::string line;
    bool inTable = false;

    while (std::getline(file, line) && static_cast<int>(frequencies.size()) < numModes) {
        if (line.find("EIGENVALUE") != std::string::npos || line.find("MODE NO") != std::string::npos) {
            inTable = true;
            continue;
        }
        if (!inTable) continue;
        if (line.find_first_not_of(" \t\r\n") == std::string::npos) continue;

        std::istringstream iss(line);
        std::vector<double> cols;
        double v = 0.0;
        while (iss >> v) cols.push_back(v);
        if (cols.size() < 4) {
            if (!frequencies.empty()) break;
            continue;
        }

        // CalculiX .dat EIGENVALUE OUTPUT columns (5):
        //   mode_no, eigenvalue [rad^2/s^2], real_part [1/s], omega [rad/s], freq [Hz]
        // (Legacy code read 4 columns and mislabelled omega [rad/s] as freq [Hz] — off by 2*pi.)
        const double modeNo = cols[0];
        const double eigenvalue = cols[1];
        double freqHz = 0.0;
        if (cols.size() >= 5) {
            const double omega = cols[3];
            freqHz = cols[4];
            if (eigenvalue > 0.0) {
                const double sqrtLam = std::sqrt(eigenvalue);
                if (std::abs(omega - sqrtLam) > 1e-2 * sqrtLam ||
                    std::abs(freqHz * kTwoPi - omega) > 1e-2 * std::max(omega, 1e-30)) {
                    result.errorCode = "OUTPUT_VALIDATION_FAILED";
                    result.message = "Inconsistent eigenvalue/omega/freq_Hz columns in CalculiX .dat table";
                    return result;
                }
            }
        } else {
            // 4-column variant: mode_no, eigenvalue, omega, freq_Hz — verify consistency.
            const double omega = cols[2];
            freqHz = cols[3];
            if (eigenvalue > 0.0 && std::abs(freqHz * kTwoPi - std::sqrt(eigenvalue)) > 1e-2 * std::sqrt(eigenvalue)) {
                result.errorCode = "OUTPUT_VALIDATION_FAILED";
                result.message = "4-column table fails 2*pi*f == sqrt(lambda) check";
                return result;
            }
        }
        (void)modeNo;
        if (freqHz > 0.0 && std::isfinite(freqHz)) frequencies.push_back(freqHz);
    }

    if (frequencies.empty()) {
        result.errorCode = "ADAPTER_PROTOCOL_ERROR";
        result.message = "No verified eigenvalue rows found in CalculiX .dat output";
        return result;
    }

    result.numModesComputed = static_cast<int>(frequencies.size());
    result.naturalFrequencies = frequencies;
    result.firstNaturalFrequency = frequencies.front();
    result.lowestFrequency = *std::min_element(frequencies.begin(), frequencies.end());
    result.highestFrequency = *std::max_element(frequencies.begin(), frequencies.end());
    for (size_t i = 0; i < frequencies.size(); ++i) {
        ModeShape mode;
        mode.modeNumber = static_cast<int>(i) + 1;
        mode.frequency = frequencies[i];
        mode.period_s = 1.0 / frequencies[i];
        mode.wavelength = 0.0;
        mode.dampingRatio = 0.0; // undamped — former 0.05*(i+1) invention removed
        result.modeShapes.push_back(mode);
    }
    result.success = true;
    return result;
}

ModalAnalysisResult CalculiXModalSolver::SolveAnalytical(const CalculiXModalConfig& config) {
    ModalAnalysisResult result;
    result.isIdealized1DBeam = true;
    result.engineUsed = "Analytical Euler-Bernoulli 1D Cantilever (Blevins roots)";

    if (!config.useCantileverIdealization) {
        result.errorCode = "INVALID_INPUT";
        result.message = "Set useCantileverIdealization=true with explicit length_m, width_m, height_m; "
                         "former hardcoded L=0.1 m, A=0.01 m^2 fallback has been removed.";
        return result;
    }
    if (!(config.length_m > 0.0) || !(config.width_m > 0.0) || !(config.height_m > 0.0) ||
        !(config.youngsModulus > 0.0) || !(config.density > 0.0)) {
        result.errorCode = "OUT_OF_RANGE";
        result.message = "Cantilever idealization requires finite positive length_m, width_m, height_m, E, rho";
        return result;
    }

    const double L = config.length_m;
    const double A = config.width_m * config.height_m;
    const double I = config.width_m * std::pow(config.height_m, 3) / 12.0;
    const double baseFreq = ComputeBeamFrequency(config.youngsModulus, config.density, L, A, I);
    if (!(baseFreq > 0.0)) {
        result.errorCode = "OUT_OF_RANGE";
        result.message = "Computed base frequency is non-positive";
        return result;
    }

    const int numModes = std::max(1, config.numModes);
    const int samples = std::max(2, config.modeShapeSamples);
    for (int i = 1; i <= numModes; ++i) {
        const double beta = CantileverRoot(i);
        const double freq = (beta * beta) * baseFreq; // beta_n^2, NOT beta_n!
        if (freq < config.minFrequency || freq > config.maxFrequency) continue;

        result.naturalFrequencies.push_back(freq);
        ModeShape mode;
        mode.modeNumber = i;
        mode.frequency = freq;
        mode.period_s = 1.0 / freq;
        mode.wavelength = 0.0;
        mode.dampingRatio = 0.0; // undamped

        const double sigma = (std::cosh(beta) + std::cos(beta)) / (std::sinh(beta) + std::sin(beta));
        mode.nodalDisplacements.resize(static_cast<size_t>(samples));
        double maxAmp = 0.0;
        for (int j = 0; j < samples; ++j) {
            const double xi = static_cast<double>(j) / static_cast<double>(samples - 1);
            const double bx = beta * xi;
            const double phi = (std::cosh(bx) - std::cos(bx)) - sigma * (std::sinh(bx) - std::sin(bx));
            mode.nodalDisplacements[static_cast<size_t>(j)] = phi;
            maxAmp = std::max(maxAmp, std::abs(phi));
        }
        if (maxAmp > 0.0) {
            for (double& val : mode.nodalDisplacements) val /= maxAmp;
        }
        result.modeShapes.push_back(mode);
    }

    if (result.naturalFrequencies.empty()) {
        result.errorCode = "OUT_OF_RANGE";
        result.message = "No cantilever modes fall within [" + std::to_string(config.minFrequency) +
                         ", " + std::to_string(config.maxFrequency) + "] Hz";
        return result;
    }

    result.numModesComputed = static_cast<int>(result.naturalFrequencies.size());
    result.firstNaturalFrequency = result.naturalFrequencies.front();
    result.lowestFrequency = result.naturalFrequencies.front();
    result.highestFrequency = result.naturalFrequencies.back();
    result.assumptions = {
        "1D slender Euler-Bernoulli beam in bending about the weak axis (height_m); rotary inertia and shear deformation neglected",
        "Clamped at x=0 (u = du/dx = 0), free at x=L",
        "Undamped free vibration: dampingRatio = 0 and dampingPredicted = false",
        "Mode shapes are exact clamped-free eigenfunctions normalized to max|phi| = 1 (dimensionless)"
    };
    result.success = true;
    return result;
}

double CalculiXModalSolver::ComputeBeamFrequency(double youngsModulus, double density,
                                                double length, double area, double momentOfInertia) {
    if (youngsModulus <= 0.0 || density <= 0.0 || momentOfInertia <= 0.0 ||
        area <= 0.0 || length <= 0.0) {
        return 0.0;
    }
    const double stiffness_term = (youngsModulus * momentOfInertia) / (density * area);
    const double length_term = std::pow(length, 4);
    return (1.0 / kTwoPi) * std::sqrt(stiffness_term / length_term);
}

bool CalculiXModalSolver::ProbeCalculiX() {
    m_CalculiXBinary = FindCalculiXOnPath();
    return !m_CalculiXBinary.empty();
}

} // namespace SZM::FEA
