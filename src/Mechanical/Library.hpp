#pragma once

/**
 * @file Library.hpp
 * @brief Standards-based reusable component library (Roadmap Plan 03, batch 03A).
 *
 * The library is data, not code: every record cites an entry in the source
 * table below, every dimension is stored in SI, and every derived value is
 * labelled with its provenance. Records that cannot be modelled honestly are
 * still shipped (with `unsupported` entries) so the UI can show *why* a
 * capability is missing instead of pretending.
 *
 * Scope shipped in 03A:
 *   - sources:       ISO 15:2017, ISO 4017:2022, ISO 4762:2004, ISO 273,
 *                    ISO 286-2:2010, DIN 6885-1, ISO 606:2015
 *   - bearings:      deep-groove ball bearings 6000/6200/6300 first choices
 *   - fasteners:     hex head screws (ISO 4017) and socket head cap screws
 *                    (ISO 4762) with thread + clearance-hole pattern ports
 *   - keys:          DIN 6885-1 key sections matched to shaft ranges
 *   - chains:        ISO 606 roller chains 06B/08B/10B/12B
 *
 * Deliberately NOT shipped yet (tracked, not faked):
 *   - gear tooth geometry tables and gear rating (needs a gear calculator
 *     review; AGMA/ISO 6336 data must not be invented)
 *   - spring catalogues (vendor data, licensing review pending)
 *   - timing-belt tooth profiles (vendor-specific)
 */

#include <map>
#include <optional>
#include <string>
#include <vector>

#include "Mechanical/Ports.hpp"

namespace SZM::Mechanical {

/// The full provenance table for the library. Keys are stable part references.
[[nodiscard]] const std::map<std::string, SourceRef>& LibrarySources();

/// All part records, validated (each part must return no `E_*` issues).
[[nodiscard]] const std::vector<PartDefinition>& LibraryParts();

/// Look up a part by its stable id ("BRG-6202", "FST-ISO4017-M8x30", ...).
[[nodiscard]] const PartDefinition* FindPart(const std::string& partId);

/// Filter helper used by the UI/API (empty category returns everything).
[[nodiscard]] std::vector<const PartDefinition*> PartsByCategory(const std::string& category);

/// Categories present in the library, sorted.
[[nodiscard]] std::vector<std::string> LibraryCategories();

/// Validate every record against its source and the port contract.
/// Returns issue strings prefixed with the part id. Empty = fully valid.
[[nodiscard]] std::vector<std::string> ValidateLibrary();

}  // namespace SZM::Mechanical
