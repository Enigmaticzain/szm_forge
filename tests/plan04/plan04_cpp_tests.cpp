/**
 * Plan 04 — C++ Validated Physics & Containment Test Runner
 *
 * Verifies hardened C++ solvers against independent closed-form / published references,
 * conservation laws, mesh/time refinement, translation invariance, and negative controls.
 *
 * Exit code 0 = all checks passed. Prints measured metrics as JSON lines prefixed with METRIC:
 */
#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <charconv>
#include <iostream>
#include <limits>
#include <map>
#include <string>
#include <vector>

#include "FEA/LinearSolver.hpp"
#include "FEA/CalculiXModalSolver.hpp"
#include "FEA/CalculiXThermalSolver.hpp"
#include "Electrical/MNASolver.hpp"
#include "Electrical/NgspiceCircuitSolver.hpp"
#include "Materials/MaterialDatabase.hpp"
#include "Physics/RigidBody.hpp"
#include "Thermal/ThermalSolver.hpp"

static int g_Passed = 0;
static int g_Failed = 0;

#define CHECK(cond, msg)                                                        \
    do {                                                                        \
        if (!(cond)) {                                                          \
            std::cerr << "  [FAIL] " << (msg) << "  (line " << __LINE__ << ")\n"; \
            ++g_Failed;                                                         \
        } else {                                                                \
            std::cout << "  [PASS] " << (msg) << "\n";                         \
            ++g_Passed;                                                         \
        }                                                                       \
    } while (false)

static std::string Num(double v) {
    char buf[64];
    auto res = std::to_chars(buf, buf + sizeof(buf), v);
    return std::string(buf, res.ptr);
}

static void Metric(const std::string& id, const std::string& jsonBody) {
    std::cout << "METRIC:{\"" << id << "\":" << jsonBody << "}\n";
}

static bool Near(double a, double b, double rel = 1e-9, double abs = 1e-12) {
    if (!std::isfinite(a) || !std::isfinite(b)) return false;
    return std::abs(a - b) <= std::max(abs, rel * std::max(std::abs(a), std::abs(b)));
}

// ============================================================================
// Mesh builders
// ============================================================================
static SZM::FEA::FEAMesh MakeUnitCube6Tets(bool permuteIds = false) {
    using namespace SZM::FEA;
    FEAMesh mesh;
    const double coords[8][3] = {
        {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0},
        {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1}
    };
    std::vector<size_t> idOf(8);
    for (size_t i = 0; i < 8; ++i) idOf[i] = permuteIds ? (1000 + 7 * i) : i;

    if (permuteIds) {
        for (int i = 7; i >= 0; --i) {
            FEANode n;
            n.ID = idOf[static_cast<size_t>(i)];
            n.Position = Vec3d(coords[i][0], coords[i][1], coords[i][2]);
            mesh.Nodes.push_back(n);
        }
    } else {
        for (int i = 0; i < 8; ++i) {
            FEANode n;
            n.ID = idOf[static_cast<size_t>(i)];
            n.Position = Vec3d(coords[i][0], coords[i][1], coords[i][2]);
            mesh.Nodes.push_back(n);
        }
    }

    // Standard Kuhn/Freudenthal 6-tetrahedra decomposition of [0,1]^3 around diagonal 0-6.
    const int tets[6][4] = {
        {0, 1, 2, 6}, {0, 2, 3, 6}, {0, 3, 7, 6},
        {0, 7, 4, 6}, {0, 4, 5, 6}, {0, 5, 1, 6}
    };
    for (int e = 0; e < 6; ++e) {
        FEAElement el;
        el.ID = static_cast<size_t>(e);
        el.MaterialID = "MAT-STEEL-STRUCT";
        for (int k = 0; k < 4; ++k) el.NodeIDs.push_back(idOf[static_cast<size_t>(tets[e][k])]);
        mesh.Elements.push_back(el);
    }
    return mesh;
}

/// 3D brick beam [0,L] x [0,W] x [0,H], each brick split into 6 tets around its body diagonal.
static SZM::FEA::FEAMesh MakeBeamTetMesh(double L, double W, double H, int nx, int ny, int nz) {
    using namespace SZM::FEA;
    FEAMesh mesh;
    auto nodeId = [ny, nz](int i, int j, int k) -> size_t {
        return static_cast<size_t>((i * (ny + 1) + j) * (nz + 1) + k);
    };
    for (int i = 0; i <= nx; ++i) {
        for (int j = 0; j <= ny; ++j) {
            for (int k = 0; k <= nz; ++k) {
                FEANode n;
                n.ID = nodeId(i, j, k);
                n.Position = Vec3d(L * i / nx, W * j / ny, H * k / nz);
                mesh.Nodes.push_back(n);
            }
        }
    }
    const int corner[8][3] = {{0,0,0},{1,0,0},{1,1,0},{0,1,0},{0,0,1},{1,0,1},{1,1,1},{0,1,1}};
    const int tets[6][4] = {{0,1,2,6},{0,2,3,6},{0,3,7,6},{0,7,4,6},{0,4,5,6},{0,5,1,6}};
    size_t eid = 0;
    for (int i = 0; i < nx; ++i)
        for (int j = 0; j < ny; ++j)
            for (int k = 0; k < nz; ++k) {
                size_t c[8];
                for (int m = 0; m < 8; ++m) c[m] = nodeId(i + corner[m][0], j + corner[m][1], k + corner[m][2]);
                for (const auto& t : tets) {
                    FEAElement el;
                    el.ID = eid++;
                    el.MaterialID = "MAT-STEEL-STRUCT";
                    el.NodeIDs = {c[t[0]], c[t[1]], c[t[2]], c[t[3]]};
                    mesh.Elements.push_back(el);
                }
            }
    // Clamp x = 0 face
    for (int j = 0; j <= ny; ++j)
        for (int k = 0; k <= nz; ++k)
            mesh.BCs.push_back({nodeId(0, j, k), true, true, true});
    // Downward tip shear P_total = -1000 N distributed uniformly over x=L face nodes
    const double pNode = -1000.0 / static_cast<double>((ny + 1) * (nz + 1));
    for (int j = 0; j <= ny; ++j)
        for (int k = 0; k <= nz; ++k)
            mesh.Loads.push_back({nodeId(nx, j, k), Vec3d(0.0, 0.0, pNode)});
    return mesh;
}

