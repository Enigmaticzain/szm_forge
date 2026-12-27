#pragma once

#include "../Data/SceneGraph.hpp"
#include "../Data/UUID.hpp"
#include <array>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <string>
#include <memory>
#include <stdexcept>
#include <optional>

namespace SZM::Assembly {

    // ----------------------------------------------------------------
    //  Material override — applied per-instance (e.g. paint colour)
    // ----------------------------------------------------------------
    struct MaterialOverride {
        bool  IsActive  = false;
        float RGBA[4]   = {1.f, 1.f, 1.f, 1.f};
        float Roughness = 0.5f;
        float Metallic  = 0.0f;
    };

    enum class AssetType {
        Part,
        Assembly
    };

    // ----------------------------------------------------------------
    //  BasePart — heavy CAD data loaded ONCE into the part registry
    // ----------------------------------------------------------------
    struct BasePart {
        UUID        PartID;
        std::string PartName;
        float       Mass     = 0.0f;        ///< [kg]
        float       LocalCG[3] = {0,0,0};   ///< Local centre-of-gravity [m]
        // std::shared_ptr<Geometry::SolidBody> Geometry; // wired in 110-Series
    };

    // ----------------------------------------------------------------
    //  AssemblyTemplate — reusable sub-assembly definition
    // ----------------------------------------------------------------
    struct AssemblyTemplate {
        UUID        TemplateID;
        std::string TemplateName;
        
        struct ComponentRef {
            UUID assetID;
            AssetType type;
            SZM::Transform localTransform;
        };
        std::vector<ComponentRef> Components;
    };

    // ----------------------------------------------------------------
    //  InstanceNode — lightweight reference inserted into SceneGraph
    // ----------------------------------------------------------------
    class InstanceNode : public SZM::Entity {
    public:
        InstanceNode(std::string name, UUID assetRef, AssetType type, const SZM::Transform& tx)
            : SZM::Entity(std::move(name))
            , m_AssetUUID(assetRef)
            , m_AssetType(type)
        {
            SetLocalTransform(tx);
        }

        UUID             GetAssetUUID() const { return m_AssetUUID;  }
        AssetType        GetAssetType() const { return m_AssetType;  }
        MaterialOverride GetMaterial()     const { return m_Material;      }
        void SetMaterialOverride(const MaterialOverride& mat) { m_Material = mat; }

    private:
        UUID             m_AssetUUID;
        AssetType        m_AssetType;
        MaterialOverride m_Material;
    };

    // ----------------------------------------------------------------
    //  Family definition — one reusable record, never a placement
    // ----------------------------------------------------------------
    //
    // Assignment 13.001. A family owns the authored values once: identity, a
    // definition revision, the parameters *with their source unit* and the
    // material reference. It never carries a transform and never carries a
    // per-instance override; those live on FamilyOccurrence.
    struct FamilyDefinition {
        std::string FamilyID;                 ///< stable catalogue identity
        uint32_t    DefinitionRevision = 1;
        std::string Name;
        std::string SourceKind;               ///< "mechanical-library", ...
        std::string SourceID;                 ///< e.g. "FST-ISO4017-M8x30"
        std::string SourceRevision;           ///< e.g. "2026-12-07"
        std::string SourceUnit    = "m";      ///< unit the authored numbers use
        std::unordered_map<std::string, double> Parameters;  ///< in SourceUnit
        std::string MaterialID;               ///< empty = no material assigned
        uint32_t    MaterialRevision = 1;
        SZM::UUID   BasePartUUID  = SZM::UUID::Null(); ///< registry entry, not an occurrence
        std::string ContentKey;               ///< key for derived previews
    };

