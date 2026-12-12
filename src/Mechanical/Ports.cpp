#include "Mechanical/Ports.hpp"

#include <algorithm>
#include <cmath>
#include <set>

namespace SZM::Mechanical {

namespace {

constexpr double kTiny = 1e-12;

std::string FormatIssue(const std::string& code, const std::string& detail) {
    return detail.empty() ? code : code + ": " + detail;
}

}  // namespace

// ---------------------------------------------------------------------------
//  Vec3
// ---------------------------------------------------------------------------

double Vec3::Norm() const {
    return std::sqrt(x * x + y * y + z * z);
}

Vec3 Vec3::Normalized() const {
    const double n = Norm();
    if (n < kTiny) return {0.0, 0.0, 0.0};
    return {x / n, y / n, z / n};
}

bool Vec3::IsFinite() const {
    return std::isfinite(x) && std::isfinite(y) && std::isfinite(z);
}

// ---------------------------------------------------------------------------
//  Enum string forms (stable, used by the JSON library and the Python mirror)
// ---------------------------------------------------------------------------

std::string ToString(PortKind kind) {
    switch (kind) {
        case PortKind::Shaft: return "shaft";
        case PortKind::Bore: return "bore";
        case PortKind::Keyway: return "keyway";
        case PortKind::Key: return "key";
        case PortKind::GearMesh: return "gear_mesh";
        case PortKind::Sprocket: return "sprocket";
        case PortKind::Chain: return "chain";
        case PortKind::BoltPattern: return "bolt_pattern";
        case PortKind::Thread: return "thread";
        case PortKind::MountingFace: return "mounting_face";
        case PortKind::TimingPulley: return "timing_pulley";
        case PortKind::SpringSeat: return "spring_seat";
        case PortKind::FluidPort: return "fluid_port";
        case PortKind::SignalPort: return "signal_port";
    }
    return "unknown";
}

std::optional<PortKind> PortKindFromString(const std::string& text) {
    static const std::map<std::string, PortKind> kMap = {
        {"shaft", PortKind::Shaft},
        {"bore", PortKind::Bore},
        {"keyway", PortKind::Keyway},
        {"key", PortKind::Key},
        {"gear_mesh", PortKind::GearMesh},
        {"sprocket", PortKind::Sprocket},
        {"chain", PortKind::Chain},
        {"bolt_pattern", PortKind::BoltPattern},
        {"thread", PortKind::Thread},
        {"mounting_face", PortKind::MountingFace},
        {"timing_pulley", PortKind::TimingPulley},
        {"spring_seat", PortKind::SpringSeat},
        {"fluid_port", PortKind::FluidPort},
        {"signal_port", PortKind::SignalPort},
    };
    const auto it = kMap.find(text);
    if (it == kMap.end()) return std::nullopt;
    return it->second;
}

std::string ToString(Gender gender) {
    switch (gender) {
        case Gender::Male: return "male";
        case Gender::Female: return "female";
        case Gender::Neutral: return "neutral";
    }
    return "neutral";
}

std::optional<Gender> GenderFromString(const std::string& text) {
    if (text == "male") return Gender::Male;
    if (text == "female") return Gender::Female;
    if (text == "neutral") return Gender::Neutral;
    return std::nullopt;
}

std::string ToString(Provenance provenance) {
    switch (provenance) {
        case Provenance::Catalogue: return "catalogue";
        case Provenance::Derived: return "derived";
        case Provenance::Estimated: return "estimated";
        case Provenance::Unavailable: return "unavailable";
    }
    return "unavailable";
}

std::optional<Provenance> ProvenanceFromString(const std::string& text) {
    if (text == "catalogue") return Provenance::Catalogue;
    if (text == "derived") return Provenance::Derived;
    if (text == "estimated") return Provenance::Estimated;
    if (text == "unavailable") return Provenance::Unavailable;
    return std::nullopt;
}

// ---------------------------------------------------------------------------
//  Port validation
// ---------------------------------------------------------------------------

bool Port::IsPhysical() const {
    // Interfaces that exist in the physical model (used for interference,
    // contact and load-path analysis). Signal/fluid ports are metadata only.
    return kind != PortKind::SignalPort && kind != PortKind::FluidPort;
}

std::vector<std::string> ValidatePort(const Port& port) {
    std::vector<std::string> issues;
    if (port.id.empty()) {
        issues.push_back(FormatIssue("E_PORT_ID_EMPTY", "port id is required"));
    }
    if (!port.frame.origin.IsFinite() || !port.frame.axis.IsFinite() ||
        !port.frame.refDir.IsFinite()) {
        issues.push_back(FormatIssue("E_PORT_FRAME_NONFINITE", port.id));
        return issues;
    }
    const double axisNorm = port.frame.axis.Norm();
    if (std::abs(axisNorm - 1.0) > 1e-6) {
        issues.push_back(FormatIssue(
            "E_PORT_AXIS_NOT_UNIT", port.id + " |axis| = " + std::to_string(axisNorm)));
    }
    if (!port.size.IsValid()) {
        issues.push_back(FormatIssue("E_PORT_SIZE_INVALID", port.id));
    }
    if (port.size.nominal <= 0.0 && port.kind != PortKind::SignalPort &&
        port.kind != PortKind::MountingFace) {
        issues.push_back(FormatIssue("E_PORT_SIZE_MISSING", port.id));
    }

    auto requireAttr = [&](const std::string& key, const std::string& why) {
        const auto value = port.Attribute(key);
        if (!value.has_value() || !(*value > 0.0)) {
            issues.push_back(FormatIssue("W_PORT_ATTR_MISSING",
                                         port.id + " requires attribute '" + key + "' (" + why + ")"));
        }
    };

    switch (port.kind) {
        case PortKind::GearMesh:
            if (port.count <= 0) issues.push_back(FormatIssue("E_PORT_GEAR_TEETH", port.id));
            if (!(port.module > 0.0)) issues.push_back(FormatIssue("E_PORT_GEAR_MODULE", port.id));
            if (!(port.pressureAngleRad > 0.0) ||
                std::abs(port.pressureAngleRad) >= 1.5708) {
                issues.push_back(FormatIssue("E_PORT_GEAR_PRESSURE_ANGLE", port.id));
            }
            requireAttr("face_width_m", "gear face width");
            break;
        case PortKind::Sprocket:
            if (port.count <= 0) issues.push_back(FormatIssue("E_PORT_SPROCKET_TEETH", port.id));
            requireAttr("roller_diameter_m", "chain roller diameter");
            break;
        case PortKind::Chain:
            requireAttr("roller_diameter_m", "chain roller diameter");
            requireAttr("inner_width_m", "chain inner width");
            break;
        case PortKind::TimingPulley:
            if (port.count <= 0) issues.push_back(FormatIssue("E_PORT_PULLEY_TEETH", port.id));
            requireAttr("belt_width_m", "belt width");
            break;
        case PortKind::BoltPattern:
            if (port.count <= 0) issues.push_back(FormatIssue("E_PORT_BOLT_COUNT", port.id));
            requireAttr("clearance_hole_m", "clearance hole diameter");
            break;
        case PortKind::Thread:
            if (!port.Attribute("pitch_m").has_value()) {
                issues.push_back(FormatIssue("E_PORT_THREAD_PITCH", port.id));
            }
            break;
        case PortKind::Key:
        case PortKind::Keyway:
            requireAttr("height_m", "key height");
            break;
        case PortKind::Shaft:
        case PortKind::Bore:
            requireAttr("width_m", "seat width");
            break;
        case PortKind::MountingFace:
            requireAttr("face_height_m", "mounting face height");
            break;
        case PortKind::SpringSeat:
        case PortKind::FluidPort:
        case PortKind::SignalPort:
            break;
    }
    return issues;
}

// ---------------------------------------------------------------------------
//  Part validation
// ---------------------------------------------------------------------------

const Port* PartDefinition::FindPort(const std::string& portId) const {
    for (const auto& port : ports) {
        if (port.id == portId) return &port;
    }
    return nullptr;
}

std::size_t PartDefinition::PortCount(PortKind kind) const {
    return static_cast<std::size_t>(
        std::count_if(ports.begin(), ports.end(),
                      [kind](const Port& port) { return port.kind == kind; }));
}

std::vector<std::string> ValidatePart(const PartDefinition& part,
                                      const std::map<std::string, SourceRef>& knownSources) {
    std::vector<std::string> issues;
    if (part.partId.empty()) {
        issues.push_back(FormatIssue("E_PART_ID_EMPTY", "part id is required"));
    }
    if (part.name.empty()) {
        issues.push_back(FormatIssue("E_PART_NAME_EMPTY", part.partId));
    }
    if (part.sourceKey.empty()) {
        issues.push_back(FormatIssue("E_PART_SOURCE_EMPTY",
                                     part.partId + " must cite a source; traceability is required"));
    } else if (knownSources.find(part.sourceKey) == knownSources.end()) {
        issues.push_back(FormatIssue("E_PART_SOURCE_UNKNOWN",
                                     part.partId + " cites unknown source '" + part.sourceKey + "'"));
    }
    if (part.standard.empty()) {
        issues.push_back(FormatIssue("E_PART_STANDARD_EMPTY", part.partId));
    }

    std::set<std::string> seenPorts;
    for (const auto& port : part.ports) {
        for (const auto& issue : ValidatePort(port)) {
            issues.push_back(FormatIssue("E_PART_PORT", part.partId + "." + issue));
        }
        if (!seenPorts.insert(port.id).second) {
            issues.push_back(FormatIssue("E_PART_PORT_DUPLICATE",
                                         part.partId + " has duplicate port id '" + port.id + "'"));
        }
    }
    if (part.ports.empty()) {
        issues.push_back(FormatIssue("E_PART_NO_PORTS",
                                     part.partId + " has no mating interfaces; it cannot attach"));
    }

    std::set<std::string> seenDatums;
    for (const auto& datum : part.datums) {
        if (datum.id.empty()) {
            issues.push_back(FormatIssue("E_PART_DATUM_ID_EMPTY", part.partId));
        } else if (!seenDatums.insert(datum.id).second) {
            issues.push_back(FormatIssue("E_PART_DATUM_DUPLICATE",
                                         part.partId + " has duplicate datum '" + datum.id + "'"));
        }
    }

    if (part.mass.has_value()) {
        const auto& mass = *part.mass;
        if (mass.massKg <= 0.0) {
            issues.push_back(FormatIssue("E_PART_MASS_INVALID", part.partId));
        }
        if (mass.provenance == Provenance::Unavailable) {
            issues.push_back(FormatIssue("E_PART_MASS_UNLABELED",
                                         part.partId + " declares mass without provenance"));
        }
        // Principal moments are non-negative and every real body satisfies the
        // triangle inequality Ixx + Iyy >= Izz (and cyclic permutations).
        const double ixx = mass.inertia[0];
        const double iyy = mass.inertia[1];
        const double izz = mass.inertia[2];
        if (ixx < 0.0 || iyy < 0.0 || izz < 0.0) {
            issues.push_back(FormatIssue("E_PART_INERTIA_NEGATIVE", part.partId));
        } else {
            const double scale = std::max({ixx, iyy, izz, 1.0});
            const double tol = 1e-9 * scale;
            if (ixx + iyy + tol < izz || iyy + izz + tol < ixx || izz + ixx + tol < iyy) {
                issues.push_back(FormatIssue("E_PART_INERTIA_TRIANGLE", part.partId));
            }
        }
    }
    return issues;
}

// ---------------------------------------------------------------------------
//  Dimensional helpers
// ---------------------------------------------------------------------------

namespace geometry {

double GearReferenceDiameter(double module, int teeth, double helixAngleRad) {
    return module * static_cast<double>(teeth) / std::cos(helixAngleRad);
}

double GearBaseDiameter(double referenceDiameter, double pressureAngleRad) {
    return referenceDiameter * std::cos(pressureAngleRad);
}

double GearTipDiameter(double module, int teeth, double helixAngleRad,
                       double addendumCoefficient) {
    return GearReferenceDiameter(module, teeth, helixAngleRad) +
           2.0 * addendumCoefficient * module;
}

double GearRootDiameter(double module, int teeth, double helixAngleRad,
                        double dedendumCoefficient) {
    return GearReferenceDiameter(module, teeth, helixAngleRad) -
           2.0 * dedendumCoefficient * module;
}

double GearCentreDistance(double module, int teethA, int teethB,
                          double helixAngleRadA, double helixAngleRadB) {
    // A mesh is geometrically valid only when both members share a helix angle
    // (a spur pair is beta = 0 for both). Averaging would hide an invalid
    // design, so the caller must supply a consistent pair.
    return 0.5 * (GearReferenceDiameter(module, teethA, helixAngleRadA) +
                  GearReferenceDiameter(module, teethB, helixAngleRadB));
}

double GearTransverseModule(double module, double helixAngleRad) {
    return module / std::cos(helixAngleRad);
}

double SprocketPitchDiameter(double chainPitch, int teeth) {
    if (teeth < 3) return 0.0;
    return chainPitch / std::sin(3.14159265358979323846 / static_cast<double>(teeth));
}

double TimingPulleyPitchDiameter(double beltPitch, int teeth) {
    return beltPitch * static_cast<double>(teeth) / 3.14159265358979323846;
}

double SprocketTipDiameter(double chainPitch, int teeth) {
    if (teeth < 3) return 0.0;
    const double piOverZ = 3.14159265358979323846 / static_cast<double>(teeth);
    return chainPitch * (0.6 + 1.0 / std::tan(piOverZ));
}

// ---------------------------------------------------------------------------
//  Idealised solid properties
// ---------------------------------------------------------------------------

namespace {

void ReorderInertiaForAxis(std::array<double, 6>& inertia) {
    // Input layout is about Z: [Ixx, Iyy, Izz, Ixy, Ixz, Iyz].
    // Rotating the primitive about X maps Z -> Y and Y -> -Z, so
    // I_about_X = Iyy, I_about_Y = Izz, I_about_Z = Ixx.
    const std::array<double, 6> in = inertia;
    inertia = {in[1], in[2], in[0], 0.0, 0.0, 0.0};
}

}  // namespace

SolidProperties SolidCylinder(double radius, double height, double density, bool alongZ) {
    SolidProperties p;
    if (!(radius > 0.0) || !(height > 0.0) || !(density > 0.0)) return p;
    const double volume = 3.14159265358979323846 * radius * radius * height;
    p.volumeM3 = volume;
    p.massKg = volume * density;
    const double iAxial = 0.5 * p.massKg * radius * radius;
    const double iTransverse = p.massKg * (3.0 * radius * radius + height * height) / 12.0;
    p.inertia = {iTransverse, iTransverse, iAxial, 0.0, 0.0, 0.0};
    if (!alongZ) ReorderInertiaForAxis(p.inertia);
    return p;
}

SolidProperties HollowCylinder(double outerRadius, double innerRadius, double height,
                               double density, bool alongZ) {
    SolidProperties p;
    if (!(outerRadius > innerRadius) || !(innerRadius >= 0.0) || !(height > 0.0) ||
        !(density > 0.0)) {
        return p;
    }
    const double volume =
        3.14159265358979323846 * (outerRadius * outerRadius - innerRadius * innerRadius) * height;
    p.volumeM3 = volume;
    p.massKg = volume * density;
    const double iAxial = 0.5 * p.massKg * (outerRadius * outerRadius + innerRadius * innerRadius);
    const double iTransverse =
        p.massKg * (3.0 * (outerRadius * outerRadius + innerRadius * innerRadius) + height * height) /
        12.0;
    p.inertia = {iTransverse, iTransverse, iAxial, 0.0, 0.0, 0.0};
    if (!alongZ) ReorderInertiaForAxis(p.inertia);
    return p;
}

SolidProperties SolidBox(double sizeX, double sizeY, double sizeZ, double density) {
    SolidProperties p;
    if (!(sizeX > 0.0) || !(sizeY > 0.0) || !(sizeZ > 0.0) || !(density > 0.0)) return p;
    const double volume = sizeX * sizeY * sizeZ;
    p.volumeM3 = volume;
    p.massKg = volume * density;
    p.inertia = {
        p.massKg * (sizeY * sizeY + sizeZ * sizeZ) / 12.0,
        p.massKg * (sizeX * sizeX + sizeZ * sizeZ) / 12.0,
        p.massKg * (sizeX * sizeX + sizeY * sizeY) / 12.0,
        0.0,
        0.0,
        0.0,
    };
    return p;
}

}  // namespace geometry

}  // namespace SZM::Mechanical
