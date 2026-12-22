#pragma once

/**
 * @file Ports.hpp
 * @brief Canonical mechanical part / port / datum contract (Roadmap Plan 03, ported from PR 19).
 *
 * This header is the single authoritative definition of a reusable mechanical
 * part and its mating interfaces for SZM Forge. It is deliberately independent
 * of any CAD kernel, ECS registry or solver so that:
 *
 *   - the component library can be authored, validated and tested in isolation;
 *   - the assembly/constraint solver (Plan 03, ported from PR 19) consumes typed ports rather
 *     than re-discovering geometry from meshes;
 *   - every value carries a unit-convention (SI) and a provenance label.
 *
 * CRITICAL UNIT RULE
 * ------------------
 * All lengths are stored in **metres**, all masses in **kilograms**, all
 * angles in **radians**, all torques in **newton-metres**. There are no
 * millimetre values in this model. Catalogue data expressed in millimetres
 * must be converted by the loader, and the conversion is covered by tests.
 *
 * FRAME RULE
 * ----------
 * A port frame is expressed in the **part-local right-handed frame**:
 *   - `origin` : mating point (metres)
 *   - `axis`   : outward mating normal / rotation axis, unit length
 *   - `refDir` : in-plane reference direction used to orient bolt patterns and
 *                keyways, unit length and orthogonal to `axis` when used.
 * Ports never carry world transforms; assembly placement stays in the
 * assembly layer.
 */

#include <array>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>

namespace SZM::Mechanical {

// ---------------------------------------------------------------------------
//  Small geometry primitives (part-local only; no kernel dependency)
// ---------------------------------------------------------------------------

struct Vec3 {
    double x = 0.0;
    double y = 0.0;
    double z = 0.0;

    Vec3() = default;
    Vec3(double x_, double y_, double z_) : x(x_), y(y_), z(z_) {}

    Vec3 operator+(const Vec3& v) const { return {x + v.x, y + v.y, z + v.z}; }
    Vec3 operator-(const Vec3& v) const { return {x - v.x, y - v.y, z - v.z}; }
    Vec3 operator*(double s) const { return {x * s, y * s, z * s}; }

    [[nodiscard]] double Dot(const Vec3& v) const { return x * v.x + y * v.y + z * v.z; }
    [[nodiscard]] Vec3 Cross(const Vec3& v) const {
        return {y * v.z - z * v.y, z * v.x - x * v.z, x * v.y - y * v.x};
    }
    [[nodiscard]] double Norm() const;
    [[nodiscard]] Vec3 Normalized() const;
    [[nodiscard]] bool IsFinite() const;
};

/// Part-local frame. `origin` and vectors in metres / radians.
struct Frame {
    Vec3 origin;
    Vec3 axis{0.0, 0.0, 1.0};
    Vec3 refDir{1.0, 0.0, 0.0};
};

// ---------------------------------------------------------------------------
//  Port taxonomy
// ---------------------------------------------------------------------------

enum class PortKind : std::uint8_t {
    Shaft,         ///< cylindrical male journal / shaft end
    Bore,          ///< cylindrical female bore (bearing seat, hub bore)
    Keyway,        ///< female key slot in a shaft or hub
    Key,           ///< male parallel key
    GearMesh,      ///< involute gear tooth interface
    Sprocket,      ///< roller-chain sprocket
    Chain,         ///< roller chain (sold as a part in its own right)
    BoltPattern,   ///< fastener pattern (holes + thread specification)
    Thread,        ///< single threaded interface
    MountingFace,  ///< planar mounting interface (may reference a bolt pattern)
    TimingPulley,  ///< toothed timing-belt pulley
    SpringSeat,    ///< compression/extension spring seat
    FluidPort,     ///< hydraulic/pneumatic connection
    SignalPort,    ///< electrical/control connector
};

/// Human-readable and stable serialised form ("shaft", "bore", ...).
[[nodiscard]] std::string ToString(PortKind kind);
[[nodiscard]] std::optional<PortKind> PortKindFromString(const std::string& text);

enum class Gender : std::uint8_t { Male, Female, Neutral };
[[nodiscard]] std::string ToString(Gender gender);
[[nodiscard]] std::optional<Gender> GenderFromString(const std::string& text);

// ---------------------------------------------------------------------------
//  Tolerance
// ---------------------------------------------------------------------------

/**
 * @brief A size with explicit ISO-style limit deviations.
 *
 * `upper` and `lower` are signed deviations from `nominal` (both metres).
 * Example: an H7 hole of 12 mm is Tolerance{0.012, +18e-6, 0.0};
 * a k6 shaft of 12 mm is Tolerance{0.012, +12e-6, +1e-6}.
 *
 * A tolerance whose upper == lower == 0 means "nominal only; limits not
 * declared". Compatibility checks must treat undeclared limits explicitly
 * (see Compatibility.hpp) instead of silently assuming a fit.
 */
struct Tolerance {
    double nominal = 0.0;
    double upper = 0.0;
    double lower = 0.0;

