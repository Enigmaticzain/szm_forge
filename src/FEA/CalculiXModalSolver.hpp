#pragma once

#include <string>
#include <vector>
#include <complex>
#include <memory>

namespace SZM::FEA {

    /**
     * @struct CalculiXModalConfig
     * @brief Configuration for modal/eigenvalue analysis (SI units).
     */
    struct CalculiXModalConfig {
        int numModes = 10;                  // Number of modes requested
        double minFrequency = 0.0;          // Hz (cycles/s)
        double maxFrequency = 10000.0;      // Hz (cycles/s)

        // Material properties (explicit; solver validates positivity)
        double density = 7850.0;            // kg/m^3
        double youngsModulus = 210e9;       // Pa
        double poissonRatio = 0.3;          // [-]

        // Plan 04: explicit opt-in to 1D Euler-Bernoulli cantilever idealization.
        // When false (default), missing/failed CalculiX returns success=false rather
        // than substituting frequencies of an unrelated hardcoded 0.1 m block.
        bool   useCantileverIdealization = false;
        double length_m = 0.0;              // Beam span L [m]
        double width_m = 0.0;               // Cross-section width b [m]
        double height_m = 0.0;              // Cross-section height h (bending plane) [m]
        int    modeShapeSamples = 33;       // Samples along x/L in [0,1]

        // Constraints (fixed node IDs for CalculiX deck)
        std::vector<int> fixedNodes;
    };

    /**
     * @struct ModeShape
     * @brief Single undamped normal mode result.
     */
    struct ModeShape {
        int modeNumber = 0;
        double frequency = 0.0;             // Hz (cycles/s)
        double period_s = 0.0;              // s (= 1 / frequency; explicitly seconds)
        double wavelength = 0.0;            // DEPRECATED: 0.0 (standing bending modes are not travelling waves; 1/f is seconds, not metres)
        double dampingRatio = 0.0;          // [-] always 0.0: undamped eigenvalue analysis predicts NO damping
        std::vector<double> nodalDisplacements; // Normalized |phi|_max = 1 along x/L [-]
    };

    /**
     * @struct ModalAnalysisResult
     * @brief Results from modal/eigenvalue analysis.
     */
    struct ModalAnalysisResult {
        bool success = false;
        std::string engineUsed;
        std::string errorCode;              ///< Empty on success
        int numModesComputed = 0;
        std::vector<double> naturalFrequencies;  // Hz
        std::vector<ModeShape> modeShapes;
        double firstNaturalFrequency = 0.0; // Hz
        double lowestFrequency = 0.0;       // Hz
        double highestFrequency = 0.0;      // Hz
        bool dampingPredicted = false;      // Always false: undamped real eigenvalue problem
        bool isIdealized1DBeam = false;     // True when using explicit Euler-Bernoulli cantilever
        std::vector<std::string> assumptions;
        std::string message;
    };

    /**
     * @class CalculiXModalSolver
     * @brief CalculiX modal driver + validated 1D Euler-Bernoulli cantilever reference.
     */
    class CalculiXModalSolver {
    public:
        CalculiXModalSolver() = default;
        ~CalculiXModalSolver() = default;

        std::string GenerateModalInputFile(const CalculiXModalConfig& config);
        ModalAnalysisResult RunModalAnalysis(const CalculiXModalConfig& config);
        ModalAnalysisResult ParseModalResults(const std::string& outputPath, int numModes);
        ModalAnalysisResult SolveAnalytical(const CalculiXModalConfig& config);

        /// Base factor sqrt(E*I/(rho*A*L^4)) / (2*pi) [Hz]; multiply by beta_n^2 for mode n.
        double ComputeBeamFrequency(double youngsModulus, double density,
                                   double length, double area, double momentOfInertia);

        /// Exact clamped-free root beta_n of cos(beta)*cosh(beta) + 1 = 0 (1-based n).
        static double CantileverRoot(int modeNumber);

    private:
        bool ProbeCalculiX();
        std::string m_CalculiXBinary;
    };

} // namespace SZM::FEA