    // ----------------------------------------------------------------
    //  Family occurrence — one placed part, owns identity and placement
    // ----------------------------------------------------------------
    struct FamilyOccurrenceRecord {
        /// Persisted identity of this placement (stable across reopen).
        std::string OccurrenceID;
        std::string FamilyID;
        uint32_t    DefinitionRevision = 0;   ///< pinned; 0 = unresolved static row
        std::string Name;
        uint32_t    Revision = 1;             ///< bumped by changes to *this* row only
        SZM::Transform Transform{};           ///< placement, never a family value
        /// Runtime scene-graph handle. Deliberately separate from OccurrenceID:
        /// reopening the project creates new handles and rebinds them.
        SZM::UUID   EntityUUID = SZM::UUID::Null();
        bool        HasMaterialOverride = false;
        MaterialOverride Material{};
        /// Material identity override ("m-steel-109"); empty with the flag set
        /// means the occurrence explicitly has no material.
        std::string MaterialOverrideID;
        std::unordered_map<std::string, double> ParameterOverrides; ///< inherited when absent
        bool        HasStaticGeometry = false; ///< family not identified: keep geometry
    };

    /// The effective values of one occurrence: family values plus its overrides.
    struct ResolvedOccurrence {
        std::string OccurrenceID;
        std::string FamilyID;
        uint32_t    DefinitionRevision = 0;
        std::unordered_map<std::string, double> EffectiveParameters; ///< SourceUnit
        std::vector<std::string> InheritedParameters;
        std::vector<std::string> OverriddenParameters;
        std::string MaterialID;
        uint32_t    MaterialRevision = 1;
        bool        MaterialInherited = true;
        std::string PreviewKey;
        SZM::Transform Transform{};
    };

    /// Result of a family edit: which occurrences changed and which kept a value.
    struct FamilyEditResult {
        uint32_t DefinitionRevision = 0;
        std::string ContentKey;
        std::vector<std::string> Propagated; ///< inherited -> value changed
        std::vector<std::string> Detached;   ///< kept its own overridden value
    };

    /// One occurrence pinned to a definition revision this build does not know.
    class UnsupportedFamilyRevision : public std::runtime_error {
    public:
        UnsupportedFamilyRevision(std::string message, std::string familyID,
                                 std::string occurrenceID, uint32_t currentRevision)
            : std::runtime_error(std::move(message))
            , FamilyID(std::move(familyID))
            , OccurrenceID(std::move(occurrenceID))
            , CurrentRevision(currentRevision) {}

        std::string FamilyID;
        std::string OccurrenceID;
        uint32_t    CurrentRevision = 0;
    };

    // ----------------------------------------------------------------
    //  Stable mate references (assignment 17.001)
    //
    //  A mate record pins each side to an authored feature port by its
    //  persisted occurrence ID + feature ID + port ID (for example the
    //  "bore-A"/"axis" port of a drilled plate). The semantic IDs are the
    //  authority: after a parametric edit the adapter supplies regenerated
    //  port candidates (B-rep face evidence translated into occurrence-local
    //  frames) and the resolver matches the authored feature first. A
    //  deleted feature, a missing datum, or several matching candidates is
    //  reported unresolved/ambiguous with the original record preserved —
    //  the resolver never attaches the nearest candidate silently. Units
    //  follow the assembly graph convention (metres, as in Transform).
    // ----------------------------------------------------------------
    struct MatePortReferenceRecord {
        std::string OccurrenceID;             ///< persisted occurrence identity
        std::string FeatureID;                ///< authored feature; empty = legacy evidence-only
        std::string PortID = "wall";          ///< e.g. "wall", "axis", "center"
        std::string DatumID;                  ///< supporting datum, when authored
        std::string FaceRef;                  ///< legacy "<feature>/<port>" evidence, if any
        bool              HasExpectedAxis = false;
        std::array<double, 3> ExpectedAxis{0.0, 0.0, 1.0}; ///< occurrence-local
        bool              HasExpectedDiameter = false;
        double            ExpectedDiameter = 0.0;          ///< metres
    };

    struct MateReferenceRecord {
        std::string MateID;                   ///< persisted mate identity
        std::string OccurrenceA;
        std::string OccurrenceB;
        bool              AllowTouching = true;
        bool              HasReferenceA = false;
        MatePortReferenceRecord ReferenceA;
        bool              HasReferenceB = false;
        MatePortReferenceRecord ReferenceB;
    };

