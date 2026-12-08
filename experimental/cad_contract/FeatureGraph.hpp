#pragma once

// Isolated, kernel-neutral CAD feature-history contract. This module is not yet
// wired into the application or a solid-modeling kernel. Its purpose is to
// provide executable semantics for identity, dependency invalidation, and mesh
// role separation while integration work is pending.

#include <cstdint>
#include <cmath>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

namespace SZM::CADContract {

enum class FeatureKind {
    Sketch, Extrusion, Revolution, Hole, Fillet, Chamfer, Shell, Sweep, Loft,
    BooleanUnion, BooleanDifference, BooleanIntersection
};

enum class TopologyKind { Face, Edge, Vertex };

struct TopologyReference {
    std::string ownerFeatureId;
    TopologyKind kind = TopologyKind::Face;
    // Persistent naming token supplied by the authoritative B-Rep adapter.
    // It is intentionally opaque here; a mesh index is not a valid token.
    std::string persistentToken;
};

struct Feature {
    std::string id;
    FeatureKind kind = FeatureKind::Sketch;
    std::vector<std::string> inputs;
    std::vector<TopologyReference> references;
    std::map<std::string, double> parameters;
    std::uint64_t revision = 1;
    std::uint64_t evaluatedRevision = 0;
};

enum class MeshPurpose { SurfaceRendering, VolumeFiniteElement };

struct DerivedMeshStamp {
    std::string ownerFeatureId;
    std::uint64_t sourceRevision = 0;
    MeshPurpose purpose = MeshPurpose::SurfaceRendering;
    bool hasVolumeElements = false;
};

class FeatureGraph {
public:
    void Add(Feature feature) {
        if (feature.id.empty()) throw std::invalid_argument("feature id must not be empty");
        if (m_features.count(feature.id)) throw std::invalid_argument("duplicate feature id: " + feature.id);
        if (feature.revision == 0) feature.revision = 1;
        feature.evaluatedRevision = 0;
        for (const auto& input : feature.inputs) {
            if (!m_features.count(input)) throw std::invalid_argument("missing input feature: " + input);
        }
        for (const auto& ref : feature.references) {
            if (ref.ownerFeatureId.empty() || !m_features.count(ref.ownerFeatureId))
                throw std::invalid_argument("missing topology-reference owner");
            if (ref.persistentToken.empty()) throw std::invalid_argument("topology token must not be empty");
        }
        m_features.emplace(feature.id, std::move(feature));
    }

    const Feature& Get(const std::string& id) const {
        const auto it = m_features.find(id);
        if (it == m_features.end()) throw std::out_of_range("unknown feature: " + id);
        return it->second;
    }

    void SetParameter(const std::string& id, const std::string& name, double value) {
        if (name.empty()) throw std::invalid_argument("parameter name must not be empty");
        if (!std::isfinite(value)) throw std::invalid_argument("parameter must be finite");
        auto it = m_features.find(id);
        if (it == m_features.end()) throw std::out_of_range("unknown feature: " + id);
        it->second.parameters[name] = value;
        InvalidateFrom(id);
    }

    // A successful kernel adapter calls this only after its B-Rep recompute
    // succeeds. This contract stores revisions, never an approximate mesh.
    void MarkEvaluated(const std::string& id, std::uint64_t revision) {
        auto it = m_features.find(id);
        if (it == m_features.end()) throw std::out_of_range("unknown feature: " + id);
        if (revision != it->second.revision) throw std::invalid_argument("stale evaluation revision");
        it->second.evaluatedRevision = revision;
    }

    bool IsEvaluationCurrent(const std::string& id) const {
        const auto& feature = Get(id);
        if (feature.evaluatedRevision == 0 || feature.evaluatedRevision != feature.revision) return false;
        for (const auto& input : feature.inputs) if (!IsEvaluationCurrent(input)) return false;
        return true;
    }

    bool IsMeshCurrent(const DerivedMeshStamp& mesh) const {
        const auto it = m_features.find(mesh.ownerFeatureId);
        if (it == m_features.end() || !IsEvaluationCurrent(mesh.ownerFeatureId)) return false;
        return mesh.sourceRevision == it->second.revision;
    }

    // A display tessellation is never accepted as a volumetric FEA mesh,
    // regardless of whether its triangles are watertight or visually closed.
    bool IsValidVolumeMeshForFEA(const DerivedMeshStamp& mesh) const {
        return mesh.purpose == MeshPurpose::VolumeFiniteElement && mesh.hasVolumeElements
            && IsMeshCurrent(mesh);
    }

    std::vector<std::string> TopologicalOrder() const {
        std::vector<std::string> result;
        std::set<std::string> emitted;
        while (result.size() != m_features.size()) {
            bool progress = false;
            for (const auto& [id, feature] : m_features) {
                if (emitted.count(id)) continue;
                bool ready = true;
                for (const auto& input : feature.inputs) ready = ready && emitted.count(input);
                for (const auto& ref : feature.references) ready = ready && emitted.count(ref.ownerFeatureId);
                if (ready) {
                    result.push_back(id);
                    emitted.insert(id);
                    progress = true;
                }
            }
            if (!progress) throw std::logic_error("feature dependency cycle");
        }
        return result;
    }

    std::size_t Size() const noexcept { return m_features.size(); }

private:
    std::map<std::string, Feature> m_features;

    void InvalidateFrom(const std::string& changedId) {
        std::set<std::string> invalid{changedId};
        bool progress = true;
        while (progress) {
            progress = false;
            for (auto& [id, feature] : m_features) {
                if (invalid.count(id)) continue;
                bool depends = false;
                for (const auto& input : feature.inputs) depends |= invalid.count(input) != 0;
                for (const auto& ref : feature.references) depends |= invalid.count(ref.ownerFeatureId) != 0;
                if (depends) {
                    invalid.insert(id);
                    progress = true;
                }
            }
        }
        for (const auto& id : invalid) {
            auto& feature = m_features.at(id);
            ++feature.revision;
            feature.evaluatedRevision = 0;
        }
    }
};

} // namespace SZM::CADContract