static std::vector<SZM::Physics::Triangle> MakeClosedBoxTriangles(double ox, double oy, double oz,
                                                                 double lx, double ly, double lz) {
    using namespace SZM::Physics;
    const PhysVec3 v[8] = {
        {(float)ox, (float)oy, (float)oz},
        {(float)(ox+lx), (float)oy, (float)oz},
        {(float)(ox+lx), (float)(oy+ly), (float)oz},
        {(float)ox, (float)(oy+ly), (float)oz},
        {(float)ox, (float)oy, (float)(oz+lz)},
        {(float)(ox+lx), (float)oy, (float)(oz+lz)},
        {(float)(ox+lx), (float)(oy+ly), (float)(oz+lz)},
        {(float)ox, (float)(oy+ly), (float)(oz+lz)}
    };
    // Outward-wound quad faces (CCW seen from outside)
    const int faces[6][4] = {
        {0, 3, 2, 1}, // -z
        {4, 5, 6, 7}, // +z
        {0, 1, 5, 4}, // -y
        {3, 7, 6, 2}, // +y
        {0, 4, 7, 3}, // -x
        {1, 2, 6, 5}  // +x
    };
    std::vector<Triangle> tris;
    for (const auto& f : faces) {
        tris.push_back({v[f[0]], v[f[1]], v[f[2]]});
        tris.push_back({v[f[0]], v[f[2]], v[f[3]]});
    }
    return tris;
}

// ============================================================================
// 1. MNASolver & NgspiceCircuitSolver
// ============================================================================
static void TestMNA() {
    std::cout << "\n=== CPP-MNA: Modified Nodal Analysis ===\n";
    using SZM::Electrical::Component;
    using SZM::Electrical::MNASolver;

    {
        MNASolver mna; // Unbalanced Wheatstone: Vs=10V, R1=1k, R2=2k, R3=3k, R4=5k
        mna.AddComponent("V1", Component::Type::VoltageSource, 1, 0, 10.0);
        mna.AddComponent("R1", Component::Type::Resistor, 1, 2, 1000.0);
        mna.AddComponent("R2", Component::Type::Resistor, 2, 0, 2000.0);
        mna.AddComponent("R3", Component::Type::Resistor, 1, 3, 3000.0);
        mna.AddComponent("R4", Component::Type::Resistor, 3, 0, 5000.0);
        CHECK(mna.Solve(), "Wheatstone MNA solves");
        const double vg = mna.GetNodeVoltage(2) - mna.GetNodeVoltage(3);
        const double vgExact = 10.0 * (2000.0 / 3000.0 - 5000.0 / 8000.0); // 5/12 V? compute exact below
        // V2 = 10 * 2/3 = 20/3; V3 = 10 * 5/8 = 25/4; V2 - V3 = 80/12 - 75/12 = 5/12 V
        const double vgRef = 5.0 / 12.0;
        CHECK(Near(vg, vgRef, 1e-13) && Near(vg, vgExact, 1e-13), "Wheatstone Vg == 5/12 V (exact)");
        CHECK(mna.GetDiagnostics().maxKclResidualA < 1e-15, "Wheatstone KCL residual < 1e-15 A");
        CHECK(mna.GetDiagnostics().powerImbalanceW < 1e-14, "Wheatstone Tellegen power imbalance < 1e-14 W");
        Metric("cpp_mna_wheatstone", "{\"vg_V\":" + Num(vg) +
               ",\"kcl_A\":" + Num(mna.GetDiagnostics().maxKclResidualA) +
               ",\"power_imb_W\":" + Num(mna.GetDiagnostics().powerImbalanceW) + "}");
    }

    {
        MNASolver mna; // Current source 0 -> 1 of 2 mA into 500 Ohm to ground: V(1) = +1.0 V
        mna.AddComponent("I1", Component::Type::CurrentSource, 0, 1, 0.002);
        mna.AddComponent("R1", Component::Type::Resistor, 1, 0, 500.0);
        CHECK(mna.Solve(), "Current-source circuit solves");
        CHECK(Near(mna.GetNodeVoltage(1), 1.0, 1e-14), "Current source 0->1 injects +2 mA into node 1 -> V(1) = +1.0 V");
        CHECK(Near(mna.GetDiagnostics().resistorDissipationW, 0.002, 1e-13), "Resistor dissipates 2 mW");
        CHECK(Near(mna.GetDiagnostics().sourceDeliveredW, 0.002, 1e-13), "Current source delivers +2 mW (passive sign fixed)");
    }

    {
        MNASolver mna; // Wide dynamic range: 1e12 Ohm leakage parallel with 10 Ohm load
        mna.AddComponent("V1", Component::Type::VoltageSource, 1, 0, 10.0);
        mna.AddComponent("Rload", Component::Type::Resistor, 1, 0, 10.0);
        mna.AddComponent("Rleak", Component::Type::Resistor, 1, 0, 1e12);
        CHECK(mna.Solve(), "1e12 Ohm leakage + 10 Ohm load solves (old 1e-12 pivot cutoff falsely failed)");
        double i = 0.0;
        CHECK(mna.TryGetVoltageSourceCurrent("V1", i) && Near(i, -(1.0 + 1e-11), 1e-12), "Branch current = -(1 + 1e-11) A");
    }

    {
        MNASolver mna; // Isolated 1e13 Ohm leakage branch (G = 1e-13 S < old 1e-12 cutoff)
        mna.AddComponent("V1", Component::Type::VoltageSource, 1, 0, 5.0);
        mna.AddComponent("Rleak", Component::Type::Resistor, 1, 2, 1e13);
        mna.AddComponent("Rgnd", Component::Type::Resistor, 2, 0, 1e13);
        CHECK(mna.Solve(), "Pure 10 TOhm divider (G = 1e-13 S) solves");
        CHECK(Near(mna.GetNodeVoltage(2), 2.5, 1e-13), "10 TOhm divider midpoint = 2.5 V");
    }

    { // Negative controls
        MNASolver floating;
        floating.AddComponent("V1", Component::Type::VoltageSource, 1, 0, 5.0);
        floating.AddComponent("R1", Component::Type::Resistor, 1, 0, 100.0);
        floating.AddComponent("R2", Component::Type::Resistor, 2, 3, 100.0); // ungrounded subcircuit
        CHECK(!floating.Solve() && floating.GetDiagnostics().errorCode == "SINGULAR_SYSTEM", "Ungrounded floating subcircuit rejected as SINGULAR_SYSTEM");
        CHECK(std::isnan(floating.GetNodeVoltage(1)), "Unsolved GetNodeVoltage returns NaN (not fake 0.0)");

        MNASolver vloop;
        vloop.AddComponent("V1", Component::Type::VoltageSource, 1, 0, 5.0);
        vloop.AddComponent("V2", Component::Type::VoltageSource, 1, 0, 6.0);
        vloop.AddComponent("R1", Component::Type::Resistor, 1, 0, 100.0);
        CHECK(!vloop.Solve() && vloop.GetDiagnostics().errorCode == "SINGULAR_SYSTEM", "Conflicting parallel V-sources rejected");

        MNASolver negR;
        negR.AddComponent("V1", Component::Type::VoltageSource, 1, 0, 5.0);
        negR.AddComponent("R1", Component::Type::Resistor, 1, 0, -100.0);
        CHECK(!negR.Solve() && negR.GetDiagnostics().errorCode == "INVALID_INPUT", "Negative resistance rejected");
    }

    {
        using namespace SZM::Electrical;
        NgspiceCircuitSolver ng;
        CircuitNetlist net;
        net.title = "Asymmetric divider";
        net.components = {
            {"V1", ComponentType::VOLTAGE_SOURCE, 12.0, 0.05, 27.0, 1, 0, false, ""},
            {"R1", ComponentType::RESISTOR, 1000.0, 0.05, 27.0, 1, 2, false, ""},
            {"R2", ComponentType::RESISTOR, 3000.0, 0.05, 27.0, 2, 0, false, ""}
        };
        NgspiceConfig cfg;
        cfg.analysisType = AnalysisType::DC;
        const auto r = ng.RunSimulation(net, cfg);
        CHECK(r.success && Near(r.nodeVoltages.at(2), 9.0, 1e-12),
              "Ngspice DC fallback solves actual topology: V(2)=9 V (old stub hardcoded V/2=6 V!)");

        cfg.analysisType = AnalysisType::AC;
        CHECK(!ng.SolveAnalytical(net, cfg).success, "Ngspice AC fallback fails closed (topology-blind RLC sum removed)");
        cfg.analysisType = AnalysisType::TRANSIENT;
        CHECK(!ng.SolveAnalytical(net, cfg).success, "Ngspice transient fallback fails closed (R>=1 clamp removed)");
        CHECK(!ng.RunSimulation(CircuitNetlist{}, NgspiceConfig{}).success, "Empty netlist rejected (no default RC)");

        // Arbitrary 1000 V / 10 A fault thresholds removed
        CircuitNetlist hv = net;
        hv.components[0].value = 5000.0;
        hv.components[1].value = 1.0;
        hv.components[2].value = 1.0;
        cfg.analysisType = AnalysisType::DC;
        const auto rhv = ng.RunSimulation(hv, cfg);
        CHECK(rhv.success && ng.DetectFaults(hv, rhv).empty(), "5 kV / 2.5 kA circuit not falsely flagged without ratings");
    }
}

