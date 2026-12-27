#include "AssemblyGraph.hpp"
#include "KinematicSolver.hpp"
#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <sstream>

namespace SZM::Assembly {

namespace {

SZM::Transform MultiplyTransform(const SZM::Transform& a, const SZM::Transform& b) {
    SZM::Transform out{};
    for (int col = 0; col < 4; ++col) {
        for (int row = 0; row < 4; ++row) {
            float sum = 0.0f;
            for (int k = 0; k < 4; ++k) {
                sum += a.matrix[k * 4 + row] * b.matrix[col * 4 + k];
            }
            out.matrix[col * 4 + row] = sum;
        }
    }
    return out;
}

// FNV-1a 64 over a canonical text form. The key is adapter-local: it exists so
// a derived preview can never be reused for another revision or unit. The
// persisted interchange form is owned by the TypeScript and Python codecs.
std::string Hash64(const std::string& text) {
    uint64_t value = 0xcbf29ce484222325ULL;
    for (unsigned char character : text) {
        value ^= static_cast<uint64_t>(character);
        value *= 0x100000001b3ULL;
    }
    std::ostringstream out;
    out << std::hex << std::setw(16) << std::setfill('0') << value;
    return out.str();
}

std::string FormatDouble(double value) {
    std::ostringstream out;
    out << std::setprecision(17) << value;
    return out.str();
}

template <typename Map>
std::vector<std::string> SortedKeys(const Map& map) {
    std::vector<std::string> keys;
    keys.reserve(map.size());
    for (const auto& [name, unused] : map) {
        (void)unused;
        keys.push_back(name);
    }
    std::sort(keys.begin(), keys.end());
    return keys;
}

template <typename Map>
std::string CanonicalParameters(const Map& map) {
    std::string text;
    for (const auto& name : SortedKeys(map)) {
        text += name;
        text += '=';
        text += FormatDouble(map.at(name));
        text += ';';
    }
    return text;
}

std::string FamilyContentKey(const FamilyDefinition& family) {
    std::string text = "family|" + family.FamilyID + "|" +
                       std::to_string(family.DefinitionRevision) + "|" +
                       family.SourceKind + "|" + family.SourceID + "|" +
                       family.SourceRevision + "|" + family.SourceUnit + "|" +
                       CanonicalParameters(family.Parameters) + "|" +
                       family.MaterialID + "|" + std::to_string(family.MaterialRevision);
    return "fk1-" + Hash64(text);
}

std::string OccurrencePreviewKey(const std::string& familyKey,
                                 const FamilyOccurrenceRecord& occurrence,
                                 const std::unordered_map<std::string, double>& effective,
                                 const std::string& materialID) {
    std::string text = "occ|" + familyKey + "|" + occurrence.OccurrenceID + "|" +
                       CanonicalParameters(effective) + "|" + materialID;
    return "fp1-" + Hash64(text);
}

// --- stable mate reference helpers (17.001) ---------------------------------
double VectorNorm3(const std::array<double, 3>& value) {
    return std::sqrt(value[0] * value[0] + value[1] * value[1] + value[2] * value[2]);
}

bool VectorFinite3(const std::array<double, 3>& value) {
    return std::isfinite(value[0]) && std::isfinite(value[1]) && std::isfinite(value[2]);
}

double Dot3(const std::array<double, 3>& a, const std::array<double, 3>& b) {
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
}

std::array<double, 3> Normalized3(const std::array<double, 3>& value) {
    const double norm = VectorNorm3(value);
    if (!std::isfinite(norm) || norm <= 1e-12) return {0.0, 0.0, 0.0};
    return {value[0] / norm, value[1] / norm, value[2] / norm};
}

// SZM::Transform stores a column-major 4x4 (translation in [12..14]).
std::array<double, 3> TransformPoint(const SZM::Transform& transform,
                                     const std::array<double, 3>& point) {
    const float* m = transform.matrix;
    return {
        m[0] * point[0] + m[4] * point[1] + m[8] * point[2] + m[12],
        m[1] * point[0] + m[5] * point[1] + m[9] * point[2] + m[13],
        m[2] * point[0] + m[6] * point[1] + m[10] * point[2] + m[14],
    };
}

std::array<double, 3> TransformDirection(const SZM::Transform& transform,
                                         const std::array<double, 3>& direction) {
    const float* m = transform.matrix;
    const std::array<double, 3> rotated = {
        m[0] * direction[0] + m[4] * direction[1] + m[8] * direction[2],
        m[1] * direction[0] + m[5] * direction[1] + m[9] * direction[2],
        m[2] * direction[0] + m[6] * direction[1] + m[10] * direction[2],
    };
    const std::array<double, 3> normalized = Normalized3(rotated);
    return VectorNorm3(normalized) > 0.0 ? normalized : Normalized3(direction);
}

ResolvedMateSide ResolveMateSide(
        const FamilyOccurrenceRecord* occurrence,
        const std::vector<RegeneratedPortCandidate>& candidates,
        bool hasReference,
        const MatePortReferenceRecord& reference,
        const std::string& sideOccurrenceID) {
    ResolvedMateSide out;
    const auto unresolved = [&](const std::string& reason, const std::string& message,
                                std::size_t count = 0) {
        out.Status = "ambiguous_evidence" == reason ? MateReferenceStatus::Ambiguous
                                                    : MateReferenceStatus::Unresolved;
        out.Reason = reason;
        out.Message = message;
        out.CandidateCount = count;
        out.HasCandidate = false;
        return out;
    };
    if (!occurrence) {
        return unresolved("missing_occurrence",
                          "mate references unknown occurrence \"" + sideOccurrenceID +
                          "\"; restore the occurrence or explicitly repoint the mate");
    }
    if (!hasReference) {
        out.Status = MateReferenceStatus::Resolved;
        out.Reason = "occurrence_only";
        out.Message = "occurrence-pair mate without an authored feature reference";
        return out;
    }

    const auto finishResolved = [&](const RegeneratedPortCandidate& candidate,
                                    bool diameterChanged) {
        out.Status = MateReferenceStatus::Resolved;
        out.Reason = "";
        out.Message = "authored feature/port reference resolved uniquely";
        out.HasCandidate = true;
        out.Candidate = candidate;
        out.DiameterChanged = diameterChanged;
        out.CandidateCount = 1;
        out.WorldOrigin = TransformPoint(occurrence->Transform, candidate.Origin);
        out.WorldAxis = TransformDirection(occurrence->Transform, candidate.Axis);
        return out;
    };

    if (!reference.FeatureID.empty()) {
        // Semantic resolution first: the authored feature+port must exist in
        // the regenerated candidates. Geometry is never searched for a
        // "close enough" substitute.
        std::vector<const RegeneratedPortCandidate*> matches;
        bool featurePortSeen = false;
        for (const auto& candidate : candidates) {
            if (candidate.FeatureID != reference.FeatureID) continue;
            if (!reference.PortID.empty() && candidate.PortID != reference.PortID) continue;
            featurePortSeen = true;
            if (!reference.DatumID.empty() && candidate.DatumID != reference.DatumID) continue;
            matches.push_back(&candidate);
        }
        if (matches.empty()) {
            if (featurePortSeen) {
                return unresolved("datum_mismatch",
                                  "supporting datum \"" + reference.DatumID +
                                  "\" does not match regenerated feature \"" +
                                  reference.FeatureID +
                                  "\"; restore the datum or repoint the reference");
            }
            return unresolved("feature_deleted",
                              "feature \"" + reference.FeatureID + "\" (port \"" +
                              reference.PortID + "\") is not present on occurrence \"" +
                              sideOccurrenceID +
                              "\" after regeneration; restore it or explicitly "
                              "repoint the mate — the original selection is preserved");
        }
        if (matches.size() > 1) {
            return unresolved("ambiguous_evidence",
                              std::to_string(matches.size()) +
                              " regenerated candidates match feature \"" +
                              reference.FeatureID + "\" on occurrence \"" +
                              sideOccurrenceID +
                              "\"; the mate needs explicit repair — no nearest candidate was selected",
                              matches.size());
        }
        const RegeneratedPortCandidate& candidate = *matches[0];
        if (reference.HasExpectedAxis &&
            Dot3(Normalized3(candidate.Axis), Normalized3(reference.ExpectedAxis)) < 1.0 - 1e-9) {
            return unresolved("evidence_mismatch",
                              "regenerated axis for feature \"" + reference.FeatureID +
                              "\" does not match the authored expected axis; "
                              "restore the feature orientation or repoint the mate");
        }
        bool diameterChanged = false;
        if (reference.HasExpectedDiameter && candidate.HasDiameter) {
            diameterChanged = std::abs(candidate.Diameter - reference.ExpectedDiameter) > 1e-9;
        }
        return finishResolved(candidate, diameterChanged);
    }

    // Legacy evidence-only reference: exact port/datum/axis/diameter filters.
    // Several survivors are ambiguous; zero survivors are unresolved. No
    // distance ranking is ever applied.
    std::vector<const RegeneratedPortCandidate*> matches;
    for (const auto& candidate : candidates) {
        if (!reference.PortID.empty() && candidate.PortID != reference.PortID) continue;
        if (!reference.DatumID.empty() && candidate.DatumID != reference.DatumID) continue;
        if (reference.HasExpectedAxis &&
            Dot3(Normalized3(candidate.Axis), Normalized3(reference.ExpectedAxis)) < 1.0 - 1e-9) {
            continue;
        }
        if (reference.HasExpectedDiameter &&
            (!candidate.HasDiameter ||
             std::abs(candidate.Diameter - reference.ExpectedDiameter) > 1e-9)) {
            continue;
        }
        matches.push_back(&candidate);
    }
    if (matches.empty()) {
        return unresolved("evidence_not_found",
                          "no regenerated port on occurrence \"" + sideOccurrenceID +
                          "\" matches the authored evidence; restore the feature "
                          "or explicitly repoint the reference");
    }
    if (matches.size() > 1) {
        return unresolved("ambiguous_evidence",
                          std::to_string(matches.size()) +
                          " regenerated candidates match the authored evidence on occurrence \"" +
                          sideOccurrenceID +
                          "\"; add a stable feature ID or expected diameter/axis — "
                          "no nearest candidate was selected",
                          matches.size());
    }
    return finishResolved(*matches[0], false);
}

} // namespace

// ------------------------------------------------- RegisterBasePart --
void AssemblyGraphManager::RegisterBasePart(std::shared_ptr<BasePart> part) {
    if (!part) return;
    m_PartRegistry[part->PartID] = std::move(part);
}

void AssemblyGraphManager::RegisterAssemblyTemplate(std::shared_ptr<AssemblyTemplate> templ) {
    if (!templ) return;
    m_TemplateRegistry[templ->TemplateID] = std::move(templ);
}

std::shared_ptr<InstanceNode> AssemblyGraphManager::InstantiateAsset(
    std::shared_ptr<SZM::Entity> parent,
    UUID                          assetUUID,
    AssetType                     type,
    const SZM::Transform&         transform,
    const std::string&            instanceName)
{
    std::unordered_set<UUID> activeTemplates;
    return InstantiateAssetImpl(std::move(parent), assetUUID, type, transform, instanceName, activeTemplates);
}

std::shared_ptr<InstanceNode> AssemblyGraphManager::InstantiateAssetImpl(
    std::shared_ptr<SZM::Entity> parent,
    UUID                          assetUUID,
    AssetType                     type,
    const SZM::Transform&         transform,
    const std::string&            instanceName,
    std::unordered_set<UUID>&     activeTemplates)
{
    if (!parent) {
        throw std::invalid_argument("[SZM Assembly] InstantiateAsset: parent node must not be null.");
    }

    // Build and validate the complete subtree before attaching it to the live
    // scene graph. In the old order a missing part/template (or a cycle in a
    // nested template) threw only after AddChild(), leaving a dangling,
    // externally visible instance behind the failed command.
    if (type == AssetType::Part) {
        if (m_PartRegistry.find(assetUUID) == m_PartRegistry.end()) {
            throw std::runtime_error("[SZM Assembly] InstantiateAsset: UUID not registered in part library.");
        }
    } else if (type == AssetType::Assembly) {
        if (!activeTemplates.insert(assetUUID).second) {
            throw std::runtime_error("[SZM Assembly] InstantiateAsset: cyclic assembly template detected.");
        }
        if (m_TemplateRegistry.find(assetUUID) == m_TemplateRegistry.end()) {
            activeTemplates.erase(assetUUID);
            throw std::runtime_error("[SZM Assembly] InstantiateAsset: UUID not registered in template library.");
        }
    }

    auto instance = std::make_shared<InstanceNode>(instanceName, assetUUID, type, transform);

    if (type == AssetType::Assembly) {
        const auto& templ = m_TemplateRegistry.at(assetUUID);
        try {
            for (size_t i = 0; i < templ->Components.size(); ++i) {
                const auto& comp = templ->Components[i];
                InstantiateAssetImpl(
                    instance,
                    comp.assetID,
                    comp.type,
                    comp.localTransform,
                    templ->TemplateName + "_comp" + std::to_string(i),
                    activeTemplates);
            }
        } catch (...) {
            activeTemplates.erase(assetUUID);
            throw;
        }
        activeTemplates.erase(assetUUID);
    }

    // This is the only mutation of the caller-visible graph. All registry,
    // cycle and descendant checks above have succeeded before reaching it.
    parent->AddChild(instance);
    return instance;
}

// --------------------------------------------------- GenerateBOM -----
void AssemblyGraphManager::TraverseForBOM(
    const std::shared_ptr<SZM::Entity>&  node,
    std::unordered_map<UUID, BOMEntry>&  bomMap) const
{
    if (!node) return;

    if (auto inst = std::dynamic_pointer_cast<InstanceNode>(node)) {
        if (inst->GetAssetType() == AssetType::Part) {
            UUID id = inst->GetAssetUUID();
            auto it = m_PartRegistry.find(id);
            if (it != m_PartRegistry.end()) {
                const auto& bp = it->second;
                if (bomMap.find(id) == bomMap.end())
                    bomMap[id] = BOMEntry{ bp->PartName, id, 0, 0.0f };
                bomMap[id].Quantity++;
                bomMap[id].TotalMass += bp->Mass;
            }
        }
    }

    for (const auto& child : node->GetChildren())
        TraverseForBOM(child, bomMap);
}

std::vector<BOMEntry> AssemblyGraphManager::GenerateBOM() const {
    std::unordered_map<UUID, BOMEntry> bomMap;
    TraverseForBOM(m_Root, bomMap);

    std::vector<BOMEntry> result;
    result.reserve(bomMap.size());
    for (auto& [id, entry] : bomMap)
        result.push_back(entry);
    return result;
}

// ----------------------------------------- CalculateMassProperties --
void AssemblyGraphManager::TraverseForMassCG(
    const std::shared_ptr<SZM::Entity>& node,
    const SZM::Transform&               parentWorld,
    float&                              totalMass,
    float                               massMoments[3]) const
{
    if (!node) return;

    const SZM::Transform nodeWorld = MultiplyTransform(parentWorld, node->GetLocalTransform());

    if (auto inst = std::dynamic_pointer_cast<InstanceNode>(node)) {
        if (inst->GetAssetType() == AssetType::Part) {
            auto it = m_PartRegistry.find(inst->GetAssetUUID());
            if (it != m_PartRegistry.end()) {
                const auto& bp = it->second;
                float m = bp->Mass;
                totalMass += m;

                const float* mat = nodeWorld.matrix;
                const float wx = mat[0] * bp->LocalCG[0] + mat[4] * bp->LocalCG[1] + mat[8]  * bp->LocalCG[2] + mat[12];
                const float wy = mat[1] * bp->LocalCG[0] + mat[5] * bp->LocalCG[1] + mat[9]  * bp->LocalCG[2] + mat[13];
                const float wz = mat[2] * bp->LocalCG[0] + mat[6] * bp->LocalCG[1] + mat[10] * bp->LocalCG[2] + mat[14];
                massMoments[0] += wx * m;
                massMoments[1] += wy * m;
                massMoments[2] += wz * m;
            }
        }
    }

    for (const auto& child : node->GetChildren())
        TraverseForMassCG(child, nodeWorld, totalMass, massMoments);
}

void AssemblyGraphManager::CalculateMassProperties(float& outMass, float outCG[3]) const {
    outMass    = 0.0f;
    float mm[3] = {0.f, 0.f, 0.f};
    const SZM::Transform identity{};
    TraverseForMassCG(m_Root, identity, outMass, mm);
    if (outMass > 0.0f) {
        outCG[0] = mm[0] / outMass;
        outCG[1] = mm[1] / outMass;
        outCG[2] = mm[2] / outMass;
    } else {
        outCG[0] = outCG[1] = outCG[2] = 0.0f;
    }
}

// ------------------------------------------- GetInstancedDrawData ---
void AssemblyGraphManager::TraverseForInstances(
    const std::shared_ptr<SZM::Entity>& node,
    const SZM::Transform&               parentWorld,
    UUID                                target,
    std::vector<SZM::Transform>&        out) const
{
    if (!node) return;
    const SZM::Transform nodeWorld = MultiplyTransform(parentWorld, node->GetLocalTransform());
    if (auto inst = std::dynamic_pointer_cast<InstanceNode>(node))
        if (inst->GetAssetUUID() == target)
            out.push_back(nodeWorld);
    for (const auto& child : node->GetChildren())
        TraverseForInstances(child, nodeWorld, target, out);
}

std::vector<SZM::Transform> AssemblyGraphManager::GetInstancedDrawData(UUID partUUID) const {
    std::vector<SZM::Transform> transforms;
    const SZM::Transform identity{};
    TraverseForInstances(m_Root, identity, partUUID, transforms);
    return transforms;
}

// ============================ family definitions and occurrences (13.001) ===

void AssemblyGraphManager::RegisterFamilyDefinition(FamilyDefinition family) {
    if (family.FamilyID.empty()) {
        throw std::invalid_argument("[SZM Assembly] RegisterFamilyDefinition: family ID must not be empty.");
    }
    if (family.DefinitionRevision < 1) {
        throw std::invalid_argument("[SZM Assembly] RegisterFamilyDefinition: definition revision must be >= 1.");
    }
    if (family.SourceUnit != "mm" && family.SourceUnit != "m") {
        throw std::invalid_argument("[SZM Assembly] RegisterFamilyDefinition: source unit must be \"mm\" or \"m\".");
    }
    // The key always describes the record it is stored with, never a stale one.
    family.ContentKey = FamilyContentKey(family);
    m_FamilyRegistry[family.FamilyID] = std::move(family);
}

const FamilyDefinition* AssemblyGraphManager::FindFamily(const std::string& familyID) const {
    const auto it = m_FamilyRegistry.find(familyID);
    return it == m_FamilyRegistry.end() ? nullptr : &it->second;
}

std::shared_ptr<InstanceNode> AssemblyGraphManager::PlaceFamilyOccurrence(
    std::shared_ptr<SZM::Entity> parent,
    const std::string&           occurrenceID,
    const std::string&           familyID,
    const SZM::Transform&        transform,
    const std::string&           instanceName)
{
    if (occurrenceID.empty()) {
        throw std::invalid_argument("[SZM Assembly] PlaceFamilyOccurrence: occurrence ID must not be empty.");
    }
    if (m_Occurrences.find(occurrenceID) != m_Occurrences.end()) {
        throw std::runtime_error("[SZM Assembly] PlaceFamilyOccurrence: duplicate persisted occurrence ID.");
    }
    const FamilyDefinition* family = FindFamily(familyID);
    if (!family) {
        // An unresolved family is kept for explicit repair; the static geometry
        // path exists for exactly that case.
        throw std::runtime_error("[SZM Assembly] PlaceFamilyOccurrence: family \"" + familyID +
                                 "\" is not registered in this build.");
    }
    // No invented registry entry: a family without a BasePart cannot report a
    // mass, so the caller must register the part first.
    const auto node = InstantiateAsset(parent, family->BasePartUUID, AssetType::Part,
                                       transform, instanceName);

    FamilyOccurrenceRecord record;
    record.OccurrenceID       = occurrenceID;
    record.FamilyID           = familyID;
    record.DefinitionRevision = family->DefinitionRevision;
    record.Name               = instanceName;
    record.Revision           = 1;
    record.Transform          = transform;
    record.EntityUUID         = node->GetUUID();
    m_Occurrences[occurrenceID] = std::move(record);
    m_EntityToOccurrence[node->GetUUID()] = occurrenceID;
    return node;
}

void AssemblyGraphManager::RecordStaticOccurrence(const std::string&    occurrenceID,
                                                 const std::string&    name,
                                                 const SZM::Transform& transform) {
    if (occurrenceID.empty()) {
        throw std::invalid_argument("[SZM Assembly] RecordStaticOccurrence: occurrence ID must not be empty.");
    }
    if (m_Occurrences.find(occurrenceID) != m_Occurrences.end()) {
        throw std::runtime_error("[SZM Assembly] RecordStaticOccurrence: duplicate persisted occurrence ID.");
    }
    FamilyOccurrenceRecord record;
    record.OccurrenceID      = occurrenceID;
    record.Name              = name;
    record.Revision          = 1;
    record.Transform         = transform;
    record.HasStaticGeometry = true;
    m_Occurrences[occurrenceID] = std::move(record);
}

void AssemblyGraphManager::RebindOccurrenceEntity(const std::string& occurrenceID,
                                                 SZM::UUID          entityUUID) {
    auto it = m_Occurrences.find(occurrenceID);
    if (it == m_Occurrences.end()) {
        throw std::runtime_error("[SZM Assembly] RebindOccurrenceEntity: unknown occurrence ID.");
    }
    // A runtime handle belongs to at most one persisted occurrence.
    m_EntityToOccurrence.erase(it->second.EntityUUID);
    const auto other = m_EntityToOccurrence.find(entityUUID);
    if (other != m_EntityToOccurrence.end()) {
        auto otherRecord = m_Occurrences.find(other->second);
        if (otherRecord != m_Occurrences.end()) otherRecord->second.EntityUUID = SZM::UUID::Null();
        m_EntityToOccurrence.erase(other);
    }
    it->second.EntityUUID = entityUUID;
    m_EntityToOccurrence[entityUUID] = occurrenceID;
}

const FamilyOccurrenceRecord* AssemblyGraphManager::FindOccurrence(
    const std::string& occurrenceID) const {
    const auto it = m_Occurrences.find(occurrenceID);
    return it == m_Occurrences.end() ? nullptr : &it->second;
}

std::string AssemblyGraphManager::OccurrenceIDForEntity(SZM::UUID entityUUID) const {
    const auto it = m_EntityToOccurrence.find(entityUUID);
    return it == m_EntityToOccurrence.end() ? std::string{} : it->second;
}

FamilyOccurrenceRecord& AssemblyGraphManager::RequireOccurrence(const std::string& occurrenceID) {
    auto it = m_Occurrences.find(occurrenceID);
    if (it == m_Occurrences.end()) {
        throw std::runtime_error("[SZM Assembly] unknown persisted occurrence ID \"" +
                                 occurrenceID + "\".");
    }
    return it->second;
}

ResolvedOccurrence AssemblyGraphManager::ResolveOccurrence(const std::string& occurrenceID) const {
    const auto it = m_Occurrences.find(occurrenceID);
    if (it == m_Occurrences.end()) {
        throw std::runtime_error("[SZM Assembly] ResolveOccurrence: unknown persisted occurrence ID.");
    }
    const FamilyOccurrenceRecord& occurrence = it->second;
    ResolvedOccurrence resolved;
    resolved.OccurrenceID = occurrence.OccurrenceID;
    resolved.FamilyID     = occurrence.FamilyID;
    resolved.Transform    = occurrence.Transform;

    if (occurrence.HasStaticGeometry || occurrence.FamilyID.empty()) {
        // No family identified: keep the static row, never guess a definition.
        resolved.DefinitionRevision = occurrence.DefinitionRevision;
        resolved.MaterialInherited  = !occurrence.HasMaterialOverride;
        resolved.MaterialID         = occurrence.HasMaterialOverride
                                          ? occurrence.MaterialOverrideID : std::string{};
        resolved.PreviewKey = "static-" + Hash64(occurrence.OccurrenceID);
        return resolved;
    }

    const FamilyDefinition* family = FindFamily(occurrence.FamilyID);
    if (!family) {
        throw std::runtime_error("[SZM Assembly] ResolveOccurrence: family \"" +
                                 occurrence.FamilyID + "\" is unresolved.");
    }
    if (occurrence.DefinitionRevision > family->DefinitionRevision) {
        throw UnsupportedFamilyRevision(
            "[SZM Assembly] occurrence \"" + occurrence.OccurrenceID +
            "\" pins family \"" + occurrence.FamilyID + "\" revision " +
            std::to_string(occurrence.DefinitionRevision) + " but this build knows revision " +
            std::to_string(family->DefinitionRevision) + "; the file was left unchanged.",
            occurrence.FamilyID, occurrence.OccurrenceID, family->DefinitionRevision);
    }

    resolved.DefinitionRevision = family->DefinitionRevision;
    resolved.EffectiveParameters = family->Parameters;
    for (const auto& name : SortedKeys(family->Parameters)) {
        if (occurrence.ParameterOverrides.find(name) == occurrence.ParameterOverrides.end()) {
            resolved.InheritedParameters.push_back(name);
        }
    }
    for (const auto& name : SortedKeys(occurrence.ParameterOverrides)) {
        resolved.EffectiveParameters[name] = occurrence.ParameterOverrides.at(name);
        resolved.OverriddenParameters.push_back(name);
    }
    resolved.MaterialInherited = !occurrence.HasMaterialOverride;
    resolved.MaterialID        = occurrence.HasMaterialOverride
                                     ? occurrence.MaterialOverrideID : family->MaterialID;
    resolved.MaterialRevision  = family->MaterialRevision;
    resolved.PreviewKey = OccurrencePreviewKey(family->ContentKey, occurrence,
                                              resolved.EffectiveParameters, resolved.MaterialID);
    return resolved;
}

void AssemblyGraphManager::SetOccurrenceParameterOverride(const std::string& occurrenceID,
                                                         const std::string& name,
                                                         double             value) {
    FamilyOccurrenceRecord& occurrence = RequireOccurrence(occurrenceID);
    if (occurrence.HasStaticGeometry) {
        throw std::runtime_error("[SZM Assembly] SetOccurrenceParameterOverride: static "
                                 "geometry has no family value to override.");
    }
    if (name.empty()) {
        throw std::invalid_argument("[SZM Assembly] SetOccurrenceParameterOverride: empty parameter name.");
    }
    occurrence.ParameterOverrides[name] = value;
    // Only this occurrence moves; the family and every sibling stay as they are.
    ++occurrence.Revision;
}

void AssemblyGraphManager::ClearOccurrenceParameterOverride(const std::string& occurrenceID,
                                                           const std::string& name) {
    FamilyOccurrenceRecord& occurrence = RequireOccurrence(occurrenceID);
    const auto it = occurrence.ParameterOverrides.find(name);
    if (it == occurrence.ParameterOverrides.end()) return;
    occurrence.ParameterOverrides.erase(it);
    ++occurrence.Revision;
}

void AssemblyGraphManager::SetOccurrencePaint(const std::string& occurrenceID,
                                             const MaterialOverride& paint) {
    FamilyOccurrenceRecord& occurrence = RequireOccurrence(occurrenceID);
    // Render-only: the material identity (and the family inheritance) is
    // untouched, so the occurrence is still reported as inheriting.
    occurrence.Material = paint;
    ++occurrence.Revision;
}

void AssemblyGraphManager::SetOccurrenceMaterialIdentityOverride(
    const std::string& occurrenceID, const std::string& materialID) {
    FamilyOccurrenceRecord& occurrence = RequireOccurrence(occurrenceID);
    occurrence.HasMaterialOverride = true;
    occurrence.MaterialOverrideID  = materialID;
    ++occurrence.Revision;
}

FamilyEditResult AssemblyGraphManager::ReviseFamilyParameter(const std::string& familyID,
                                                            const std::string& name,
                                                            double             value) {
    auto familyIt = m_FamilyRegistry.find(familyID);
    if (familyIt == m_FamilyRegistry.end()) {
        throw std::runtime_error("[SZM Assembly] ReviseFamilyParameter: family \"" + familyID +
                                 "\" is not registered.");
    }
    if (name.empty()) {
        throw std::invalid_argument("[SZM Assembly] ReviseFamilyParameter: empty parameter name.");
    }
    FamilyDefinition& family = familyIt->second;
    family.Parameters[name] = value;
    ++family.DefinitionRevision;
    family.ContentKey = FamilyContentKey(family);

    FamilyEditResult result;
    result.DefinitionRevision = family.DefinitionRevision;
    result.ContentKey         = family.ContentKey;
    for (auto& [occurrenceID, occurrence] : m_Occurrences) {
        if (occurrence.FamilyID != familyID) continue;
        if (occurrence.ParameterOverrides.find(name) != occurrence.ParameterOverrides.end()) {
            result.Detached.push_back(occurrenceID);   // keeps its own value
            continue;
        }
        occurrence.DefinitionRevision = family.DefinitionRevision;
        ++occurrence.Revision;
        result.Propagated.push_back(occurrenceID);
    }
    std::sort(result.Propagated.begin(), result.Propagated.end());
    std::sort(result.Detached.begin(), result.Detached.end());
    return result;
}

std::size_t AssemblyGraphManager::OccurrenceCount(const std::string& familyID) const {
    std::size_t count = 0;
    for (const auto& [occurrenceID, occurrence] : m_Occurrences) {
        (void)occurrenceID;
        if (occurrence.FamilyID == familyID) ++count;
    }
    return count;
}

// ============================ stable mate references (17.001) =================

namespace {

void NormaliseMateReference(MatePortReferenceRecord& reference,
                            const std::string& sideOccurrenceID,
                            const std::string& sideName) {
    if (reference.OccurrenceID.empty()) {
        reference.OccurrenceID = sideOccurrenceID;
    }
    if (reference.OccurrenceID != sideOccurrenceID) {
        throw std::invalid_argument("[SZM Assembly] RegisterMateReference: reference_" +
                                    sideName + ".OccurrenceID \"" + reference.OccurrenceID +
                                    "\" disagrees with its side occurrence \"" +
                                    sideOccurrenceID + "\".");
    }
    if (reference.PortID.empty()) {
        reference.PortID = "wall";
    }
    if (!reference.FaceRef.empty()) {
        const std::size_t slash = reference.FaceRef.find('/');
        const std::string faceFeature = reference.FaceRef.substr(0, slash);
        const std::string facePort = slash == std::string::npos
                                         ? std::string{}
                                         : reference.FaceRef.substr(slash + 1);
        if (faceFeature.empty() || facePort.find('/') != std::string::npos) {
            throw std::invalid_argument("[SZM Assembly] RegisterMateReference: faceRef \"" +
                                        reference.FaceRef +
                                        "\" must be \"<feature>/<port>\".");
        }
        if (!reference.FeatureID.empty() && reference.FeatureID != faceFeature) {
            throw std::invalid_argument("[SZM Assembly] RegisterMateReference: faceRef feature \"" +
                                        faceFeature + "\" disagrees with featureID \"" +
                                        reference.FeatureID + "\".");
        }
        reference.FeatureID = faceFeature;
        if (!facePort.empty()) {
            reference.PortID = facePort;
        }
    }
    if (reference.HasExpectedAxis) {
        const double norm = VectorNorm3(reference.ExpectedAxis);
        if (!VectorFinite3(reference.ExpectedAxis) || !std::isfinite(norm) || norm <= 1e-12) {
            throw std::invalid_argument("[SZM Assembly] RegisterMateReference: expected axis "
                                        "must be a finite non-zero direction.");
        }
    }
    if (reference.HasExpectedDiameter &&
        (!std::isfinite(reference.ExpectedDiameter) || reference.ExpectedDiameter <= 0.0)) {
        throw std::invalid_argument("[SZM Assembly] RegisterMateReference: expected diameter "
                                    "must be finite and positive.");
    }
}

} // namespace

void AssemblyGraphManager::RegisterMateReference(MateReferenceRecord record) {
    if (record.MateID.empty()) {
        throw std::invalid_argument("[SZM Assembly] RegisterMateReference: mate ID must not be empty.");
    }
    if (m_MateReferences.find(record.MateID) != m_MateReferences.end()) {
        throw std::runtime_error("[SZM Assembly] RegisterMateReference: duplicate persisted mate ID.");
    }
    if (record.OccurrenceA.empty() || record.OccurrenceB.empty()) {
        throw std::invalid_argument("[SZM Assembly] RegisterMateReference: both occurrence IDs "
                                    "must not be empty.");
    }
    if (record.OccurrenceA == record.OccurrenceB) {
        throw std::invalid_argument("[SZM Assembly] RegisterMateReference: a mate needs two "
                                    "different occurrences.");
    }
    if (record.HasReferenceA) {
        NormaliseMateReference(record.ReferenceA, record.OccurrenceA, "a");
    }
    if (record.HasReferenceB) {
        NormaliseMateReference(record.ReferenceB, record.OccurrenceB, "b");
    }
    m_MateReferences[record.MateID] = std::move(record);
}

const MateReferenceRecord* AssemblyGraphManager::FindMateReference(const std::string& mateID) const {
    const auto it = m_MateReferences.find(mateID);
    return it == m_MateReferences.end() ? nullptr : &it->second;
}

void AssemblyGraphManager::SetRegeneratedPortCandidates(
        const std::string& occurrenceID,
        std::vector<RegeneratedPortCandidate> candidates) {
    if (m_Occurrences.find(occurrenceID) == m_Occurrences.end()) {
        throw std::runtime_error("[SZM Assembly] SetRegeneratedPortCandidates: unknown "
                                 "persisted occurrence ID \"" + occurrenceID + "\".");
    }
    for (auto& candidate : candidates) {
        if (candidate.OccurrenceID.empty()) {
            candidate.OccurrenceID = occurrenceID;
        }
        if (candidate.OccurrenceID != occurrenceID) {
            throw std::invalid_argument("[SZM Assembly] SetRegeneratedPortCandidates: candidate "
                                        "occurrence \"" + candidate.OccurrenceID +
                                        "\" disagrees with target \"" + occurrenceID + "\".");
        }
        if (!VectorFinite3(candidate.Origin) || !VectorFinite3(candidate.Axis) ||
            VectorNorm3(candidate.Axis) <= 1e-12) {
            throw std::invalid_argument("[SZM Assembly] SetRegeneratedPortCandidates: candidate "
                                        "origin/axis must be finite with a non-zero axis.");
        }
    }
    m_RegeneratedPorts[occurrenceID] = std::move(candidates);
}

ResolvedMate AssemblyGraphManager::ResolveMateReference(const std::string& mateID) const {
    const auto it = m_MateReferences.find(mateID);
    if (it == m_MateReferences.end()) {
        throw std::runtime_error("[SZM Assembly] ResolveMateReference: unknown persisted mate ID \"" +
                                 mateID + "\".");
    }
    const MateReferenceRecord& record = it->second;
    const auto findOccurrence = [&](const std::string& occurrenceID) {
        const auto found = m_Occurrences.find(occurrenceID);
        return found == m_Occurrences.end() ? nullptr : &found->second;
    };
    const auto findCandidates = [&](const std::string& occurrenceID) ->
            const std::vector<RegeneratedPortCandidate>& {
        static const std::vector<RegeneratedPortCandidate> kEmpty;
        const auto found = m_RegeneratedPorts.find(occurrenceID);
        return found == m_RegeneratedPorts.end() ? kEmpty : found->second;
    };

    ResolvedMate resolved;
    resolved.MateID = record.MateID;
    resolved.SideA = ResolveMateSide(findOccurrence(record.OccurrenceA),
                                     findCandidates(record.OccurrenceA),
                                     record.HasReferenceA, record.ReferenceA,
                                     record.OccurrenceA);
    resolved.SideB = ResolveMateSide(findOccurrence(record.OccurrenceB),
                                     findCandidates(record.OccurrenceB),
                                     record.HasReferenceB, record.ReferenceB,
                                     record.OccurrenceB);

    const ResolvedMateSide* firstProblem = nullptr;
    bool anyAmbiguous = false;
    for (const ResolvedMateSide* side : {&resolved.SideA, &resolved.SideB}) {
        if (side->Status == MateReferenceStatus::Ambiguous) anyAmbiguous = true;
        if (!firstProblem && side->Status != MateReferenceStatus::Resolved) {
            firstProblem = side;
        }
    }
    if (firstProblem && firstProblem->Status == MateReferenceStatus::Unresolved) {
        resolved.Status = MateReferenceStatus::Unresolved;
    } else if (anyAmbiguous) {
        resolved.Status = MateReferenceStatus::Ambiguous;
        if (!firstProblem) firstProblem = &resolved.SideA;
    } else if (record.HasReferenceA || record.HasReferenceB) {
        resolved.Status = MateReferenceStatus::Resolved;
    } else {
        resolved.Status = MateReferenceStatus::LegacyValid;
    }
    if (resolved.Status == MateReferenceStatus::Unresolved ||
        resolved.Status == MateReferenceStatus::Ambiguous) {
        const ResolvedMateSide* problem = firstProblem;
        if (!problem || problem->Status == MateReferenceStatus::Resolved) {
            problem = resolved.SideA.Status != MateReferenceStatus::Resolved
                          ? &resolved.SideA : &resolved.SideB;
        }
        resolved.Reason = problem->Reason;
        resolved.Message = problem->Message;
    }
    return resolved;
}

std::vector<ResolvedMate> AssemblyGraphManager::ResolveAllMateReferences() const {
    std::vector<std::string> ids;
    ids.reserve(m_MateReferences.size());
    for (const auto& [mateID, record] : m_MateReferences) {
        (void)record;
        ids.push_back(mateID);
    }
    std::sort(ids.begin(), ids.end());
    std::vector<ResolvedMate> resolved;
    resolved.reserve(ids.size());
    for (const auto& mateID : ids) {
        resolved.push_back(ResolveMateReference(mateID));
    }
    return resolved;
}

// ============================ constraint health (24.001) =====================

namespace {

// Replace "body <id>" tokens with occurrence names for editor-facing lines.
std::string WithOccurrenceNames(
        const std::string& text,
        const std::unordered_map<uint32_t, std::string>& bodyToOccurrence) {
    std::string out = text;
    std::vector<uint32_t> ids;
    ids.reserve(bodyToOccurrence.size());
    for (const auto& [id, unused] : bodyToOccurrence) {
        (void)unused;
        ids.push_back(id);
    }
    std::sort(ids.begin(), ids.end(), [](uint32_t a, uint32_t b) {
        return std::to_string(a).size() > std::to_string(b).size();
    });
    for (const uint32_t id : ids) {
        const std::string token = "body " + std::to_string(id);
        std::size_t pos = 0;
        while ((pos = out.find(token, pos)) != std::string::npos) {
            out.replace(pos, token.size(), bodyToOccurrence.at(id));
            pos += bodyToOccurrence.at(id).size();
        }
    }
    return out;
}

} // namespace

AssemblyConstraintHealth AssemblyGraphManager::BuildConstraintHealth(
        const SolverDiagnostics& diagnostics,
        const std::unordered_map<uint32_t, std::string>& bodyToOccurrence) const {
    AssemblyConstraintHealth health;
    health.TotalFreeDOF = diagnostics.SystemFreeDOF;

    const auto occurrenceFor = [&](uint32_t bodyId) {
        const auto it = bodyToOccurrence.find(bodyId);
        return it == bodyToOccurrence.end() ? "body-" + std::to_string(bodyId) : it->second;
    };

    // Persisted records in deterministic (mate-ID) order for pair matching.
    std::vector<const MateReferenceRecord*> records;
    records.reserve(m_MateReferences.size());
    for (const auto& [mateID, record] : m_MateReferences) {
        (void)mateID;
        records.push_back(&record);
    }
    std::sort(records.begin(), records.end(), [](const MateReferenceRecord* a,
                                                 const MateReferenceRecord* b) {
        return a->MateID < b->MateID;
    });

    std::unordered_set<std::string> matchedRecords;
    const auto findRecord = [&](const MateResidualReport& mate,
                                const std::string& occA, const std::string& occB) {
        for (const MateReferenceRecord* record : records) {
            if (record->MateID == mate.JointId) return record;
        }
        for (const MateReferenceRecord* record : records) {
            const bool forward = record->OccurrenceA == occA && record->OccurrenceB == occB;
            const bool reverse = record->OccurrenceA == occB && record->OccurrenceB == occA;
            if (forward || reverse) return record;
        }
        return static_cast<const MateReferenceRecord*>(nullptr);
    };

    for (const auto& mate : diagnostics.Mates) {
        ConstraintHealthEntry entry;
        entry.SolverJointId = mate.JointId;
        entry.OccurrenceA = occurrenceFor(mate.BodyA);
        entry.OccurrenceB = occurrenceFor(mate.BodyB);
        entry.ResidualNorm = mate.Norm;
        const MateReferenceRecord* record = findRecord(mate, entry.OccurrenceA, entry.OccurrenceB);
        if (record) {
            matchedRecords.insert(record->MateID);
            entry.MateID = record->MateID;
            const ResolvedMate resolved = ResolveMateReference(record->MateID);
            if (!resolved.IsValid()) {
                entry.Status = ConstraintHealthStatus::UnresolvedReference;
                entry.Message = resolved.Message;
            } else {
                entry.Status = mate.Satisfied ? ConstraintHealthStatus::Satisfied
                                              : ConstraintHealthStatus::Conflicting;
                entry.Message = mate.Message;
            }
        } else {
            entry.MateID = mate.JointId;
            entry.Status = mate.Satisfied ? ConstraintHealthStatus::Satisfied
                                          : ConstraintHealthStatus::Conflicting;
            entry.Message = mate.Message;
        }
        if (entry.Status == ConstraintHealthStatus::Conflicting ||
            entry.Status == ConstraintHealthStatus::UnresolvedReference) {
            health.HasConflicts = true;
        }
        health.Entries.push_back(std::move(entry));
    }

    // Persisted mates with no solver joint are reported, never dropped.
    for (const MateReferenceRecord* record : records) {
        if (matchedRecords.count(record->MateID)) continue;
        ConstraintHealthEntry entry;
        entry.MateID = record->MateID;
        entry.SolverJointId = "";
        entry.OccurrenceA = record->OccurrenceA;
        entry.OccurrenceB = record->OccurrenceB;
        const ResolvedMate resolved = ResolveMateReference(record->MateID);
        if (!resolved.IsValid()) {
            entry.Status = ConstraintHealthStatus::UnresolvedReference;
            entry.Message = resolved.Message;
        } else {
            entry.Status = ConstraintHealthStatus::NotInSolver;
            entry.Message = "mate '" + record->MateID + "' (" + record->OccurrenceA +
                            "-" + record->OccurrenceB +
                            ") is recorded but has no joint in the current solve; "
                            "add it to the solver or remove the record";
        }
        if (entry.Status == ConstraintHealthStatus::UnresolvedReference) {
            health.HasConflicts = true;
        }
        health.Entries.push_back(std::move(entry));
    }

    // Component free-motion and grounding lines in occurrence terms.
    for (const auto& component : diagnostics.Components) {
        std::string names;
        for (size_t i = 0; i < component.BodyIds.size(); ++i) {
            if (i) names += ", ";
            names += occurrenceFor(component.BodyIds[i]);
        }
        std::string line = "component [" + names + "]: " +
                           std::to_string(component.FreeDOF) + " free DOF";
        if (!component.IsGrounded && component.HasMates) line += " (no ground)";
        if (!component.FreeMotions.empty()) {
            line += "; free: ";
            for (size_t i = 0; i < component.FreeMotions.size(); ++i) {
                if (i) line += "; ";
                line += WithOccurrenceNames(component.FreeMotions[i], bodyToOccurrence);
            }
        }
        health.Messages.push_back(std::move(line));
    }
    for (const auto& grounding : diagnostics.Groundings) {
        health.Messages.push_back(
            WithOccurrenceNames(grounding.Message, bodyToOccurrence) + " (" +
            grounding.JointId + ")");
    }
    return health;
}

} // namespace SZM::Assembly