    static Tolerance Exact(double nominalSize) { return {nominalSize, 0.0, 0.0}; }

    [[nodiscard]] bool HasDeclaredLimits() const {
        return !(upper == 0.0 && lower == 0.0);
    }
    [[nodiscard]] bool IsValid() const {
        return nominal > 0.0 && upper >= lower;
    }
    [[nodiscard]] double Max() const { return nominal + upper; }
    [[nodiscard]] double Min() const { return nominal + lower; }
};

// ---------------------------------------------------------------------------
//  Operating limits (all optional; "not recorded" is a first-class state)
// ---------------------------------------------------------------------------

struct Limits {
    std::optional<double> maxSpeedRpm;
    std::optional<double> maxTorqueNm;
    std::optional<double> maxRadialLoadN;
    std::optional<double> maxAxialLoadN;
    std::optional<double> maxTemperatureC;
    std::string note;
};

// ---------------------------------------------------------------------------
//  Port
// ---------------------------------------------------------------------------

/**
 * @brief One mating interface of a reusable part.
 *
 * The meaning of each numeric field depends on `kind`; this table is part of
 * the contract and is enforced by ValidatePort():
 *
 *  kind            | `size`                       | `count`      | attributes
 *  ----------------|------------------------------|--------------|-----------------------------
 *  Shaft / Bore    | journal / bore diameter      | -            | "width_m" seat width
 *  Keyway / Key    | key width b                  | -            | "height_m" key height h
 *  GearMesh        | reference diameter d = m*z    | teeth z      | "face_width_m", module_m
 *  Sprocket        | pitch diameter               | teeth z      | "roller_diameter_m"
 *  Chain           | chain pitch                  | -            | "roller_diameter_m", "inner_width_m"
 *  BoltPattern     | nominal thread diameter      | bolt count   | "pitch_circle_m", "clearance_hole_m"
 *  Thread          | nominal thread diameter      | -            | "pitch_m"
 *  MountingFace    | face width                   | -            | "face_height_m", "bolt_pattern_*"
 *  TimingPulley    | belt pitch                   | teeth z      | "belt_width_m"
 *  SpringSeat      | seat diameter                | -            | "spring_rate_n_per_m" (if authored)
 *  FluidPort       | nominal passage diameter     | -            | reference = thread/port spec
 *  SignalPort      | -                            | pins         | reference = connector spec
 */
struct Port {
    std::string id;                            ///< unique within the part
    PortKind kind = PortKind::Shaft;
    Gender gender = Gender::Neutral;
    Frame frame;

    Tolerance size;                            ///< primary mating dimension
    std::int32_t count = 0;                    ///< teeth / bolt count / pins
    double module = 0.0;                       ///< gear module [m] (GearMesh only)
    double pressureAngleRad = 0.0;             ///< gear pressure angle [rad]
    double helixAngleRad = 0.0;                ///< signed helix angle [rad], 0 = spur

    std::map<std::string, double> attributes;  ///< SI extras, see table above
    std::string reference;                     ///< standard / catalogue designation
    Limits limits;
    std::string notes;

