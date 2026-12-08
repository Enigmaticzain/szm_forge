#include "Mechanical/PlacementHistory.hpp"

#include <algorithm>

namespace SZM::Mechanical {

std::string ToString(CommitStatus status) {
    switch (status) {
        case CommitStatus::Committed: return "committed";
        case CommitStatus::RejectedIncompatible: return "rejected_incompatible";
        case CommitStatus::RejectedNeedsAcknowledgement: return "rejected_needs_acknowledgement";
        case CommitStatus::RejectedNoPreviousPose: return "rejected_no_previous_pose";
    }
    return "rejected_incompatible";
}

void PlacementHistory::SetPose(const std::string& partId, const Transform3& transform) {
    if (auto* existing = FindPart(partId)) {
        existing->transform = transform;
        return;
    }
    m_Parts.push_back({partId, transform});
}

bool PlacementHistory::HasPart(const std::string& partId) const {
    return GetPart(partId) != nullptr;
}

const PlacedPart* PlacementHistory::GetPart(const std::string& partId) const {
    for (const auto& part : m_Parts) {
        if (part.partId == partId) return &part;
    }
    return nullptr;
}

PlacedPart* PlacementHistory::FindPart(const std::string& partId) {
    for (auto& part : m_Parts) {
        if (part.partId == partId) return &part;
    }
    return nullptr;
}

CommitResult PlacementHistory::Commit(const SnapPreview& preview, bool acknowledgeMarginal) {
    CommitResult result;

    const auto verdict = preview.compatibility.verdict;
    if (verdict == CompatibilityVerdict::Incompatible ||
        verdict == CompatibilityVerdict::Undetermined) {
        result.status = CommitStatus::RejectedIncompatible;
        result.detail = preview.Summary();
        return result;
    }
    if (verdict == CompatibilityVerdict::Marginal && !acknowledgeMarginal) {
        result.status = CommitStatus::RejectedNeedsAcknowledgement;
        result.detail = "marginal fit requires explicit acknowledgement: " + preview.Summary();
        return result;
    }
    if (!preview.snap.valid) {
        result.status = CommitStatus::RejectedIncompatible;
        result.detail = "snap is not valid: " + ToString(preview.snap.issue);
        return result;
    }

    PlacedPart* moving = FindPart(preview.movingPartId);
    if (moving == nullptr) {
        result.status = CommitStatus::RejectedNoPreviousPose;
        result.detail = "moving part '" + preview.movingPartId +
                        "' is not registered; SetPose() first so undo has an anchor";
        return result;
    }

    PlacementRecord record;
    record.recordId = "PLACE-" + std::to_string(m_NextId++);
    record.basePartId = preview.basePartId;
    record.basePortId = preview.basePortId;
    record.movingPartId = preview.movingPartId;
    record.movingPortId = preview.movingPortId;
    record.verdict = ToString(preview.compatibility.verdict);
    for (const auto& issue : preview.compatibility.issues) {
        record.issueCodes.push_back(issue.code);
    }
    record.previousTransform = moving->transform;
    record.appliedTransform = preview.snap.transform;

    moving->transform = preview.snap.transform;

    m_Undo.push_back(record);
    m_Redo.clear();
    while (m_Undo.size() > m_Capacity) {
        m_Undo.pop_front();
        ++m_Dropped;
    }

    result.status = CommitStatus::Committed;
    result.recordId = record.recordId;
    result.detail = preview.Summary();
    return result;
}

bool PlacementHistory::Undo(std::string& summary) {
    if (m_Undo.empty()) return false;
    const PlacementRecord record = m_Undo.back();
    m_Undo.pop_back();

    if (auto* part = FindPart(record.movingPartId)) {
        part->transform = record.previousTransform;
    }
    m_Redo.push_back(record);
    summary = "undid " + record.recordId + " (" + record.movingPartId + "." +
              record.movingPortId + " -> " + record.basePartId + "." + record.basePortId + ")";
    return true;
}

bool PlacementHistory::Redo(std::string& summary) {
    if (m_Redo.empty()) return false;
    const PlacementRecord record = m_Redo.back();
    m_Redo.pop_back();

    if (auto* part = FindPart(record.movingPartId)) {
        part->transform = record.appliedTransform;
    }
    m_Undo.push_back(record);
    while (m_Undo.size() > m_Capacity) {
        m_Undo.pop_front();
        ++m_Dropped;
    }
    summary = "redid " + record.recordId;
    return true;
}

}  // namespace SZM::Mechanical