    /// One regenerated port candidate supplied by the adapter after recompute.
    struct RegeneratedPortCandidate {
        std::string OccurrenceID;
        std::string FeatureID;
        std::string PortID = "wall";
        std::string DatumID;
        std::string FaceRef;                  ///< regenerated face evidence label
        std::array<double, 3> Origin{0.0, 0.0, 0.0}; ///< occurrence-local point on the port [m]
        std::array<double, 3> Axis{0.0, 0.0, 1.0};   ///< occurrence-local directed axis
        bool              HasDiameter = false;
        double            Diameter = 0.0;            ///< metres
    };

    enum class MateReferenceStatus {
        Resolved,          ///< every authored reference resolved uniquely
        Unresolved,        ///< a referenced feature/datum/occurrence is gone or mismatched
        Ambiguous,         ///< several regenerated candidates match; explicit repair required
        LegacyValid        ///< occurrence-pair rule without feature references
    };

    struct ResolvedMateSide {
        MateReferenceStatus Status = MateReferenceStatus::Unresolved;
        std::string Reason;                    ///< machine-readable, empty when resolved
        std::string Message;                   ///< actionable explanation
        bool              HasCandidate = false;
        RegeneratedPortCandidate Candidate;    ///< valid when HasCandidate
        std::array<double, 3> WorldOrigin{0.0, 0.0, 0.0};
        std::array<double, 3> WorldAxis{0.0, 0.0, 1.0};
        std::size_t       CandidateCount = 0;
        bool              DiameterChanged = false;
    };

    struct ResolvedMate {
        std::string MateID;
        MateReferenceStatus Status = MateReferenceStatus::Unresolved;
        std::string Reason;                    ///< first unresolved side reason
        std::string Message;
        ResolvedMateSide SideA;
        ResolvedMateSide SideB;
        bool IsValid() const {
            return Status == MateReferenceStatus::Resolved ||
                   Status == MateReferenceStatus::LegacyValid;
        }
    };

    // ----------------------------------------------------------------
    //  Constraint health (assignment 24.001)
    //
    //  BuildConstraintHealth maps KinematicSolver diagnostics onto the
    //  persisted mate/occurrence IDs above, so the editor can highlight
    //  the exact parts a residual or conflict belongs to. Matching is by
    //  solver joint ID == persisted MateID first, then by occurrence pair;
    //  a record whose authored reference no longer resolves surfaces as
    //  UnresolvedReference instead of being silently treated as healthy,
    //  and a record with no solver joint is reported rather than dropped.
    //  SolverDiagnostics is defined in KinematicSolver.hpp; this header
    //  only forward-declares it to stay Eigen-free.
    // ----------------------------------------------------------------
    struct SolverDiagnostics;

    enum class ConstraintHealthStatus {
        Satisfied,            ///< solver joint present, residual within tolerance
        Conflicting,          ///< solver joint present, residual exceeds tolerance
        UnresolvedReference,  ///< persisted mate reference no longer resolves
        NotInSolver           ///< persisted mate has no joint in the current solve
    };

    struct ConstraintHealthEntry {
        std::string MateID;          ///< persisted ID when matched, else solver joint ID
        std::string SolverJointId;   ///< empty when the record is not in the solver
        std::string OccurrenceA;
        std::string OccurrenceB;
        ConstraintHealthStatus Status = ConstraintHealthStatus::NotInSolver;
        double      ResidualNorm = 0.0;  ///< solver residual norm (0 when not in solver)
        std::string Message;             ///< actionable line for the editor
    };

    struct AssemblyConstraintHealth {
        std::vector<ConstraintHealthEntry> Entries;
        /// Component free-motion and grounding lines with occurrence names.
        std::vector<std::string> Messages;
        int  TotalFreeDOF = 0;
        bool HasConflicts = false;   ///< any Conflicting or UnresolvedReference entry
    };

    // ----------------------------------------------------------------
    //  Bill of Materials entry
    // ----------------------------------------------------------------
    struct BOMEntry {
        std::string PartName;
        UUID        PartID;
        uint32_t    Quantity  = 0;
        float       TotalMass = 0.0f; ///< [kg]
    };

