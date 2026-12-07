#include "CouplingManager.hpp"
#include "SimulationComponent.hpp"
#include "../Materials/MaterialDatabase.hpp"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <mutex>
#include <unordered_map>

namespace SZM {

namespace {
std::mutex s_CouplingMutex;
std::unordered_map<const CouplingManager*, std::unordered_map<SimulationComponent*, float>>
    s_ThermalContributions;
} // namespace

void CouplingManager::Initialize() {
    std::cout << "[CouplingManager] Initialized.\n";
}

void CouplingManager::Shutdown() {
    {
        std::lock_guard<std::mutex> lock(s_CouplingMutex);
        m_CoupledComponents.clear();
        s_ThermalContributions.erase(this);
    }
    std::cout << "[CouplingManager] Shutdown.\n";
}

void CouplingManager::RegisterComponent(SimulationComponent* comp) {
    if (!comp) return;
    std::lock_guard<std::mutex> lock(s_CouplingMutex);
    auto it = std::find(m_CoupledComponents.begin(), m_CoupledComponents.end(), comp);
    if (it == m_CoupledComponents.end()) {
        m_CoupledComponents.push_back(comp);
    }
}

void CouplingManager::UnregisterComponent(SimulationComponent* comp) {
    if (!comp) return;
    std::lock_guard<std::mutex> lock(s_CouplingMutex);
    std::erase(m_CoupledComponents, comp);
    auto it = s_ThermalContributions.find(this);
    if (it != s_ThermalContributions.end()) {
        it->second.erase(comp);
    }
}

void CouplingManager::ClearComponents() {
    std::lock_guard<std::mutex> lock(s_CouplingMutex);
    m_CoupledComponents.clear();
    s_ThermalContributions.erase(this);
}

void CouplingManager::PreStepCoupling(double dt) {
    // Before solvers run, map data between them.
    // e.g. Thermal expansion loads mapped to FEA mechanical solver.
    TransferThermalToMechanical(dt);
}

void CouplingManager::PostStepCoupling(double dt) {
    // After solvers run, map data back.
    // e.g. Fluid convection/heat transfer applied to thermal boundaries.
    TransferFluidToThermal(dt);
}

void CouplingManager::TransferThermalToMechanical(double /*dt*/) {
    std::lock_guard<std::mutex> lock(s_CouplingMutex);
    auto& contributions = s_ThermalContributions[this];
    const auto& matDb = Materials::MaterialDatabase::GetInstance();
    constexpr double kReferenceTempK = 293.15;

    for (auto* comp : m_CoupledComponents) {
        if (!comp || !std::isfinite(comp->temperature) || !std::isfinite(comp->youngsModulus)) {
            continue;
        }

        // Constrained axial thermal stress: sigma_th = E * alpha * |deltaT|,
        // computed only when both E and material CTE alpha are physically defined.
        double alpha = 0.0;
        double E = static_cast<double>(comp->youngsModulus);
        if (!comp->materialId.empty()) {
            if (const auto mat = matDb.GetMaterial(comp->materialId); mat.has_value()) {
                if (mat->thermalExpansion > 0.0 && std::isfinite(mat->thermalExpansion)) {
                    alpha = mat->thermalExpansion;
                }
                if (E <= 0.0 && mat->youngsModulus > 0.0 && std::isfinite(mat->youngsModulus)) {
                    E = mat->youngsModulus * 1e9;
                }
            }
        }

        const double deltaT = comp->temperature - kReferenceTempK;
        float newThermal = 0.0f;
        if (E > 0.0 && alpha > 0.0 && std::abs(deltaT) > 1e-3) {
            const double thermalStress = E * alpha * std::abs(deltaT);
            if (std::isfinite(thermalStress)) {
                newThermal = static_cast<float>(thermalStress);
            }
        }

        float prevThermal = 0.0f;
        if (auto it = contributions.find(comp); it != contributions.end()) {
            prevThermal = it->second;
        }
        // Remove previous frame's thermal offset before applying the current step's offset
        comp->stress = std::max(0.0f, comp->stress - prevThermal) + newThermal;
        if (newThermal > 0.0f) {
            contributions[comp] = newThermal;
        } else {
            contributions.erase(comp);
        }
    }
}

void CouplingManager::TransferFluidToThermal(double dt) {
    if (dt <= 0.0 || !std::isfinite(dt)) {
        return;
    }
    std::lock_guard<std::mutex> lock(s_CouplingMutex);
    // Natural convection relaxation toward ambient when no external heat input is active.
    constexpr double h = 10.0;       // Natural convection coefficient [W/(m^2*K)]
    constexpr double T_env = 293.15; // Ambient temperature [K]
    constexpr double Cp = 500.0;     // Reference specific heat [J/(kg*K)]

    for (auto* comp : m_CoupledComponents) {
        if (!comp || !std::isfinite(comp->temperature)) continue;
        if (comp->heatInput < 1e-3f && comp->temperature > static_cast<float>(T_env)) {
            const double area = static_cast<double>(comp->area);
            const double thickness = static_cast<double>(comp->thickness);
            const double density = static_cast<double>(comp->density);
            const double mass = density * area * thickness;

            if (area > 0.0 && mass > 0.0 && std::isfinite(mass)) {
                const double Q_conv = h * area * (comp->temperature - T_env);
                const double rawDeltaT = -(Q_conv / (mass * Cp)) * dt;
                // Clamp cooling so large dt cannot overshoot below ambient temperature.
                const double clampedDeltaT = std::max(T_env - static_cast<double>(comp->temperature), rawDeltaT);
                comp->temperature = static_cast<float>(static_cast<double>(comp->temperature) + clampedDeltaT);
            }
        }
    }
}

} // namespace SZM
