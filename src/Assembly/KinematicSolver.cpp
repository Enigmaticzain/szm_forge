#include "KinematicSolver.hpp"
#include <Eigen/Dense>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <iostream>
#include <limits>
#include <numeric>
#include <stdexcept>

namespace SZM::Assembly {

namespace {

std::string FormatNumber(double value) {
    char buffer[64];
    std::snprintf(buffer, sizeof(buffer), "%.6g", value);
    return buffer;
}

const char* const kTranslationNames[3] = {"X", "Y", "Z"};
const char* const kRotationNames[3] = {"X", "Y", "Z"};

struct UnionFind {
    std::vector<int> Parent;
    explicit UnionFind(int n) : Parent(n) {
        std::iota(Parent.begin(), Parent.end(), 0);
    }
    int Find(int x) {
        while (Parent[x] != x) {
            Parent[x] = Parent[Parent[x]];
            x = Parent[x];
        }
        return x;
    }
    void Unite(int a, int b) {
        a = Find(a);
        b = Find(b);
        if (a != b) Parent[std::max(a, b)] = std::min(a, b);
    }
};

bool PoseMatches(const Eigen::Isometry3d& a, const Eigen::Isometry3d& b) {
    if ((a.translation() - b.translation()).norm() > 1e-12) return false;
    const Eigen::Matrix3d delta = a.rotation() * b.rotation().transpose();
    return Eigen::AngleAxisd(delta).angle() <= 1e-12;
}

} // namespace

// ---------------------------------------------------------------- AddBody
void KinematicSolver::AddBody(std::shared_ptr<RigidBodyState> body) {
    if (!body) return;
    // One registration per body ID: a second registration would corrupt the
    // column layout (the map would point at one body while ActiveDOF counted
    // both). Draw calls rebind IDs through their own stores.
    if (FindBody(body->ID)) return;
    m_Bodies.push_back(std::move(body));
    // The authored pose is the first last-consistent pose for this body.
    m_LastConsistentPoses[m_Bodies.back()->ID] = m_Bodies.back()->Transform;
    RebuildColumnMap();
    ++m_Revision;
}

// ---------------------------------------------------------------- AddMate
void KinematicSolver::AddMate(std::shared_ptr<IMate3D> mate, std::string jointId) {
    if (!mate) return;
    if (jointId.empty()) {
        int n = static_cast<int>(m_Mates.size()) + 1;
        jointId = "mate-" + std::to_string(n);
        while (std::any_of(m_Mates.begin(), m_Mates.end(),
                           [&](const MateEntry& e) { return e.JointId == jointId; })) {
            jointId = "mate-" + std::to_string(++n);
        }
    }
    if (std::any_of(m_Mates.begin(), m_Mates.end(),
                    [&](const MateEntry& e) { return e.JointId == jointId; })) {
        throw std::invalid_argument(
            "[SZM Kinematics] AddMate: duplicate joint ID \"" + jointId + "\".");
    }
    m_Mates.push_back(MateEntry{std::move(mate), std::move(jointId)});
    RecomputeConstraintTotal();
    ++m_Revision;
}

void KinematicSolver::AddMate(std::shared_ptr<IMate3D> mate) {
    AddMate(std::move(mate), std::string{});
}

// ------------------------------------------------------------ RemoveMate
bool KinematicSolver::RemoveMate(const std::string& jointId) {
    const auto it = std::find_if(m_Mates.begin(), m_Mates.end(),
                                 [&](const MateEntry& e) { return e.JointId == jointId; });
    if (it == m_Mates.end()) return false;
    m_Mates.erase(it);
    RecomputeConstraintTotal();
    ++m_Revision;
    return true;
}

// ------------------------------------------------------- SetBodyGrounded
bool KinematicSolver::SetBodyGrounded(uint32_t bodyId, bool grounded) {
    auto body = FindBody(bodyId);
    if (!body || body->IsGrounded == grounded) return body != nullptr;
    body->IsGrounded = grounded;
    RebuildColumnMap();
    ++m_Revision;
    return true;
}

// -------------------------------------------------------------- FindBody
std::shared_ptr<RigidBodyState> KinematicSolver::FindBody(uint32_t id) {
    for (auto& b : m_Bodies)
        if (b && b->ID == id) return b;
    return nullptr;
}

const RigidBodyState* KinematicSolver::FindBodyConst(uint32_t id) const {
    for (const auto& b : m_Bodies)
        if (b && b->ID == id) return b.get();
    return nullptr;
}

// ------------------------------------------------------- RebuildColumnMap
void KinematicSolver::RebuildColumnMap() {
    // Rebuilt from the live IsGrounded flags at every Solve/Diagnose so a
    // caller flipping RigidBodyState::IsGrounded directly (or SetBodyGrounded)
    // can never leave stale columns behind.
    m_ColumnMap.clear();
    m_ActiveDOFCount = 0;
    for (const auto& body : m_Bodies) {
        if (!body || body->IsGrounded) continue;
        m_ColumnMap[body->ID] = m_ActiveDOFCount;
        m_ActiveDOFCount += 6;
    }
}

// ------------------------------------------------- RecomputeConstraintTotal
void KinematicSolver::RecomputeConstraintTotal() {
    m_TotalConstraints = 0;
    for (const auto& entry : m_Mates) m_TotalConstraints += entry.Mate->GetConstraintCount();
}

// --------------------------------------------------- CaptureConsistentPoses
void KinematicSolver::CaptureConsistentPoses() {
    for (const auto& body : m_Bodies)
        if (body) m_LastConsistentPoses[body->ID] = body->Transform;
}

// ---------------------------------------------------- RestoreConsistentPoses
void KinematicSolver::RestoreConsistentPoses() {
    for (auto& body : m_Bodies) {
        if (!body) continue;
        const auto it = m_LastConsistentPoses.find(body->ID);
        if (it != m_LastConsistentPoses.end()) body->Transform = it->second;
    }
}

// ---------------------------------------------------- GetLastConsistentPose
bool KinematicSolver::GetLastConsistentPose(uint32_t bodyId, Eigen::Isometry3d& out) const {
    const auto it = m_LastConsistentPoses.find(bodyId);
    if (it == m_LastConsistentPoses.end()) return false;
    out = it->second;
    return true;
}

// ------------------------------------------------------------- ApplyDeltas
void KinematicSolver::ApplyDeltas(const Eigen::VectorXd& delta) {
    for (auto& body : m_Bodies) {
        if (!body || body->IsGrounded) continue;
        auto it = m_ColumnMap.find(body->ID);
        if (it == m_ColumnMap.end()) continue;
        int col = it->second;
        if (col < 0 || col + 5 >= delta.size()) continue;

        Eigen::Vector3d dT(delta(col), delta(col+1), delta(col+2));
        body->Transform.translation() += dT;

        Eigen::Vector3d dR(delta(col+3), delta(col+4), delta(col+5));
        double angle = dR.norm();
        if (angle > 1e-8) {
            Eigen::AngleAxisd rot(angle, dR.normalized());
            body->Transform.linear() =
                rot.toRotationMatrix() * body->Transform.linear();
        }
    }
}

// ----------------------------------------------------------------- Assemble
void KinematicSolver::Assemble(Eigen::MatrixXd& J, Eigen::VectorXd& F) const {
    J = Eigen::MatrixXd::Zero(m_TotalConstraints, m_ActiveDOFCount);
    F = Eigen::VectorXd::Zero(m_TotalConstraints);

    int row = 0;
    for (const auto& entry : m_Mates) {
        const auto& mate = entry.Mate;
        auto* bA = const_cast<RigidBodyState*>(FindBodyConst(mate->GetBodyA_ID()));
        auto* bB = const_cast<RigidBodyState*>(FindBodyConst(mate->GetBodyB_ID()));
        mate->BindStates(bA, bB);
        if (!bA || !bB) {
            row += mate->GetConstraintCount();
            continue;
        }
        mate->EvaluateResidual(F, row);
        int colA = -1, colB = -1;
        if (!bA->IsGrounded) {
            const auto it = m_ColumnMap.find(mate->GetBodyA_ID());
            if (it != m_ColumnMap.end()) colA = it->second;
        }
        if (!bB->IsGrounded) {
            const auto it = m_ColumnMap.find(mate->GetBodyB_ID());
            if (it != m_ColumnMap.end()) colB = it->second;
        }
        mate->FillJacobian(J, row, colA, colB);
        row += mate->GetConstraintCount();
    }
}

// ---------------------------------------------------------- BuildDiagnostics
SolverDiagnostics KinematicSolver::BuildDiagnostics(
        const Eigen::VectorXd* bestResiduals, double residualTolerance) const {
    SolverDiagnostics out;
    out.Revision = m_Revision;
    out.SolvedRevision = m_Diagnostics.SolvedRevision;
    out.ResidualTolerance = residualTolerance;

    Eigen::MatrixXd J;
    Eigen::VectorXd F;
    Assemble(J, F);

    const Eigen::VectorXd& reportF = bestResiduals ? *bestResiduals : F;
    if (bestResiduals) out.ResidualsAtBestPose = true;

    // Grounding is an explicit object-level constraint, listed per body —
    // never implied by the absence of Jacobian columns.
    for (const auto& body : m_Bodies) {
        if (!body || !body->IsGrounded) continue;
        GroundingReport grounding;
        grounding.BodyId = body->ID;
        grounding.JointId = "ground:" + std::to_string(body->ID);
        grounding.Message = grounding.JointId + " locks all 6 DOF of body " +
                            std::to_string(body->ID);
        out.Groundings.push_back(std::move(grounding));
    }

    // Per-mate residual owners.
    bool allSatisfied = true;
    int row = 0;
    std::vector<int> mateRowStart;
    mateRowStart.reserve(m_Mates.size());
    for (const auto& entry : m_Mates) {
        const auto& mate = entry.Mate;
        const int count = mate->GetConstraintCount();
        mateRowStart.push_back(row);
        MateResidualReport report;
        report.JointId = entry.JointId;
        report.BodyA = mate->GetBodyA_ID();
        report.BodyB = mate->GetBodyB_ID();
        const bool registered = FindBodyConst(report.BodyA) != nullptr &&
                                FindBodyConst(report.BodyB) != nullptr;
        report.ReferencesRegisteredBodies = registered;
        report.Residuals.assign(count, 0.0);
        double normSq = 0.0;
        for (int i = 0; i < count; ++i) {
            const double value = (row + i < reportF.size()) ? reportF(row + i) : 0.0;
            report.Residuals[static_cast<size_t>(i)] = value;
            normSq += value * value;
        }
        report.Norm = std::sqrt(normSq);
        report.Satisfied = registered && report.Norm <= residualTolerance;
        if (!registered) {
            const uint32_t missing = FindBodyConst(report.BodyA) ? report.BodyB : report.BodyA;
            report.Message = "mate '" + entry.JointId + "' references unregistered body " +
                             std::to_string(missing) +
                             "; register the body or remove the mate";
            out.Conflicts.push_back(report.Message);
            allSatisfied = false;
        } else if (!report.Satisfied) {
            report.Message = "mate '" + entry.JointId + "' (bodies " +
                             std::to_string(report.BodyA) + "-" +
                             std::to_string(report.BodyB) + ") residual " +
                             FormatNumber(report.Norm) + " exceeds tolerance " +
                             FormatNumber(residualTolerance);
            out.Conflicts.push_back(report.Message);
            allSatisfied = false;
        } else {
            report.Message = "mate '" + entry.JointId + "' satisfied (residual " +
                             FormatNumber(report.Norm) + ")";
        }
        out.Mates.push_back(std::move(report));
        row += count;
    }
    out.Converged = allSatisfied;
    // SolvedRevision is deliberately preserved from the previous report:
    // only a converged Solve stamps the current revision (see Solve()).

    // Connected components over registered bodies, linked by mates whose
    // both bodies are registered.
    const int bodyCount = static_cast<int>(m_Bodies.size());
    std::unordered_map<uint32_t, int> bodyIndex;
    for (int i = 0; i < bodyCount; ++i) bodyIndex[m_Bodies[static_cast<size_t>(i)]->ID] = i;
    UnionFind components(bodyCount);
    std::vector<std::vector<int>> compMates(static_cast<size_t>(bodyCount));
    for (int m = 0; m < static_cast<int>(m_Mates.size()); ++m) {
        const auto& mate = m_Mates[static_cast<size_t>(m)].Mate;
        const auto ia = bodyIndex.find(mate->GetBodyA_ID());
        const auto ib = bodyIndex.find(mate->GetBodyB_ID());
        if (ia == bodyIndex.end() || ib == bodyIndex.end()) continue;
        components.Unite(ia->second, ib->second);
    }
    std::unordered_map<int, std::vector<int>> bodiesByRoot;
    for (int i = 0; i < bodyCount; ++i) bodiesByRoot[components.Find(i)].push_back(i);
    for (int m = 0; m < static_cast<int>(m_Mates.size()); ++m) {
        const auto& mate = m_Mates[static_cast<size_t>(m)].Mate;
        const auto ia = bodyIndex.find(mate->GetBodyA_ID());
        if (ia == bodyIndex.end() || bodyIndex.find(mate->GetBodyB_ID()) == bodyIndex.end()) continue;
        compMates[static_cast<size_t>(components.Find(ia->second))].push_back(m);
    }

    std::vector<int> roots;
    roots.reserve(bodiesByRoot.size());
    for (const auto& [root, unused] : bodiesByRoot) {
        (void)unused;
        roots.push_back(root);
    }
    std::sort(roots.begin(), roots.end(), [&](int a, int b) {
        return m_Bodies[static_cast<size_t>(a)]->ID < m_Bodies[static_cast<size_t>(b)]->ID;
    });

    int totalFree = 0;
    for (const int root : roots) {
        ComponentReport comp;
        std::vector<int> members = bodiesByRoot[root];
        std::sort(members.begin(), members.end(), [&](int a, int b) {
            return m_Bodies[static_cast<size_t>(a)]->ID < m_Bodies[static_cast<size_t>(b)]->ID;
        });
        std::unordered_map<uint32_t, int> localCol;
        for (const int idx : members) {
            const auto& body = m_Bodies[static_cast<size_t>(idx)];
            comp.BodyIds.push_back(body->ID);
            if (body->IsGrounded) comp.IsGrounded = true;
            const auto colIt = m_ColumnMap.find(body->ID);
            if (colIt != m_ColumnMap.end()) {
                localCol[body->ID] = comp.ActiveDOF;
                comp.ActiveDOF += 6;
            }
        }
        const auto& mateIdxs = compMates[static_cast<size_t>(root)];
        comp.HasMates = !mateIdxs.empty();
        for (const int mi : mateIdxs) {
            comp.JointIds.push_back(m_Mates[static_cast<size_t>(mi)].JointId);
            comp.ConstraintRows += m_Mates[static_cast<size_t>(mi)].Mate->GetConstraintCount();
        }

        // Component Jacobian (rows of component mates x active columns).
        int rank = 0;
        Eigen::MatrixXd V;  // cols x cols, null-space basis in trailing columns
        if (comp.ActiveDOF > 0) {
            if (comp.ConstraintRows > 0) {
                Eigen::MatrixXd Jc = Eigen::MatrixXd::Zero(comp.ConstraintRows, comp.ActiveDOF);
                int localRow = 0;
                for (const int mi : mateIdxs) {
                    const auto& entry = m_Mates[static_cast<size_t>(mi)];
                    const int count = entry.Mate->GetConstraintCount();
                    const int globalRow = mateRowStart[static_cast<size_t>(mi)];
                    const uint32_t ids[2] = {entry.Mate->GetBodyA_ID(), entry.Mate->GetBodyB_ID()};
                    for (const uint32_t id : ids) {
                        const auto lc = localCol.find(id);
                        if (lc == localCol.end()) continue;
                        const auto gc = m_ColumnMap.find(id);
                        if (gc == m_ColumnMap.end()) continue;
                        Jc.block(localRow, lc->second, count, 6) =
                            J.block(globalRow, gc->second, count, 6);
                    }
                    localRow += count;
                }
                Eigen::BDCSVD<Eigen::MatrixXd> svd(Jc, Eigen::ComputeFullV);
                const Eigen::VectorXd sigmas = svd.singularValues();
                const double sigmaMax = sigmas.size() ? sigmas(0) : 0.0;
                const double threshold =
                    std::max(comp.ConstraintRows, comp.ActiveDOF) * sigmaMax *
                    kRankRelativeTolerance;
                for (int i = 0; i < sigmas.size(); ++i)
                    if (sigmas(i) > threshold) ++rank;
                V = svd.matrixV();
            } else {
                V = Eigen::MatrixXd::Identity(comp.ActiveDOF, comp.ActiveDOF);
            }
        }
        comp.Rank = rank;
        comp.FreeDOF = comp.ActiveDOF - rank;

        // Name each free motion by its dominant null-space DOFs.
        for (int k = rank; k < comp.ActiveDOF; ++k) {
            std::vector<std::string> names;
            double best = -1.0;
            int bestIdx = -1;
            for (int i = 0; i < comp.ActiveDOF; ++i) {
                const double coeff = (k < V.cols()) ? std::abs(V(i, k)) : 0.0;
                if (coeff > best) { best = coeff; bestIdx = i; }
                if (coeff >= 0.5) names.push_back(DescribeDof(members, localCol, i));
            }
            if (names.empty() && bestIdx >= 0) names.push_back(DescribeDof(members, localCol, bestIdx));
            std::string motion;
            for (size_t i = 0; i < names.size(); ++i) {
                if (i) motion += " + ";
                motion += names[i];
            }
            comp.FreeMotions.push_back(motion);
        }

        if (!comp.HasMates) {
            comp.Message = comp.IsGrounded
                ? "grounded body " + std::to_string(comp.BodyIds.front()) +
                      " locked by ground constraint; no mates"
                : "disconnected body " + std::to_string(comp.BodyIds.front()) +
                      ": all 6 DOF free (no mates, no ground)";
        } else {
            std::string ids;
            for (size_t i = 0; i < comp.BodyIds.size(); ++i) {
                if (i) ids += ", ";
                ids += std::to_string(comp.BodyIds[i]);
            }
            comp.Message = (comp.IsGrounded
                                ? "grounded component [" + ids + "]: "
                                : "component without a ground [" + ids +
                                      "] (rigid-body motion included): ") +
                           std::to_string(comp.FreeDOF) + " free DOF";
            if (comp.FreeDOF == 0) comp.Message += " (fully constrained)";
        }
        totalFree += comp.FreeDOF;
        out.Components.push_back(std::move(comp));
    }
    out.SystemFreeDOF = totalFree;

    // Honest stale-pose flag: true only when every body still sits on its
    // last consistent pose.
    out.PoseIsLastConsistent = true;
    for (const auto& body : m_Bodies) {
        if (!body) continue;
        const auto it = m_LastConsistentPoses.find(body->ID);
        if (it == m_LastConsistentPoses.end() || !PoseMatches(body->Transform, it->second)) {
            out.PoseIsLastConsistent = false;
            break;
        }
    }
    return out;
}

// ------------------------------------------------------------------ Diagnose
SolverDiagnostics KinematicSolver::Diagnose(double residualTolerance) {
    RebuildColumnMap();
    RecomputeConstraintTotal();
    SolverDiagnostics diagnostics = BuildDiagnostics(nullptr, residualTolerance);
    // Diagnose measures; only a converged Solve stamps the revision.
    diagnostics.SolvedRevision = m_Diagnostics.SolvedRevision;
    m_Diagnostics = diagnostics;
    m_SystemDOF = m_Diagnostics.SystemFreeDOF;
    return m_Diagnostics;
}

// ------------------------------------------------------------------ Solve
bool KinematicSolver::Solve(int maxIterations, double tolerance) {
    RebuildColumnMap();
    RecomputeConstraintTotal();

    if (m_Mates.empty()) {
        CaptureConsistentPoses();
        m_Diagnostics = BuildDiagnostics(nullptr, tolerance);
        m_Diagnostics.SolvedRevision = m_Revision;
        m_SystemDOF = m_Diagnostics.SystemFreeDOF;
        return true;
    }

    // A mate referencing an unregistered body can never be satisfied by
    // iterating: its rows assemble as zeros, which would otherwise look
    // converged. Fail the revision up front and let diagnostics name it.
    const bool hasUnknownRefs = std::any_of(
        m_Mates.begin(), m_Mates.end(), [&](const MateEntry& entry) {
            return !FindBodyConst(entry.Mate->GetBodyA_ID()) ||
                   !FindBodyConst(entry.Mate->GetBodyB_ID());
        });

    double bestNorm = std::numeric_limits<double>::infinity();
    Eigen::VectorXd bestResiduals;
    bool converged = false;

    if (hasUnknownRefs) {
        Eigen::MatrixXd J;
        Eigen::VectorXd F;
        Assemble(J, F);
        bestResiduals = F;
    }

    for (int iter = 0; !hasUnknownRefs; ++iter) {
        Eigen::MatrixXd J;
        Eigen::VectorXd F;
        Assemble(J, F);

        const double norm = F.norm();
        if (norm < bestNorm) {
            bestNorm = norm;
            bestResiduals = F;
        }
        if (norm < tolerance) {
            converged = true;
            break;
        }
        if (iter >= maxIterations || m_ActiveDOFCount == 0) break;

        Eigen::BDCSVD<Eigen::MatrixXd> svd(J,
            Eigen::ComputeThinU | Eigen::ComputeThinV);
        const Eigen::VectorXd delta = svd.solve(-F);
        if (delta.size() == 0 || delta.cwiseAbs().maxCoeff() <= 1e-14) break; // stalled
        ApplyDeltas(delta);
    }

    if (converged) {
        CaptureConsistentPoses();
        m_Diagnostics = BuildDiagnostics(nullptr, tolerance);
        m_Diagnostics.SolvedRevision = m_Revision; // the only stamping path
        m_SystemDOF = m_Diagnostics.SystemFreeDOF;
        return true;
    }

    // Failure: bodies return to the last consistent pose. The attempted
    // revision keeps its old SolvedRevision stamp, and per-mate residuals
    // are reported at the least-squares best pose seen while trying, so
    // the conflicting owners stay named without the model jumping.
    RestoreConsistentPoses();
    m_Diagnostics = BuildDiagnostics(bestResiduals.size() == 0 ? nullptr : &bestResiduals,
                                     tolerance);
    // SolvedRevision intentionally untouched: the attempted revision is
    // not stamped solved.
    m_SystemDOF = m_Diagnostics.SystemFreeDOF;
    std::cerr << "[SZM Kinematics] Assembly solver did not converge at revision "
              << m_Revision << "; bodies restored to last consistent pose (revision "
              << m_Diagnostics.SolvedRevision << "). See GetDiagnostics().\n";
    return false;
}

std::string KinematicSolver::DescribeDof(
        const std::vector<int>& members,
        const std::unordered_map<uint32_t, int>& localCol, int localIndex) const {
    for (const int idx : members) {
        const auto& body = m_Bodies[static_cast<size_t>(idx)];
        const auto it = localCol.find(body->ID);
        if (it == localCol.end()) continue;
        const int offset = localIndex - it->second;
        if (offset < 0 || offset > 5) continue;
        if (offset < 3) {
            return "body " + std::to_string(body->ID) + " translation along " +
                   kTranslationNames[offset];
        }
        return "body " + std::to_string(body->ID) + " rotation about " +
               kRotationNames[offset - 3];
    }
    return "unknown DOF";
}

} // namespace SZM::Assembly
