#pragma once

#include "FastenerDataTypes.hpp"
#include "Mates.hpp"
#include "Data/SceneGraph.hpp"
#include "Data/UUID.hpp"
#include "Data/UUIDGenerator.hpp"
#include "Geometry/MathTypes.hpp"
#include <cstdint>
#include <deque>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace SZM::Assembly {

// Forward declarations
class KinematicSolver;

/**
 * AttachmentManager - Comprehensive fastener, hinge, and weld management
 * 
 * This system provides precise placement and control of mechanical attachments
 * including:
 * - Bolts with patterns and specifications
 * - Hinges with pivot control and limits
 * - Welds with bead visualization
 * 
 * Integrates with the kinematic solver for hinge motion simulation.
 */
class AttachmentManager {
public:
    AttachmentManager() = default;
    ~AttachmentManager() = default;
    
    // ============================================================================
    // BOLT OPERATIONS
    // ============================================================================
    
    /**
     * Place a single bolt at a specific location
     */
    UUID PlaceBolt(
        uint32_t ownerInstanceId,
        const SurfaceReference& surface,
        const BoltSpec& spec
    );
    
    /**
     * Place multiple bolts in a pattern
     */
    std::vector<UUID> PlaceBoltPattern(
        uint32_t ownerInstanceId,
        const SurfaceReference& baseSurface,
        const BoltSpec& spec,
        const BoltPattern& pattern
    );
    
    /**
     * Place a bolt pattern centered on a point
     */
    std::vector<UUID> PlaceBoltPatternCentered(
        uint32_t ownerInstanceId,
        const Geometry::Vector3& center,
        const Geometry::Vector3& surfaceNormal,
        const BoltSpec& spec,
        const BoltPattern& pattern
    );
    
    /**
     * Modify an existing bolt
     */
    bool ModifyBolt(const UUID& id, const BoltSpec& newSpec);
    
    /**
     * Remove a bolt
     */
    bool RemoveBolt(const UUID& id);
    
    /**
     * Get bolt by ID
     */
    BoltInstance* GetBolt(const UUID& id);
    const BoltInstance* GetBolt(const UUID& id) const;
    
    /**
     * Get all bolts for an instance
     */
    std::vector<BoltInstance*> GetBoltsForInstance(uint32_t instanceId);
    
    /**
     * Get bolt count
     */
    size_t GetBoltCount() const { return m_Data.bolts.size(); }
    
    // ============================================================================
    // HINGE OPERATIONS
    // ============================================================================
    
    /**
     * Place a hinge between two parts
     */
    UUID PlaceHinge(
        uint32_t instanceA,
        uint32_t instanceB,
        const Geometry::Vector3& pivotPoint,
        const Geometry::Vector3& axis,
        const HingeSpec& spec
    );
    
    /**
     * Place a hinge by selecting surface references
     * (calculates pivot and axis automatically from surfaces)
     */
    UUID PlaceHingeFromSurfaces(
        uint32_t instanceA,
        uint32_t instanceB,
        const SurfaceReference& surfaceA,
        const SurfaceReference& surfaceB,
        const HingeSpec& spec
    );
    
    /**
     * Modify an existing hinge
     */
    bool ModifyHinge(const UUID& id, const HingeSpec& newSpec);
    
    /**
     * Update hinge angle (for simulation)
     */
    void UpdateHingeAngle(const UUID& id, float angleDegrees);
    
    /**
     * Remove a hinge
     */
    bool RemoveHinge(const UUID& id);
    
    /**
     * Get hinge by ID
     */
    HingeInstance* GetHinge(const UUID& id);
    const HingeInstance* GetHinge(const UUID& id) const;
    
    /**
     * Get all hinges for an instance
     */
    std::vector<HingeInstance*> GetHingesForInstance(uint32_t instanceId);
    
    /**
     * Get hinge count
     */
    size_t GetHingeCount() const { return m_Data.hinges.size(); }
    
