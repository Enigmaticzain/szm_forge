#include "Mechanical/Bom.hpp"

#include <algorithm>
#include <cmath>
#include <map>

#include "Mechanical/Library.hpp"

namespace SZM::Mechanical {

namespace {

constexpr double kTiny = 1e-15;

/// Rank provenance by trust: Catalogue is strongest, Unavailable weakest.
int ProvenanceRank(Provenance provenance) {
    switch (provenance) {
        case Provenance::Catalogue: return 3;
        case Provenance::Derived: return 2;
        case Provenance::Estimated: return 1;
        case Provenance::Unavailable: return 0;
    }
    return 0;
}

Provenance Weakest(Provenance a, Provenance b) {
    return ProvenanceRank(a) <= ProvenanceRank(b) ? a : b;
}

/// Row-major 3x3 multiply: out = a * b.
std::array<double, 9> Multiply3(const std::array<double, 9>& a, const std::array<double, 9>& b) {
    std::array<double, 9> out{};
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            double sum = 0.0;
            for (int k = 0; k < 3; ++k) sum += a[row * 3 + k] * b[k * 3 + col];
            out[row * 3 + col] = sum;
        }
    }
    return out;
}

std::array<double, 9> Transpose3(const std::array<double, 9>& a) {
    return {a[0], a[3], a[6], a[1], a[4], a[7], a[2], a[5], a[8]};
}

/// Expand the packed (Ixx Iyy Izz Ixy Iyz Ixz) form into a full matrix.
std::array<double, 9> UnpackTensor(const std::array<double, 6>& inertia) {
    return {inertia[0], inertia[3], inertia[5],
            inertia[3], inertia[1], inertia[4],
            inertia[5], inertia[4], inertia[2]};
}

std::array<double, 6> PackTensor(const std::array<double, 9>& m) {
    return {m[0], m[4], m[8], m[1], m[5], m[2]};
}

}  // namespace

std::array<double, 6> TransportInertia(const std::array<double, 6>& inertia, double mass,
                                       const Transform3& referenceRotation, const Vec3& fromPoint,
                                       const Vec3& toPoint) {
    const std::array<double, 9> full = UnpackTensor(inertia);

    std::array<double, 9> rotation{};
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            rotation[row * 3 + col] = referenceRotation.rotation[row * 3 + col];
        }
    }

    // Rotate: I' = R I R^T
    std::array<double, 9> rotated = Multiply3(Multiply3(rotation, full), Transpose3(rotation));

    // Parallel axis: I'' = I' + m (|d|^2 E - d d^T)
    const Vec3 d = toPoint - fromPoint;
    const double d2 = d.Dot(d);
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            const double delta = (row == col) ? 1.0 : 0.0;
            const double component = row == 0 ? (col == 0 ? d.x : (col == 1 ? d.y : d.z))
                                    : row == 1 ? (col == 0 ? d.x : (col == 1 ? d.y : d.z))
                                               : (col == 0 ? d.x : (col == 1 ? d.y : d.z));
            rotated[row * 3 + col] += mass * (d2 * delta - component * component);
        }
    }
    return PackTensor(rotated);
}

std::array<double, 3> PrincipalMoments(const std::array<double, 6>& inertia) {
    // Closed-form symmetric 3x3 eigenvalues are error-prone; use a small
    // Jacobi iteration, which is exact to machine precision in a handful of
    // sweeps for a 3x3 symmetric matrix and needs no dependency.
    std::array<double, 9> a = UnpackTensor(inertia);
    for (int sweep = 0; sweep < 64; ++sweep) {
        // Largest off-diagonal magnitude.
        int p = 0;
        int q = 1;
        double maxOff = std::abs(a[1]);
        if (std::abs(a[2]) > maxOff) { maxOff = std::abs(a[2]); p = 0; q = 2; }
        if (std::abs(a[5]) > maxOff) { maxOff = std::abs(a[5]); p = 1; q = 2; }
        if (maxOff < 1e-18) break;

        const double app = a[p * 3 + p];
        const double aqq = a[q * 3 + q];
        const double apq = a[p * 3 + q];
        const double theta = 0.5 * (aqq - app) / apq;
        const double t = (theta >= 0.0 ? 1.0 : -1.0) /
                         (std::abs(theta) + std::sqrt(theta * theta + 1.0));
        const double c = 1.0 / std::sqrt(t * t + 1.0);
        const double s = t * c;

        // Apply the Givens rotation from both sides.
        std::array<double, 9> next = a;
        for (int k = 0; k < 3; ++k) {
            next[k * 3 + p] = c * a[k * 3 + p] - s * a[k * 3 + q];
            next[k * 3 + q] = s * a[k * 3 + p] + c * a[k * 3 + q];
        }
        std::array<double, 9> final = next;
        for (int k = 0; k < 3; ++k) {
            final[p * 3 + k] = c * next[p * 3 + k] - s * next[q * 3 + k];
            final[q * 3 + k] = s * next[p * 3 + k] + c * next[q * 3 + k];
        }
        final[p * 3 + q] = 0.0;
        final[q * 3 + p] = 0.0;
        a = final;
    }

    std::array<double, 3> values = {a[0], a[4], a[8]};
    std::sort(values.begin(), values.end());
    return values;
}

