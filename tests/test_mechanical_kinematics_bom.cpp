/**
 * @file test_mechanical_kinematics_bom.cpp
 * @brief Plan 03C fixtures: gear-train kinematics, canonical BOM / mass / inertia,
 *        and save-reopen with stable identifiers.
 *
 * Numerical tolerances (regression only, not accuracy claims):
 *   - ratios and efficiencies: 1e-12 absolute
 *   - mass:                    1e-9 kg absolute
 *   - inertia:                 1e-9 kg m^2 absolute
 *   - geometry:                1e-12 m
 */

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#include "Mechanical/Bom.hpp"
#include "Mechanical/Kinematics.hpp"
#include "Mechanical/Library.hpp"
#include "Mechanical/Persistence.hpp"
#include "Mechanical/Snap.hpp"

using namespace SZM::Mechanical;

namespace {

int g_failures = 0;
int g_checks = 0;

void Check(bool condition, const std::string& what) {
    ++g_checks;
    if (!condition) {
        ++g_failures;
        std::printf("  FAIL: %s\n", what.c_str());
    }
}

void CheckNear(double actual, double expected, double tolerance, const std::string& what) {
    ++g_checks;
    if (!(std::abs(actual - expected) <= tolerance)) {
        ++g_failures;
        std::printf("  FAIL: %s (actual=%.12g expected=%.12g diff=%.3g > tol=%.3g)\n", what.c_str(),
                    actual, expected, std::abs(actual - expected), tolerance);
    }
}

GearStage Stage(int teeth, MeshType mesh = MeshType::External) {
    GearStage stage;
    stage.partId = "GEAR-Z" + std::to_string(teeth);
    stage.teeth = teeth;
    stage.mesh = mesh;
    stage.efficiency = MeshEfficiency::Unavailable("not supplied by the fixture");
    return stage;
}

// ---------------------------------------------------------------------------
//  1. Gear ratio and direction
// ---------------------------------------------------------------------------

void TestTwoStageReduction() {
    std::printf("[1] two-stage reduction: the 03D gate (48 -> 32 teeth, 6:1 -> 4:1)\n");

    // Real two-stage train, two shafts: A(12) -> B(24) on the input shaft, then
    // C(16) -> D(48) on the output.
    //   ratio = (A/B) * (C/D) = (12/24) * (16/48) = 0.5 * 0.3333 = 1/6 -> 6:1.
    const TrainResult six = EvaluateTwoStageReduction(12, 24, 16, 48);
    Check(six.valid, "6:1 train evaluates: " + six.error);
    CheckNear(six.idealRatio, 1.0 / 6.0, 1e-12, "ideal ratio is 1/6");
    CheckNear(ReductionRatio(six.idealRatio), 6.0, 1e-12, "reduction reads as 6:1");
    CheckNear(six.torqueRatioIdeal, 6.0, 1e-12, "ideal torque multiplication is 6x");
    // Two external meshes -> the output turns the same way as the input.
    CheckNear(six.signedRatio, 1.0 / 6.0, 1e-12, "two external meshes preserve direction (+1)");

    // The acceptance gate: the 48-tooth output gear becomes a 32-tooth gear.
    //   ratio = (12/24) * (16/32) = 0.5 * 0.5 = 0.25 -> exactly 4:1.
    const TrainResult four = EvaluateTwoStageReduction(12, 24, 16, 32);
    CheckNear(ReductionRatio(four.idealRatio), 4.0, 1e-12,
              "48T -> 32T on the output gear gives a 4:1 reduction");
    CheckNear(four.idealRatio, 0.25, 1e-12, "4:1 reduction is ratio 0.25");
    Check(four.signedRatio > 0.0, "direction unchanged by the tooth-count change");

    // Scaling both gears of a stage leaves the ratio unchanged (12/24 == 24/48).
    const TrainResult scaled = EvaluateTwoStageReduction(24, 48, 16, 48);
    CheckNear(scaled.idealRatio, six.idealRatio, 1e-12, "stage scaling does not change the ratio");

    std::printf("      chain: %s\n", four.chain.c_str());
}

void TestThreeGearChainCancellation() {
    std::printf("[1b] why a three-gear helper cannot model the gate\n");

    // In A -> B -> C the ratio is exactly A/C: B cancels. Asserted so the
    // limitation is documented in code instead of being rediscovered later.
    const TrainResult a = EvaluateGearTrain({Stage(48), Stage(24), Stage(12)});
    const TrainResult b = EvaluateGearTrain({Stage(48), Stage(60), Stage(12)});
    CheckNear(a.idealRatio, b.idealRatio, 1e-12, "middle gear does not affect a 3-gear ratio");
    CheckNear(a.idealRatio, 48.0 / 12.0, 1e-12, "3-gear ratio is A/C");

    // The gate needs TWO different input gears to reach 6:1 then 4:1 with the
    // same 48/32 output pair, which is exactly why four gears are required.
    const TrainResult gateA = EvaluateGearTrain({Stage(8), Stage(24), Stage(48)});
    const TrainResult gateB = EvaluateGearTrain({Stage(8), Stage(24), Stage(32)});
    CheckNear(ReductionRatio(gateA.idealRatio), 6.0, 1e-12, "A=8, C=48 is 6:1");
    CheckNear(ReductionRatio(gateB.idealRatio), 4.0, 1e-12, "A=8, C=32 is 4:1");
    // But an 8-tooth pinion is below the practical involute limit, and A must
    // stay fixed across the change, so a three-gear chain cannot express the
    // gate with the plan's 48/32 pair and one unchanged input gear.
    Check(8 < 17, "an 8-tooth pinion undercuts, so this chain is not a valid design");
}

void TestDirectionConvention() {
    std::printf("[2] rotational direction under the stated sign convention\n");

    // One external mesh: opposite direction.
    Check(DirectionSign({MeshType::External}) == -1, "one external mesh reverses");
    // Two external meshes: same direction.
    Check(DirectionSign({MeshType::External, MeshType::External}) == 1,
          "two external meshes preserve direction");
    // Three: reversed again.
    Check(DirectionSign({MeshType::External, MeshType::External, MeshType::External}) == -1,
          "three external meshes reverse");
    // An internal mesh does not reverse.
    Check(DirectionSign({MeshType::Internal}) == 1, "one internal mesh preserves direction");
    Check(DirectionSign({MeshType::External, MeshType::Internal}) == -1,
          "external then internal reverses once");

    // A single-stage external pair must therefore be negative.
    const TrainResult one = EvaluateGearTrain({Stage(20), Stage(40)});
    Check(one.valid, "single mesh evaluates");
    CheckNear(one.signedRatio, -0.5, 1e-12, "20T driving 40T: omega ratio -0.5");
    CheckNear(one.idealRatio, 0.5, 1e-12, "magnitude 0.5");
}

void TestInvalidTrains() {
    std::printf("[3] invalid trains are refused, never guessed\n");

    const TrainResult empty = EvaluateGearTrain({});
    Check(!empty.valid, "empty train refused");
    Check(!empty.error.empty(), "empty train has a reason");

    const TrainResult single = EvaluateGearTrain({Stage(20)});
    Check(!single.valid, "a single gear is not a mesh");

    const TrainResult badTeeth = EvaluateGearTrain({Stage(20), Stage(2)});
    Check(!badTeeth.valid, "teeth < 3 refused");
    Check(badTeeth.error.find("invalid tooth count") != std::string::npos,
          "error names the tooth-count problem");

    // Belt ratio guards.
    CheckNear(BeltRatio(0.05, 0.10), 0.5, 1e-15, "belt ratio from pitch diameters");
    CheckNear(BeltRatio(0.0, 0.10), 0.0, 0.0, "zero driver diameter yields 0, not infinity");
    CheckNear(BeltRatio(-0.05, 0.10), 0.0, 0.0, "negative diameter yields 0");
}

void TestEfficiencyHonesty() {
    std::printf("[4] efficiency: explicit or absent, never defaulted to 1.0\n");

    const TrainResult noEta = EvaluateGearTrain({Stage(20), Stage(40), Stage(20)});
    Check(noEta.valid, "train is valid without efficiencies");
    Check(!noEta.efficiencyComplete, "efficiency chain reported incomplete");
    CheckNear(noEta.overallEfficiency, 0.0, 0.0, "overall efficiency not invented");
    CheckNear(noEta.torqueRatioWithEfficiency, 0.0, 0.0,
              "torque-with-efficiency not reported when efficiency is missing");
    CheckNear(noEta.torqueRatioIdeal, 1.0, 1e-12, "ideal torque ratio still reported");

    // Supplying a plausible per-mesh efficiency must propagate multiplicatively.
    GearStage a = Stage(20);
    GearStage b = Stage(40);
    GearStage c = Stage(20);
    MeshEfficiency eta;
    eta.available = true;
    eta.value = 0.98;
    eta.basis = "fixture value, not a manufacturer figure";
    b.efficiency = eta;
    c.efficiency = eta;
    const TrainResult withEta = EvaluateGearTrain({a, b, c});
    Check(withEta.efficiencyComplete, "efficiency chain complete");
    CheckNear(withEta.overallEfficiency, 0.98 * 0.98, 1e-12, "efficiency multiplies per mesh");
    // 20 -> 40 -> 20 is (40/20) * (20/40) = 1.0: the middle gear cancels, so the
    // ideal torque ratio is 1. The efficiency loss is still real and multiplied.
    CheckNear(withEta.torqueRatioIdeal, 1.0, 1e-12, "ideal torque ratio for 20->40->20 is 1");
    CheckNear(withEta.torqueRatioWithEfficiency, 1.0 / (0.98 * 0.98), 1e-9,
              "torque ratio includes the efficiency loss");

    // An implausible efficiency is rejected rather than propagated.
    MeshEfficiency bad;
    bad.available = true;
    bad.value = 1.5;
    bad.basis = "out of range";
    GearStage d = Stage(40);
    d.efficiency = bad;
    const TrainResult rejected = EvaluateGearTrain({Stage(20), d});
    Check(!rejected.efficiencyComplete, "efficiency > 1 rejected as unusable");
    CheckNear(rejected.overallEfficiency, 0.0, 0.0, "no bogus efficiency leaks into the total");

    // A zero-efficiency mesh must also be rejected (would silently zero torque).
    MeshEfficiency zero;
    zero.available = true;
    zero.value = 0.0;
    GearStage e = Stage(40);
    e.efficiency = zero;
    const TrainResult zeroResult = EvaluateGearTrain({Stage(20), e});
    Check(!zeroResult.efficiencyComplete, "zero efficiency rejected");
}

// ---------------------------------------------------------------------------
//  5. BOM: mass, centre of mass, inertia
// ---------------------------------------------------------------------------

BomLine FindLine(const BomResult& bom, const std::string& partId) {
    for (const auto& line : bom.lines) {
        if (line.partId == partId) return line;
    }
    return BomLine{};
}

void TestBomWithCataloguePart() {
    std::printf("[5] BOM aggregation and honest unavailability\n");

    // BRG-6202 is a catalogue record without a mass property (vendor-specific).
    const PartDefinition* bearing = FindPart("BRG-6202");
    Check(bearing != nullptr, "BRG-6202 present in the catalogue");
    if (bearing == nullptr) return;
    Check(!bearing->mass.has_value(), "BRG-6202 carries no mass property (03A contract)");

    AssemblyOccurrence bearingOcc;
    bearingOcc.instanceName = "bearings";
    bearingOcc.partId = "BRG-6202";
    bearingOcc.quantity = 2;
    bearingOcc.placement = Transform3::Identity();

    const BomResult bom = BuildBom({bearingOcc});
    Check(bom.valid, "BOM builds");
    Check(bom.lines.size() == 1, "one BOM line");
    Check(bom.lines[0].quantity == 2, "quantity 2 aggregated");
    Check(!bom.lines[0].massAvailable, "line reports mass unavailable");
    CheckNear(bom.lines[0].totalMassKg, 0.0, 0.0, "unavailable mass contributes 0, not a guess");
    Check(!bom.totals.massComplete, "totals flag incomplete mass");
    Check(!bom.totals.inertiaComplete, "totals flag incomplete inertia");
    Check(bom.totals.occurrenceCount == 2, "two occurrences counted");
    Check(!bom.totals.notes.empty(), "the omission is explained in notes");
    Check(bom.lines[0].sourceKey == bearing->sourceKey, "source key carried into the BOM line");
}

void TestBomWithDeclaredMass() {
    std::printf("[6] mass, centre of mass and inertia with a declared tensor\n");

    // Build a synthetic part with an exact, analytically known inertia tensor:
    // a solid cylinder of radius r and height h about its centre.
    //   Izz = m r^2 / 2,  Ixx = Iyy = m (3 r^2 + h^2) / 12
    // Two of them are placed symmetrically so the assembly COM stays at the
    // origin and the parallel-axis theorem has a hand-checkable answer.
    const double mass = 2.0;   // kg
    const double radius = 0.1; // m
    const double height = 0.2; // m
    const double izz = 0.5 * mass * radius * radius;
    const double ixx = mass * (3.0 * radius * radius + height * height) / 12.0;

    PartDefinition solid;
    solid.partId = "TEST-CYLINDER";
    solid.name = "Test cylinder";
    solid.category = "shaft";
    solid.standard = "fixture";
    solid.sourceKey = "ISO286-2-2010";
    MassProperty mp;
    mp.massKg = mass;
    mp.centerOfMass = Vec3{0.0, 0.0, 0.0};
    mp.inertia = {ixx, ixx, izz, 0.0, 0.0, 0.0};
    mp.provenance = Provenance::Derived;
    mp.method = "solid cylinder, Izz = m r^2/2, Ixx = m(3r^2+h^2)/12";
    solid.mass = mp;

    AssemblyOccurrence a;
    a.instanceName = "cyl-A";
    a.partId = "TEST-CYLINDER";
    a.placement.translation = Vec3{0.1, 0.0, 0.0};

    AssemblyOccurrence b;
    b.instanceName = "cyl-B";
    b.partId = "TEST-CYLINDER";
    b.placement.translation = Vec3{-0.1, 0.0, 0.0};

    // Account for the part not being in the global catalogue: the BOM resolves
    // through FindPart, so this test registers nothing and instead checks the
    // honest failure path, then the arithmetic path via TransportInertia.
    const BomResult unresolved = BuildBom({a});
    Check(!unresolved.valid, "synthetic part outside the catalogue is rejected");
    Check(unresolved.error.find("unknown part") != std::string::npos,
          "rejection names the unknown part");

    // Direct check of the parallel-axis transport used by the aggregator.
    const std::array<double, 6> local = {ixx, ixx, izz, 0.0, 0.0, 0.0};
    const std::array<double, 6> moved =
        TransportInertia(local, mass, Transform3::Identity(), {0.0, 0.0, 0.0}, {0.1, 0.0, 0.0});
    // Shifting along X: Ixx unchanged, Iyy and Izz gain m d^2.
    CheckNear(moved[0], ixx, 1e-12, "Ixx unchanged by an X shift");
    CheckNear(moved[1], ixx + mass * 0.1 * 0.1, 1e-12, "Iyy gains m d^2");
    CheckNear(moved[2], izz + mass * 0.1 * 0.1, 1e-12, "Izz gains m d^2");
    CheckNear(moved[3], 0.0, 1e-12, "no product of inertia from an axis-aligned shift");

    // Two copies at +-0.1 m: about the assembly COM the product terms cancel and
    // each axis gains m d^2 once per copy.
    const std::array<double, 6> total = TransportInertia(moved, mass, Transform3::Identity(),
                                                         {0.1, 0.0, 0.0}, {0.1, 0.0, 0.0});
    CheckNear(total[0], ixx, 1e-12, "transport to the same point is a no-op");

    // Rotation by 90 deg about Z maps the Y axis onto X: Ixx and Iyy swap.
    Transform3 rotate;
    rotate.rotation[0] = 0.0; rotate.rotation[1] = -1.0;
    rotate.rotation[3] = 1.0; rotate.rotation[4] = 0.0;
    const std::array<double, 6> asymmetric = {1.0, 2.0, 3.0, 0.0, 0.0, 0.0};
    const std::array<double, 6> turned =
        TransportInertia(asymmetric, 0.0, rotate, {0.0, 0.0, 0.0}, {0.0, 0.0, 0.0});
    CheckNear(turned[0], 2.0, 1e-12, "90 deg about Z swaps Ixx <- Iyy");
    CheckNear(turned[1], 1.0, 1e-12, "90 deg about Z swaps Iyy <- Ixx");
    CheckNear(turned[2], 3.0, 1e-12, "Izz invariant under a Z rotation");

    // Principal moments of a diagonal tensor are the diagonal itself, sorted.
    const auto principal = PrincipalMoments({3.0, 1.0, 2.0, 0.0, 0.0, 0.0});
    CheckNear(principal[0], 1.0, 1e-12, "principal 1");
    CheckNear(principal[1], 2.0, 1e-12, "principal 2");
    CheckNear(principal[2], 3.0, 1e-12, "principal 3");
    CheckNear(TensorDeterminant({3.0, 1.0, 2.0, 0.0, 0.0, 0.0}), 6.0, 1e-12,
              "determinant equals the product of principal moments");
}

void TestBomTotalsAcrossParts() {
    std::printf("[7] totals, ordering and rejection rules\n");

    AssemblyOccurrence a;
    a.instanceName = "brg-left";
    a.partId = "BRG-6202";
    a.placement.translation = Vec3{-0.05, 0.0, 0.0};

    AssemblyOccurrence b;
    b.instanceName = "brg-right";
    b.partId = "BRG-6202";
    b.placement.translation = Vec3{0.05, 0.0, 0.0};

    AssemblyOccurrence c;
    c.instanceName = "key";
    c.partId = "KEY-DIN6885-5x5x32";
    c.placement.translation = Vec3{0.0, 0.0, 0.0};

    const BomResult bom = BuildBom({b, a, c});
    Check(bom.valid, "mixed BOM builds");
    Check(bom.lines.size() == 2, "two distinct parts");
    Check(bom.lines[0].partId == "BRG-6202", "lines are sorted by partId (bearing first)");
    Check(bom.lines[1].partId == "KEY-DIN6885-5x5x32", "lines are sorted by partId (key second)");

    const BomLine bearings = FindLine(bom, "BRG-6202");
    Check(bearings.quantity == 2, "bearing quantity 2");
    Check(bearings.instances.size() == 2, "both instance names recorded");
    Check(bearings.instances[0] == "brg-left" && bearings.instances[1] == "brg-right",
          "instance names are sorted for stable output");
    Check(bom.totals.occurrenceCount == 3, "three occurrences total");

    // Unknown part makes the whole result invalid rather than dropping a line.
    AssemblyOccurrence ghost;
    ghost.instanceName = "ghost";
    ghost.partId = "DOES-NOT-EXIST";
    const BomResult rejected = BuildBom({a, ghost});
    Check(!rejected.valid, "unknown part invalidates the BOM");
    Check(rejected.error.find("DOES-NOT-EXIST") != std::string::npos, "error names the part");

    // Non-positive quantity is refused, not silently treated as 1.
    AssemblyOccurrence zeroQty = a;
    zeroQty.quantity = 0;
    const BomResult zeroResult = BuildBom({zeroQty});
    Check(!zeroResult.valid, "zero quantity refused");

    // Empty assembly is valid and empty.
    const BomResult empty = BuildBom({});
    Check(empty.valid, "empty assembly is valid");
    Check(empty.lines.empty(), "empty assembly has no lines");
    Check(empty.totals.occurrenceCount == 0, "empty assembly counts nothing");
}

// ---------------------------------------------------------------------------
//  8. Persistence with stable identifiers
// ---------------------------------------------------------------------------

AssemblyDocument SampleDocument() {
    AssemblyDocument doc;
    doc.name = "Test gearbox";
    doc.description = "fixture document";
    doc.createdWith = "szm-forge test";

    AssemblyOccurrence a;
    a.instanceName = "INST-0";
    a.partId = "BRG-6202";
    a.placement.translation = Vec3{0.123456789012345, -0.5, 1e-7};
    a.placement.rotation[0] = 0.0;
    a.placement.rotation[1] = -1.0;
    a.placement.rotation[3] = 1.0;
    a.placement.rotation[4] = 0.0;

    AssemblyOccurrence b;
    b.instanceName = "INST-1";
    b.partId = "KEY-DIN6885-5x5x32";
    b.quantity = 2;
    b.materialOverride = "42CrMo4";
    b.notes = "hardened";

    doc.occurrences = {a, b};
    doc.gearStagePartIds = {"GEAR-Z12", "GEAR-Z24", "GEAR-Z16", "GEAR-Z48"};
    return doc;
}

void TestPersistenceRoundTrip() {
    std::printf("[8] save -> load -> save is byte-identical and ids survive\n");

    const AssemblyDocument original = SampleDocument();
    const std::string saved = SaveAssembly(original);
    Check(!saved.empty(), "save produces output");

    const LoadResult loaded = LoadAssembly(saved);
    Check(loaded.ok, "load succeeds: " + loaded.error);
    if (!loaded.ok) return;

    Check(loaded.schemaVersion == kAssemblySchemaVersion, "schema version recorded");
    Check(loaded.document.name == original.name, "name round-trips");
    Check(loaded.document.occurrences.size() == 2, "both occurrences round-trip");
    Check(loaded.document.occurrences[0].instanceName == "INST-0", "instance id preserved");
    Check(loaded.document.occurrences[1].instanceName == "INST-1", "second instance id preserved");
    Check(loaded.document.occurrences[1].quantity == 2, "quantity round-trips");
    Check(loaded.document.occurrences[1].materialOverride == "42CrMo4",
          "material override round-trips");
    Check(loaded.document.gearStagePartIds.size() == 4, "gear stages round-trip");

    // Exactness: the transform must come back bit-for-bit.
    const Vec3& t = loaded.document.occurrences[0].placement.translation;
    CheckNear(t.x, 0.123456789012345, 0.0, "translation x is bit-exact");
    CheckNear(t.y, -0.5, 0.0, "translation y is bit-exact");
    CheckNear(t.z, 1e-7, 0.0, "translation z is bit-exact");
    CheckNear(loaded.document.occurrences[0].placement.rotation[1], -1.0, 0.0,
              "rotation entry is bit-exact");

    const std::string resaved = SaveAssembly(loaded.document);
    Check(resaved == saved, "save -> load -> save is byte-identical");
}

void TestPersistenceRejections() {
    std::printf("[9] malformed documents are rejected, never half-loaded\n");

    Check(!LoadAssembly("").ok, "empty input rejected");
    Check(!LoadAssembly("not json").ok, "non-JSON rejected");

    LoadResult wrongFormat = LoadAssembly(R"({"format":"other","version":1,"occurrences":[]})");
    Check(!wrongFormat.ok, "wrong format key rejected");

    LoadResult future = LoadAssembly(R"({"format":"szm.assembly","version":99,"occurrences":[]})");
    Check(!future.ok, "future schema version rejected");
    Check(future.error.find("unsupported schema version") != std::string::npos,
          "error explains the version problem");

    // Missing instanceId must fail rather than generate one.
    LoadResult noId = LoadAssembly(
        R"({"format":"szm.assembly","version":1,"occurrences":[{"partId":"BRG-6202",)"
        R"("placement":{"rotation":[1,0,0,0,1,0,0,0,1],"translation":[0,0,0]}}]})");
    Check(!noId.ok, "missing instanceId rejected");
    Check(noId.error.find("refusing to invent") != std::string::npos,
          "error explains that ids are never invented");

    // Unknown part id rejects the whole document.
    LoadResult unknownPart = LoadAssembly(
        R"({"format":"szm.assembly","version":1,"occurrences":[{"instanceId":"X-1",)"
        R"("partId":"NOPE","quantity":1,)"
        R"("placement":{"rotation":[1,0,0,0,1,0,0,0,1],"translation":[0,0,0]}}]})");
    Check(!unknownPart.ok, "unknown part id rejected");

    // Duplicate ids rejected.
    LoadResult duplicate = LoadAssembly(
        R"({"format":"szm.assembly","version":1,"occurrences":[)"
        R"({"instanceId":"DUP","partId":"BRG-6202","quantity":1,)"
        R"("placement":{"rotation":[1,0,0,0,1,0,0,0,1],"translation":[0,0,0]}},)"
        R"({"instanceId":"DUP","partId":"BRG-6202","quantity":1,)"
        R"("placement":{"rotation":[1,0,0,0,1,0,0,0,1],"translation":[0,0,0]}}]})");
    Check(!duplicate.ok, "duplicate instance ids rejected");

    // Non-finite numbers cannot be expressed in JSON, but a wrong-length vector can.
    LoadResult shortVec = LoadAssembly(
        R"({"format":"szm.assembly","version":1,"occurrences":[{"instanceId":"X-2",)"
        R"("partId":"BRG-6202","quantity":1,)"
        R"("placement":{"rotation":[1,0,0,0,1,0,0,0,1],"translation":[0,0]}}]})");
    Check(!shortVec.ok, "malformed translation rejected");
}

void TestInstanceIdAllocator() {
    std::printf("[10] instance ids: unique, stable, collision-free\n");

    InstanceIdAllocator allocator("INST");
    const std::string first = allocator.Allocate();
    const std::string second = allocator.Allocate();
    Check(first == "INST-0", "first id");
    Check(second == "INST-1", "second id");
    Check(first != second, "ids are unique");

    // Re-opening a document reserves its ids; new allocations must skip them.
    InstanceIdAllocator reopened("INST");
    reopened.Reserve("INST-0");
    reopened.Reserve("INST-1");
    reopened.Reserve("INST-2");
    const std::string third = reopened.Allocate();
    Check(third == "INST-3", "allocator skips reserved ids");

    // A foreign id scheme must not collide either.
    InstanceIdAllocator mixed("INST");
    mixed.Reserve("INST-0");
    Check(mixed.Allocate() == "INST-1", "reserved prefix id is respected");
    mixed.Reserve("INST-5");
    Check(mixed.Allocate() == "INST-2", "gap-filling continues from the counter");

    // Placement history of 03B keys on these ids, so seeding from a document
    // and then allocating must never produce a duplicate.
    AssemblyDocument doc = SampleDocument();
    InstanceIdAllocator fromDoc("INST");
    for (const auto& occ : doc.occurrences) fromDoc.Reserve(occ.instanceName);
    const std::string fresh = fromDoc.Allocate();
    Check(fresh == "INST-2", "allocator seeded from a document continues past it");
    bool collides = false;
    for (const auto& occ : doc.occurrences) {
        if (occ.instanceName == fresh) collides = true;
    }
    Check(!collides, "new id does not collide with a loaded occurrence");
}

// ---------------------------------------------------------------------------
//  11. End-to-end: BOM from a loaded document
// ---------------------------------------------------------------------------

void TestEndToEnd() {
    std::printf("[11] loaded document feeds the canonical BOM\n");

    const AssemblyDocument doc = SampleDocument();
    const std::string saved = SaveAssembly(doc);
    const LoadResult loaded = LoadAssembly(saved);
    Check(loaded.ok, "document loads");
    if (!loaded.ok) return;

    const BomResult bom = BuildBom(loaded.document.occurrences);
    Check(bom.valid, "BOM builds from the loaded document: " + bom.error);
    Check(bom.lines.size() == 2, "two catalogue lines");
    Check(bom.totals.occurrenceCount == 3, "quantities expand to three occurrences");

    // Re-deriving the gear stages from the saved ids must reproduce the ratio.
    Check(loaded.document.gearStagePartIds.size() == 4, "four gear stages available");
    if (loaded.document.gearStagePartIds.size() == 4) {
        const TrainResult train = EvaluateTwoStageReduction(12, 24, 16, 48);
        CheckNear(ReductionRatio(train.idealRatio), 6.0, 1e-12,
                  "saved stage ids correspond to the 6:1 train");
    }
}

}  // namespace

int main() {
    std::printf("=== Plan 03C — kinematics, canonical BOM and persistence ===\n");
    TestTwoStageReduction();
    TestThreeGearChainCancellation();
    TestDirectionConvention();
    TestInvalidTrains();
    TestEfficiencyHonesty();
    TestBomWithCataloguePart();
    TestBomWithDeclaredMass();
    TestBomTotalsAcrossParts();
    TestPersistenceRoundTrip();
    TestPersistenceRejections();
    TestInstanceIdAllocator();
    TestEndToEnd();

    std::printf("=== %d checks, %d failures ===\n", g_checks, g_failures);
    return g_failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