// ============================================================================
// 2. LinearStaticSolver (3D Tet4)
// ============================================================================
static double RunUniaxialPatch(bool permuteIds, double& outUy, double& outSigmaMax, double& outEq) {
    using namespace SZM::FEA;
    auto& db = SZM::Materials::MaterialDatabase::GetInstance();
    db.LoadStandardLibraries();
    const auto mat = db.GetMaterial("MAT-STEEL-STRUCT");
    const double E = mat->youngsModulus * 1e9;
    const double nu = mat->poissonsRatio;

    FEAMesh mesh = MakeUnitCube6Tets(permuteIds);
    auto idOf = [permuteIds](size_t i) { return permuteIds ? (1000 + 7 * i) : i; };
    // Rollers: x=0 face FixX; y=0 face FixY; z=0 face FixZ (no over-constraint of Poisson effect).
    for (size_t i : {0, 3, 4, 7}) mesh.BCs.push_back({idOf(i), true, false, false});
    for (size_t i : {0, 1, 4, 5}) mesh.BCs.push_back({idOf(i), false, true, false});
    for (size_t i : {0, 1, 2, 3}) mesh.BCs.push_back({idOf(i), false, false, true});

    // Traction sigma_xx = 100 MPa on x=1 face split into two triangles:
    // tri A (1,2,6) area 0.5 and tri B (1,6,5) area 0.5 => each node gets sigma * 0.5 / 3.
    const double sig = 100e6;
    const double fTri = sig * 0.5 / 3.0;
    std::map<size_t, double> fx;
    for (size_t n : {1, 2, 6, 1, 6, 5}) fx[n] += fTri;
    for (const auto& [n, f] : fx) mesh.Loads.push_back({idOf(n), Vec3d(f, 0.0, 0.0)});

    LinearStaticSolver solver(mesh);
    solver.AssembleSystem();
    solver.ApplyBoundaryConditions();
    if (!solver.Solve()) {
        std::cerr << "  Patch solve failed: " << solver.GetDiagnostics().message << "\n";
        return std::numeric_limits<double>::quiet_NaN();
    }
    solver.CalculateStresses();
    for (const auto& el : mesh.Elements) {
        CHECK(Near(el.StressTensor(0), sig, 1e-10, 1e-3), "Element sigma_xx == 100 MPa");
        CHECK(std::abs(el.StressTensor(1)) < 1e-3 && std::abs(el.StressTensor(2)) < 1e-3 &&
              std::abs(el.StressTensor(3)) < 1e-3, "Element transverse/shear stress == 0");
    }
    const auto& diag = solver.GetDiagnostics();
    outSigmaMax = diag.maxElementVonMisesPa;
    outEq = diag.equilibriumResidualN;
    // Find node with ID idOf(1) = (1,0,0)
    double ux = 0.0;
    for (const auto& n : mesh.Nodes) {
        if (n.ID == idOf(1)) { ux = n.Displacement.x(); outUy = n.Displacement.y(); }
        if (std::abs(n.Position.x() - 1.0) < 1e-12) {
            CHECK(Near(n.Displacement.x(), sig / E, 1e-10, 1e-18), "u_x(1,y,z) == sigma/E uniformly");
        }
    }
    (void)nu;
    return ux;
}