double TensorDeterminant(const std::array<double, 6>& inertia) {
    return inertia[0] * (inertia[1] * inertia[2] - inertia[4] * inertia[4]) -
           inertia[3] * (inertia[3] * inertia[2] - inertia[4] * inertia[5]) +
           inertia[5] * (inertia[3] * inertia[4] - inertia[1] * inertia[5]);
}

BomResult BuildBom(const std::vector<AssemblyOccurrence>& occurrences) {
    BomResult result;

    // 1. Resolve every occurrence first: an unresolvable part invalidates the
    //    whole BOM rather than silently dropping a line.
    struct Resolved {
        const PartDefinition* part = nullptr;
        const AssemblyOccurrence* occurrence = nullptr;
    };
    std::vector<Resolved> resolved;
    for (const auto& occurrence : occurrences) {
        if (occurrence.quantity <= 0) {
            result.error = "occurrence '" + occurrence.instanceName +
                           "' has a non-positive quantity; refusing to guess";
            return result;
        }
        const PartDefinition* part = FindPart(occurrence.partId);
        if (part == nullptr) {
            result.error = "occurrence '" + occurrence.instanceName + "' references unknown part '" +
                           occurrence.partId + "'";
            return result;
        }
        resolved.push_back(Resolved{part, &occurrence});
    }
    if (resolved.empty()) {
        result.valid = true;
        result.totals.notes.push_back("assembly is empty");
        return result;
    }

    // 2. Aggregate per part id, using an ordered map for stable output.
    std::map<std::string, BomLine> lines;
    for (const auto& entry : resolved) {
        const PartDefinition& part = *entry.part;
        const AssemblyOccurrence& occurrence = *entry.occurrence;

        BomLine& line = lines[part.partId];
        if (line.partId.empty()) {
            line.partId = part.partId;
            line.name = part.name;
            line.category = part.category;
            line.standard = part.standard;
            line.sourceKey = part.sourceKey;
            line.massAvailable = part.mass.has_value();
            if (part.mass.has_value()) {
                line.unitMassKg = part.mass->massKg;
                line.massProvenance = part.mass->provenance;
                line.massMethod = part.mass->method;
                line.inertiaAvailable = part.mass->provenance != Provenance::Unavailable;
                line.unitInertia = part.mass->inertia;
                line.inertiaMethod = part.mass->method;
            }
        }
        line.quantity += occurrence.quantity;
        line.instances.push_back(occurrence.instanceName);
        if (!occurrence.materialOverride.empty()) {
            line.notes.push_back("material override on '" + occurrence.instanceName + "': " +
                                 occurrence.materialOverride +
                                 " (not applied to mass; no density model in this batch)");
        }
    }

    // 3. Totals: mass, first moment, and transported inertia.
    double totalMass = 0.0;
    double momentX = 0.0;
    double momentY = 0.0;
    double momentZ = 0.0;
    bool massComplete = true;
    bool inertiaComplete = true;
    Provenance massProvenance = Provenance::Catalogue;
    int unavailableMassCount = 0;
    int occurrenceCount = 0;

    for (auto& [partId, line] : lines) {
        (void)partId;
        line.totalMassKg = line.massAvailable ? line.unitMassKg * line.quantity : 0.0;
        occurrenceCount += line.quantity;

        if (!line.massAvailable) {
            massComplete = false;
            inertiaComplete = false;
            unavailableMassCount += line.quantity;
            result.totals.notes.push_back("part '" + line.partId +
                                          "' has no mass property; excluded from totals");
            continue;
        }
        massProvenance = Weakest(massProvenance, line.massProvenance);
        if (!line.inertiaAvailable) inertiaComplete = false;
    }

    // Per-occurrence accumulation (quantity expands to distinct placements).
    std::map<std::string, std::vector<const AssemblyOccurrence*>> byPart;
    for (const auto& entry : resolved) byPart[entry.part->partId].push_back(entry.occurrence);

    struct InertiaContribution {
        std::array<double, 6> tensor{};
        double mass = 0.0;
        Vec3 centre;
    };
    std::vector<InertiaContribution> contributions;

    for (const auto& [partId, occurrences] : byPart) {
        const PartDefinition* part = FindPart(partId);
        if (part == nullptr || !part->mass.has_value()) continue;
        const MassProperty& mass = *part->mass;
        for (const AssemblyOccurrence* occurrence : occurrences) {
            for (int copy = 0; copy < occurrence->quantity; ++copy) {
                (void)copy;
                const Vec3 worldCentre = occurrence->placement.Apply(mass.centerOfMass);
                const double m = mass.massKg;
                totalMass += m;
                momentX += worldCentre.x * m;
                momentY += worldCentre.y * m;
                momentZ += worldCentre.z * m;

                if (mass.provenance != Provenance::Unavailable) {
                    // Rotate the local tensor into the assembly frame and move it
                    // to the assembly origin for now; the shift to the final COM
                    // is applied in a second pass below (needs the COM).
                    const std::array<double, 6> rotated =
                        TransportInertia(mass.inertia, m, occurrence->placement, mass.centerOfMass,
                                         occurrence->placement.Apply(mass.centerOfMass));
                    contributions.push_back(InertiaContribution{rotated, m, worldCentre});
                }
            }
        }
    }

    result.totals.occurrenceCount = occurrenceCount;
    result.totals.lineCount = static_cast<int>(lines.size());
    result.totals.unavailableMassCount = unavailableMassCount;
    result.totals.massComplete = massComplete;
    result.totals.totalMassKg = totalMass;
    result.totals.massProvenance = massComplete ? massProvenance : Provenance::Unavailable;

    Vec3 centreOfMass{0.0, 0.0, 0.0};
    if (totalMass > kTiny) {
        centreOfMass = {momentX / totalMass, momentY / totalMass, momentZ / totalMass};
        result.totals.centreOfMassValid = true;
        result.totals.centreOfMass = centreOfMass;
    } else if (massComplete) {
        result.totals.notes.push_back("total mass is zero; centre of mass undefined");
    }

    // 4. Aggregate inertia about the assembly centre of mass.
    std::array<double, 6> aggregate{};
    if (inertiaComplete && result.totals.centreOfMassValid) {
        for (const auto& contribution : contributions) {
            // Shift each part's tensor from its own COM to the assembly COM.
            const std::array<double, 6> shifted = TransportInertia(
                contribution.tensor, contribution.mass, Transform3::Identity(), contribution.centre,
                centreOfMass);
            for (std::size_t i = 0; i < 6; ++i) aggregate[i] += shifted[i];
        }
        result.totals.inertiaComplete = true;
        result.totals.inertia = aggregate;
        result.totals.inertiaProvenance = massProvenance;
        result.totals.inertiaMethod =
            "sum of rotated catalogue tensors, parallel-axis shifted to the assembly COM";
    } else {
        result.totals.inertiaComplete = false;
        for (double& value : result.totals.inertia) value = 0.0;
        result.totals.notes.push_back(
            "assembly inertia not reported: at least one part has no inertia tensor");
    }

    // 5. Finalise lines: sort instance lists, assign stable order.
    result.lines.clear();
    result.lines.reserve(lines.size());
    for (auto& [partId, line] : lines) {
        (void)partId;
        std::sort(line.instances.begin(), line.instances.end());
        result.lines.push_back(std::move(line));
    }
    // std::map already iterated in partId order; keep it explicit anyway.
    std::sort(result.lines.begin(), result.lines.end(),
              [](const BomLine& a, const BomLine& b) { return a.partId < b.partId; });

    result.valid = true;
    return result;
}

}  // namespace SZM::Mechanical