    // ============================================================================
    // WELD OPERATIONS
    // ============================================================================
    
    /**
     * Place a weld along a line between two parts
     */
    UUID PlaceWeld(
        const std::vector<uint32_t>& instanceIds,
        const Geometry::Vector3& start,
        const Geometry::Vector3& end,
        const WeldSpec& spec
    );
    
    /**
     * Place a fillet weld along an edge
     */
    UUID PlaceFilletWeldAlongEdge(
        uint32_t edgeInstanceId,
        const Geometry::Vector3& start,
        const Geometry::Vector3& end,
        const WeldSpec& spec
    );
    
    /**
     * Place a weld-all-around on a part
     */
    UUID PlaceWeldAllAround(
        uint32_t instanceId,
        const WeldSpec& spec
    );
    
    /**
     * Place spot welds along a pattern
     */
    std::vector<UUID> PlaceSpotWelds(
        uint32_t instanceId,
        const SurfaceReference& surface,
        const WeldSpec& spec,
        const BoltPattern& pattern
    );
    
    /**
     * Modify an existing weld
     */
    bool ModifyWeld(const UUID& id, const WeldSpec& newSpec);
    
    /**
     * Remove a weld
     */
    bool RemoveWeld(const UUID& id);
    
    /**
     * Get weld by ID
     */
    WeldInstance* GetWeld(const UUID& id);
    const WeldInstance* GetWeld(const UUID& id) const;
    
    /**
     * Get welds for an instance
     */
    std::vector<WeldInstance*> GetWeldsForInstance(uint32_t instanceId);
    
    /**
     * Get weld count
     */
    size_t GetWeldCount() const { return m_Data.welds.size(); }
    
    // ============================================================================
    // SELECTION & EDITING
    // ============================================================================
    
    /**
     * Select an attachment by ID
     */
    void SelectAttachment(const UUID& id);
    
    /**
     * Clear selection
     */
    void ClearSelection();
    
    /**
     * Get selected attachment
     */
    BoltInstance* GetSelectedBolt();
    HingeInstance* GetSelectedHinge();
    WeldInstance* GetSelectedWeld();
    
    /**
     * Select attachment at world position (ray pick)
     */
    UUID PickAttachment(
        const Geometry::Vector3& rayOrigin,
        const Geometry::Vector3& rayDirection,
        float maxDistance = 1000.0f
    );
    
    // ============================================================================
    // PLACEMENT MODE
    // ============================================================================
    
    /**
     * Enter bolt placement mode
     */
    void StartBoltPlacement(const BoltSpec& spec);
    
    /**
     * Enter hinge placement mode
     */
    void StartHingePlacement(const HingeSpec& spec);
    
    /**
     * Enter weld placement mode
     */
    void StartWeldPlacement(const WeldSpec& spec);
    
    /**
     * Cancel placement mode
     */
    void CancelPlacement();
    
    /**
     * Confirm current placement
     */
    UUID ConfirmPlacement();
    
    /**
     * Update placement preview
     */
    void UpdatePlacementPreview(
        const SurfaceReference& surface,
        const Geometry::Vector3& position
    );
    
    /**
     * Check if in placement mode
     */
    bool IsInPlacementMode() const;
    AttachmentSystemData::AttachmentKind GetPlacementKind() const;
    
    // ============================================================================
    // SNAP & GRID
    // ============================================================================
    
    /**
     * Snap a position to nearest snap point
     */
    Geometry::Vector3 SnapPosition(const Geometry::Vector3& position) const;
    
    /**
     * Get surface info at position (for placement)
     */
    SurfaceReference GetSurfaceAt(const Geometry::Vector3& position) const;
    
    /**
     * Set snap settings
     */
    void SetSnapSettings(bool grid, bool edge, bool vertex, bool center, float gridSize, float snapRadius);
    
    /**
     * Get snap settings
     */
    void GetSnapSettings(bool& grid, bool& edge, bool& vertex, bool& center, 
                         float& gridSize, float& snapRadius) const;
    