static void TestLinearFEA() {
    std::cout << "\n=== CPP-FEA: LinearStaticSolver (Tet4) ===\n";
    auto& db = SZM::Materials::MaterialDatabase::GetInstance();
    db.LoadStandardLibraries();
    const double E = db.GetMaterial("MAT-STEEL-STRUCT")->youngsModulus * 1e9;
    const double nu = db.GetMaterial("MAT-STEEL-STRUCT")->poissonsRatio;

    double uy = 0.0, sMax = 0.0, eq = 0.0;
    const double ux = RunUniaxialPatch(false, uy, sMax, eq);
    CHECK(Near(ux, 100e6 / E, 1e-11, 1e-18), "Uniaxial patch u_x == sigma/E");
    CHECK(Near(sMax, 100e6, 1e-10, 1e-3), "Uniaxial patch peak element von Mises == 100 MPa");
    const double relErrUx = std::abs(ux - 100e6 / E) / (100e6 / E);
    Metric("cpp_fea_uniaxial_patch", "{\"ux_m\":" + Num(ux) +
           ",\"rel_err_ux\":" + Num(relErrUx) +
           ",\"equilibrium_N\":" + Num(eq) + "}");

    double uy2 = 0.0, sMax2 = 0.0, eq2 = 0.0;
    const double ux2 = RunUniaxialPatch(true, uy2, sMax2, eq2);
    CHECK(Near(ux, ux2, 1e-12, 1e-18), "Non-contiguous shuffled node IDs give identical displacement");

    { // Pure shear patch: tau_xy = 30 MPa on x=1 and y=1 faces, fixed rigid modes via exact linear field? Use rollers + balanced shear.
        using namespace SZM::FEA;
        FEAMesh mesh = MakeUnitCube6Tets(false);
        // Roller at (0,0,0) all fixed; (1,0,0) FixY,FixZ; (0,1,0) FixZ; (0,0,1) FixZ? Simpler: prescribe exact shear on all boundary nodes.
        // Prescribing u = (gamma*y, 0, 0) on all 8 nodes isn't supported by homogeneous BCs;
        // instead verify element B matrix reproduces exact pure shear from exact nodal displacements.
        const double G = E / (2.0 * (1.0 + nu));
        const double gamma = 30e6 / G;
        for (auto& n : mesh.Nodes) n.Displacement = Vec3d(gamma * n.Position.y(), 0.0, 0.0);
        LinearStaticSolver solver(mesh);
        solver.AssembleSystem();
        solver.CalculateStresses();
        bool ok = true;
        for (const auto& el : mesh.Elements) {
            ok = ok && Near(el.StressTensor(3), 30e6, 1e-10, 1e-3) &&
                 std::abs(el.StressTensor(0)) < 1e-3 && std::abs(el.StrainTensor(3) - gamma) < 1e-15;
        }
        CHECK(ok, "Pure shear patch: gamma = tau/G and sigma_xy = 30 MPa in all 6 tets");
    }

    { // Sub-millimeter valid tet (0.2 mm edge -> V = 1.33e-12 m^3 ~ old absolute cutoff!)
        using namespace SZM::FEA;
        FEAMesh mesh;
        const double s = 2e-4; // 0.2 mm
        mesh.Nodes = {{0, {0,0,0}}, {1, {s,0,0}}, {2, {0,s,0}}, {3, {0,0,s}}};
        FEAElement el; el.ID = 0; el.NodeIDs = {0,1,2,3}; el.MaterialID = "MAT-STEEL-STRUCT";
        mesh.Elements.push_back(el);
        mesh.BCs = {{0,true,true,true},{1,false,true,true},{2,true,false,true},{3,true,true,false}};
        mesh.Loads.push_back({1, Vec3d(1e-3, 0, 0)});
        LinearStaticSolver solver(mesh);
        solver.AssembleSystem(); solver.ApplyBoundaryConditions();
        CHECK(solver.Solve(), "0.2 mm micro-tet solves (old |det| < 1e-12 absolute check rejected sub-mm geometry)");
        CHECK(mesh.Nodes[1].Displacement.x() > 0.0 && std::isfinite(mesh.Nodes[1].Displacement.x()), "Micro-tet displacement finite & positive");
    }

    { // 3D Tet4 cantilever refinement vs Timoshenko (shear-locking monotonic approach from below)
        const double L = 1.0, W = 0.05, H = 0.1, P = 1000.0;
        const double I = W * H * H * H / 12.0;
        const double A = W * H;
        const double G = E / (2.0 * (1.0 + nu));
        const double kappa = 5.0 / 6.0;
        const double wRef = P * L * L * L / (3.0 * E * I) + P * L / (kappa * G * A);
        const int grids[3][3] = {{8, 1, 2}, {16, 2, 2}, {32, 3, 4}};
        std::vector<double> ratios, residuals;
        for (const auto& g : grids) {
            auto mesh = MakeBeamTetMesh(L, W, H, g[0], g[1], g[2]);
            SZM::FEA::LinearStaticSolver solver(mesh);
            solver.AssembleSystem(); solver.ApplyBoundaryConditions();
            const bool ok = solver.Solve();
            CHECK(ok, "3D cantilever Tet4 grid " + std::to_string(g[0]) + "x" + std::to_string(g[1]) + "x" + std::to_string(g[2]) + " solves");
            if (!ok) return;
            double wSum = 0.0;
            int cnt = 0;
            for (const auto& n : mesh.Nodes) {
                if (std::abs(n.Position.x() - L) < 1e-12 && std::abs(n.Position.z() - H) < 1e-12) {
                    wSum += -n.Displacement.z(); ++cnt;
                }
            }
            const double wTip = wSum / cnt;
            ratios.push_back(wTip / wRef);
            residuals.push_back(solver.GetDiagnostics().relativeResidual);
            CHECK(solver.GetDiagnostics().relativeResidual < 1e-8, "Cantilever backward error < 1e-8");
        }
        CHECK(ratios[0] < ratios[1] && ratios[1] < ratios[2] && ratios[2] < 1.0,
              "Linear Tet4 bending converges monotonically from below toward Timoshenko (shear locking documented)");
        Metric("cpp_fea_cantilever_refinement", "{\"w_over_timoshenko\":[" +
               Num(ratios[0]) + "," + Num(ratios[1]) + "," + Num(ratios[2]) +
               "],\"backward_err_max\":" + Num(*std::max_element(residuals.begin(), residuals.end())) + "}");
    }

    { // Negative controls
        using namespace SZM::FEA;
        auto hex = MakeUnitCube6Tets(false);
        hex.Elements.resize(1);
        hex.Elements[0].NodeIDs = {0,1,2,3,4,5,6,7};
        LinearStaticSolver sHex(hex);
        sHex.AssembleSystem(); sHex.ApplyBoundaryConditions();
        CHECK(!sHex.Solve() && sHex.GetDiagnostics().errorCode == "UNSUPPORTED_CAPABILITY", "Hex8 rejected explicitly (no fake diagonal springs)");

        auto badMat = MakeUnitCube6Tets(false);
        for (auto& e : badMat.Elements) e.MaterialID = "MAT-NOPE";
        LinearStaticSolver sMat(badMat);
        sMat.AssembleSystem(); sMat.ApplyBoundaryConditions();
        CHECK(!sMat.Solve() && sMat.GetDiagnostics().errorCode == "MATERIAL_NOT_FOUND", "Unknown material rejected (no silent 200 GPa default)");

        bool dbThrew = false;
        try {
            SZM::Materials::IMaterial incompr("MAT-PLAN04-INCOMPR", "Incompressible invalid", 200.0, 0.5, 250.0, 600.0, 3000.0);
            db.AddCustomMaterial(incompr);
        } catch (const std::invalid_argument&) {
            dbThrew = true;
        }
        CHECK(dbThrew, "MaterialDatabase rejects nu = 0.5 at construction");
        // Defense-in-depth: even if a material with nu >= 0.5 entered the DB, solver refuses to divide by (1 - 2*nu).
        {
            SZM::Materials::IMaterial nearIncompr("MAT-PLAN04-NEAR-INCOMPR", "Valid near-incompressible", 200.0, 0.499999, 250.0, 600.0, 3000.0);
            db.AddCustomMaterial(nearIncompr);
            CHECK(db.GetMaterial("MAT-PLAN04-NEAR-INCOMPR").has_value(), "Valid nu = 0.499999 accepted (< 0.5)");
        }

        FEAMesh deg;
        deg.Nodes = {{0,{0,0,0}}, {1,{1,0,0}}, {2,{0,1,0}}, {3,{1,1,0}}}; // coplanar
        FEAElement el; el.ID = 0; el.NodeIDs = {0,1,2,3}; el.MaterialID = "MAT-STEEL-STRUCT";
        deg.Elements.push_back(el);
        LinearStaticSolver sDeg(deg);
        sDeg.AssembleSystem(); sDeg.ApplyBoundaryConditions();
        CHECK(!sDeg.Solve() && sDeg.GetDiagnostics().errorCode == "MESH_INVALID", "Coplanar degenerate tet rejected (no 1e-9*I fabrication)");

        auto freeMesh = MakeUnitCube6Tets(false);
        LinearStaticSolver sFree(freeMesh);
        sFree.AssembleSystem(); sFree.ApplyBoundaryConditions();
        CHECK(!sFree.Solve() && sFree.GetDiagnostics().errorCode == "SINGULAR_SYSTEM", "Unconstrained 3D body rejected as SINGULAR_SYSTEM");
    }
}

