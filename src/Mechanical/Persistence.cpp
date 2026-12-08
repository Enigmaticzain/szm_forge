#include "Mechanical/Persistence.hpp"

#include <algorithm>
#include <cmath>
#include <sstream>

#include <nlohmann/json.hpp>

#include "Mechanical/Library.hpp"

namespace SZM::Mechanical {

namespace {

using nlohmann::json;

constexpr const char* kFormatKey = "format";
constexpr const char* kVersionKey = "version";

json ToJsonVec(const Vec3& v) { return json::array({v.x, v.y, v.z}); }

bool ReadVec(const json& node, Vec3& out) {
    if (!node.is_array() || node.size() != 3) return false;
    for (int i = 0; i < 3; ++i) {
        if (!node[i].is_number()) return false;
        const double value = node[i].get<double>();
        if (!std::isfinite(value)) return false;
        out = Vec3{node[0].get<double>(), node[1].get<double>(), node[2].get<double>()};
        (void)i;
    }
    return true;
}

json ToJsonTransform(const Transform3& t) {
    json rotation = json::array();
    for (double value : t.rotation) rotation.push_back(value);
    return json{{"rotation", rotation}, {"translation", ToJsonVec(t.translation)}};
}

bool ReadTransform(const json& node, Transform3& out) {
    if (!node.is_object()) return false;
    if (!node.contains("rotation") || !node.contains("translation")) return false;
    const json& rotation = node.at("rotation");
    if (!rotation.is_array() || rotation.size() != 9) return false;
    for (std::size_t i = 0; i < 9; ++i) {
        if (!rotation[i].is_number()) return false;
        const double value = rotation[i].get<double>();
        if (!std::isfinite(value)) return false;
        out.rotation[i] = value;
    }
    return ReadVec(node.at("translation"), out.translation);
}

}  // namespace

std::string ValidateAssemblyDocument(const AssemblyDocument& document) {
    if (document.occurrences.empty()) {
        // An empty assembly is legal; it simply has nothing to validate.
        return {};
    }

    std::vector<std::string> seen;
    seen.reserve(document.occurrences.size());
    for (const auto& occurrence : document.occurrences) {
        if (occurrence.instanceName.empty()) {
            return "an occurrence has an empty instance name";
        }
        if (std::find(seen.begin(), seen.end(), occurrence.instanceName) != seen.end()) {
            return "duplicate instance name '" + occurrence.instanceName + "'";
        }
        seen.push_back(occurrence.instanceName);

        if (occurrence.quantity <= 0) {
            return "occurrence '" + occurrence.instanceName + "' has a non-positive quantity";
        }
        if (FindPart(occurrence.partId) == nullptr) {
            return "occurrence '" + occurrence.instanceName + "' references unknown part '" +
                   occurrence.partId + "'";
        }
        for (double value : occurrence.placement.rotation) {
            if (!std::isfinite(value)) {
                return "occurrence '" + occurrence.instanceName + "' has a non-finite rotation";
            }
        }
        if (!occurrence.placement.translation.IsFinite()) {
            return "occurrence '" + occurrence.instanceName + "' has a non-finite translation";
        }
    }
    return {};
}

std::string SaveAssembly(const AssemblyDocument& document, const std::string& producer) {
    json root;
    root[kFormatKey] = kAssemblySchemaName;
    root[kVersionKey] = kAssemblySchemaVersion;
    root["name"] = document.name;
    root["description"] = document.description;
    root["createdWith"] = document.createdWith.empty() ? producer : document.createdWith;

    json occurrences = json::array();
    for (const auto& occurrence : document.occurrences) {
        json entry;
        entry["instanceId"] = occurrence.instanceName;
        entry["partId"] = occurrence.partId;
        entry["quantity"] = occurrence.quantity;
        entry["placement"] = ToJsonTransform(occurrence.placement);
        if (!occurrence.materialOverride.empty()) {
            entry["materialOverride"] = occurrence.materialOverride;
        }
        if (!occurrence.notes.empty()) entry["notes"] = occurrence.notes;
        occurrences.push_back(entry);
    }
    root["occurrences"] = occurrences;
    root["gearStages"] = document.gearStagePartIds;
    if (!document.notes.empty()) root["notes"] = document.notes;

    // nlohmann writes doubles with the shortest representation that round-trips
    // exactly, which is what makes Save -> Load -> Save byte-identical.
    return root.dump(2, ' ', false, nlohmann::json::error_handler_t::replace);
}

LoadResult LoadAssembly(const std::string& jsonText) {
    LoadResult result;

    json root = json::parse(jsonText, nullptr, /*allow_exceptions=*/false);
    if (root.is_discarded()) {
        result.error = "document is not valid JSON";
        return result;
    }
    if (!root.is_object()) {
        result.error = "document root must be an object";
        return result;
    }
    if (!root.contains(kFormatKey) || !root.at(kFormatKey).is_string() ||
        root.at(kFormatKey).get<std::string>() != kAssemblySchemaName) {
        result.error = std::string("document is not a ") + kAssemblySchemaName + " document";
        return result;
    }
    if (!root.contains(kVersionKey) || !root.at(kVersionKey).is_number_integer()) {
        result.error = "document has no integer version";
        return result;
    }
    const int version = root.at(kVersionKey).get<int>();
    result.schemaVersion = version;
    if (version < 1 || version > kAssemblySchemaVersion) {
        result.error = "unsupported schema version " + std::to_string(version) + " (this build reads " +
                       std::to_string(kAssemblySchemaVersion) + ")";
        return result;
    }

    result.document.name = root.value("name", std::string{});
    result.document.description = root.value("description", std::string{});
    result.document.createdWith = root.value("createdWith", std::string{});
    result.document.notes = root.value("notes", std::string{});

    if (root.contains("gearStages")) {
        if (!root.at("gearStages").is_array()) {
            result.error = "gearStages must be an array";
            return result;
        }
        for (const auto& stage : root.at("gearStages")) {
            if (!stage.is_string()) {
                result.error = "gearStages entries must be strings";
                return result;
            }
            result.document.gearStagePartIds.push_back(stage.get<std::string>());
        }
    }

    if (!root.contains("occurrences")) {
        result.error = "document has no occurrences array";
        return result;
    }
    if (!root.at("occurrences").is_array()) {
        result.error = "occurrences must be an array";
        return result;
    }

    for (const auto& entry : root.at("occurrences")) {
        if (!entry.is_object()) {
            result.error = "each occurrence must be an object";
            return result;
        }
        if (!entry.contains("instanceId") || !entry.at("instanceId").is_string()) {
            // Refusing here is deliberate: generating an id would silently break
            // every reference that keyed on the original.
            result.error = "an occurrence is missing instanceId; refusing to invent one";
            return result;
        }
        AssemblyOccurrence occurrence;
        occurrence.instanceName = entry.at("instanceId").get<std::string>();
        occurrence.partId = entry.value("partId", std::string{});
        occurrence.quantity = entry.value("quantity", 1);
        occurrence.materialOverride = entry.value("materialOverride", std::string{});
        occurrence.notes = entry.value("notes", std::string{});

        if (!entry.contains("placement") || !ReadTransform(entry.at("placement"), occurrence.placement)) {
            result.error = "occurrence '" + occurrence.instanceName +
                           "' has a missing or malformed placement";
            return result;
        }
        result.document.occurrences.push_back(std::move(occurrence));
    }

    const std::string validation = ValidateAssemblyDocument(result.document);
    if (!validation.empty()) {
        result.error = validation;
        return result;
    }
    if (version < kAssemblySchemaVersion) {
        result.warnings.push_back("document was written with schema version " +
                                  std::to_string(version) + "; migrated on load");
    }

    result.ok = true;
    return result;
}

// ---------------------------------------------------------------------------
//  InstanceIdAllocator
// ---------------------------------------------------------------------------

InstanceIdAllocator::InstanceIdAllocator(std::string prefix) : m_Prefix(std::move(prefix)) {
    if (m_Prefix.empty()) m_Prefix = "INST";
}

void InstanceIdAllocator::Reserve(const std::string& existingId) {
    if (std::find(m_Reserved.begin(), m_Reserved.end(), existingId) == m_Reserved.end()) {
        m_Reserved.push_back(existingId);
    }
}

std::string InstanceIdAllocator::Next() {
    // Skip past anything already reserved, including ids that were reserved with
    // a different scheme (e.g. loaded from a document).
    for (;;) {
        const std::string candidate = m_Prefix + "-" + std::to_string(m_Counter);
        ++m_Counter;
        if (std::find(m_Reserved.begin(), m_Reserved.end(), candidate) == m_Reserved.end()) {
            return candidate;
        }
    }
}

std::string InstanceIdAllocator::Allocate() {
    const std::string id = Next();
    Reserve(id);
    return id;
}

}  // namespace SZM::Mechanical