    // ============================================================================
    // KINEMATIC INTEGRATION
    // ============================================================================
    
    /**
     * Connect to kinematic solver for hinge simulation
     */
    void SetKinematicSolver(KinematicSolver* solver);
    
    /**
     * Apply hinge constraints to solver
     */
    void ApplyHingeConstraints();
    
    /**
     * Remove hinge constraints from solver
     */
    void RemoveHingeConstraints();
    
    // ============================================================================
    // DEFAULT SPECIFICATIONS
    // ============================================================================
    
    /**
     * Get/set default bolt specification
     */
    const BoltSpec& GetDefaultBoltSpec() const { return m_Data.defaultBoltSpec; }
    void SetDefaultBoltSpec(const BoltSpec& spec) { m_Data.defaultBoltSpec = spec; }
    
    /**
     * Get/set default hinge specification
     */
    const HingeSpec& GetDefaultHingeSpec() const { return m_Data.defaultHingeSpec; }
    void SetDefaultHingeSpec(const HingeSpec& spec) { m_Data.defaultHingeSpec = spec; }
    
    /**
     * Get/set default weld specification
     */
    const WeldSpec& GetDefaultWeldSpec() const { return m_Data.defaultWeldSpec; }
    void SetDefaultWeldSpec(const WeldSpec& spec) { m_Data.defaultWeldSpec = spec; }
    
    // ============================================================================
    // SERIALIZATION
    // ============================================================================
    
    /**
     * Save all attachments to JSON
     */
    bool SaveToJSON(const std::string& filepath) const;
    
    /**
     * Load attachments from JSON
     */
    bool LoadFromJSON(const std::string& filepath);
    
    /**
     * Get data reference (for rendering)
     */
    const AttachmentSystemData& GetData() const { return m_Data; }
    AttachmentSystemData& GetData() { return m_Data; }
    
    // ============================================================================
    // ANALYSIS
    // ============================================================================
    
    /**
     * Calculate total clamp force from all bolts
     */
    float CalculateTotalClampForce() const;
    
    /**
     * Calculate total weld strength
     */
    float CalculateTotalWeldStrength() const;
    
    /**
     * Check if assembly is adequately fastened
     */
    bool IsAdequatelyFastened() const;
    
    /**
     * Generate report of all attachments
     */
    std::string GenerateAttachmentReport() const;

    // ========================================================================
    // PORT SNAP PLACEMENT (assignment 15.003)
    //
    // Snap a moving occurrence onto a base occurrence so their part-local
    // port frames engage: origins coincide, axes end anti-parallel (the
    // shaft-into-bore convention) or parallel on request, and reference
    // directions align when both ports carry a usable reference. The snap
    // transform is the tested PR #19 frame alignment (Snap.cpp: shortest-arc
    // axis rotation plus a signed twist about the target axis) ported onto
    // world port frames, then composed once with the moving occurrence's
    // current world pose. A preview proposes motion and names the fit
    // verdict; only CommitPortSnap mutates state, as one undoable record.
    // ========================================================================

    struct PortSnapOptions {
        bool parallelAxes = false;       ///< false: engagement (anti-parallel axes)
        bool alignReference = true;      ///< twist so reference directions align
        double originToleranceM = 1.0e-6;                    ///< acceptance: 1 um
        double axisToleranceRad = 1.7453292519943295e-4;     ///< acceptance: 0.01 deg
    };

    struct PortSnapRequest {
        uint32_t BaseInstanceId = 0;
        uint32_t MovingInstanceId = 0;
        std::string BasePortId;
        std::string MovingPortId;
        MatePortFrame BasePort;    ///< part-local frame of the base (target) port [m]
        MatePortFrame MovingPort;  ///< part-local frame of the moving port [m]
    };