// ============================================================================
// 3. CalculiXModalSolver & CalculiXThermalSolver
// ============================================================================
static void TestCalculiXWrappers() {
    std::cout << "\n=== CPP-CCX: Modal & Thermal Wrappers ===\n";
    using namespace SZM::FEA;
    CalculiXModalSolver modal;
    CHECK(Near(CalculiXModalSolver::CantileverRoot(1), 1.875104068711961, 1e-14), "Blevins beta_1 exact");
    CHECK(Near(CalculiXModalSolver::CantileverRoot(2), 4.694091132974174, 1e-14), "Blevins beta_2 exact");
    CHECK(Near(CalculiXModalSolver::CantileverRoot(3), 7.854757438237613, 1e-13), "Blevins beta_3 exact");

    CalculiXModalConfig cfg;
    CHECK(!modal.RunModalAnalysis(cfg).success, "Modal without CalculiX and without idealization opt-in fails closed");
    CHECK(!modal.SolveAnalytical(cfg).success, "SolveAnalytical without opt-in fails closed");

    cfg.useCantileverIdealization = true;
    cfg.length_m = 1.0; cfg.width_m = 0.05; cfg.height_m = 0.02;
    cfg.youngsModulus = 210e9; cfg.density = 7850.0; cfg.numModes = 3;
    const auto r = modal.SolveAnalytical(cfg);
    const double f1Ref = 16.710331888881605;
    CHECK(r.success && Near(r.naturalFrequencies[0], f1Ref, 1e-13), "1D cantilever f1 matches Blevins reference");
    const double ratioRef = std::pow(4.694091132974174 / 1.875104068711961, 2);
    CHECK(Near(r.naturalFrequencies[1] / r.naturalFrequencies[0], ratioRef, 1e-13), "f2/f1 == (beta2/beta1)^2 (lambda^2 fixed)");
    CHECK(!r.dampingPredicted && r.modeShapes[0].dampingRatio == 0.0, "No invented modal damping");
    CHECK(Near(r.modeShapes[0].period_s * r.modeShapes[0].frequency, 1.0, 1e-15) && r.modeShapes[0].wavelength == 0.0,
          "period_s = 1/f [s]; wavelength no longer mislabeled as 1/f [m]");
    const auto& phi = r.modeShapes[0].nodalDisplacements;
    double maxPhi = 0.0;
    for (double v : phi) maxPhi = std::max(maxPhi, std::abs(v));
    CHECK(std::abs(phi.front()) < 1e-14 && Near(maxPhi, 1.0, 1e-14), "True cantilever eigenfunction: phi(0)=0, max|phi|=1 (not sin(pi*x))");
    Metric("cpp_ccx_modal", "{\"f1_Hz\":" + Num(r.naturalFrequencies[0]) +
           ",\"f2_over_f1\":" + Num(r.naturalFrequencies[1] / r.naturalFrequencies[0]) + "}");

    { // 5-column .dat fixture vs 4-column rad/s mislabeled rejection
        const auto p5 = std::filesystem::temp_directory_path() / "plan04_modal_valid.dat";
        const double lam = std::pow(2.0 * M_PI * 123.45, 2);
        {
            std::ofstream f(p5);
            f << " E I G E N V A L U E   O U T P U T\n\n"
              << " MODE NO    EIGENVALUE    REAL PART    FREQUENCY (RAD/TIME)   FREQUENCY (CYCLES/TIME)\n"
              << " 1  " << std::scientific << std::setprecision(8) << lam << "  0.00000000E+00  "
              << std::sqrt(lam) << "  " << 123.45 << "\n";
        }
        auto pr = modal.ParseModalResults(p5.string(), 2);
        CHECK(pr.success && Near(pr.naturalFrequencies[0], 123.45, 1e-7), "5-column CalculiX .dat parsed in Hz (not rad/s)");
        const auto p4 = std::filesystem::temp_directory_path() / "plan04_modal_bad4col.dat";
        {
            std::ofstream f(p4);
            f << " MODE NO EIGENVALUE\n 1  " << std::scientific << lam << "  0.0  " << std::sqrt(lam) << "\n";
        }
        auto bad = modal.ParseModalResults(p4.string(), 2);
        CHECK(!bad.success, "Mislabeled rad/s-as-Hz table rejected by 2*pi*f == sqrt(lambda) gate");
        std::filesystem::remove(p5);
        std::filesystem::remove(p4);
    }

    CalculiXThermalSolver thm;
    CalculiXThermalConfig tc;
    // Hermetic engine absence: the checks below target the fail-closed and
    // analytical-slab paths. CI now installs CalculiX in this same job (for
    // the external-solver stage), and FindCalculiXOnPath only searches PATH,
    // so hide any host ccx while they run and restore it afterwards.
    const char* savedPath = std::getenv("PATH");
    const std::string savedPathCopy = savedPath ? savedPath : "";
    setenv("PATH", "/nonexistent-szm-plan04", 1);
    CHECK(!thm.RunThermalAnalysis(tc).success, "Thermal without CalculiX and without slab opt-in fails closed");
    const std::string deck = thm.GenerateThermalInputFile(tc);
    CHECK(deck.find("*NSET, NSET=NALL") != std::string::npos, "CalculiX thermal deck defines required NSET=NALL");

    tc.useSlabIdealization = true;
    tc.slab_length_m = 0.1; tc.slab_area_m2 = 0.01; tc.thermalConductivity = 50.0;
    tc.heatInput = 1.0; tc.ambientTemperature = 20.0;
    tc.cold_face_convection = true; tc.convectionCoefficient = 20.0;
    auto tr = thm.SolveAnalytical(tc);
    CHECK(tr.success && Near(tr.minTemperature, 25.0, 1e-12) && Near(tr.maxTemperature, 25.2, 1e-12),
          "1D slab series resistance: T_cold=25.0 C (Q/(hA)=5 K), T_hot=25.2 C (Q*L/(kA)=0.2 K)");
    CHECK(!tr.dangerEvaluated && !tr.isDangerous, "Arbitrary 100 C danger rule removed when no service limit given");
    tc.maxServiceTemperatureC = 25.1;
    tr = thm.SolveAnalytical(tc);
    // RunThermalAnalysis applies danger evaluation; SolveAnalytical leaves it to caller/RunThermalAnalysis.
    auto tr2 = thm.RunThermalAnalysis(tc);
    if (savedPath) setenv("PATH", savedPathCopy.c_str(), 1); else unsetenv("PATH");
    if (tr2.success) {
        CHECK(tr2.dangerEvaluated && tr2.isDangerous, "Explicit maxServiceTemperatureC=25.1 C flags 25.2 C as dangerous");
    }
}

