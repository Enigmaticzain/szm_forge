/**
 * @file test_assembly_constraint_diagnostics.cpp
 * @brief Assignment 24.001 — diagnose underconstrained and contradictory
 * assemblies before any simulation runs.
 *
 * Independent acceptance checks from the brief:
 *   1. Removing the hinge constraint increases relative freedom in its
 *      component; adding it back restores the previous DOF count
 *      (and removing the ground adds exactly the 6 rigid-body DOF).
 *   2. Demanding 0 mm and 5 mm on the same grounded slider reports the
 *      offending constraints by joint ID and never stamps the new
 *      revision solved; the body keeps its last consistent pose.
 *
 * Plus the negative fixtures the brief asks for: contradictory,
 * disconnected and free components, a redundant-but-consistent mate pair
 * (rank-based DOF, not rows-based), an all-grounded contradiction a
 * previous solver stamped solved, and a mate referencing an unregistered
 * body. AssemblyGraph health mapping (solver joint -> persisted mate /
 * occurrence IDs) is checked against the 17.001 stable references.
 *
 * Build and run (local g++ form; CMake registers the same target):
 *   g++ -std=c++20 -Wall -Wextra -I src -I <eigen-include> \
 *       src/Assembly/AssemblyGraph.cpp src/Assembly/KinematicSolver.cpp \
 *       src/Data/SceneGraph.cpp \
 *       tests/test_assembly_constraint_diagnostics.cpp \
 *       -o /tmp/test_assembly_constraint_diagnostics
 *   /tmp/test_assembly_constraint_diagnostics
 */

#include <cmath>
#include <cstdio>
#include <memory>
#include <string>

#include "Assembly/AssemblyGraph.hpp"
#include "Assembly/KinematicSolver.hpp"
#include "Assembly/KinematicTypes.hpp"
#include "Assembly/Mates.hpp"

using namespace SZM::Assembly;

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

bool Near(double a, double b, double tolerance) { return std::abs(a - b) <= tolerance; }

bool PoseNear(const Eigen::Isometry3d& a, const Eigen::Isometry3d& b, double tolerance) {
    if ((a.translation() - b.translation()).norm() > tolerance) return false;
    const Eigen::Matrix3d delta = a.rotation() * b.rotation().transpose();
    return Eigen::AngleAxisd(delta).angle() <= tolerance;
}

const ComponentReport* ComponentOf(const SolverDiagnostics& diag, uint32_t bodyId) {
    for (const auto& comp : diag.Components)
        for (const uint32_t id : comp.BodyIds)
            if (id == bodyId) return &comp;
    return nullptr;
}

const MateResidualReport* MateOf(const SolverDiagnostics& diag, const std::string& jointId) {
    for (const auto& mate : diag.Mates)
        if (mate.JointId == jointId) return &mate;
    return nullptr;
}

bool ConflictsMention(const SolverDiagnostics& diag, const std::string& needle) {
    for (const auto& line : diag.Conflicts)
        if (line.find(needle) != std::string::npos) return true;
    return false;
}

/// Test-local signed distance mate along the base body's Z axis (metres).
/// The solver diagnostics under test are mate-agnostic (they work through
/// IMate3D), so the 0 mm / 5 mm slider fixture lives here instead of
/// widening the production mate catalogue in Mates.hpp.
class DistanceMate final : public IMate3D {
public:
    uint32_t BodyA, BodyB;
    double TargetMeters;
    const RigidBodyState* StateA = nullptr;
    const RigidBodyState* StateB = nullptr;