    [[nodiscard]] std::optional<double> Attribute(const std::string& key) const {
        const auto it = attributes.find(key);
        if (it == attributes.end()) return std::nullopt;
        return it->second;
    }
    [[nodiscard]] bool IsPhysical() const;
};

/// Validate one port; returns issue codes (empty vector = valid).
[[nodiscard]] std::vector<std::string> ValidatePort(const Port& port);

// ---------------------------------------------------------------------------
//  Provenance
// ---------------------------------------------------------------------------

/**
 * @brief How a value was obtained. Never upgrade this silently.
 *
 * Catalogue   – transcribed from a named standard/vendor table (source required)
 * Derived     – computed exactly from catalogued dimensions (e.g. pitch dia)
 * Estimated   – computed from an idealised envelope; NOT a verified mass
 * Unavailable – deliberately absent; consumers must not invent a value
 */
enum class Provenance : std::uint8_t { Catalogue, Derived, Estimated, Unavailable };
[[nodiscard]] std::string ToString(Provenance provenance);
[[nodiscard]] std::optional<Provenance> ProvenanceFromString(const std::string& text);

struct SourceRef {
    std::string key;          ///< stable key referenced by parts
    std::string title;        ///< e.g. "ISO 15:2017 radial bearings — boundary dimensions"
    std::string url;          ///< upstream reference actually consulted
    std::string checkedDate;  ///< ISO date of last verification
    std::string notes;
};

// ---------------------------------------------------------------------------
//  Datums and mass properties
// ---------------------------------------------------------------------------

struct Datum {
    std::string id;
    Frame frame;
    std::string purpose;
};

/**
 * @brief Mass / centre-of-mass / inertia in the part-local frame.
 *
 * `inertia` holds the six independent components about the centre of mass:
 * [Ixx, Iyy, Izz, Ixy, Ixz, Iyz] in kg·m². A `provenance` other than
 * Catalogue/Derived must be surfaced to the user, not hidden.
 */
struct MassProperty {
    double massKg = 0.0;
    Vec3 centerOfMass;
    std::array<double, 6> inertia{0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
    Provenance provenance = Provenance::Unavailable;
    std::string method;
};

// ---------------------------------------------------------------------------
//  Part
// ---------------------------------------------------------------------------

struct PartDefinition {
    std::string partId;      ///< stable identifier, e.g. "BRG-6202"
    std::string name;
    std::string category;    ///< bearing / fastener / key / chain / gear / pulley / shaft
    std::string standard;    ///< governing standard, e.g. "ISO 15:2017"
    std::string revision;    ///< data revision date (ISO 8601)
    std::string sourceKey;   ///< must exist in the library source table
    std::map<std::string, double> parameters;  ///< SI dimensional parameters
    std::vector<Port> ports;
    std::vector<Datum> datums;
    std::optional<MassProperty> mass;
    std::vector<std::string> unsupported;      ///< explicitly not modelled
    std::string notes;

    [[nodiscard]] const Port* FindPort(const std::string& portId) const;
    [[nodiscard]] std::size_t PortCount(PortKind kind) const;
};

/// Validate one part; returns issue codes (empty vector = valid).
[[nodiscard]] std::vector<std::string> ValidatePart(const PartDefinition& part,
                                                   const std::map<std::string, SourceRef>& knownSources);

// ---------------------------------------------------------------------------
//  Dimensional helpers shared by builders and checks
// ---------------------------------------------------------------------------

namespace geometry {

/// involute spur/helical reference (pitch) diameter d = m z / cos(beta)
[[nodiscard]] double GearReferenceDiameter(double module, int teeth, double helixAngleRad);
[[nodiscard]] double GearBaseDiameter(double referenceDiameter, double pressureAngleRad);
[[nodiscard]] double GearTipDiameter(double module, int teeth, double helixAngleRad,
                                     double addendumCoefficient = 1.0);
[[nodiscard]] double GearRootDiameter(double module, int teeth, double helixAngleRad,
                                      double dedendumCoefficient = 1.25);
[[nodiscard]] double GearCentreDistance(double module, int teethA, int teethB,
                                        double helixAngleRadA = 0.0, double helixAngleRadB = 0.0);
[[nodiscard]] double GearTransverseModule(double module, double helixAngleRad);

/// pitch diameter of a roller-chain sprocket or timing pulley: d = p / sin(pi/z)
[[nodiscard]] double SprocketPitchDiameter(double chainPitch, int teeth);
/// timing-belt pulley pitch diameter: d = p z / pi
[[nodiscard]] double TimingPulleyPitchDiameter(double beltPitch, int teeth);
/// outside diameter of a sprocket: d_a = p (0.6 + cot(pi/z))  [ISO 606 practice]
[[nodiscard]] double SprocketTipDiameter(double chainPitch, int teeth);

/// Mass/inertia of idealised primitives (SI). Used by builders only.
struct SolidProperties {
    double volumeM3 = 0.0;
    double massKg = 0.0;
    Vec3 centerOfMass;
    std::array<double, 6> inertia{0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
};

[[nodiscard]] SolidProperties SolidCylinder(double radius, double height, double density,
                                            bool alongZ = true);
[[nodiscard]] SolidProperties HollowCylinder(double outerRadius, double innerRadius, double height,
                                             double density, bool alongZ = true);
[[nodiscard]] SolidProperties SolidBox(double sizeX, double sizeY, double sizeZ, double density);

}  // namespace geometry

}  // namespace SZM::Mechanical