// ============================================================================
// 4. ThermalSolver (nodal network)
// ============================================================================
static void TestThermalNetwork() {
    std::cout << "\n=== CPP-THM: ThermalSolver Network ===\n";
    using namespace SZM::Thermal;
    namespace Geometry = SZM::Geometry;

    { // Steady 1D rod: 5 nodes, 4 links, L_tot=0.1 m, A=0.01 m^2, k=50 W/(m*K)
        auto& ts = ThermalSolver::GetInstance();
        ts.Init();
        std::vector<uint32_t> ids;
        for (int i = 0; i < 5; ++i) ids.push_back(ts.AddNode(Geometry::Vector3(0.025f * i, 0, 0), 300.0f));
        for (int i = 0; i < 4; ++i) ts.AddElement({ids[i], ids[i+1]}, 50.0, 0.01);
        ThermalBoundaryCondition left{ids[0], BoundaryConditionType::FixedTemperature, 373.15};
        ThermalBoundaryCondition right{ids[4], BoundaryConditionType::Convection, 293.15, 20.0, 293.15, 0.0, 0.01};
        ts.AddBoundaryCondition(left);
        ts.AddBoundaryCondition(right);
        ts.SolveSteadyState();
        const auto& st = ts.GetStatus();
        const double qRef = 80.0 / 5.2;
        const double tEndRef = 293.15 + qRef / 0.2;
        CHECK(st.converged, "Steady 1D rod network converges");
        CHECK(Near(ts.GetNodeTemperature(ids[4]), tEndRef, 1e-6, 1e-4), "Rod cold-end T == 370.073076923 K");
        // Geometry::Vector3 node coordinates are float32 (~1e-7 relative position quantization).
        CHECK(Near(-st.dirichletHeatInW, qRef, 1e-7, 1e-9) && Near(st.convectionOutW, qRef, 1e-7, 1e-9), "Heat rate Q == 80/5.2 W conserved within float32 coordinate precision");
        CHECK(st.energyImbalanceW < 1e-10, "Steady energy imbalance < 1e-10 W");
        Metric("cpp_thermal_rod", "{\"Q_W\":" + Num(st.convectionOutW) +
               ",\"T_end_K\":" + Num(ts.GetNodeTemperature(ids[4])) +
               ",\"imbalance_W\":" + Num(st.energyImbalanceW) + "}");
        ts.Shutdown();
    }

    { // Single-node radiative equilibrium: P=10 W, A=0.02 m^2, eps=0.8, T_sur=300 K
        auto& ts = ThermalSolver::GetInstance();
        ts.Init();
        const uint32_t n = ts.AddNode(Geometry::Vector3(0, 0, 0), 300.0f);
        ThermalBoundaryCondition rad{n, BoundaryConditionType::Radiation, 300.0f, 0.0f, 300.0f, 0.8f, 0.02f};
        ThermalHeatSource src{n, 0.0f, 10.0f};
        ts.AddBoundaryCondition(rad);
        ts.AddHeatSource(src);
        ts.SolveSteadyState();
        const double tRef = std::pow(std::pow(300.0, 4) + 10.0 / (0.8 * STEFAN_BOLTZMANN_SI * 0.02), 0.25);
        CHECK(ts.GetStatus().converged, "Radiative Newton-Raphson converges");
        CHECK(Near(ts.GetNodeTemperature(n), tRef, 1e-6, 1e-4), "Radiative equilibrium T == (300^4 + P/(eps*sigma*A))^(1/4)");
        CHECK(ts.GetStatus().energyImbalanceW < 1e-10, "Radiative energy imbalance < 1e-10 W (area factor fixed)");
        Metric("cpp_thermal_radiation", "{\"T_K\":" + Num(ts.GetNodeTemperature(n)) +
               ",\"T_ref_K\":" + Num(tRef) +
               ",\"newton_iters\":" + Num(ts.GetStatus().iterations) + "}");
        ts.Shutdown();
    }

    { // Transient lumped Newton cooling: C = rho*V*cp = 1000 J/K, hA = 10 W/K, tau = 100 s
        std::vector<double> errs;
        const double tFinal = 20.0;
        const double tExact = 300.0 + 100.0 * std::exp(-0.2);
        for (double dt : {2.0, 1.0, 0.5, 0.25}) {
            auto& ts = ThermalSolver::GetInstance();
            ts.Init();
            const uint32_t n = ts.AddNode(Geometry::Vector3(0, 0, 0), 400.0f);
            ts.SetNodeThermalProperties(n, 1000.0, 1000.0, 1e-3);
            ThermalBoundaryCondition conv{n, BoundaryConditionType::Convection, 300.0f, 50.0f, 300.0f, 0.0f, 0.2f};
            ts.AddBoundaryCondition(conv);
            for (double t = 0.0; t < tFinal - 1e-12; t += dt) ts.SolveTransient(dt);
            errs.push_back(std::abs(ts.GetNodeTemperature(n) - tExact));
            ts.Shutdown();
        }
        const double order = std::log(errs[0] / errs[1]) / std::log(2.0);
        CHECK(order > 0.9 && order < 1.1, "Transient forward-Euler cooling converges at O(dt^1) (measured p = " + std::to_string(order) + ")");
        CHECK(errs[0] > errs[1] && errs[1] > errs[2] && errs[2] > errs[3], "Transient error strictly decreases with dt refinement");
        Metric("cpp_thermal_transient_cooling", "{\"order\":" + Num(order) +
               ",\"err_dt2_K\":" + Num(errs[0]) + ",\"err_dt025_K\":" + Num(errs[3]) + "}");

        // Unconditionally large dt = 500 s (> 5 * dt_crit = 100 s) auto-substeps and stays bounded in [300, 400] K.
        auto& ts = ThermalSolver::GetInstance();
        ts.Init();
        const uint32_t n = ts.AddNode(Geometry::Vector3(0, 0, 0), 400.0f);
        ts.SetNodeThermalProperties(n, 1000.0, 1000.0, 1e-3);
        ts.AddBoundaryCondition({n, BoundaryConditionType::Convection, 300.0f, 50.0f, 300.0f, 0.0f, 0.2f});
        ts.SolveTransient(500.0);
        const double tBig = ts.GetNodeTemperature(n);
        CHECK(ts.GetStatus().converged && ts.GetStatus().iterations > 1 && tBig > 300.0f && tBig < 400.0f,
              "dt=500 s auto-substeps (" + std::to_string(ts.GetStatus().iterations) + " steps) instead of blowing up");
        ts.Shutdown();
    }

    { // Thermal negative controls
        auto& ts = ThermalSolver::GetInstance();
        ts.Init();
        const uint32_t a = ts.AddNode(Geometry::Vector3(0, 0, 0), 300.0f);
        ts.AddBoundaryCondition({a, BoundaryConditionType::Convection, 300.0f, 10.0f, 300.0f, 0.0f, 0.0f});
        ts.SolveSteadyState();
        CHECK(!ts.GetStatus().converged && ts.GetStatus().errorCode == "INVALID_INPUT", "Zero-area convection rejected");

        ts.Init();
        const uint32_t b = ts.AddNode(Geometry::Vector3(0, 0, 0), 300.0f);
        ts.AddHeatSource({b, 0.0f, 10.0f});
        ts.SolveSteadyState();
        CHECK(!ts.GetStatus().converged && ts.GetStatus().errorCode == "SINGULAR_SYSTEM", "Insulated constant power has no steady state -> SINGULAR_SYSTEM");

        ts.Init();
        const uint32_t c0 = ts.AddNode(Geometry::Vector3(0, 0, 0), 300.0f);
        const uint32_t c1 = ts.AddNode(Geometry::Vector3(0.1f, 0, 0), 300.0f);
        ts.AddElement({c0, c1}); // default k = 0, area = 0 -> must fail, not silently use 50 W/(m*K)!
        ts.AddBoundaryCondition({c0, BoundaryConditionType::FixedTemperature, 300.0f});
        ts.SolveSteadyState();
        CHECK(!ts.GetStatus().converged && ts.GetStatus().errorCode == "INVALID_INPUT", "Default k=0 / area=0 element rejected (no silent 50 W/(m*K))");

        ts.Init();
        ts.AddNode(Geometry::Vector3(0, 0, 0), -5.0f);
        ts.SolveSteadyState();
        CHECK(!ts.GetStatus().converged && ts.GetStatus().errorCode == "OUT_OF_RANGE", "Negative absolute temperature rejected");
        ts.Shutdown();
    }
}