    // ----------------------------------------------------------------
    //  AssemblyGraphManager
    // ----------------------------------------------------------------
    class AssemblyGraphManager {
    public:
        explicit AssemblyGraphManager(std::shared_ptr<SZM::Entity> assemblyRoot)
            : m_Root(std::move(assemblyRoot)) {}

        /// Register a BasePart into the in-memory part registry (load-once)
        void RegisterBasePart(std::shared_ptr<BasePart> part);

        /// Register an AssemblyTemplate
        void RegisterAssemblyTemplate(std::shared_ptr<AssemblyTemplate> templ);

        /// Instantiate a registered asset (Part or Assembly) under a parent scene-graph node
        std::shared_ptr<InstanceNode> InstantiateAsset(
            std::shared_ptr<SZM::Entity> parent,
            UUID                         assetUUID,
            AssetType                    type,
            const SZM::Transform&        transform,
            const std::string&           instanceName = "Instance"
        );

        /// Traverse the graph and produce a flat Bill of Materials
        std::vector<BOMEntry> GenerateBOM() const;

        /// Compute assembly total mass and centre-of-gravity
        void CalculateMassProperties(float& outTotalMass, float outCG[3]) const;

        /// Collect all world transforms for a given part UUID (for instanced draw calls)
        std::vector<SZM::Transform> GetInstancedDrawData(UUID partUUID) const;

        // ---------------- family definitions and occurrences (13.001) ------
        /// Register (or replace) one reusable family definition.
        void RegisterFamilyDefinition(FamilyDefinition family);

        /// The stored definition, or nullptr when this build does not have it.
        const FamilyDefinition* FindFamily(const std::string& familyID) const;

        /// Place one occurrence of a registered family under a scene-graph node.
        /// The persisted occurrence ID and the runtime entity handle are kept
        /// separate; the same occurrence ID can be rebound after a reopen.
        std::shared_ptr<InstanceNode> PlaceFamilyOccurrence(
            std::shared_ptr<SZM::Entity> parent,
            const std::string&           occurrenceID,
            const std::string&           familyID,
            const SZM::Transform&        transform,
            const std::string&           instanceName = "Instance");

        /// Record an occurrence whose family could not be identified. Its static
        /// geometry is preserved; nothing is invented about the family.
        void RecordStaticOccurrence(
            const std::string&    occurrenceID,
            const std::string&    name,
            const SZM::Transform& transform);

        /// Re-attach a persisted occurrence ID to a runtime handle after reopen.
        void RebindOccurrenceEntity(const std::string& occurrenceID, SZM::UUID entityUUID);

        const FamilyOccurrenceRecord* FindOccurrence(const std::string& occurrenceID) const;

        /// Persisted occurrence ID for a runtime handle (empty when unknown).
        std::string OccurrenceIDForEntity(SZM::UUID entityUUID) const;

        /// Effective family values for one occurrence. Throws
        /// UnsupportedFamilyRevision when the pinned revision is newer than the
        /// stored definition; throws std::runtime_error for an unknown family.
        ResolvedOccurrence ResolveOccurrence(const std::string& occurrenceID) const;

        /// Detach one value on one occurrence (detach-on-edit). Only that
        /// occurrence's revision moves; the family and its siblings are untouched.
        void SetOccurrenceParameterOverride(const std::string& occurrenceID,
                                            const std::string& name, double value);

        /// Drop an override so the occurrence inherits the family value again.
        void ClearOccurrenceParameterOverride(const std::string& occurrenceID,
                                              const std::string& name);

        /// Per-instance paint (render only). It never changes material identity
        /// and therefore never detaches the occurrence from family inheritance.
        void SetOccurrencePaint(const std::string& occurrenceID,
                                const MaterialOverride& paint);

        /// Detach the material *identity* of one occurrence (e.g. a different
        /// product class). Only this occurrence's revision moves.
        void SetOccurrenceMaterialIdentityOverride(const std::string& occurrenceID,
                                                   const std::string& materialID);

