#pragma once

/**
 * @file Persistence.hpp
 * @brief Save/reopen an assembly with **stable identifiers** (Plan 03, 03C).
 *
 * The acceptance gate for this batch is "saves/reopens with stable IDs". That
 * phrasing hides the hard part: an assembly must survive a round-trip without
 * its instance identities drifting, because a BOM diff, an undo record or a
 * later kinematics solve all key on those ids.
 *
 * Design rules
 * ------------
 * - The document format is JSON with an explicit `format` and `version`. Loading
 *   a future version is an error, not a best-effort guess.
 * - `instanceId` is stored, never regenerated. If a document omits it, loading
 *   fails rather than inventing an id that would silently break references.
 * - Loading validates every part id against the 03A catalogue and every
 *   transform for finiteness. A document that references an unknown part is
 *   rejected as a whole — a half-loaded assembly is worse than a clear error.
 * - Round-trip fidelity is exact: doubles are written with `max_digits10` so
 *   `Save -> Load -> Save` is byte-identical (asserted in the fixture).
 * - Nothing here touches the filesystem: the caller reads and writes the
 *   string. That keeps the module testable and keeps I/O policy out of the
 *   mechanical layer.
 */

#include <string>
#include <vector>

#include "Mechanical/Bom.hpp"

namespace SZM::Mechanical {

/// Current on-disk schema version. Bump only with a migration path.
inline constexpr int kAssemblySchemaVersion = 1;
inline constexpr const char* kAssemblySchemaName = "szm.assembly";

struct AssemblyDocument {
    std::string name;
    std::string description;
    std::vector<AssemblyOccurrence> occurrences;

    /// Optional gear-train intent, saved verbatim so a reopened assembly can
    /// re-derive its kinematics without re-entering data.
    std::vector<std::string> gearStagePartIds;

    std::string createdWith;   ///< free-form producer tag
    std::string notes;
};

struct LoadResult {
    bool ok = false;
    std::string error;
    AssemblyDocument document;
    int schemaVersion = 0;
    /// Non-fatal problems (e.g. a note field was dropped). Loaded documents with
    /// warnings are still usable.
    std::vector<std::string> warnings;
};

/// Serialise to a stable, pretty-printed JSON string.
[[nodiscard]] std::string SaveAssembly(const AssemblyDocument& document,
                                       const std::string& producer = "szm-forge");

/// Parse and validate. Never throws.
[[nodiscard]] LoadResult LoadAssembly(const std::string& json);

/**
 * @brief Deterministic instance identifiers.
 *
 * `instanceId` must be unique within a document and stable across save/load.
 * This helper produces `<prefix>-<n>` values and refuses to reuse a name that is
 * already present, so callers that add parts incrementally cannot create a
 * collision that would corrupt a later diff.
 */
class InstanceIdAllocator {
public:
    explicit InstanceIdAllocator(std::string prefix = "INST");

    /// Register an existing id (e.g. when re-opening a document).
    void Reserve(const std::string& existingId);

    /// Next unused id. Call `Reserve` with the returned value to advance.
    [[nodiscard]] std::string Next();

    /// Convenience: allocate and reserve in one step.
    [[nodiscard]] std::string Allocate();

    [[nodiscard]] std::size_t ReservedCount() const { return m_Reserved.size(); }

private:
    std::string m_Prefix;
    std::size_t m_Counter = 0;
    std::vector<std::string> m_Reserved;  ///< linear scan is fine at assembly scale
};

/// Validate that a document is internally consistent (unique ids, known parts,
/// finite transforms). Returns an empty string when valid.
[[nodiscard]] std::string ValidateAssemblyDocument(const AssemblyDocument& document);

}  // namespace SZM::Mechanical
