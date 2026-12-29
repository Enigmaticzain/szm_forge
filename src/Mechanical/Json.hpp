#pragma once

/**
 * @file Json.hpp
 * @brief Serialisation of the part/port contract to the interchange schema.
 *
 * The JSON produced here is the *contract between the C++ library and the
 * Python service* (ai_service/mechanical_library.py). It is versioned by
 * `schema` and is consumed by:
 *   - the desktop/web API layer (read-only catalogue browsing)
 *   - ai_service/tests fixtures that assert C++/Python parity
 *
 * Nothing in this file invents engineering values: it only serialises what the
 * library record already contains, including `unsupported` fields.
 */

#include <nlohmann/json.hpp>

#include "Mechanical/Compatibility.hpp"
#include "Mechanical/Library.hpp"
#include "Mechanical/Ports.hpp"

namespace SZM::Mechanical::json_io {

inline constexpr const char* kSchemaVersion = "1.0.0";

[[nodiscard]] nlohmann::json ToJson(const Tolerance& tolerance);
[[nodiscard]] nlohmann::json ToJson(const Frame& frame);
[[nodiscard]] nlohmann::json ToJson(const Limits& limits);
[[nodiscard]] nlohmann::json ToJson(const Port& port);
[[nodiscard]] nlohmann::json ToJson(const MassProperty& mass);
[[nodiscard]] nlohmann::json ToJson(const SourceRef& source);
[[nodiscard]] nlohmann::json ToJson(const PartDefinition& part);
[[nodiscard]] nlohmann::json ToJson(const CompatibilityResult& result);

/// Full catalogue payload: sources, parts and categories, plus schema version.
[[nodiscard]] nlohmann::json CatalogueToJson();

/// Serialise a compatibility result including both port identities.
[[nodiscard]] nlohmann::json CompatibilityToJson(const Port& a, const Port& b,
                                                 const CompatibilityResult& result);

}  // namespace SZM::Mechanical::json_io
