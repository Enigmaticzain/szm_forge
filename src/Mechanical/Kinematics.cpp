#include "Mechanical/Kinematics.hpp"

#include <cmath>
#include <sstream>

namespace SZM::Mechanical {

namespace {

constexpr double kTiny = 1e-12;

std::string FormatNumber(double value, int precision = 6) {
    std::ostringstream out;
    out.setf(std::ios::fixed);
    out.precision(precision);
    out << value;
    return out.str();
}

}  // namespace

std::string ToString(MeshType type) {
    switch (type) {
        case MeshType::External: return "external";
        case MeshType::Internal: return "internal";
    }
    return "external";
}

MeshEfficiency MeshEfficiency::Unavailable(const std::string& why) {
    MeshEfficiency out;
    out.available = false;
    out.basis = why;
    return out;
}

bool MeshEfficiency::IsUsable() const {
    return available && value > 0.0 && value <= 1.0 && std::isfinite(value);
}

int DirectionSign(const std::vector<MeshType>& meshes) {
    int sign = 1;
    for (const MeshType mesh : meshes) {
        // External mesh reverses the direction, internal preserves it.
        if (mesh == MeshType::External) sign = -sign;
    }
    return sign;
}

TrainResult EvaluateGearTrain(const std::vector<GearStage>& stages) {
    TrainResult result;

    if (stages.size() < 2) {
        result.error = "a train needs at least two gears to form a mesh";
        return result;
    }
    for (std::size_t i = 0; i < stages.size(); ++i) {
        if (!stages[i].IsValid()) {
            result.error = "stage " + std::to_string(i) + " has an invalid tooth count (" +
                           std::to_string(stages[i].teeth) + "); teeth must be >= 3";
            return result;
        }
    }

    result.stageCount = static_cast<int>(stages.size()) - 1;

    double ratio = 1.0;
    int sign = 1;
    double efficiency = 1.0;
    bool efficiencyComplete = true;
    std::ostringstream chain;
    std::vector<MeshType> meshes;

    // omega_driven / omega_driver = z_driver / z_driven. A 48-tooth driver
    // turning a 24-tooth gear speeds it up 2x (ratio 2.0, reduction 0.5); a
    // 12-tooth driver turning a 24-tooth gear halves it (ratio 0.5).
    chain << "z" << stages.front().teeth;
    for (std::size_t i = 1; i < stages.size(); ++i) {
        const GearStage& driver = stages[i - 1];
        const GearStage& driven = stages[i];

        const double meshRatio = static_cast<double>(driver.teeth) / static_cast<double>(driven.teeth);
        if (!std::isfinite(meshRatio) || std::abs(meshRatio) < kTiny) {
            result.error = "stage " + std::to_string(i) + " produces a non-finite ratio";
            return result;
        }
        ratio *= meshRatio;

        if (driven.mesh == MeshType::External) sign = -sign;
        meshes.push_back(driven.mesh);

        chain << " (" << ToString(driven.mesh) << ") -> z" << driven.teeth;

        if (driven.efficiency.IsUsable()) {
            efficiency *= driven.efficiency.value;
        } else {
            efficiencyComplete = false;
            if (!driven.efficiency.basis.empty()) {
                result.notes.push_back("stage " + std::to_string(i) +
                                       " efficiency unavailable: " + driven.efficiency.basis);
            } else {
                result.notes.push_back("stage " + std::to_string(i) +
                                       " efficiency not supplied; efficiency chain incomplete");
            }
        }
    }

    result.valid = true;
    result.idealRatio = ratio;
    result.signedRatio = sign * ratio;
    result.efficiencyComplete = efficiencyComplete;
    result.overallEfficiency = efficiencyComplete ? efficiency : 0.0;

    result.torqueRatioIdeal = 1.0 / ratio;
    if (efficiencyComplete && efficiency > 0.0) {
        result.torqueRatioWithEfficiency = 1.0 / (ratio * efficiency);
    } else {
        result.torqueRatioWithEfficiency = 0.0;
        result.notes.push_back(
            "torque with efficiency not reported: at least one mesh efficiency is missing");
    }

    chain << " | sign " << (sign > 0 ? "+1" : "-1") << " | eta ";
    if (efficiencyComplete) {
        chain << FormatNumber(efficiency, 4);
    } else {
        chain << "incomplete";
    }
    result.chain = chain.str();

    if (std::abs(ratio - 1.0) < kTiny) {
        result.notes.push_back("train ratio is exactly 1 (equal tooth counts)");
    }
    return result;
}

double ReductionRatio(double idealRatio) {
    if (!std::isfinite(idealRatio) || std::abs(idealRatio) < kTiny) return 0.0;
    return 1.0 / idealRatio;
}

TrainResult EvaluateTwoStageReduction(int teethA, int teethB, int teethC, int teethD) {
    // Two meshes on two shafts: A -> B (input to intermediate), then C -> D
    // (intermediate to output), with B and C rigidly on the intermediate shaft.
    // Feeding four gears through EvaluateGearTrain directly would create a
    // spurious B -> C mesh, so the intermediate shaft is modelled by composing
    // the two stage ratios explicitly.
    TrainResult result = EvaluateGearTrain({GearStage{"A", teethA, MeshType::External,
                                                      MeshEfficiency::Unavailable("n/a")},
                                            GearStage{"B", teethB, MeshType::External,
                                                      MeshEfficiency::Unavailable("n/a")}});
    if (!result.valid) return result;

    const TrainResult second = EvaluateGearTrain(
        {GearStage{"C", teethC, MeshType::External, MeshEfficiency::Unavailable("n/a")},
         GearStage{"D", teethD, MeshType::External, MeshEfficiency::Unavailable("n/a")}});
    if (!second.valid) return second;

    result.idealRatio = result.idealRatio * second.idealRatio;
    result.signedRatio = result.signedRatio * second.signedRatio;
    result.stageCount = 2;
    result.torqueRatioIdeal = 1.0 / result.idealRatio;
    result.overallEfficiency = 0.0;
    result.torqueRatioWithEfficiency = 0.0;
    result.efficiencyComplete = false;
    result.chain = "A" + std::to_string(teethA) + " -> B" + std::to_string(teethB) +
                   " || C" + std::to_string(teethC) + " -> D" + std::to_string(teethD) +
                   " | sign " + (result.signedRatio < 0 ? "-1" : "+1") + " | eta incomplete";
    return result;
}

double BeltRatio(double driverPitchDiameter, double drivenPitchDiameter) {
    if (!std::isfinite(driverPitchDiameter) || !std::isfinite(drivenPitchDiameter)) return 0.0;
    if (driverPitchDiameter <= kTiny || drivenPitchDiameter <= kTiny) return 0.0;
    // omega_out / omega_in = d_driver / d_driven. Explicitly assumes no slip and
    // no pitch-line velocity loss; that assumption is the caller's to accept.
    return driverPitchDiameter / drivenPitchDiameter;
}

}  // namespace SZM::Mechanical
