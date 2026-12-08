#pragma once

#include <string>
#include <vector>
#include <map>
#include <memory>
#include <limits>

namespace SZM::FEA {

    struct CalculiXThermalConfig {
        enum AnalysisMode { STEADY_STATE, TRANSIENT };

        AnalysisMode mode = STEADY_STATE;
        double ambientTemperature = 20.0;    // degC
        double heatInput = 100.0;            // W
        double convectionCoefficient = 10.0; // W/(m^2*K)
        double duration = 3600.0;            // s (transient)
        int timeSteps = 100;

        double density = 7850.0;             // kg/m^3
        double thermalConductivity = 50.0;   // W/(m*K)
        double specificHeat = 500.0;         // J/(kg*K)

        // Plan 04: explicit opt-in to 1D steady slab idealization when CalculiX is absent.
        bool   useSlabIdealization = false;
        double slab_length_m = 0.0;          // m
        double slab_area_m2 = 0.0;           // m^2
        bool   cold_face_convection = false; // true: cold face convects at h to ambient; false: cold face fixed at ambientTemperature

        // Optional material service limit [degC]. NaN => danger NOT evaluated (no arbitrary 100 C rule).
        double maxServiceTemperatureC = std::numeric_limits<double>::quiet_NaN();

        std::map<int, double> fixedTemperatures; // Node ID -> Temperature [degC]
    };

    struct ThermalAnalysisResult {
        bool success = false;
        std::string engineUsed;
        std::string errorCode;
        double maxTemperature = 0.0;         // degC (legacy convention on this class)
        double minTemperature = 0.0;         // degC
        double averageTemperature = 0.0;     // degC (arithmetic nodal mean)
        double temperatureRise = 0.0;        // K (= max - min)
        std::vector<double> temperatureField; // degC at nodes
        std::vector<double> heatFluxField;    // W/m^2
        bool isDangerous = false;
        bool dangerEvaluated = false;        // False unless maxServiceTemperatureC was provided
        bool isIdealized1DSlab = false;
        std::vector<std::string> assumptions;
        std::string message;
    };

    class CalculiXThermalSolver {
    public:
        CalculiXThermalSolver() = default;
        ~CalculiXThermalSolver() = default;

        std::string GenerateThermalInputFile(const CalculiXThermalConfig& config);
        ThermalAnalysisResult RunThermalAnalysis(const CalculiXThermalConfig& config);
        ThermalAnalysisResult ParseThermalResults(const std::string& outputPath);
        ThermalAnalysisResult SolveAnalytical(const CalculiXThermalConfig& config);

    private:
        bool ProbeCalculiX();
        std::string m_CalculiXBinary;
    };

} // namespace SZM::FEA