        /// Edit one authored family parameter: bump the definition revision and
        /// report which occurrences inherited the change and which kept theirs.
        FamilyEditResult ReviseFamilyParameter(const std::string& familyID,
                                               const std::string& name, double value);

        /// Number of occurrences that resolve to a family (all revisions).
        std::size_t OccurrenceCount(const std::string& familyID) const;

        // ---------------- stable mate references (17.001) -------------------
        /// Persist one authored mate record. The record is stored verbatim
        /// and is never rewritten by resolution: a deleted target stays
        /// visible for explicit repair. Throws std::invalid_argument on a
        /// duplicate/empty mate ID, an empty occurrence ID, a reference
        /// whose occurrence disagrees with its side, or a zero expected axis.
        void RegisterMateReference(MateReferenceRecord record);

        /// The stored authored record, or nullptr when unknown. Resolution
        /// never mutates this record.
        const MateReferenceRecord* FindMateReference(const std::string& mateID) const;

        /// Replace the regenerated port candidates for one occurrence (the
        /// adapter calls this after every recompute). Throws when the
        /// persisted occurrence ID is unknown.
        void SetRegeneratedPortCandidates(const std::string& occurrenceID,
                                          std::vector<RegeneratedPortCandidate> candidates);

        /// Resolve one mate record against the current candidates. Semantic
        /// feature IDs match before any evidence filtering; several matches
        /// are Ambiguous, zero matches are Unresolved — never nearest.
        ResolvedMate ResolveMateReference(const std::string& mateID) const;

        /// Resolve every mate record, sorted by mate ID for determinism.
        std::vector<ResolvedMate> ResolveAllMateReferences() const;

        /// Map solver diagnostics (24.001) onto persisted mate IDs and
        /// occurrence IDs. `bodyToOccurrence` translates solver body IDs
        /// to persisted occurrence IDs; unmapped bodies appear as
        /// "body-<id>". Never mutates the stored mate records.
        AssemblyConstraintHealth BuildConstraintHealth(
            const SolverDiagnostics& diagnostics,
            const std::unordered_map<uint32_t, std::string>& bodyToOccurrence) const;

    private:
        std::unordered_map<std::string, FamilyDefinition>       m_FamilyRegistry;
        std::unordered_map<std::string, FamilyOccurrenceRecord> m_Occurrences;
        std::unordered_map<SZM::UUID, std::string>              m_EntityToOccurrence;
        std::unordered_map<std::string, MateReferenceRecord>    m_MateReferences;
        std::unordered_map<std::string, std::vector<RegeneratedPortCandidate>>
            m_RegeneratedPorts;  ///< per persisted occurrence ID, adapter-supplied
        std::shared_ptr<SZM::Entity>                           m_Root;
        std::unordered_map<UUID, std::shared_ptr<BasePart>>    m_PartRegistry;
        std::unordered_map<UUID, std::shared_ptr<AssemblyTemplate>> m_TemplateRegistry;

        std::shared_ptr<InstanceNode> InstantiateAssetImpl(
            std::shared_ptr<SZM::Entity> parent,
            UUID                         assetUUID,
            AssetType                    type,
            const SZM::Transform&        transform,
            const std::string&           instanceName,
            std::unordered_set<UUID>&    activeTemplates
        );

        void TraverseForBOM(
            const std::shared_ptr<SZM::Entity>&      node,
            std::unordered_map<UUID, BOMEntry>&       bomMap) const;

        void TraverseForMassCG(
            const std::shared_ptr<SZM::Entity>&      node,
            const SZM::Transform&                    parentWorld,
            float&                                   totalMass,
            float                                    massMoments[3]) const;

        void TraverseForInstances(
            const std::shared_ptr<SZM::Entity>&      node,
            const SZM::Transform&                    parentWorld,
            UUID                                     targetPart,
            std::vector<SZM::Transform>&             out) const;

        FamilyOccurrenceRecord& RequireOccurrence(const std::string& occurrenceID);
    };

} // namespace SZM::Assembly