    struct PortSnapPreview {
        bool Valid = false;
        bool CanCommit = false;
        bool NeedsAcknowledgement = false;
        bool TwistUnconstrained = false;
        /// Reason-coded refusal (E_...), naming the failed fit or frame.
        std::string Diagnostic;
        std::string FitCode;
        std::string FitDetail;
        std::string InspectorLine;
        uint32_t BaseInstanceId = 0;
        uint32_t MovingInstanceId = 0;
        std::string BasePortId;
        std::string MovingPortId;
        Eigen::Isometry3d PreviousMovingPose = Eigen::Isometry3d::Identity();
        Eigen::Isometry3d SnappedMovingPose = Eigen::Isometry3d::Identity();
        /// Rigid world delta: SnappedMovingPose = SnapDelta * PreviousMovingPose.
        Eigen::Isometry3d SnapDelta = Eigen::Isometry3d::Identity();
        double DeltaTranslationM = 0.0;
        double DeltaRotationRad = 0.0;
        double ResidualOriginM = 0.0;
        double ResidualAxisRad = 0.0;
        /// Moving axis . base axis after the snap (about -1 anti-parallel).
        double AxisDotAfter = 0.0;
        std::vector<std::string> Notes;
    };

    /// One committed snap: instance/port references plus the exact poses, so
    /// undo restores the stored previous pose instead of recomputing one.
    struct PortSnapRecord {
        uint64_t RecordId = 0;
        uint32_t BaseInstanceId = 0;
        uint32_t MovingInstanceId = 0;
        std::string BasePortId;
        std::string MovingPortId;
        Eigen::Isometry3d PreviousPose = Eigen::Isometry3d::Identity();
        Eigen::Isometry3d SnappedPose = Eigen::Isometry3d::Identity();
        Eigen::Isometry3d SnapDelta = Eigen::Isometry3d::Identity();
        std::string FitCode;
        std::string FitDetail;
        double ResidualOriginM = 0.0;
        double ResidualAxisRad = 0.0;
    };

    struct PortSnapCommitResult {
        bool Committed = false;
        std::string Detail;
        uint64_t RecordId = 0;
    };

    /**
     * Preview one port pair. Pure: mutates nothing. The two world poses are
     * the occurrences' current world transforms (compose them from the
     * hierarchy first); the part-local port frames come from the request.
     * Fit eligibility reuses the 14.002 seat verdicts: a blocked seat names
     * its fit code here and can never commit, a confirmation seat needs an
     * explicit acknowledgement, and an unchecked seat is never silent.
     */
    PortSnapPreview PreviewPortSnap(
        const PortSnapRequest& request,
        const Eigen::Isometry3d& baseWorldPose,
        const Eigen::Isometry3d& movingWorldPose) const;
    PortSnapPreview PreviewPortSnap(
        const PortSnapRequest& request,
        const Eigen::Isometry3d& baseWorldPose,
        const Eigen::Isometry3d& movingWorldPose,
        const PortSnapOptions& options) const;

    /// Preview every base x moving candidate pair (candidate port IDs and
    /// per-pair compatibility), in the order supplied.
    std::vector<PortSnapPreview> PreviewPortSnapCandidates(
        uint32_t baseInstanceId,
        const std::vector<std::pair<std::string, MatePortFrame>>& basePorts,
        uint32_t movingInstanceId,
        const std::vector<std::pair<std::string, MatePortFrame>>& movingPorts,
        const Eigen::Isometry3d& baseWorldPose,
        const Eigen::Isometry3d& movingWorldPose) const;
    std::vector<PortSnapPreview> PreviewPortSnapCandidates(
        uint32_t baseInstanceId,
        const std::vector<std::pair<std::string, MatePortFrame>>& basePorts,
        uint32_t movingInstanceId,
        const std::vector<std::pair<std::string, MatePortFrame>>& movingPorts,
        const Eigen::Isometry3d& baseWorldPose,
        const Eigen::Isometry3d& movingWorldPose,
        const PortSnapOptions& options) const;

