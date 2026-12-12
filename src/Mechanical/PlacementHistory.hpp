#pragma once

/**
 * @file PlacementHistory.hpp
 * @brief Preview / commit / undo for port-based placement (Plan 03, ported from PR 19).
 *
 * Plan 03 requires "compatibility-aware attachment points and snapping with
 * explicit tolerances and preview/undo". This is the undo half: every commit
 * records the pose it replaced so it can be restored exactly.
 *
 * Design rules:
 *   - A commit is refused unless the preview's compatibility verdict allows
 *     it. `marginal` needs an explicit acknowledgement flag.
 *   - Undo restores the *stored* previous transform, not a recomputed one.
 *   - The stack is bounded; dropping the oldest entry is reported, never silent.
 */

#include <cstddef>
#include <deque>
#include <string>
#include <vector>

#include "Mechanical/Snap.hpp"

namespace SZM::Mechanical {

/// Pose of one placed part in the assembly frame.
struct PlacedPart {
    std::string partId;
    Transform3 transform;
};

struct PlacementRecord {
    std::string recordId;
    std::string basePartId;
    std::string basePortId;
    std::string movingPartId;
    std::string movingPortId;
    std::string verdict;       ///< compatibility verdict at commit time
    std::vector<std::string> issueCodes;
    Transform3 previousTransform;
    Transform3 appliedTransform;
};

enum class CommitStatus : std::uint8_t {
    Committed,
    RejectedIncompatible,   ///< verdict incompatible / undetermined
    RejectedNeedsAcknowledgement,  ///< verdict marginal, caller did not acknowledge
    RejectedNoPreviousPose, ///< moving part not registered in the scene
};

[[nodiscard]] std::string ToString(CommitStatus status);

struct CommitResult {
    CommitStatus status = CommitStatus::RejectedIncompatible;
    std::string detail;
    std::string recordId;
};

class PlacementHistory {
public:
    explicit PlacementHistory(std::size_t capacity = 64) : m_Capacity(capacity) {}

    /// Register (or move) a part. The current transform is the undo anchor.
    void SetPose(const std::string& partId, const Transform3& transform);
    [[nodiscard]] bool HasPart(const std::string& partId) const;
    [[nodiscard]] const PlacedPart* GetPart(const std::string& partId) const;

    /**
     * @brief Apply a preview and record the undo entry.
     *
     * @param acknowledgeMarginal Explicit user consent for a Marginal verdict.
     */
    CommitResult Commit(const SnapPreview& preview, bool acknowledgeMarginal);

    /// Undo the most recent commit. Returns false when the stack is empty.
    bool Undo(std::string& summary);
    /// Re-apply the most recently undone commit. Returns false when empty.
    bool Redo(std::string& summary);

    [[nodiscard]] std::size_t UndoDepth() const { return m_Undo.size(); }
    [[nodiscard]] std::size_t RedoDepth() const { return m_Redo.size(); }
    [[nodiscard]] std::size_t DroppedRecords() const { return m_Dropped; }
    [[nodiscard]] const std::deque<PlacementRecord>& Records() const { return m_Undo; }

private:
    std::size_t m_Capacity;
    std::size_t m_Dropped = 0;
    std::size_t m_NextId = 1;
    std::vector<PlacedPart> m_Parts;
    std::deque<PlacementRecord> m_Undo;
    std::vector<PlacementRecord> m_Redo;

    PlacedPart* FindPart(const std::string& partId);
    void PushRedoBounded(const PlacementRecord& record);
};

}  // namespace SZM::Mechanical