    DistanceMate(uint32_t a, uint32_t b, double target)
        : BodyA(a), BodyB(b), TargetMeters(target) {}
    int GetConstraintCount() const override { return 1; }
    uint32_t GetBodyA_ID() const override { return BodyA; }
    uint32_t GetBodyB_ID() const override { return BodyB; }
    void BindStates(const RigidBodyState* a, const RigidBodyState* b) override {
        StateA = a; StateB = b;
    }
    double Eval(const Eigen::Isometry3d& tA, const Eigen::Isometry3d& tB) const {
        const Eigen::Vector3d axis = (tA.rotation() * Eigen::Vector3d::UnitZ()).normalized();
        return (tB.translation() - tA.translation()).dot(axis) - TargetMeters;
    }
    void EvaluateResidual(Eigen::VectorXd& r, int row) const override {
        if (StateA && StateB) r(row) = Eval(StateA->Transform, StateB->Transform);
    }
    void FillJacobian(Eigen::MatrixXd& J, int row, int colA, int colB) const override {
        if (!StateA || !StateB) return;
        const Eigen::Vector3d axis =
            (StateA->Transform.rotation() * Eigen::Vector3d::UnitZ()).normalized();
        if (colA >= 0) for (int i = 0; i < 3; ++i) J(row, colA + i) = -axis(i);
        if (colB >= 0) for (int i = 0; i < 3; ++i) J(row, colB + i) = axis(i);
        constexpr double kEps = 1e-6;
        const double base = Eval(StateA->Transform, StateB->Transform);
        for (int k = 0; k < 3; ++k) {
            Eigen::Vector3d e = Eigen::Vector3d::Zero(); e(k) = 1.0;
            const auto dR = Eigen::AngleAxisd(kEps, e).toRotationMatrix();
            if (colA >= 0) {
                Eigen::Isometry3d p = StateA->Transform; p.linear() = dR * p.linear();
                J(row, colA + 3 + k) = (Eval(p, StateB->Transform) - base) / kEps;
            }
            if (colB >= 0) {
                Eigen::Isometry3d p = StateB->Transform; p.linear() = dR * p.linear();
                J(row, colB + 3 + k) = (Eval(StateA->Transform, p) - base) / kEps;
            }
        }
    }
};

Eigen::Isometry3d Translation(double x, double y, double z) {
    Eigen::Isometry3d t = Eigen::Isometry3d::Identity();
    t.translation() = Eigen::Vector3d(x, y, z);
    return t;
}

} // namespace