    /// Register (or re-seed) an occurrence pose: the undo anchor for commits.
    void RegisterPortSnapPose(uint32_t instanceId, const Eigen::Isometry3d& pose);
    bool HasPortSnapPose(uint32_t instanceId) const;
    bool GetPortSnapPose(uint32_t instanceId, Eigen::Isometry3d& outPose) const;

    /**
     * Commit a preview as a single undoable transaction. Refusals (blocked
     * fit, missing acknowledgement, stale preview, degenerate frame) leave
     * every pose, record and the revision untouched. On success the moving
     * pose is updated, `movingState`'s transform is written when supplied,
     * and the project revision advances by one.
     */
    PortSnapCommitResult CommitPortSnap(
        const PortSnapPreview& preview,
        bool acknowledgeMarginal,
        RigidBodyState* movingState = nullptr);

    /// Undo/redo the most recent committed port snap (stored poses, exact).
    bool UndoPortSnap(std::string* summary = nullptr);
    bool RedoPortSnap(std::string* summary = nullptr);
    std::size_t PortSnapUndoDepth() const { return m_PortSnapUndo.size(); }
    std::size_t PortSnapRedoDepth() const { return m_PortSnapRedo.size(); }
    std::size_t DroppedPortSnapRecords() const { return m_PortSnapDropped; }

    /// Committed snap records, oldest first: the project storage of record.
    const std::deque<PortSnapRecord>& GetPortSnapRecords() const { return m_PortSnapUndo; }

    /// Project revision for port snaps: advances only on a committed
    /// mutation (commit, undo, redo), never on a preview or a refusal.
    uint64_t GetPortSnapRevision() const { return m_PortSnapRevision; }

    /// Serialise the committed records (instance/port refs, poses, snap
    /// delta, fit code, residuals) as one JSON object for the project file.
    std::string PortSnapRecordsToJson() const;

private:
    AttachmentSystemData m_Data;
    KinematicSolver* m_KinematicSolver = nullptr;

    // Port-snap placement state (15.003). Bounded like the PR #19 placement
    // history; dropping the oldest record is counted, never silent.
    static constexpr std::size_t kPortSnapCapacity = 64;
    std::map<uint32_t, Eigen::Isometry3d> m_PortSnapPoses;
    std::deque<PortSnapRecord> m_PortSnapUndo;
    std::vector<PortSnapRecord> m_PortSnapRedo;
    uint64_t m_PortSnapNextId = 1;
    uint64_t m_PortSnapRevision = 0;
    std::size_t m_PortSnapDropped = 0;
    
    // Generate unique IDs
    UUID GenerateUUID() {
        return UUIDGenerator::Generate();
    }
    
    // Helper: Create surface reference from position and normal
    SurfaceReference CreateSurfaceRef(
        uint32_t instanceId,
        const Geometry::Vector3& position,
        const Geometry::Vector3& normal,
        float offset = 0.0f
    );
    
    // Helper: Transform surface reference to world coordinates
    Geometry::Vector3 SurfaceToWorld(
        const SurfaceReference& surface,
        const Geometry::Vector3& instancePosition,
        const Geometry::Vector3& instanceRotation
    ) const;
    
    // Helper: Find nearest snap point
    Geometry::Vector3 FindNearestSnapPoint(const Geometry::Vector3& position) const;
    
    // Helper: Add bolt to kinematic system if needed
    void RegisterBoltConstraints(BoltInstance& bolt);
    
    // Helper: Add hinge to kinematic system
    void RegisterHingeConstraint(HingeInstance& hinge);
};

/// Convert the scene-graph (column-major float) transform to a double
/// precision isometry for port-frame composition, and back (15.003).
[[nodiscard]] Eigen::Isometry3d ToIsometry3d(const SZM::Transform& transform);
[[nodiscard]] SZM::Transform ToSceneTransform(const Eigen::Isometry3d& pose);

} // namespace SZM::Assembly
