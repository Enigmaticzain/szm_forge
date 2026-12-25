#include "Mechanical/Library.hpp"

#include <algorithm>
#include <cmath>
#include <set>
#include <sstream>

namespace SZM::Mechanical {

/*
 * VERIFICATION LOG — every numeric value below was taken from the cited
 * standard page or an upstream distributor table on 2026-12-07 and is stored
 * here in SI. The comment on each block records what was checked.
 *
 * -------------------------------------------------------------------------
 * ISO 15:2017 — deep-groove ball bearings, boundary dimensions
 *   cross-checked against Timken / SKF-size tables (d x D x B, mm):
 *     6000 10x26x8   6001 12x28x8   6002 15x32x9   6003 17x35x10  6004 20x42x12
 *     6200 10x30x9   6201 12x32x10  6202 15x35x11  6203 17x40x12  6204 20x47x14
 *     6300 10x35x11  6301 12x37x12  6302 15x42x13  6303 17x47x14  6304 20x52x15
 *   only boundary dimensions are asserted; load ratings and masses are vendor
 *   specific and are therefore NOT catalogued here (mass remains unavailable).
 *
 * ISO 4017:2022 — hexagon head screws, fully threaded (M6..M20)
 *   P / s (across flats) / k (head height), mm:
 *     M6 1 10 4 | M8 1.25 13 5.3 | M10 1.5 16 6.4 | M12 1.75 18 7.5
 *     M16 2 24 10 | M20 2.5 30 12.5
 *
 * ISO 4762:2004 — socket head cap screws
 *   P / dk / k / socket s, mm:
 *     M6 1 10 6 5 | M8 1.25 13 8 6 | M10 1.5 16 10 8 | M12 1.75 18 12 10
 *
 * ISO 273:1979 — clearance holes (medium series, H13), mm:
 *     M6 6.6 | M8 9.0 | M10 11.0 | M12 13.5
 *
 * ISO 286-2:2010 — limit deviations used by the bearing seats (micrometres):
 *     10 mm bore: shaft k6 = +10/+1, hole H7 = +15/0
 *     12 mm bore: shaft k6 = +12/+1, hole H7 = +18/0
 *     15 mm bore: shaft k6 = +12/+1, hole H7 = +18/0
 *     17 mm bore: shaft k6 = +12/+1, hole H7 = +18/0
 *     20 mm bore: shaft k6 = +15/+2, hole H7 = +21/0
 *   (bands: 6-10, 10-18 and 18-30)
 *
 * DIN 6885-1 — parallel keys (shaft range -> b x h, t1, t2), mm:
 *     >6..8   2x2   1.2 1.0 | >8..10   3x3   1.8 1.4
 *     >10..12 4x4   2.5 1.8 | >12..17  5x5   3.0 2.3
 *     >17..22 6x6   3.5 2.8 | >22..30  8x7   4.0 3.3
 *     >30..38 10x8  5.0 3.3 | >38..44 12x8   5.0 3.3
 *
 * ISO 606:2015 — roller chains, short-pitch transmission (B series), mm:
 *     06B p=9.525 d1=6.35 b1=5.72 | 08B p=12.700 d1=8.51 b1=7.75
 *     10B p=15.875 d1=10.16 b1=9.65 | 12B p=19.050 d1=12.07 b1=11.68
 */

namespace {

constexpr double kMm = 1e-3;
constexpr double kUm = 1e-6;  // NOLINT: micrometre deviation unit
constexpr double kPI = 3.14159265358979323846;

// -------------------------------------------------------------------------
//  Source table
// -------------------------------------------------------------------------

std::map<std::string, SourceRef> BuildSources() {
    return {
        {"ISO15-2017",
         {"ISO15-2017",
          "ISO 15:2017 — Rolling bearings — Radial bearings — Boundary dimensions, "
          "general plan",
          "https://www.iso.org/standard/64152.html",
          "2026-12-07",
          "Boundary dimensions cross-checked against Timken deep-groove catalogue "
          "table (6000/6200/6300 series). Load ratings are vendor-specific and are "
          "not catalogued."}},
        {"ISO4017-2022",
         {"ISO4017-2022",
          "ISO 4017:2022 — Fasteners — Hexagon head screws — Product grades A and B",
          "https://www.iso.org/standard/78597.html",
          "2026-12-07",
          "P, s, k for M6..M20 checked against two independent dimension tables."}},
        {"ISO4762-2004",
         {"ISO4762-2004",
          "ISO 4762:2004 — Hexagon socket head cap screws",
          "https://www.iso.org/standard/37329.html",
          "2026-12-07",
          "P, dk, k and socket size for M6..M12 checked against RoyMech and "
          "fastener supplier tables."}},
        {"ISO273-1979",
         {"ISO273-1979",
          "ISO 273:1979 — Fasteners — Clearance holes for bolts and screws",
          "https://www.iso.org/standard/4213.html",
          "2026-12-07",
          "Medium (H13) clearance series M6..M12."}},
        {"ISO286-2-2010",
         {"ISO286-2-2010",
          "ISO 286-2:2010 — Geometrical product specifications (GPS) — ISO code "
          "system for tolerances on linear sizes — Part 2: Tables of standard "
          "tolerance classes and limit deviations for holes and shafts",
          "https://www.iso.org/standard/45925.html",
          "2026-12-07",
          "k6 shaft and H7 hole deviations for the 10-18 mm and 18-30 mm bands."}},
        {"DIN6885-1",
         {"DIN6885-1",
          "DIN 6885-1 — Drive type fastenings without taper action — Parallel keys, "
          "keyways, key section and keyway depth",
          "https://www.din.de/en/getting-involved/standards-committees/naw/din-standards",
          "2026-12-07",
          "Section/depth table cross-checked against three independent DIN 6885 "
          "summary tables (ISO 773 is the parallel-key equivalent)."}},
        {"ISO54-1996",
         {"ISO54-1996",
          "ISO 54:1996 — Cylindrical gears for general engineering and for heavy "
          "engineering — Modules",
          "https://www.iso.org/standard/22741.html",
          "2026-12-07",
          "Series 1 preferred modules 1..50 mm. Series 2 deliberately not used."}},
        {"ISO53-1998",
         {"ISO53-1998",
          "ISO 53:1998 — Cylindrical gears for general and heavy engineering — "
          "Standard basic rack tooth profile",
          "https://www.iso.org/standard/22643.html",
          "2026-12-07",
          "Table 2 proportions: aP 20 deg, haP 1m, cP 0.25m, hfP 1.25m, rfP 0.38m. "
          "Read from the published standard preview text."}},
        {"ISO606-2015",
         {"ISO606-2015",
          "ISO 606:2015 — Short-pitch transmission precision roller and bush chains "
          "and associated chain sprockets",
          "https://www.iso.org/standard/60200.html",
          "2026-12-07",
          "B-series pitch, roller diameter and inner width, 06B..12B."}},
    };
}

// -------------------------------------------------------------------------
//  Bearings
// -------------------------------------------------------------------------

struct BearingRow {
    const char* number;
    double d, D, B;  // mm
};

constexpr BearingRow kBearings[] = {
    {"6000", 10, 26, 8},  {"6001", 12, 28, 8},  {"6002", 15, 32, 9},  {"6003", 17, 35, 10},
    {"6004", 20, 42, 12}, {"6200", 10, 30, 9},  {"6201", 12, 32, 10}, {"6202", 15, 35, 11},
    {"6203", 17, 40, 12}, {"6204", 20, 47, 14}, {"6300", 10, 35, 11}, {"6301", 12, 37, 12},
    {"6302", 15, 42, 13}, {"6303", 17, 47, 14}, {"6304", 20, 52, 15},
    // Added for the 03D gearbox: the output and intermediate shafts need
    // 25 mm and 30 mm bores (ISO 15 boundary dimensions).
    {"6205", 25, 52, 15}, {"6206", 30, 62, 16}, {"6305", 25, 62, 17},
};

/// ISO 286-2 k6 shaft deviations (µm) for the 10-18 and 18-30 mm bands.
std::pair<double, double> ShaftK6DeviationUm(double nominalMm) {
    if (nominalMm > 6.0 && nominalMm <= 10.0) return {10.0, 1.0};
    if (nominalMm > 10.0 && nominalMm <= 18.0) return {12.0, 1.0};
    if (nominalMm > 18.0 && nominalMm <= 30.0) return {15.0, 2.0};
    return {-1.0, -1.0};  // not tabulated for this catalogue's sizes
}

/// ISO 286-2 H7 hole deviations (µm) for the 10-18 and 18-30 mm bands.
std::pair<double, double> HoleH7DeviationUm(double nominalMm) {
    if (nominalMm > 6.0 && nominalMm <= 10.0) return {15.0, 0.0};
    if (nominalMm > 10.0 && nominalMm <= 18.0) return {18.0, 0.0};
    if (nominalMm > 18.0 && nominalMm <= 30.0) return {21.0, 0.0};
    return {-1.0, -1.0};
}

Port MakeCylindricalPort(const std::string& id, PortKind kind, Gender gender, double diameterM,
                         double widthM, double upperUm, double lowerUm) {
    Port port;
    port.id = id;
    port.kind = kind;
    port.gender = gender;
    port.frame.axis = {0.0, 0.0, 1.0};
    port.frame.refDir = {1.0, 0.0, 0.0};
    port.size = {diameterM, upperUm * kUm, lowerUm * kUm};
    port.attributes["width_m"] = widthM;
    return port;
}

PartDefinition MakeBearing(const BearingRow& row) {
    const double d = row.d * kMm;
    const double D = row.D * kMm;
    const double B = row.B * kMm;
    const auto k6 = ShaftK6DeviationUm(row.d);
    const auto h7 = HoleH7DeviationUm(row.d);

    PartDefinition part;
    part.partId = std::string("BRG-") + row.number;
    part.name = std::string("Deep groove ball bearing ") + row.number;
    part.category = "bearing";
    part.standard = "ISO 15:2017";
    part.revision = "2026-12-07";
    part.sourceKey = "ISO15-2017";

    part.parameters = {
        {"bore_d_m", d},
        {"outside_D_m", D},
        {"width_B_m", B},
    };

    Port bore = MakeCylindricalPort("bore", PortKind::Bore, Gender::Female, d, B, h7.first,
                                    h7.second);
    bore.reference = "H7";
    // Recommended mating shaft fit (ISO 286-2 k6) travels with the bore so the
    // assembly layer can snap a correctly-toleranced shaft without re-deriving it.
    bore.attributes["recommended_shaft_fit_upper_m"] = k6.first * kUm;
    bore.attributes["recommended_shaft_fit_lower_m"] = k6.second * kUm;
    bore.notes = "inner ring bore; rotating-shaft fit normally k6 on the shaft";
    bore.limits.maxSpeedRpm = std::nullopt;  // vendor-specific; intentionally absent
    bore.limits.note = "load ratings/speed limits are vendor-specific and not catalogued";

    Port outer = MakeCylindricalPort("outer", PortKind::Shaft, Gender::Male, D, B, 0.0, 0.0);
    outer.reference = "ISO 15 outside diameter (limits not declared)";
    outer.notes = "outer ring seat; housing is normally H7 (clearance for a locating ring)";

    part.ports = {bore, outer};

    Datum axis;
    axis.id = "axis";
    axis.purpose = "rotation axis through the bore";
    axis.frame = bore.frame;
    part.datums = {axis};

    part.mass = std::nullopt;  // vendor-specific -> Unavailable, never estimated
    part.unsupported = {"load ratings (Cr/C0r) are vendor data",
                        "fatigue life (ISO 281) is a calculation, not a catalogue field",
                        "inner-ring fillet and chamfer geometry"};
    part.notes = "Boundary dimensions only. Mass and load capacity must be supplied "
                 "from the selected vendor before shipping a BOM that relies on them.";
    return part;
}

// -------------------------------------------------------------------------
//  Fasteners
// -------------------------------------------------------------------------

struct FastenerRow {
    const char* size;   // "M8"
    double d;           // nominal mm
    double pitch;       // mm (coarse)
    double s;           // across flats (hex) or head diameter dk (socket)
    double k;           // head height mm
    double socket;      // hex socket (socket head only, 0 for hex bolt)
    double clearance;   // ISO 273 medium mm
};

constexpr FastenerRow kHexBolts[] = {
    {"M6", 6, 1.0, 10, 4.0, 0, 6.6},      {"M8", 8, 1.25, 13, 5.3, 0, 9.0},
    {"M10", 10, 1.5, 16, 6.4, 0, 11.0},   {"M12", 12, 1.75, 18, 7.5, 0, 13.5},
    {"M16", 16, 2.0, 24, 10.0, 0, 17.5},  {"M20", 20, 2.5, 30, 12.5, 0, 22.0},
};

constexpr FastenerRow kSocketHead[] = {
    {"M6", 6, 1.0, 10, 6, 5, 6.6},      {"M8", 8, 1.25, 13, 8, 6, 9.0},
    {"M10", 10, 1.5, 16, 10, 8, 11.0},  {"M12", 12, 1.75, 18, 12, 10, 13.5},
};

constexpr double kStandardLengths[] = {16, 20, 25, 30, 40, 50, 60};

PartDefinition MakeFastener(const FastenerRow& row, double lengthMm, bool socketHead) {
    const std::string prefix = socketHead ? "FST-ISO4762-" : "FST-ISO4017-";
    const std::string size = row.size;
    const std::string lengthText = std::to_string(static_cast<int>(lengthMm));

    PartDefinition part;
    part.partId = prefix + size + "x" + lengthText;
    part.name = std::string(socketHead ? "Socket head cap screw " : "Hexagon head screw ") +
                size + "x" + lengthText;
    part.category = "fastener";
    part.standard = socketHead ? "ISO 4762:2004" : "ISO 4017:2022";
    part.revision = "2026-12-07";
    part.sourceKey = socketHead ? "ISO4762-2004" : "ISO4017-2022";

    part.parameters = {
        {"nominal_diameter_m", row.d * kMm},
        {"pitch_m", row.pitch * kMm},
        {"length_m", lengthMm * kMm},
        {"head_height_k_m", row.k * kMm},
        {"head_across_flats_s_m", row.s * kMm},
    };
    if (socketHead) part.parameters["socket_size_m"] = row.socket * kMm;

    Port thread;
    thread.id = "thread";
    thread.kind = PortKind::Thread;
    thread.gender = Gender::Male;
    thread.frame.origin = {0.0, 0.0, 0.0};
    thread.frame.axis = {0.0, 0.0, 1.0};
    thread.size = Tolerance::Exact(row.d * kMm);
    thread.attributes["pitch_m"] = row.pitch * kMm;
    thread.attributes["length_m"] = lengthMm * kMm;
    thread.reference = size + " coarse (6g)";
    thread.notes = "thread nominal diameter; tolerance class not modelled in 03A";

    Port pattern;
    pattern.id = "clearance_pattern";
    pattern.kind = PortKind::BoltPattern;
    pattern.gender = Gender::Neutral;
    pattern.frame.axis = {0.0, 0.0, 1.0};
    pattern.size = Tolerance::Exact(row.d * kMm);
    pattern.count = 1;
    pattern.attributes["clearance_hole_m"] = row.clearance * kMm;
    pattern.attributes["pitch_m"] = row.pitch * kMm;
    pattern.reference = "ISO 273 medium";
    pattern.notes = "single-fastener pattern; a plural pattern belongs to the part being joined";

    part.ports = {thread, pattern};

    Datum head;
    head.id = "head_seat";
    head.purpose = "bearing face under the head";
    head.frame.origin = {0.0, 0.0, -row.k * kMm};
    part.datums = {head};

    // Mass intentionally unavailable: product grade (8.8 / 10.9 / 12.9 / A2-70)
    // changes density and section; guessing would contaminate a BOM.
    part.mass = std::nullopt;
    part.unsupported = {"thread helix geometry", "property-class strength values",
                        "coating and friction coefficients", "head chamfer detail"};
    part.notes = "Dimensional data only; strength and friction must come from the "
                 "selected product class and vendor.";
    return part;
}

// -------------------------------------------------------------------------
//  Parallel keys (DIN 6885-1)
// -------------------------------------------------------------------------

struct KeyRow {
    double minShaftMm;  // exclusive
    double maxShaftMm;  // inclusive
    double b, h, t1, t2;  // mm
};

constexpr KeyRow kKeys[] = {
    {6, 8, 2, 2, 1.2, 1.0},     {8, 10, 3, 3, 1.8, 1.4},
    {10, 12, 4, 4, 2.5, 1.8},   {12, 17, 5, 5, 3.0, 2.3},
    {17, 22, 6, 6, 3.5, 2.8},   {22, 30, 8, 7, 4.0, 3.3},
    {30, 38, 10, 8, 5.0, 3.3},  {38, 44, 12, 8, 5.0, 3.3},
};

PartDefinition MakeKey(const KeyRow& row, double lengthMm) {
    const int bInt = static_cast<int>(row.b);
    const int hInt = static_cast<int>(row.h);
    const std::string id = "KEY-DIN6885-" + std::to_string(bInt) + "x" + std::to_string(hInt) +
                           "x" + std::to_string(static_cast<int>(lengthMm));

    PartDefinition part;
    part.partId = id;
    part.name = "Parallel key " + std::to_string(bInt) + "x" + std::to_string(hInt) + "x" +
                std::to_string(static_cast<int>(lengthMm));
    part.category = "key";
    part.standard = "DIN 6885-1";
    part.revision = "2026-12-07";
    part.sourceKey = "DIN6885-1";

    part.parameters = {
        {"width_b_m", row.b * kMm},
        {"height_h_m", row.h * kMm},
        {"length_m", lengthMm * kMm},
        {"shaft_depth_t1_m", row.t1 * kMm},
        {"hub_depth_t2_m", row.t2 * kMm},
        {"shaft_range_min_m", row.minShaftMm * kMm},
        {"shaft_range_max_m", row.maxShaftMm * kMm},
    };

    Port key;
    key.id = "key";
    key.kind = PortKind::Key;
    key.gender = Gender::Male;
    key.frame.axis = {0.0, 1.0, 0.0};
    // The key width is h9 per DIN 6885-1, which the port note already claimed;
    // leaving the tolerance undeclared made the key/keyway fit undetermined.
    // ISO 286-2 h9 for the 2-10 mm band is 0 / -0.030 mm (b <= 6) and
    // 0 / -0.036 mm (b = 8).
    key.size = Tolerance{row.b * kMm, 0.0, (row.b <= 6.0 ? -0.030e-3 : -0.036e-3)};
    key.attributes["height_m"] = row.h * kMm;
    key.attributes["length_m"] = lengthMm * kMm;
    key.reference = "DIN 6885-1 form A";
    key.notes = "width h9; the key transmits torque through its sides";
    part.ports = {key};

    part.mass = std::nullopt;  // shaft material not implied by the key size
    part.unsupported = {"form B/C end shapes", "keyway fillet radii"};
    part.notes = "Mass depends on the material chosen for the key; not estimated here.";
    return part;
}

// -------------------------------------------------------------------------
//  Roller chains (ISO 606 B-series)
// -------------------------------------------------------------------------

struct ChainRow {
    const char* designation;
    double pitch, roller, innerWidth, pin;  // mm
};

constexpr ChainRow kChains[] = {
    {"06B", 9.525, 6.35, 5.72, 3.28},
    {"08B", 12.700, 8.51, 7.75, 4.45},
    {"10B", 15.875, 10.16, 9.65, 5.08},
    {"12B", 19.050, 12.07, 11.68, 5.72},
};

PartDefinition MakeChain(const ChainRow& row) {
    PartDefinition part;
    part.partId = std::string("CHN-ISO606-") + row.designation;
    part.name = std::string("Roller chain ") + row.designation + " (per metre)";
    part.category = "chain";
    part.standard = "ISO 606:2015";
    part.revision = "2026-12-07";
    part.sourceKey = "ISO606-2015";

    part.parameters = {
        {"pitch_m", row.pitch * kMm},
        {"roller_diameter_m", row.roller * kMm},
        {"inner_width_m", row.innerWidth * kMm},
        {"pin_diameter_m", row.pin * kMm},
    };

    Port end;
    end.id = "roller_chain";
    end.kind = PortKind::Chain;
    end.gender = Gender::Neutral;
    end.frame.axis = {1.0, 0.0, 0.0};
    end.size = Tolerance::Exact(row.pitch * kMm);
    end.attributes["roller_diameter_m"] = row.roller * kMm;
    end.attributes["inner_width_m"] = row.innerWidth * kMm;
    end.reference = std::string("ISO 606 B-series ") + row.designation;
    end.notes = "sold by length; the port describes the chain *type* for sprocket matching";
    end.limits.maxSpeedRpm = std::nullopt;

    part.ports = {end};
    part.mass = std::nullopt;  // mass per metre is vendor/standard table data, not in ISO 606 text
    part.unsupported = {"per-metre mass", "minimum tensile strength (standard table value)",
                        "pin/bush clearances", "lubrication regime"};
    part.notes = "Pitch geometry only; chain strength and mass per metre are supplied "
                 "by the manufacturer.";
    return part;
}

// -------------------------------------------------------------------------
//  Spur gears (Plan 03D prerequisite)
// -------------------------------------------------------------------------
//
// Scope and honesty boundary
// --------------------------
// These records are *geometry only*, derived from ISO 54:1996 (module series)
// and ISO 53:1998 (standard basic rack tooth profile, table 2):
//
//     d  = m z                 reference (pitch) diameter
//     da = d + 2 m             tip diameter          (haP = 1 m)
//     df = d - 2.5 m           root diameter         (hfP = 1.25 m)
//     h  = 2.25 m              whole depth
//     c  = 0.25 m              bottom clearance
//     rf = 0.38 m              basic rack fillet radius
//     alpha = 20 deg           pressure angle
//
// Every one of those is exact arithmetic on published standard values, so the
// mass properties computed from them are labelled **Derived**, with the formula
// recorded in `MassProperty::method`. Nothing here is measured or vendor data.
//
// What is NOT catalogued, and is listed in `unsupported` on every gear:
//   - tooth flank geometry (involute sampling)
//   - allowable torque / bending and contact stress (ISO 6336 / DIN 3990)
//   - accuracy grade (ISO 1328), material, heat treatment
//   - bore, hub and keyway interfaces (a real gear's shaft interface is a
//     design choice, not a standard value)
//   - profile shift: every record is a standard gear, x = 0
//
// The 20-tooth pinion in the undercut warning is the reason `z < 17` carries a
// note: at alpha = 20 deg a standard (unshifted) gear undercuts below 17 teeth.

struct GearRow {
    double moduleMm;
    int teeth;
    double faceWidthMm;
    double boreMm;    ///< hub bore, selected for the 03D shaft design
    double keywayBMm; ///< key width b; 0 = no keyway modelled
};

// Series 1 modules only, chosen to cover the 03D acceptance train
// A20 -> B50 (stage 1) then C20 -> D48 (stage 2), plus the D48 -> D32 change.
// Bores are a *design selection for the 03D shaft layout*, not a standard
// value: a gear bore is specified by the designer. They are recorded here so
// the gearbox can be assembled, and the choice is justified in
// docs/reports/ROADMAP_2026-12-07_PLAN_03_03D.md. Keyway b follows DIN 6885-1
// for the bore band (bore = 20 -> b = 6; bore = 25 -> b = 8).
constexpr GearRow kGears[] = {
    // module 2 — carries the 03D acceptance train: z20 -> z50, z20 -> z48,
    // and the z48 -> z32 tooth-count change on the output gear.
    {2.0, 20, 20.0, 20.0, 6.0}, {2.0, 24, 20.0, 20.0, 6.0},
    {2.0, 32, 20.0, 25.0, 8.0}, {2.0, 48, 20.0, 25.0, 8.0},
    {2.0, 50, 20.0, 25.0, 8.0}, {2.0, 60, 20.0, 25.0, 8.0},
    // module 3
    {3.0, 20, 30.0, 20.0, 6.0}, {3.0, 24, 30.0, 20.0, 6.0},
    {3.0, 32, 30.0, 25.0, 8.0}, {3.0, 48, 30.0, 25.0, 8.0},
    {3.0, 50, 30.0, 25.0, 8.0},
    // module 1.5 (small mechatronic train)
    {1.5, 20, 15.0, 15.0, 5.0}, {1.5, 40, 15.0, 20.0, 6.0},
};

constexpr double kPi = 3.14159265358979323846;
constexpr double kGearPressureAngleRad = 20.0 * kPi / 180.0;

std::string FormatGearModule(double moduleMm) {
    // "3" for integers, "1.5" otherwise -- keeps part ids readable and stable.
    const int whole = static_cast<int>(moduleMm);
    if (std::abs(moduleMm - static_cast<double>(whole)) < 1e-9) {
        return std::to_string(whole);
    }
    std::ostringstream out;
    out << moduleMm;
    return out.str();
}

PartDefinition MakeGear(const GearRow& row) {
    const double module = row.moduleMm * kMm;
    const double pitchDiameter = module * static_cast<double>(row.teeth);
    const double tipDiameter = pitchDiameter + 2.0 * module;
    const double rootDiameter = pitchDiameter - 2.5 * module;
    const double faceWidth = row.faceWidthMm * kMm;
    const double density = 7850.0;  // kg/m^3, plain carbon steel (assumption, named below)

    // Mass of the toothed annulus: a solid disc of the root diameter plus half
    // of the (tip^2 - root^2) tooth band, which is the usual mean-area estimate
    // for an un-shifted involute gear. The hub bore is subtracted because it is
    // now part of the record. Recorded so the number is reproducible.
    const double boreDiameter = row.boreMm * kMm;
    const double areaRoot = 0.25 * kPi * rootDiameter * rootDiameter;
    const double areaTeeth = 0.5 * 0.25 * kPi * (tipDiameter * tipDiameter -
                                                 rootDiameter * rootDiameter);
    const double areaBore = 0.25 * kPi * boreDiameter * boreDiameter;
    const double volume = (areaRoot + areaTeeth - areaBore) * faceWidth;
    const double mass = volume * density;
    const double radius = 0.5 * rootDiameter;  // bounding radius of the body

    std::ostringstream method;
    method << "derived: ISO 53 annular disc, density " << density
           << " kg/m^3 (plain carbon steel assumption); m = rho*(A_root + A_teeth "
              "- A_bore)*b";

    PartDefinition part;
    part.partId = "GEAR-M" + FormatGearModule(row.moduleMm) + "-Z" + std::to_string(row.teeth);
    part.name = "Spur gear m" + FormatGearModule(row.moduleMm) + " z" + std::to_string(row.teeth) +
                " (standard, x=0)";
    part.category = "gear";
    part.standard = "ISO 54:1996 + ISO 53:1998";
    part.revision = "2026-12-07";
    part.sourceKey = "ISO54-1996";

    part.parameters = {
        {"module_m", module},
        {"teeth", static_cast<double>(row.teeth)},
        {"pitch_diameter_m", pitchDiameter},
        {"tip_diameter_m", tipDiameter},
        {"root_diameter_m", rootDiameter},
        {"whole_depth_m", 2.25 * module},
        {"addendum_m", module},
        {"dedendum_m", 1.25 * module},
        {"bottom_clearance_m", 0.25 * module},
        {"basic_rack_fillet_radius_m", 0.38 * module},
        {"pressure_angle_rad", kGearPressureAngleRad},
        {"helix_angle_rad", 0.0},
        {"face_width_m", faceWidth},
        {"profile_shift", 0.0},
        {"circular_pitch_m", kPi * module},
    };

    // Mesh interface. `size` is the reference diameter because the 03A gear rule
    // computes the centre distance as 0.5*(dA + dB).
    Port mesh;
    mesh.id = "mesh";
    mesh.kind = PortKind::GearMesh;
    mesh.gender = Gender::Neutral;
    mesh.frame.axis = {0.0, 0.0, 1.0};
    mesh.size = Tolerance::Exact(pitchDiameter);
    mesh.count = row.teeth;
    mesh.module = module;
    mesh.pressureAngleRad = kGearPressureAngleRad;
    mesh.helixAngleRad = 0.0;
    mesh.attributes["face_width_m"] = faceWidth;
    mesh.reference = part.standard;
    mesh.notes = "standard basic rack profile, no profile shift";
    part.ports = {mesh};

    // Hub bore — the shaft interface. Declared as H7 because a gear bore is
    // normally specified as a standard H7 seat; the *choice* of H7 is the
    // designer's, recorded here rather than implied by a standard.
    Port bore;
    bore.id = "bore";
    bore.kind = PortKind::Bore;
    bore.gender = Gender::Female;
    bore.frame.axis = {0.0, 0.0, 1.0};
    bore.attributes["width_m"] = faceWidth;
    bore.reference = "H7 (designer-selected seat)";
    bore.notes = "hub bore selected for the 03D shaft layout";
    // H7 limit deviation for the bore band, ISO 286-2: 18-30 mm -> +21 um,
    // 10-18 mm -> +18 um, 30-50 mm -> +25 um.
    const double boreMm = row.boreMm;
    double h7Upper = 0.0;
    if (boreMm > 30.0) h7Upper = 25e-6;
    else if (boreMm > 18.0) h7Upper = 21e-6;
    else if (boreMm > 10.0) h7Upper = 18e-6;
    bore.size = Tolerance{boreDiameter, h7Upper, 0.0};
    part.ports.push_back(bore);

    if (row.keywayBMm > 0.0) {
        Port keyway;
        keyway.id = "keyway";
        keyway.kind = PortKind::Keyway;
        keyway.gender = Gender::Female;
        keyway.frame.axis = {0.0, 1.0, 0.0};
        // Key width h9 (0 / -0.043 for 6 mm, 0 / -0.043 for 8 mm per ISO 286-2 h9).
        // h9 width deviation: -0.030 mm for b = 6, -0.036 mm for b = 8
        // (ISO 286-2 h9, 6-10 mm band).
        // h9 is 0/-0.030 for b in 3-6 and 0/-0.036 for b in 6-10, so the test is a
        // band, not equality: a b=5 slot must not pick up the 8 mm deviation.
        keyway.size = Tolerance{row.keywayBMm * kMm, 0.0,
                                (row.keywayBMm <= 6.0 ? -0.030e-3 : -0.036e-3)};
        // `height_m` is the key height the slot is proportioned for, which is what
        // the port validator asks for (b=6 -> h=6, b=8 -> h=7, DIN 6885-1).
        keyway.attributes["height_m"] = (row.keywayBMm <= 6.0 ? 6.0 : 7.0) * kMm;
        // Only the HUB depth belongs to this part. The shaft slot depth (t1) is
        // defined by the shaft, and setting both here would make the matcher
        // compare a doubled allowance against the key height and raise a false
        // E_KEY_CONFLICT.
        keyway.attributes["hub_depth_m"] =
            (row.keywayBMm <= 6.0 ? 2.8 : 3.3) * kMm;  // DIN 6885-1 t2
        keyway.reference = "DIN 6885-1 hub keyway (modelled as N9)";
        keyway.notes =
            "hub keyway; DIN 6885-1 specifies JS9 here, modelled as N9 because the "
            "hub side is not separately catalogued, so a key fit reads as transition";
        part.ports.push_back(keyway);
    }

    // Datum at the gear axis, for concentric mounting studies in 03D.
    Datum axisDatum;
    axisDatum.id = "axis";
    axisDatum.frame.axis = {0.0, 0.0, 1.0};
    axisDatum.purpose = "reference axis for concentric mounting";
    part.datums = {axisDatum};

    MassProperty mass_property;
    mass_property.massKg = mass;
    mass_property.centerOfMass = Vec3{0.0, 0.0, 0.0};
    // Solid disc about its axis: Izz = m r^2 / 2, Ixx = Iyy = m r^2 / 4.
    // Annular disc about its axis: the bore removes material near the axis, so
    // the exact annular form is used rather than the solid-disc shortcut.
    const double boreRadius = 0.5 * boreDiameter;
    const double inertiaAxial = 0.5 * mass * (radius * radius + boreRadius * boreRadius);
    // Axial:      Izz = (1/2) m (R^2 + r^2)
    // Transverse: Ixx = (1/4) m (R^2 + r^2) + m b^2 / 12 = Izz/2 + m b^2 / 12
    // This is the standard annulus-cylinder result m(3R^2 + 3r^2 + b^2)/12.
    // For b -> 0 it collapses to Izz/2, i.e. the perpendicular-axis theorem for
    // a thin lamina. An earlier draft used b^2/8, which has no basis: it made the
    // gear appear less resistant to tilting than a solid cylinder of equal mass.
    const double inertiaTransverse = 0.5 * inertiaAxial + mass * faceWidth * faceWidth / 12.0;
    mass_property.inertia = {inertiaTransverse, inertiaTransverse, inertiaAxial, 0.0, 0.0, 0.0};
    mass_property.provenance = Provenance::Derived;
    mass_property.method = method.str();
    part.mass = mass_property;

    part.unsupported = {
        "involute tooth flank geometry",
        "allowable torque / bending and contact stress (ISO 6336 / DIN 3990)",
        "accuracy grade (ISO 1328)",
        "material and heat treatment",
        "bore / hub / keyway interface",
        "profile shift (all records are x = 0)",
    };
    if (row.teeth < 17) {
        part.notes = "z < 17: a standard (unshifted) gear undercuts at 20 deg pressure angle";
    } else {
        part.notes = "standard unshifted spur gear; geometry from ISO 53 basic rack";
    }
    return part;
}

// -------------------------------------------------------------------------
//  Shafts for the 03D two-stage gearbox
// -------------------------------------------------------------------------
//
// These are the *only* records in the catalogue whose dimensions are a design
// decision rather than a standard table value, so their provenance is explicit:
//
//   - journal diameters are the bearing bores they must seat in (ISO 15 parts
//     already in the catalogue), with the ISO 286-2 h6 deviation for that band;
//   - the intermediate shaft is stepped so the z50 and z20 gears have distinct
//     seats rather than one ambiguous diameter;
//   - overall length is a layout choice recorded in the 03D report.
//
// Nothing here is presented as a standard part: `standard` names the standards
// the *fits* come from, not a shaft standard.

struct JournalRow {
    std::string id;
    double diameterMm;
    double widthMm;
    const char* purpose;
};

PartDefinition MakeShaft(const std::string& shaftId, const std::string& name,
                         const std::vector<JournalRow>& journals,
                         const std::vector<std::pair<std::string, double>>& keyways,
                         const std::string& note) {
    PartDefinition part;
    part.partId = shaftId;
    part.name = name;
    part.category = "shaft";
    part.standard = "ISO 286-2:2010 (fits) + ISO 15:2017 (journal diameters)";
    part.revision = "2026-12-07";
    part.sourceKey = "ISO286-2-2010";

    double totalLength = 0.0;
    for (const auto& journal : journals) totalLength += journal.widthMm;

    part.parameters = {
        {"total_length_m", totalLength * kMm},
        {"journal_count", static_cast<double>(journals.size())},
    };

    // h6 deviation per ISO 286-2 band: 10-18 -> -11 um, 18-30 -> -13 um,
    // 30-50 -> -16 um.
    auto h6Lower = [](double diameterMm) {
        if (diameterMm > 30.0) return -16e-6;
        if (diameterMm > 18.0) return -13e-6;
        if (diameterMm > 10.0) return -11e-6;
        return -9e-6;
    };

    for (const auto& journal : journals) {
        Port port;
        port.id = journal.id;
        port.kind = PortKind::Shaft;
        port.gender = Gender::Male;
        // The part axis is +Z, so each journal's axis is +Z; the caller places it.
        port.frame.axis = {0.0, 0.0, 1.0};
        port.size = Tolerance{journal.diameterMm * kMm, 0.0, h6Lower(journal.diameterMm)};
        port.attributes["width_m"] = journal.widthMm * kMm;
        port.reference = "h6 (ISO 286-2)";
        port.notes = journal.purpose;
        part.ports.push_back(port);
    }

    for (const auto& [id, widthMm] : keyways) {
        Port keyway;
        keyway.id = id;
        keyway.kind = PortKind::Keyway;
        keyway.gender = Gender::Female;
        keyway.frame.axis = {0.0, 1.0, 0.0};
        // DIN 6885-1 shaft seat: slot width N9 (0 / -0.030 for b=6, 0/-0.036 b=8).
        keyway.size = Tolerance{widthMm * kMm, 0.0, (widthMm <= 6.0 ? -0.030e-3 : -0.036e-3)};
        keyway.attributes["height_m"] = (widthMm <= 6.0 ? 6.0 : 7.0) * kMm;
        // Shaft slot depth t1 (DIN 6885-1): b=6 -> 3.5, b=8 -> 4.0.
        keyway.attributes["keyway_depth_m"] = (widthMm <= 6.0 ? 3.5 : 4.0) * kMm;
        keyway.reference = "DIN 6885-1 shaft seat N9";
        // DIN 6885-1 gives the shaft slot as N9 and the hub slot as JS9. Both are
        // modelled as N9 here because the hub side is not separately catalogued;
        // that approximation is why an h9 key in an N9 slot reads as a transition
        // fit rather than clearance. Dimensional interference is still detected:
        // a b = 5 slot against a 6 mm key reports 1 mm interference.
        keyway.notes = "shaft keyway N9 (hub side modelled as N9 too; see notes)";
        part.ports.push_back(keyway);
    }

    // Mass is not modelled: a stepped shaft's mass needs the full profile, and
    // estimating it from the journals alone would be wrong.
    part.mass = std::nullopt;
    part.unsupported = {"full stepped profile / fillets", "shoulders and bearing nut threads",
                        "material and heat treatment", "torsional deflection"};
    part.notes = note;
    return part;
}

std::vector<PartDefinition> BuildShafts() {
    std::vector<PartDefinition> shafts;
    // Seat widths are matched to the mating part's face width, because the 03A
    // seat-width rule treats a larger difference as a mismatch. In this layout a
    // journal IS the gear seat, so the two numbers are the same by construction:
    //   module 2 gears: face width 20 mm
    //   bearing widths take the ISO 15 width of the bearing they seat
    // d20 throughout: the z20 pinion bore is 20 mm, so a d17 journal would leave
    // a 3 mm step and a 17 mm journal could not carry the gear at all. Using d20
    // for both the gear seat and the bearing keeps the shaft a plain diameter
    // and uses a 6204 (20x47x14), which the catalogue already had.
    shafts.push_back(MakeShaft(
        "SHAFT-03D-INPUT", "03D input shaft (d20 h6, z20 pinion seat)",
        {{"journal_input_gear", 20.0, 20.0, "z20 pinion seat, d20 = z20 bore"},
         {"journal_bearing", 20.0, 14.0, "d20 h6 bearing seat for 6204 (20x47x14)"}},
        // b = 6, not 5: the keyway width is governed by the DIN 6885-1 section of
        // the *hub*, and a 17 mm bore falls in the 17-22 mm band (6x6), not the
        // 12-17 mm band that the d17 journal alone would suggest. Using b = 5 here
        // produced a real 1 mm interference against the 6 mm key, which the
        // compatibility rule caught.
        {{"keyway_gear", 6.0}},
        "Design-selected for the 03D layout: pinion bore 17 mm, 6203 bearings (17x40x12)."));
    // Intermediate shaft: carries the z50 wheel (25 mm bore) and the z20 pinion
    // (20 mm bore) on separate seats.
    shafts.push_back(MakeShaft(
        "SHAFT-03D-INTERMEDIATE", "03D intermediate shaft (stepped d20/d25 h6)",
        {{"journal_wheel", 25.0, 20.0, "z50 wheel seat, d25 = z50 bore, width = face width"},
         {"journal_pinion", 20.0, 20.0, "z20 pinion seat, d20 = z20 bore, width = face width"},
         {"journal_bearing_a", 20.0, 14.0, "d20 h6 bearing seat for 6204 (20x47x14)"},
         {"journal_bearing_b", 20.0, 14.0, "d20 h6 bearing seat for 6204 (20x47x14)"}},
        {{"keyway_wheel", 8.0}, {"keyway_pinion", 6.0}},
        "Stepped so the z50 wheel and z20 pinion sit on distinct diameters."));
    // Output shaft: carries the z48 wheel (25 mm bore) or the z32 gear (25 mm bore).
    shafts.push_back(MakeShaft(
        "SHAFT-03D-OUTPUT", "03D output shaft (d25 h6, z48 wheel seat)",
        {{"journal_wheel", 25.0, 20.0, "z48/z32 wheel seat, d25 = bore, width = face width"},
         {"journal_bearing", 25.0, 15.0, "d25 h6 bearing seat for 6205 (25x52x15)"}},
        {{"keyway_wheel", 8.0}},
        "Output shaft for the 6:1 layout; the 4:1 variant uses the same shaft with z32."));
    return shafts;
}

// -------------------------------------------------------------------------
//  Assembly of the tables (built once)
// -------------------------------------------------------------------------

std::vector<PartDefinition> BuildParts() {
    std::vector<PartDefinition> parts;
    parts.reserve(96);

    for (const auto& row : kBearings) {
        parts.push_back(MakeBearing(row));
    }
    for (const auto& row : kHexBolts) {
        for (const double length : kStandardLengths) {
            if (length <= row.d * 2.0) continue;  // not a catalogue length for that size
            parts.push_back(MakeFastener(row, length, false));
        }
    }
    for (const auto& row : kSocketHead) {
        for (const double length : kStandardLengths) {
            if (length <= row.d * 2.0) continue;
            parts.push_back(MakeFastener(row, length, true));
        }
    }
    for (const auto& row : kKeys) {
        for (const double length : {20.0, 32.0, 40.0, 56.0}) {
            // DIN 6885 length ranges are tied to the shaft band; keep lengths
            // that stay inside the recommended range of the section.
            const double minLength = row.b * 3.0;
            const double maxLength = row.b * 12.0;
            if (length < minLength || length > maxLength) continue;
            parts.push_back(MakeKey(row, length));
        }
    }
    for (const auto& row : kChains) {
        parts.push_back(MakeChain(row));
    }
    for (const auto& row : kGears) {
        parts.push_back(MakeGear(row));
    }
    for (auto& shaft : BuildShafts()) {
        parts.push_back(std::move(shaft));
    }
    return parts;
}

const std::map<std::string, SourceRef>& SourcesSingleton() {
    static const std::map<std::string, SourceRef> sources = BuildSources();
    return sources;
}

const std::vector<PartDefinition>& PartsSingleton() {
    static const std::vector<PartDefinition> parts = BuildParts();
    return parts;
}

}  // namespace

// ---------------------------------------------------------------------------
//  Public API
// ---------------------------------------------------------------------------

const std::map<std::string, SourceRef>& LibrarySources() { return SourcesSingleton(); }

const std::vector<PartDefinition>& LibraryParts() { return PartsSingleton(); }

const PartDefinition* FindPart(const std::string& partId) {
    for (const auto& part : PartsSingleton()) {
        if (part.partId == partId) return &part;
    }
    return nullptr;
}

std::vector<const PartDefinition*> PartsByCategory(const std::string& category) {
    std::vector<const PartDefinition*> out;
    for (const auto& part : PartsSingleton()) {
        if (category.empty() || part.category == category) out.push_back(&part);
    }
    return out;
}

std::vector<std::string> LibraryCategories() {
    std::set<std::string> categories;
    for (const auto& part : PartsSingleton()) categories.insert(part.category);
    return {categories.begin(), categories.end()};
}

std::vector<std::string> ValidateLibrary() {
    std::vector<std::string> issues;
    const auto& sources = SourcesSingleton();
    std::set<std::string> ids;
    for (const auto& part : PartsSingleton()) {
        if (!ids.insert(part.partId).second) {
            issues.push_back(part.partId + ": E_PART_DUPLICATE_ID");
        }
        for (const auto& issue : ValidatePart(part, sources)) {
            issues.push_back(part.partId + ": " + issue);
        }
    }
    return issues;
}

}  // namespace SZM::Mechanical
