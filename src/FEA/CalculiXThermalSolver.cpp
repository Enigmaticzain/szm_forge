#include "CalculiXThermalSolver.hpp"
#include <fstream>
#include <sstream>
#include <iostream>
#include <iomanip>
#include <cmath>
#include <algorithm>
#include <filesystem>
#include <numeric>
#include <cstdlib>
#include <unistd.h>

namespace SZM::FEA {

namespace {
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

std::string CalculiXThermalSolver::GenerateThermalInputFile(const CalculiXThermalConfig& config) {
    std::ostringstream inp;
    inp << std::setprecision(17);
    const double L = config.slab_length_m > 0.0 ? config.slab_length_m : 0.1;
    const double side = config.slab_area_m2 > 0.0 ? std::sqrt(config.slab_area_m2) : 0.1;

    // CalculiX temperatures are in Kelvin internally unless *INITIAL CONDITIONS / *BOUNDARY
    // use absolute Kelvin. Convert incoming degC explicitly so units are unambiguous.
    const double ambientK = config.ambientTemperature + 273.15;

    inp << "*NODE, NSET=NALL\n";
    inp << " 1, 0.0, 0.0, 0.0\n";
    inp << " 2, " << L << ", 0.0, 0.0\n";
    inp << " 3, " << L << ", " << side << ", 0.0\n";
    inp << " 4, 0.0, " << side << ", 0.0\n";
    inp << " 5, 0.0, 0.0, " << side << "\n";
    inp << " 6, " << L << ", 0.0, " << side << "\n";
    inp << " 7, " << L << ", " << side << ", " << side << "\n";
    inp << " 8, 0.0, " << side << ", " << side << "\n";

    inp << "*ELEMENT, TYPE=DC3D8, ELSET=EALL\n 1, 1,2,3,4,5,6,7,8\n";
    // Plan 04 fix: NSET=NALL was previously referenced by *NODE PRINT without ever being defined.
    inp << "*NSET, NSET=NALL\n 1,2,3,4,5,6,7,8\n";

    inp << "*MATERIAL, NAME=THERMAL_MAT\n*DENSITY\n " << config.density << "\n";
    inp << "*CONDUCTIVITY\n " << config.thermalConductivity << "\n";
    if (config.mode == CalculiXThermalConfig::TRANSIENT) {
        inp << "*SPECIFIC HEAT\n " << config.specificHeat << "\n";
    }
    inp << "*SOLID SECTION, ELSET=EALL, MATERIAL=THERMAL_MAT\n";

    inp << "*INITIAL CONDITIONS, TYPE=TEMPERATURE\n NALL, " << ambientK << "\n";
    inp << "*BOUNDARY\n";
    if (!config.fixedTemperatures.empty()) {
        for (const auto& [nodeId, tempC] : config.fixedTemperatures) {
            inp << " " << nodeId << ", 11, 11, " << (tempC + 273.15) << "\n";
        }
    } else {
        for (int nid : {1, 4, 5, 8}) inp << " " << nid << ", 11, 11, " << ambientK << "\n";
    }

    const double heatPerNode = config.heatInput / 4.0;
    if (config.mode == CalculiXThermalConfig::TRANSIENT) {
        const int steps = std::max(1, config.timeSteps);
        inp << "*STEP, INC=" << steps << "\n*HEAT TRANSFER\n "
            << (config.duration / steps) << ", " << config.duration << "\n";
    } else {
        inp << "*STEP\n*HEAT TRANSFER, STEADY STATE\n";
    }
    // *CFLUX in CalculiX heat transfer is positive INTO the node (W).
    inp << "*CFLUX\n 2, 11, " << heatPerNode << "\n 3, 11, " << heatPerNode
        << "\n 6, 11, " << heatPerNode << "\n 7, 11, " << heatPerNode << "\n";
    inp << "*NODE PRINT, NSET=NALL\n NT\n*EL PRINT, ELSET=EALL\n HFL\n*END STEP\n";
    return inp.str();
}

ThermalAnalysisResult CalculiXThermalSolver::RunThermalAnalysis(const CalculiXThermalConfig& config) {
    auto applyDanger = [&config](ThermalAnalysisResult& r) {
        if (std::isfinite(config.maxServiceTemperatureC)) {
            r.dangerEvaluated = true;
            r.isDangerous = r.maxTemperature > config.maxServiceTemperatureC;
        } else {
            r.dangerEvaluated = false;
            r.isDangerous = false;
        }
    };

    if (!(config.thermalConductivity > 0.0) || !(config.density > 0.0) ||
        config.ambientTemperature <= -273.15 || !std::isfinite(config.heatInput)) {
        ThermalAnalysisResult r;
        r.errorCode = "OUT_OF_RANGE";
        r.message = "Require k > 0, rho > 0, ambientTemperature > -273.15 C, finite heatInput";
        return r;
    }

    if (!ProbeCalculiX()) {
        auto r = SolveAnalytical(config);
        applyDanger(r);
        return r;
    }

    const std::filesystem::path tempDirPath =
        std::filesystem::temp_directory_path() / "szm_thermal_analysis";
    std::error_code ec;
    std::filesystem::create_directories(tempDirPath, ec);
    const std::string inputPath = (tempDirPath / "thermal_job.inp").string();
    {
        std::ofstream inputFile(inputPath);
        if (!inputFile.is_open()) {
            ThermalAnalysisResult r;
            r.errorCode = "ADAPTER_PROTOCOL_ERROR";
            r.message = "Failed to create thermal input file";
            return r;
        }
        inputFile << GenerateThermalInputFile(config);
    }

    const std::string cmd = "cd \"" + tempDirPath.string() + "\" && \"" + m_CalculiXBinary +
                            "\" -i thermal_job > thermal_job.log 2>&1";
    if (std::system(cmd.c_str()) != 0) {
        if (config.useSlabIdealization && config.mode == CalculiXThermalConfig::STEADY_STATE) {
            auto r = SolveAnalytical(config);
            applyDanger(r);
            return r;
        }
        ThermalAnalysisResult r;
        r.errorCode = "NOT_CONVERGED";
        r.message = "CalculiX thermal execution failed; see thermal_job.log";
        return r;
    }

    auto result = ParseThermalResults((tempDirPath / "thermal_job.dat").string());
    if (!result.success) {
        if (config.useSlabIdealization && config.mode == CalculiXThermalConfig::STEADY_STATE) {
            auto r = SolveAnalytical(config);
            applyDanger(r);
            return r;
        }
        result.errorCode = "ADAPTER_PROTOCOL_ERROR";
        return result;
    }
    // CalculiX NT output is in Kelvin; convert to legacy degC fields on this struct.
    for (double& t : result.temperatureField) t -= 273.15;
    result.maxTemperature -= 273.15;
    result.minTemperature -= 273.15;
    result.averageTemperature -= 273.15;
    result.temperatureRise = result.maxTemperature - result.minTemperature;
    result.engineUsed = m_CalculiXBinary + " (adapter lacks Plan 04 golden fixtures)";
    applyDanger(result);
    return result;
}

ThermalAnalysisResult CalculiXThermalSolver::ParseThermalResults(const std::string& outputPath) {
    ThermalAnalysisResult result;
    std::ifstream file(outputPath);
    if (!file.is_open()) {
        result.errorCode = "ADAPTER_PROTOCOL_ERROR";
        result.message = "Could not open result file";
        return result;
    }

    std::vector<double> temperaturesK;
    std::string line;
    bool inSection = false;
    while (std::getline(file, line)) {
        // CalculiX .dat header: " temperatures  for set NALL and time ..."
        if (!inSection) {
            if (line.find("temperatures") != std::string::npos && line.find("set") != std::string::npos) {
                inSection = true;
            }
            continue;
        }
        if (line.find_first_not_of(" \t\r\n") == std::string::npos) {
            if (!temperaturesK.empty()) break;
            continue;
        }
        std::istringstream iss(line);
        int nodeId = 0;
        double tempK = 0.0;
        if (iss >> nodeId >> tempK) {
            if (!(tempK > 0.0) || !std::isfinite(tempK)) {
                result.errorCode = "OUTPUT_VALIDATION_FAILED";
                result.message = "Non-physical absolute temperature parsed (<= 0 K)";
                return result;
            }
            temperaturesK.push_back(tempK);
        } else if (!temperaturesK.empty()) {
            break;
        }
    }

    if (temperaturesK.empty()) {
        result.errorCode = "ADAPTER_PROTOCOL_ERROR";
        result.message = "No nodal temperatures section found in CalculiX .dat output";
        return result;
    }
    // NOTE: temperatures here are absolute Kelvin (converted to degC by RunThermalAnalysis).
    result.maxTemperature = *std::max_element(temperaturesK.begin(), temperaturesK.end());
    result.minTemperature = *std::min_element(temperaturesK.begin(), temperaturesK.end());
    result.averageTemperature = std::accumulate(temperaturesK.begin(), temperaturesK.end(), 0.0) / temperaturesK.size();
    result.temperatureRise = result.maxTemperature - result.minTemperature;
    result.temperatureField = temperaturesK;
    result.success = true;
    return result;
}

ThermalAnalysisResult CalculiXThermalSolver::SolveAnalytical(const CalculiXThermalConfig& config) {
    ThermalAnalysisResult result;
    result.isIdealized1DSlab = true;
    result.engineUsed = "Analytical 1D Steady Slab (Fourier + optional Newton convection)";

    if (!config.useSlabIdealization || config.mode != CalculiXThermalConfig::STEADY_STATE) {
        result.errorCode = config.mode != CalculiXThermalConfig::STEADY_STATE ? "UNSUPPORTED_CAPABILITY" : "INVALID_INPUT";
        result.message = "3D/transient thermal analysis requires validated CalculiX execution. "
                         "For 1D steady slab, set useSlabIdealization=true with slab_length_m > 0 and slab_area_m2 > 0.";
        return result;
    }
    if (!(config.slab_length_m > 0.0) || !(config.slab_area_m2 > 0.0) || !(config.thermalConductivity > 0.0)) {
        result.errorCode = "OUT_OF_RANGE";
        result.message = "Slab idealization requires slab_length_m > 0, slab_area_m2 > 0, thermalConductivity > 0";
        return result;
    }
    if (config.cold_face_convection && !(config.convectionCoefficient > 0.0)) {
        result.errorCode = "SINGULAR_SYSTEM";
        result.message = "cold_face_convection=true requires convectionCoefficient > 0 (otherwise no steady heat sink)";
        return result;
    }

    const double L = config.slab_length_m;
    const double A = config.slab_area_m2;
    const double k = config.thermalConductivity;
    const double Q = config.heatInput;
    const double rCond = L / (k * A);
    const double rConv = config.cold_face_convection ? 1.0 / (config.convectionCoefficient * A) : 0.0;
    const double tCold = config.ambientTemperature + Q * rConv;
    const double tHot = tCold + Q * rCond;

    // Exact linear profile at the 8 deck nodes (x=0 cold face: 1,4,5,8; x=L hot face: 2,3,6,7).
    result.temperatureField = {tCold, tHot, tHot, tCold, tCold, tHot, tHot, tCold};
    result.heatFluxField = {Q / A};
    result.maxTemperature = std::max(tCold, tHot);
    result.minTemperature = std::min(tCold, tHot);
    result.averageTemperature = 0.5 * (tCold + tHot);
    result.temperatureRise = std::abs(tHot - tCold);
    result.assumptions = {
        "1D steady conduction through uniform slab (adiabatic lateral faces)",
        config.cold_face_convection
            ? "Cold face convects to ambient with h*A thermal resistance in series"
            : "Cold face held at ambientTemperature (Dirichlet sink)",
        "Constant thermal conductivity; no contact resistance or radiation"
    };
    result.success = true;
    return result;
}

bool CalculiXThermalSolver::ProbeCalculiX() {
    m_CalculiXBinary = FindCalculiXOnPath();
    return !m_CalculiXBinary.empty();
}

} // namespace SZM::FEA