int main() {
    std::printf("=== 24.001 constraint diagnostics ===\n");

    // ------------------------------------------------------------------
    // Acceptance 1 (+ ground removal): hinge freedom before/after.
    // ------------------------------------------------------------------
    std::printf("[hinge] grounded base + two-plate bolt (hinge) mate\n");
    SolverDiagnostics hingeDiag;
    {
        auto base = std::make_shared<RigidBodyState>(101, true);
        auto arm = std::make_shared<RigidBodyState>(102, false);
        base->Transform = Eigen::Isometry3d::Identity();
        arm->Transform = Translation(0.01, -0.02, 0.01);

        TwoPlateMatePorts ports;
        ports.BaseSeatingFace.LocalOriginMeters = Eigen::Vector3d(0.0, 0.0, 0.006);
        ports.BaseSeatingFace.LocalAxis = Eigen::Vector3d::UnitZ();
        ports.MovingSeatingFace.LocalOriginMeters = Eigen::Vector3d::Zero();
        ports.MovingSeatingFace.LocalAxis = -Eigen::Vector3d::UnitZ();
        ports.BaseClearanceHole.LocalOriginMeters = Eigen::Vector3d(0.0, 0.0, 0.006);
        ports.BaseClearanceHole.LocalAxis = Eigen::Vector3d::UnitZ();
        ports.MovingClearanceHole.LocalOriginMeters = Eigen::Vector3d::Zero();
        ports.MovingClearanceHole.LocalAxis = Eigen::Vector3d::UnitZ();

        TwoPlateMateCommand command;
        std::string diagnostic;
        Check(CreateTwoPlateMateCommand(101, 102, ports, base.get(), arm.get(),
                                        command, diagnostic),
              "hinge mate command builds from coherent ports");
        Check(command.GetIdealRemainingRelativeDOF() == 1,
              "hinge ideal remaining relative DOF is 1");

        KinematicSolver solver;
        solver.AddBody(base);
        solver.AddBody(arm);
        solver.AddMate(command.Mate, "hinge-1");
        Check(solver.Solve(80, 1e-8), "hinge assembly converges");
        Check(solver.IsCurrentRevisionSolved(), "converged solve stamps the revision");
        hingeDiag = solver.GetDiagnostics();

        const ComponentReport* comp = ComponentOf(hingeDiag, 102);
        Check(comp && comp->FreeDOF == 1, "hinged component reports exactly 1 free DOF");
        Check(comp && comp->Rank == 5 && comp->ActiveDOF == 6 && comp->ConstraintRows == 5,
              "hinge rank/rows/active are 5/5/6");
        bool namesSpin = false;
        if (comp)
            for (const auto& motion : comp->FreeMotions)
                if (motion.find("body 102") != std::string::npos &&
                    motion.find("rotation about Z") != std::string::npos)
                    namesSpin = true;
        Check(namesSpin, "free motion is named as body 102 rotation about Z (hinge spin)");
        std::printf("  solved arm at z=%.9f, free motions:", arm->Transform.translation().z());
        if (comp) for (const auto& m : comp->FreeMotions) std::printf(" [%s]", m.c_str());
        std::printf("\n");

        const Eigen::Isometry3d solvedPose = arm->Transform;

        // Remove the hinge: the arm becomes a disconnected free component.
        Check(solver.RemoveMate("hinge-1"), "hinge mate removed by joint ID");
        const SolverDiagnostics noHinge = solver.Diagnose(1e-8);
        const ComponentReport* freeComp = ComponentOf(noHinge, 102);
        Check(freeComp && freeComp->FreeDOF == 6 && !freeComp->HasMates,
              "without the hinge the arm component has all 6 DOF free");
        Check(comp && freeComp && freeComp->FreeDOF > comp->FreeDOF,
              "removing the hinge strictly increases component freedom");

        // Add it back: previous DOF count and pose restored, no jump.
        solver.AddMate(command.Mate, "hinge-1");
        Check(solver.Solve(80, 1e-8), "re-added hinge converges");
        const SolverDiagnostics restored = solver.GetDiagnostics();
        const ComponentReport* restoredComp = ComponentOf(restored, 102);
        Check(restoredComp && comp && restoredComp->FreeDOF == comp->FreeDOF,
              "re-adding the hinge restores the previous DOF count (1)");
        Check(PoseNear(arm->Transform, solvedPose, 1e-9),
              "restoring the hinge causes no pose jump");

        // Remove the ground: +6 rigid-body DOF in the same component.
        Check(solver.SetBodyGrounded(101, false), "ground removed from base");
        const SolverDiagnostics ungrounded = solver.Diagnose(1e-8);
        const ComponentReport* ugComp = ComponentOf(ungrounded, 102);
        Check(ugComp && ugComp->FreeDOF == 7 && ugComp->Rank == 5 && !ugComp->IsGrounded,
              "ungrounded hinge component has 7 free DOF (6 rigid + 1 spin), rank still 5");
        Check(ungrounded.Groundings.empty(), "no grounding entries remain after ungrounding");

        Check(solver.SetBodyGrounded(101, true), "ground restored on base");
        Check(solver.Solve(80, 1e-8), "re-grounded hinge converges");
        const ComponentReport* regrounded =
            ComponentOf(solver.GetDiagnostics(), 102);
        Check(regrounded && regrounded->FreeDOF == 1,
              "re-grounding restores 1 free DOF");
        Check(PoseNear(arm->Transform, solvedPose, 1e-9),
              "ground remove/restore causes no pose jump");
        Check(solver.GetDiagnostics().Groundings.size() == 1 &&
                  solver.GetDiagnostics().Groundings[0].JointId == "ground:101",
              "grounding reported as explicit object-level constraint ground:101");
    }

    // ------------------------------------------------------------------
    // Acceptance 2: contradictory distances on a grounded slider.
    // ------------------------------------------------------------------
    std::printf("[slider] 0 mm then contradictory 5 mm distance\n");
    SolverDiagnostics conflictDiag;
    {
        auto base = std::make_shared<RigidBodyState>(1, true);
        auto slider = std::make_shared<RigidBodyState>(2, false);
        KinematicSolver solver;
        solver.AddBody(base);
        solver.AddBody(slider);
        solver.AddMate(std::make_shared<DistanceMate>(1, 2, 0.0), "slider-0mm");
        Check(solver.Solve(50, 1e-9), "0 mm slider distance converges");
        Check(solver.IsCurrentRevisionSolved(), "0 mm revision stamped solved");
        Check(Near(slider->Transform.translation().z(), 0.0, 1e-12),
              "slider sits at z=0 after the 0 mm solve");
        const uint64_t solvedRevision = solver.GetSolvedRevision();

        solver.AddMate(std::make_shared<DistanceMate>(1, 2, 0.005), "slider-5mm");
        Check(!solver.Solve(50, 1e-9), "contradictory 0mm+5mm demand does not converge");
        Check(solver.GetSolvedRevision() == solvedRevision &&
                  !solver.IsCurrentRevisionSolved(),
              "attempted revision is never stamped solved");
        Check(Near(slider->Transform.translation().z(), 0.0, 1e-12),
              "slider keeps its last consistent pose (z=0, no jump to compromise)");
        conflictDiag = solver.GetDiagnostics();
        Check(conflictDiag.PoseIsLastConsistent && conflictDiag.ResidualsAtBestPose,
              "diagnostics state poses are last-consistent while residuals are at best pose");
        const MateResidualReport* m0 = MateOf(conflictDiag, "slider-0mm");
        const MateResidualReport* m5 = MateOf(conflictDiag, "slider-5mm");
        Check(m0 && m5 && !m0->Satisfied && !m5->Satisfied,
              "both contradictory mates are reported unsatisfied");
        Check(m0 && m5 && Near(m0->Norm, 0.0025, 1e-6) && Near(m5->Norm, 0.0025, 1e-6),
              "least-squares compromise leaves 2.5 mm residual on each owner");
        Check(ConflictsMention(conflictDiag, "slider-0mm") &&
                  ConflictsMention(conflictDiag, "slider-5mm"),
              "conflict lines name both offending joint IDs");
        const ComponentReport* comp = ComponentOf(conflictDiag, 2);
        Check(comp && comp->FreeDOF == 5 && comp->Rank == 1 && comp->ConstraintRows == 2,
              "free DOF (5) reported separately from residual owners");
        std::printf("  residuals: slider-0mm=%.6f m, slider-5mm=%.6f m; conflicts=%zu\n",
                    m0 ? m0->Norm : -1.0, m5 ? m5->Norm : -1.0,
                    conflictDiag.Conflicts.size());

        Check(solver.RemoveMate("slider-5mm"), "contradictory mate removed");
        Check(solver.Solve(50, 1e-9), "slider converges again after removal");
        Check(solver.IsCurrentRevisionSolved(), "revision stamped solved again after repair");
    }

    // ------------------------------------------------------------------
    // Negative: all-grounded contradiction (previously stamped solved).
    // ------------------------------------------------------------------
    std::printf("[grounded] 5 mm demand between two grounded bodies\n");
    {
        auto base = std::make_shared<RigidBodyState>(1, true);
        auto slider = std::make_shared<RigidBodyState>(2, true);
        KinematicSolver solver;
        solver.AddBody(base);
        solver.AddBody(slider);
        solver.AddMate(std::make_shared<DistanceMate>(1, 2, 0.005), "grounded-5mm");
        Check(!solver.Solve(50, 1e-9),
              "all-grounded unsatisfied mate is not stamped solved");
        Check(ConflictsMention(solver.GetDiagnostics(), "grounded-5mm"),
              "conflict names the grounded-5mm joint");
        Check(Near(slider->Transform.translation().z(), 0.0, 1e-12),
              "grounded slider pose untouched");
        Check(!solver.IsCurrentRevisionSolved(), "grounded contradiction leaves revision unsolved");
    }

    // ------------------------------------------------------------------
    // Redundant but consistent mates: DOF from rank, not from rows.
    // ------------------------------------------------------------------
    std::printf("[redundant] duplicate planar mates\n");
    {
        auto base = std::make_shared<RigidBodyState>(1, true);
        auto body = std::make_shared<RigidBodyState>(2, false);
        body->Transform = Translation(0.0, 0.0, 0.3);
        KinematicSolver solver;
        solver.AddBody(base);
        solver.AddBody(body);
        for (const char* id : {"planar-a", "planar-b"}) {
            solver.AddMate(std::make_shared<CoincidentPlanarMate>(
                               1, 2, Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
                               Eigen::Vector3d::Zero(), Eigen::Vector3d::UnitZ(),
                               MateAlignment::Aligned, base.get(), body.get()),
                           id);
        }
        Check(solver.Solve(80, 1e-8), "redundant consistent mates converge");
        const SolverDiagnostics diag = solver.GetDiagnostics();
        const ComponentReport* comp = ComponentOf(diag, 2);
        Check(comp && comp->ConstraintRows == 6 && comp->Rank == 3 && comp->FreeDOF == 3,
              "rank-based DOF: 6 rows rank 3 leaves 3 free DOF (not 0)");
        const MateResidualReport* pa = MateOf(diag, "planar-a");
        const MateResidualReport* pb = MateOf(diag, "planar-b");
        Check(pa && pb && pa->Satisfied && pb->Satisfied,
              "both redundant mates satisfied");
        Check(diag.Conflicts.empty(), "redundant consistent mates produce no conflicts");
    }

    // ------------------------------------------------------------------
    // Disconnected free and grounded-singleton components.
    // ------------------------------------------------------------------
    std::printf("[components] disconnected bodies\n");
    {
        auto freeBody = std::make_shared<RigidBodyState>(3, false);
        auto groundedBody = std::make_shared<RigidBodyState>(4, true);
        KinematicSolver solver;
        solver.AddBody(freeBody);
        solver.AddBody(groundedBody);
        Check(solver.Solve(10, 1e-9), "mate-less solver converges trivially");
        const SolverDiagnostics diag = solver.GetDiagnostics();
        const ComponentReport* freeComp = ComponentOf(diag, 3);
        const ComponentReport* gComp = ComponentOf(diag, 4);
        Check(freeComp && freeComp->FreeDOF == 6 && !freeComp->HasMates,
              "disconnected free body reports 6 free DOF");
        Check(gComp && gComp->FreeDOF == 0 && gComp->IsGrounded,
              "grounded singleton reports 0 free DOF");
        Check(diag.Groundings.size() == 1 && diag.Groundings[0].JointId == "ground:4",
              "grounding entry ground:4 reported explicitly");
        Check(diag.SystemFreeDOF == 6, "system free DOF sums components (6)");
    }

    // ------------------------------------------------------------------
    // Negative: mate referencing an unregistered body.
    // ------------------------------------------------------------------
    std::printf("[negative] mate to unregistered body 99\n");
    {
        auto base = std::make_shared<RigidBodyState>(1, true);
        const Eigen::Isometry3d authored = Translation(0.01, 0.0, 0.0);
        base->Transform = authored;
        KinematicSolver solver;
        solver.AddBody(base);
        solver.AddMate(std::make_shared<DistanceMate>(1, 99, 0.001), "ghost-mate");
        Check(!solver.Solve(10, 1e-9), "mate to unknown body fails the solve");
        const SolverDiagnostics diag = solver.GetDiagnostics();
        const MateResidualReport* ghost = MateOf(diag, "ghost-mate");
        Check(ghost && !ghost->ReferencesRegisteredBodies && !ghost->Satisfied,
              "ghost mate flagged as referencing an unregistered body");
        Check(ConflictsMention(diag, "ghost-mate") && ConflictsMention(diag, "body 99"),
              "conflict names the joint and the missing body 99");
        Check(PoseNear(base->Transform, authored, 1e-12),
              "registered body pose untouched by ghost-mate failure");
    }

    // ------------------------------------------------------------------
    // AssemblyGraph health: solver joints -> persisted mate/occurrence IDs.
    // ------------------------------------------------------------------
    std::printf("[health] AssemblyGraphManager::BuildConstraintHealth\n");
    {
        auto root = std::make_shared<SZM::Entity>("root");
        AssemblyGraphManager manager(root);
        manager.RecordStaticOccurrence("base-occ", "Base", SZM::Transform{});
        manager.RecordStaticOccurrence("arm-occ", "Arm", SZM::Transform{});
        manager.RecordStaticOccurrence("slider-occ", "Slider", SZM::Transform{});

        MateReferenceRecord hinge;
        hinge.MateID = "hinge-1";
        hinge.OccurrenceA = "base-occ";
        hinge.OccurrenceB = "arm-occ";
        manager.RegisterMateReference(hinge);

        MateReferenceRecord slider0;
        slider0.MateID = "slider-0mm";
        slider0.OccurrenceA = "base-occ";
        slider0.OccurrenceB = "slider-occ";
        manager.RegisterMateReference(slider0);
        MateReferenceRecord slider5 = slider0;
        slider5.MateID = "slider-5mm";
        manager.RegisterMateReference(slider5);

        MateReferenceRecord broken;
        broken.MateID = "broken-1";
        broken.OccurrenceA = "base-occ";
        broken.OccurrenceB = "arm-occ";
        broken.HasReferenceA = true;
        broken.ReferenceA.OccurrenceID = "base-occ";
        broken.ReferenceA.FeatureID = "bore-A";
        broken.ReferenceA.PortID = "axis";
        broken.HasReferenceB = true;
        broken.ReferenceB.OccurrenceID = "arm-occ";
        manager.RegisterMateReference(broken);

        const AssemblyConstraintHealth hingeHealth =
            manager.BuildConstraintHealth(hingeDiag, {{101, "base-occ"}, {102, "arm-occ"}});
        const ConstraintHealthEntry* hingeEntry = nullptr;
        const ConstraintHealthEntry* brokenEntry = nullptr;
        for (const auto& e : hingeHealth.Entries) {
            if (e.MateID == "hinge-1") hingeEntry = &e;
            if (e.MateID == "broken-1") brokenEntry = &e;
        }
        Check(hingeEntry && hingeEntry->Status == ConstraintHealthStatus::Satisfied &&
                  hingeEntry->OccurrenceA == "base-occ" && hingeEntry->OccurrenceB == "arm-occ",
              "hinge joint maps to persisted mate hinge-1 (base-occ/arm-occ), satisfied");
        Check(brokenEntry && brokenEntry->Status == ConstraintHealthStatus::UnresolvedReference,
              "deleted-feature mate surfaces as UnresolvedReference, not healthy");
        Check(hingeHealth.TotalFreeDOF == 1, "health carries total free DOF (1)");
        bool mentionsArm = false;
        bool mentionsGround = false;
        for (const auto& line : hingeHealth.Messages) {
            if (line.find("arm-occ") != std::string::npos &&
                line.find("rotation about Z") != std::string::npos) mentionsArm = true;
            if (line.find("ground:101") != std::string::npos &&
                line.find("base-occ") != std::string::npos) mentionsGround = true;
        }
        Check(mentionsArm, "component message names arm-occ spin motion for highlighting");
        Check(mentionsGround, "grounding message names base-occ (ground:101)");

        const AssemblyConstraintHealth conflictHealth = manager.BuildConstraintHealth(
            conflictDiag, {{1, "base-occ"}, {2, "slider-occ"}});
        int conflicting = 0;
        for (const auto& e : conflictHealth.Entries)
            if (e.Status == ConstraintHealthStatus::Conflicting) ++conflicting;
        Check(conflictHealth.HasConflicts && conflicting == 2,
              "contradictory slider mates map to two Conflicting health entries");
    }

    std::printf("=== %d checks, %d failure(s) ===\n", g_checks, g_failures);
    return g_failures ? 1 : 0;
}