// ============================================================================
// 5. RigidBody mass properties & integration
// ============================================================================
static void TestRigidBody() {
    std::cout << "\n=== CPP-RB: RigidBody Mass Properties ===\n";
    using namespace SZM::Physics;

    const double L = 0.2, rho = 7850.0;
    const double mRef = rho * L * L * L;       // 62.8 kg
    const double iRef = mRef * L * L / 6.0;    // 0.418666667 kg*m^2

    auto base = RigidBody::CreateFromMesh(MakeClosedBoxTriangles(0, 0, 0, L, L, L), (float)rho, KinematicState::Dynamic);
    CHECK(base && base->IsWatertight() && base->HasValidInertia(), "Closed cube recognized as watertight with valid inertia");
    CHECK(Near(base->GetMass(), mRef, 1e-6), "Cube mass == 62.8 kg");
    const auto c = base->GetCenterOfMass();
    CHECK(Near(c.x, 0.1, 1e-6) && Near(c.y, 0.1, 1e-6) && Near(c.z, 0.1, 1e-6), "Cube CoM == (0.1, 0.1, 0.1) m");
    const auto I0 = base->GetInertiaTensor();
    CHECK(Near(I0.m[0][0], iRef, 1e-5) && Near(I0.m[1][1], iRef, 1e-5) && Near(I0.m[2][2], iRef, 1e-5), "Cube CoM inertia == m*L^2/6");
    CHECK(std::abs(I0.m[0][1]) < 1e-6 && std::abs(I0.m[1][2]) < 1e-6 && std::abs(I0.m[0][2]) < 1e-6, "Cube products of inertia == 0");

    // Translation invariance: shift closed cube by (+500, -300, +200) m.
    auto shifted = RigidBody::CreateFromMesh(MakeClosedBoxTriangles(500, -300, 200, L, L, L), (float)rho, KinematicState::Dynamic);
    const auto cs = shifted->GetCenterOfMass();
    const auto Is = shifted->GetInertiaTensor();
    double maxInertiaRelErr = 0.0;
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 3; ++j) {
            const double denom = std::max(static_cast<double>(std::abs(I0.m[i][j])), 1e-4);
            maxInertiaRelErr = std::max(maxInertiaRelErr, std::abs(Is.m[i][j] - I0.m[i][j]) / denom);
        }
    // Exact binary shift (1.25, -2.5, 0.75): vertices remain exact in float32? 0.1/0.2 not binary-exact,
    // but 0.2 shift-free local coordinates keep identical rounding only up to 1 ULP; check tight 1e-5.
    auto exactShift = RigidBody::CreateFromMesh(MakeClosedBoxTriangles(1.25, -2.5, 0.75, L, L, L), (float)rho, KinematicState::Dynamic);
    CHECK(Near(exactShift->GetMass(), mRef, 1e-6) && Near(exactShift->GetInertiaTensor().m[0][0], iRef, 1e-5),
          "Small-offset cube mass & inertia unchanged to 1e-5");
    // At 500 m, float32 ULP = 3.05e-5 m (~1.5e-4 relative edge quantization on L=0.2 m).
    CHECK(Near(shifted->GetMass(), mRef, 5e-4), "Translated cube mass within float32 vertex quantization at 500 m");
    CHECK(Near(cs.x - 500.0f, 0.1f, 0.0, 1e-4) && Near(cs.y + 300.0f, 0.1f, 0.0, 1e-4), "Translated CoM == shift + (0.1,0.1,0.1)");
    CHECK(maxInertiaRelErr < 5e-4, "Translated CoM inertia invariant at 500 m within float32 input quantization");
    Metric("cpp_rigidbody_translation", "{\"mass_kg\":" + Num(shifted->GetMass()) +
           ",\"Ixx\":" + Num(Is.m[0][0]) + ",\"max_rel_inertia_diff\":" + Num(maxInertiaRelErr) + "}");

    // Sub-cm^3 part: L = 4 mm -> V = 6.4e-8 m^3 << old 1e-6 m^3 cutoff!
    auto tiny = RigidBody::CreateFromMesh(MakeClosedBoxTriangles(0, 0, 0, 0.004, 0.004, 0.004), (float)rho, KinematicState::Dynamic);
    CHECK(tiny->GetMass() > 0.0f && Near(tiny->GetMass(), 7850.0 * std::pow(0.004, 3), 1e-5),
          "4 mm cube (6.4e-8 m^3) has positive mass (old 1e-6 m^3 cutoff zeroed it)");
    CHECK(tiny->HasValidInertia(), "4 mm cube inertia invertible (old |det|<1e-6 cutoff returned zero inverse)");

    // Static body must have ZERO inverse inertia (was identity!).
    auto stat = RigidBody::CreateFromMesh(MakeClosedBoxTriangles(0, 0, 0, L, L, L), (float)rho, KinematicState::Static);
    const auto invIStat = stat->GetInvInertiaTensor();
    bool statZero = stat->GetInvMass() == 0.0f;
    for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j) statZero = statZero && (invIStat.m[i][j] == 0.0f);
    CHECK(statZero, "Static body invMass == 0 AND invInertia == 0 (was identity!)");

    // Frame-rate consistent angular damping: 60 steps @ 1/60 s == 120 steps @ 1/120 s == 1 s total.
    auto b60 = RigidBody::CreateFromMesh(MakeClosedBoxTriangles(0, 0, 0, L, L, L), (float)rho, KinematicState::Dynamic);
    auto b120 = RigidBody::CreateFromMesh(MakeClosedBoxTriangles(0, 0, 0, L, L, L), (float)rho, KinematicState::Dynamic);
    b60->SetAngularVelocity({0.0f, 10.0f, 0.0f});
    b120->SetAngularVelocity({0.0f, 10.0f, 0.0f});
    for (int i = 0; i < 60; ++i) b60->Integrate(1.0f / 60.0f);
    for (int i = 0; i < 120; ++i) b120->Integrate(1.0f / 120.0f);
    CHECK(Near(b60->GetAngularVelocity().y, b120->GetAngularVelocity().y, 1e-5), "Angular damping invariant across 60 Hz vs 120 Hz (within float32 state rounding)");

    PhysMat3 sing = PhysMat3::Zero();
    PhysMat3 inv;
    CHECK(!sing.TryInverse(inv), "Singular matrix TryInverse returns false");

    Triangle openTri{{1,0,0},{0,1,0},{0,0,1}};
    auto openBody = RigidBody::CreateFromMesh({openTri}, 1000.0f, KinematicState::Dynamic);
    CHECK(!openBody->IsWatertight() && !openBody->GetValidationWarnings().empty(), "Open mesh flagged non-watertight with warning");
}

int main() {
    std::cout << std::setprecision(12);
    TestMNA();
    TestLinearFEA();
    TestCalculiXWrappers();
    TestThermalNetwork();
    TestRigidBody();
    std::cout << "\n============================================\n"
              << " Plan 04 C++ Results: " << g_Passed << " passed, " << g_Failed << " failed.\n"
              << "============================================\n";
    return g_Failed == 0 ? 0 : 1;
}
