#include "AttachmentManager.hpp"
#include "Definitions.hpp"
#include "KinematicSolver.hpp"
#include <algorithm>
#include <fstream>
#include <iomanip>
#include <map>
#include <sstream>
#include <cmath>
#include <stdexcept>

namespace SZM::Assembly {

namespace {
bool IsFiniteVector(const Geometry::Vector3& value) {
    return std::isfinite(value.x) && std::isfinite(value.y) && std::isfinite(value.z);
}

Geometry::Vector3 ValidateBoltPlacement(const SurfaceReference& surface, const BoltSpec& spec) {
    if (!IsFiniteVector(surface.worldPosition) || !IsFiniteVector(surface.surfaceNormal)
        || !std::isfinite(surface.offset) || !std::isfinite(surface.u) || !std::isfinite(surface.v)) {
        throw std::invalid_argument("[SZM Assembly] E_NONFINITE_ATTACHMENT: bolt surface coordinates must be finite.");
    }
    const double normalLength = surface.surfaceNormal.Magnitude();
    if (normalLength <= 1e-12) {
        throw std::invalid_argument("[SZM Assembly] E_ZERO_ATTACHMENT_NORMAL: a bolt placement needs a non-zero surface normal.");
    }
    if (!std::isfinite(spec.thread.nominalDiameter) || spec.thread.nominalDiameter <= 0.0f
        || !std::isfinite(spec.thread.pitch) || spec.thread.pitch <= 0.0f
        || !std::isfinite(spec.length) || spec.length <= 0.0f) {
        throw std::invalid_argument("[SZM Assembly] E_INVALID_BOLT_SPEC: thread diameter, pitch and bolt length must be positive and finite.");
    }
    return surface.surfaceNormal * (1.0 / normalLength);
}

float PointToLineDistance(
    const Geometry::Vector3& point,
    const Geometry::Vector3& lineStart,
    const Geometry::Vector3& lineEnd
) {
    const Geometry::Vector3 ab = lineEnd - lineStart;
    const double abLenSq = ab.MagnitudeSq();
    if (abLenSq <= 1e-12) {
        return static_cast<float>((point - lineStart).Magnitude());
    }
    const double t = std::clamp((point - lineStart).Dot(ab) / abLenSq, 0.0, 1.0);
    const Geometry::Vector3 proj = lineStart + ab * t;
    return static_cast<float>((point - proj).Magnitude());
}
} // namespace

// ============================================================================
// BEARING-SEAT FIT GATE (assignment 14.002)
//
// The manager owns the last seat verdict per occurrence. A seat whose limits
// do not allow a snap is refused here, before an attachment ID is created or
// a placement preview is offered: the previous good state is retained and the
// caller gets the reason code from Definitions.hpp.
// ============================================================================

namespace {

std::map<uint32_t, SeatPairFit>& SeatFitRegistry() {
    // UI-thread owned, like the rest of AttachmentManager's mutable state.
    static std::map<uint32_t, SeatPairFit> registry;
    return registry;
}

} // namespace

bool RegisterSeatPairFit(const SeatPairFit& pair) {
    if (pair.holeInstanceId == 0 || pair.shaftInstanceId == 0
        || pair.holeInstanceId == pair.shaftInstanceId) {
        return false;
    }
    SeatFitRegistry()[pair.holeInstanceId] = pair;
    SeatFitRegistry()[pair.shaftInstanceId] = pair;
    return true;
}

SeatSnapDecision SeatSnapDecisionForInstance(uint32_t instanceId) {
    const auto& registry = SeatFitRegistry();
    const auto found = registry.find(instanceId);
    if (found == registry.end()) {
        SeatSnapDecision unchecked;
        unchecked.eligibility = SeatSnapEligibility::Unchecked;
        unchecked.code = "N_SEAT_FIT_UNCHECKED";
        unchecked.detail = "no bearing-seat fit has been classified for this occurrence";
        return unchecked;
    }
    return found->second.snap;
}

std::string SeatInspectorLineForInstance(uint32_t instanceId) {
    const auto& registry = SeatFitRegistry();
    const auto found = registry.find(instanceId);
    if (found == registry.end()) return {};
    std::ostringstream out;
    out << (instanceId == found->second.holeInstanceId ? "bore" : "shaft")
        << " occurrence " << instanceId << " of seat (bore " << found->second.holeInstanceId
        << ", shaft " << found->second.shaftInstanceId << "): "
        << found->second.fit.InspectorLine();
    return out.str();
}

bool HasRegisteredSeatFit(uint32_t instanceId) {
    return SeatFitRegistry().find(instanceId) != SeatFitRegistry().end();
}

void ClearSeatFitRegistry() {
    SeatFitRegistry().clear();
}

// ============================================================================
// BOLT OPERATIONS
// ============================================================================

UUID AttachmentManager::PlaceBolt(
    uint32_t ownerInstanceId,
    const SurfaceReference& surface,
    const BoltSpec& spec
) {
    // A bearing seat whose limits do not allow a snap is refused before an ID
    // is generated, so a rejected request leaves no partial bolt behind.
    const SeatSnapDecision seat = SeatSnapDecisionForInstance(ownerInstanceId);
    if (seat.eligibility == SeatSnapEligibility::Blocked) {
        throw std::invalid_argument("[SZM Assembly] E_SEAT_FIT_BLOCKED: " + seat.code + ": " + seat.detail);
    }

    // Validate and normalize before creating an ID or mutating manager state.
    // A caller can recover from the diagnostic without leaving a partial bolt.
    const Geometry::Vector3 normal = ValidateBoltPlacement(surface, spec);
    BoltInstance bolt;
    bolt.id = GenerateUUID();
    bolt.ownerInstanceId = ownerInstanceId;
    bolt.surfaceRef = surface;
    bolt.surfaceRef.surfaceNormal = normal;
    bolt.spec = spec;
    bolt.isVisible = true;
    bolt.isInstalled = false;

    // Calculate dimensions from thread specification.
    bolt.spec.CalculateFromThread();

    // Keep the sampled surface point un-offset; BoltInstance::GetWorldPosition
    // applies the signed offset exactly once when the world pose is requested.
    bolt.surfaceRef.worldPosition = surface.worldPosition;

    m_Data.bolts.push_back(bolt);

    // Register with kinematic system.
    RegisterBoltConstraints(m_Data.bolts.back());

    return bolt.id;
}

std::vector<UUID> AttachmentManager::PlaceBoltPattern(
    uint32_t ownerInstanceId,
    const SurfaceReference& baseSurface,
    const BoltSpec& spec,
    const BoltPattern& pattern
) {
    std::vector<UUID> ids;
    const auto localPositions = pattern.GetPositions();
    std::vector<SurfaceReference> surfaces;
    surfaces.reserve(localPositions.size());

    // Validate the entire pattern before placing the first bolt. Otherwise a
    // malformed later point would leave an externally visible partial set.
    for (const auto& localPos : localPositions) {
        if (!IsFiniteVector(localPos)) {
            throw std::invalid_argument("[SZM Assembly] E_NONFINITE_ATTACHMENT: bolt-pattern positions must be finite.");
        }
        SurfaceReference surface = baseSurface;
        surface.worldPosition = baseSurface.worldPosition + localPos;
        surface.surfaceNormal = ValidateBoltPlacement(surface, spec);
        surfaces.push_back(surface);
    }

    ids.reserve(surfaces.size());
    for (const auto& surface : surfaces) {
        ids.push_back(PlaceBolt(ownerInstanceId, surface, spec));
    }
    return ids;
}

std::vector<UUID> AttachmentManager::PlaceBoltPatternCentered(
    uint32_t ownerInstanceId,
    const Geometry::Vector3& center,
    const Geometry::Vector3& surfaceNormal,
    const BoltSpec& spec,
    const BoltPattern& pattern
) {
    const auto localPositions = pattern.GetPositions();
    std::vector<SurfaceReference> surfaces;
    surfaces.reserve(localPositions.size());
    for (const auto& localPos : localPositions) {
        if (!IsFiniteVector(localPos)) {
            throw std::invalid_argument("[SZM Assembly] E_NONFINITE_ATTACHMENT: bolt-pattern positions must be finite.");
        }
        SurfaceReference surface;
        surface.instanceId = ownerInstanceId;
        surface.worldPosition = center + localPos;
        surface.surfaceNormal = surfaceNormal;
        surface.offset = 0.0f;
        surface.snapTarget = SurfaceReference::SnapTarget::None;
        surface.surfaceNormal = ValidateBoltPlacement(surface, spec);
        surfaces.push_back(surface);
    }

    std::vector<UUID> ids;
    ids.reserve(surfaces.size());
    for (const auto& surface : surfaces) {
        ids.push_back(PlaceBolt(ownerInstanceId, surface, spec));
    }
    return ids;
}

bool AttachmentManager::ModifyBolt(const UUID& id, const BoltSpec& newSpec) {
    for (auto& bolt : m_Data.bolts) {
        if (bolt.id == id) {
            bolt.spec = newSpec;
            bolt.spec.CalculateFromThread();
            return true;
        }
    }
    return false;
}

bool AttachmentManager::RemoveBolt(const UUID& id) {
    for (auto it = m_Data.bolts.begin(); it != m_Data.bolts.end(); ++it) {
        if (it->id == id) {
            m_Data.bolts.erase(it);
            return true;
        }
    }
    return false;
}

BoltInstance* AttachmentManager::GetBolt(const UUID& id) {
    for (auto& bolt : m_Data.bolts) {
        if (bolt.id == id) return &bolt;
    }
    return nullptr;
}

const BoltInstance* AttachmentManager::GetBolt(const UUID& id) const {
    for (const auto& bolt : m_Data.bolts) {
        if (bolt.id == id) return &bolt;
    }
    return nullptr;
}

std::vector<BoltInstance*> AttachmentManager::GetBoltsForInstance(uint32_t instanceId) {
    std::vector<BoltInstance*> result;
    for (auto& bolt : m_Data.bolts) {
        if (bolt.ownerInstanceId == instanceId) {
            result.push_back(&bolt);
        }
    }
    return result;
}

// ============================================================================
// HINGE OPERATIONS
// ============================================================================

UUID AttachmentManager::PlaceHinge(
    uint32_t instanceA,
    uint32_t instanceB,
    const Geometry::Vector3& pivotPoint,
    const Geometry::Vector3& axis,
    const HingeSpec& spec
) {
    HingeInstance hinge;
    hinge.id = GenerateUUID();
    hinge.instanceA = instanceA;
    hinge.instanceB = instanceB;
    hinge.pivotPoint = pivotPoint;
    hinge.axis = axis;
    hinge.axis = hinge.axis.Normalize();
    hinge.spec = spec;
    hinge.currentAngle = 0.0f;
    hinge.isConstrained = true;
    hinge.isVisible = true;
    
    m_Data.hinges.push_back(hinge);
    
    // Register with kinematic solver
    RegisterHingeConstraint(m_Data.hinges.back());
    
    return hinge.id;
}

UUID AttachmentManager::PlaceHingeFromSurfaces(
    uint32_t instanceA,
    uint32_t instanceB,
    const SurfaceReference& surfaceA,
    const SurfaceReference& surfaceB,
    const HingeSpec& spec
) {
    // Calculate pivot point as midpoint between surfaces
    Geometry::Vector3 pivotPoint = (surfaceA.worldPosition + surfaceB.worldPosition) * 0.5f;
    
    // Calculate axis from surface normals (hinge axis is perpendicular to both normals)
    Geometry::Vector3 axis = surfaceA.surfaceNormal.Cross(surfaceB.surfaceNormal);
    
    // If normals are parallel/opposite, use default axis
    if (axis.Magnitude() < 0.001) {
        axis = Geometry::Vector3(0.0f, 1.0f, 0.0f); // Default Y axis
    } else {
        axis = axis.Normalize();
    }
    
    return PlaceHinge(instanceA, instanceB, pivotPoint, axis, spec);
}

bool AttachmentManager::ModifyHinge(const UUID& id, const HingeSpec& newSpec) {
    for (auto& hinge : m_Data.hinges) {
        if (hinge.id == id) {
            hinge.spec = newSpec;
            return true;
        }
    }
    return false;
}

void AttachmentManager::UpdateHingeAngle(const UUID& id, float angleDegrees) {
    for (auto& hinge : m_Data.hinges) {
        if (hinge.id == id) {
            // Clamp to limits
            hinge.currentAngle = std::clamp(
                angleDegrees,
                hinge.spec.minAngle,
                hinge.spec.maxAngle
            );
            return;
        }
    }
}

bool AttachmentManager::RemoveHinge(const UUID& id) {
    for (auto it = m_Data.hinges.begin(); it != m_Data.hinges.end(); ++it) {
        if (it->id == id) {
            m_Data.hinges.erase(it);
            return true;
        }
    }
    return false;
}

HingeInstance* AttachmentManager::GetHinge(const UUID& id) {
    for (auto& hinge : m_Data.hinges) {
        if (hinge.id == id) return &hinge;
    }
    return nullptr;
}

const HingeInstance* AttachmentManager::GetHinge(const UUID& id) const {
    for (const auto& hinge : m_Data.hinges) {
        if (hinge.id == id) return &hinge;
    }
    return nullptr;
}

std::vector<HingeInstance*> AttachmentManager::GetHingesForInstance(uint32_t instanceId) {
    std::vector<HingeInstance*> result;
    for (auto& hinge : m_Data.hinges) {
        if (hinge.instanceA == instanceId || hinge.instanceB == instanceId) {
            result.push_back(&hinge);
        }
    }
    return result;
}

// ============================================================================
// WELD OPERATIONS
// ============================================================================

UUID AttachmentManager::PlaceWeld(
    const std::vector<uint32_t>& instanceIds,
    const Geometry::Vector3& start,
    const Geometry::Vector3& end,
    const WeldSpec& spec
) {
    WeldInstance weld;
    weld.id = GenerateUUID();
    weld.instanceIds = instanceIds;
    weld.spec = spec;
    weld.isVisible = true;
    
    // Create single bead
    WeldBead bead;
    bead.start = start;
    bead.end = end;
    bead.direction = end - start;
    bead.length = static_cast<float>(bead.direction.Magnitude());
    bead.direction = bead.direction.Normalize();
    bead.legSize = spec.size;
    bead.throatThickness = spec.throat;
    
    weld.beads.push_back(bead);
    weld.CalculateTotalLength();
    weld.CalculateTotalStrength();
    
    m_Data.welds.push_back(weld);
    return weld.id;
}

UUID AttachmentManager::PlaceFilletWeldAlongEdge(
    uint32_t edgeInstanceId,
    const Geometry::Vector3& start,
    const Geometry::Vector3& end,
    const WeldSpec& spec
) {
    WeldInstance weld;
    weld.id = GenerateUUID();
    weld.instanceIds = {edgeInstanceId};
    weld.edgeInstanceId = edgeInstanceId;
    weld.followsEdge = true;
    weld.spec = spec;
    weld.isVisible = true;
    
    WeldBead bead;
    bead.start = start;
    bead.end = end;
    bead.direction = end - start;
    bead.length = static_cast<float>(bead.direction.Magnitude());
    bead.direction = bead.direction.Normalize();
    bead.legSize = spec.size;
    bead.throatThickness = spec.throat;
    bead.workpieceIndexA = 0;
    
    weld.beads.push_back(bead);
    weld.CalculateTotalLength();
    weld.CalculateTotalStrength();
    
    m_Data.welds.push_back(weld);
    return weld.id;
}

UUID AttachmentManager::PlaceWeldAllAround(
    uint32_t instanceId,
    const WeldSpec& spec
) {
    WeldInstance weld;
    weld.id = GenerateUUID();
    weld.instanceIds = {instanceId};
    weld.spec = spec;
    weld.spec.weldAllAround = true;
    weld.isVisible = true;
    // Note: Actual edge geometry would need to come from the part's mesh
    // For now, this creates a placeholder
    
    m_Data.welds.push_back(weld);
    return weld.id;
}

std::vector<UUID> AttachmentManager::PlaceSpotWelds(
    uint32_t instanceId,
    const SurfaceReference& surface,
    const WeldSpec& spec,
    const BoltPattern& pattern
) {
    std::vector<UUID> ids;
    
    // Override type to spot
    WeldSpec spotSpec = spec;
    spotSpec.type = WeldType::Spot;
    
    auto positions = pattern.GetPositions();
    for (const auto& localPos : positions) {
        SurfaceReference spotSurface = surface;
        spotSurface.worldPosition = surface.worldPosition + localPos;
        
        UUID id = PlaceWeld(
            {instanceId},
            spotSurface.worldPosition,
            spotSurface.worldPosition + spotSurface.surfaceNormal * 1.0f,
            spotSpec
        );
        ids.push_back(id);
    }
    
    return ids;
}

bool AttachmentManager::ModifyWeld(const UUID& id, const WeldSpec& newSpec) {
    for (auto& weld : m_Data.welds) {
        if (weld.id == id) {
            weld.spec = newSpec;
            weld.CalculateTotalStrength();
            return true;
        }
    }
    return false;
}

bool AttachmentManager::RemoveWeld(const UUID& id) {
    for (auto it = m_Data.welds.begin(); it != m_Data.welds.end(); ++it) {
        if (it->id == id) {
            m_Data.welds.erase(it);
            return true;
        }
    }
    return false;
}

WeldInstance* AttachmentManager::GetWeld(const UUID& id) {
    for (auto& weld : m_Data.welds) {
        if (weld.id == id) return &weld;
    }
    return nullptr;
}

const WeldInstance* AttachmentManager::GetWeld(const UUID& id) const {
    for (const auto& weld : m_Data.welds) {
        if (weld.id == id) return &weld;
    }
    return nullptr;
}

std::vector<WeldInstance*> AttachmentManager::GetWeldsForInstance(uint32_t instanceId) {
    std::vector<WeldInstance*> result;
    for (auto& weld : m_Data.welds) {
        for (uint32_t id : weld.instanceIds) {
            if (id == instanceId) {
                result.push_back(&weld);
                break;
            }
        }
    }
    return result;
}

// ============================================================================
// SELECTION & EDITING
// ============================================================================

void AttachmentManager::SelectAttachment(const UUID& id) {
    m_Data.selectedAttachmentId = id;
    m_Data.selectedKind = AttachmentSystemData::AttachmentKind::None;
    
    // Determine kind
    for (const auto& bolt : m_Data.bolts) {
        if (bolt.id == id) {
            m_Data.selectedKind = AttachmentSystemData::AttachmentKind::Bolt;
            return;
        }
    }
    for (const auto& hinge : m_Data.hinges) {
        if (hinge.id == id) {
            m_Data.selectedKind = AttachmentSystemData::AttachmentKind::Hinge;
            return;
        }
    }
    for (const auto& weld : m_Data.welds) {
        if (weld.id == id) {
            m_Data.selectedKind = AttachmentSystemData::AttachmentKind::Weld;
            return;
        }
    }
}

void AttachmentManager::ClearSelection() {
    m_Data.selectedAttachmentId = UUID::Null();
    m_Data.selectedKind = AttachmentSystemData::AttachmentKind::None;
}

BoltInstance* AttachmentManager::GetSelectedBolt() {
    if (m_Data.selectedKind == AttachmentSystemData::AttachmentKind::Bolt) {
        return GetBolt(m_Data.selectedAttachmentId);
    }
    return nullptr;
}

HingeInstance* AttachmentManager::GetSelectedHinge() {
    if (m_Data.selectedKind == AttachmentSystemData::AttachmentKind::Hinge) {
        return GetHinge(m_Data.selectedAttachmentId);
    }
    return nullptr;
}

WeldInstance* AttachmentManager::GetSelectedWeld() {
    if (m_Data.selectedKind == AttachmentSystemData::AttachmentKind::Weld) {
        return GetWeld(m_Data.selectedAttachmentId);
    }
    return nullptr;
}

UUID AttachmentManager::PickAttachment(
    const Geometry::Vector3& rayOrigin,
    const Geometry::Vector3& rayDirection,
    float maxDistance
) {
    UUID closestId;
    float closestDist = maxDistance;
    
    // Check bolts
    for (const auto& bolt : m_Data.bolts) {
        Geometry::Vector3 toBolt = bolt.GetWorldPosition() - rayOrigin;
        float t = toBolt.Dot(rayDirection);
        if (t > 0 && t < closestDist) {
            Geometry::Vector3 closest = rayOrigin + rayDirection * t;
            float dist = static_cast<float>((closest - bolt.GetWorldPosition()).Magnitude());
            if (dist < 5.0f) { // Pick radius 5mm
                closestDist = t;
                closestId = bolt.id;
            }
        }
    }
    
    // Check hinges
    for (const auto& hinge : m_Data.hinges) {
        Geometry::Vector3 toHinge = hinge.pivotPoint - rayOrigin;
        float t = toHinge.Dot(rayDirection);
        if (t > 0 && t < closestDist) {
            Geometry::Vector3 closest = rayOrigin + rayDirection * t;
            float dist = static_cast<float>((closest - hinge.pivotPoint).Magnitude());
            if (dist < 10.0f) { // Larger pick radius for hinges
                closestDist = t;
                closestId = hinge.id;
            }
        }
    }
    
    // Check welds
    for (const auto& weld : m_Data.welds) {
        for (const auto& bead : weld.beads) {
            // Simple line distance check
            Geometry::Vector3 toStart = bead.start - rayOrigin;
            float t = toStart.Dot(rayDirection);
            if (t > 0 && t < closestDist) {
                Geometry::Vector3 closest = rayOrigin + rayDirection * t;
                float dist = PointToLineDistance(closest, bead.start, bead.end);
                if (dist < 5.0f) {
                    closestDist = t;
                    closestId = weld.id;
                    break;
                }
            }
        }
    }
    
    return closestId;
}

// ============================================================================
// PLACEMENT MODE
// ============================================================================

void AttachmentManager::StartBoltPlacement(const BoltSpec& spec) {
    CancelPlacement();
    m_Data.defaultBoltSpec = spec;
    m_Data.isPlacingBolt = true;
    m_Data.selectedKind = AttachmentSystemData::AttachmentKind::Bolt;
}

void AttachmentManager::StartHingePlacement(const HingeSpec& spec) {
    CancelPlacement();
    m_Data.defaultHingeSpec = spec;
    m_Data.isPlacingHinge = true;
    m_Data.selectedKind = AttachmentSystemData::AttachmentKind::Hinge;
}

void AttachmentManager::StartWeldPlacement(const WeldSpec& spec) {
    CancelPlacement();
    m_Data.defaultWeldSpec = spec;
    m_Data.isPlacingWeld = true;
    m_Data.selectedKind = AttachmentSystemData::AttachmentKind::Weld;
}

void AttachmentManager::CancelPlacement() {
    m_Data.isPlacingBolt = false;
    m_Data.isPlacingHinge = false;
    m_Data.isPlacingWeld = false;
    m_Data.showPreview = false;
}

UUID AttachmentManager::ConfirmPlacement() {
    if (!m_Data.showPreview) return UUID::Null();
    
    UUID result;
    
    if (m_Data.isPlacingBolt) {
        result = PlaceBolt(
            m_Data.previewSurface.instanceId,
            m_Data.previewSurface,
            m_Data.defaultBoltSpec
        );
    } else if (m_Data.isPlacingHinge) {
        // For hinges, need two instances
        // This would need UI interaction to complete
        // Placeholder for now
    } else if (m_Data.isPlacingWeld) {
        // Similar - needs UI interaction
    }
    
    m_Data.showPreview = false;
    return result;
}

void AttachmentManager::UpdatePlacementPreview(
    const SurfaceReference& surface,
    const Geometry::Vector3& position
) {
    // Snap eligibility comes from the seat fit: a blocked seat never offers a
    // preview, and ConfirmPlacement then returns a null ID (previous state kept).
    const SeatSnapDecision seat = SeatSnapDecisionForInstance(surface.instanceId);
    if (seat.eligibility == SeatSnapEligibility::Blocked) {
        m_Data.showPreview = false;
        return;
    }
    m_Data.previewSurface = surface;
    m_Data.previewPosition = position;
    m_Data.showPreview = true;
}

bool AttachmentManager::IsInPlacementMode() const {
    return m_Data.isPlacingBolt || m_Data.isPlacingHinge || m_Data.isPlacingWeld;
}

AttachmentSystemData::AttachmentKind AttachmentManager::GetPlacementKind() const {
    if (m_Data.isPlacingBolt) return AttachmentSystemData::AttachmentKind::Bolt;
    if (m_Data.isPlacingHinge) return AttachmentSystemData::AttachmentKind::Hinge;
    if (m_Data.isPlacingWeld) return AttachmentSystemData::AttachmentKind::Weld;
    return AttachmentSystemData::AttachmentKind::None;
}

// ============================================================================
// SNAP & GRID
// ============================================================================

Geometry::Vector3 AttachmentManager::SnapPosition(const Geometry::Vector3& position) const {
    Geometry::Vector3 result = position;
    
    if (m_Data.snapToGrid) {
        float gridSize = m_Data.gridSize;
        result.x = std::round(result.x / gridSize) * gridSize;
        result.y = std::round(result.y / gridSize) * gridSize;
        result.z = std::round(result.z / gridSize) * gridSize;
    }
    
    // Additional edge/vertex snapping would require mesh data
    // This is a placeholder that could be enhanced
    
    return result;
}

SurfaceReference AttachmentManager::GetSurfaceAt(const Geometry::Vector3& position) const {
    SurfaceReference ref;
    ref.worldPosition = position;
    ref.surfaceNormal = Geometry::Vector3(0, 0, 1); // Default normal
    ref.u = 0.5f;
    ref.v = 0.5f;
    ref.offset = 0.0f;
    ref.snapTarget = SurfaceReference::SnapTarget::None;
    return ref;
}

void AttachmentManager::SetSnapSettings(
    bool grid, bool edge, bool vertex, bool center,
    float gridSize, float snapRadius
) {
    m_Data.snapToGrid = grid;
    m_Data.snapToEdge = edge;
    m_Data.snapToVertex = vertex;
    m_Data.snapToCenter = center;
    m_Data.gridSize = gridSize;
    m_Data.snapRadius = snapRadius;
}

void AttachmentManager::GetSnapSettings(
    bool& grid, bool& edge, bool& vertex, bool& center,
    float& gridSize, float& snapRadius
) const {
    grid = m_Data.snapToGrid;
    edge = m_Data.snapToEdge;
    vertex = m_Data.snapToVertex;
    center = m_Data.snapToCenter;
    gridSize = m_Data.gridSize;
    snapRadius = m_Data.snapRadius;
}

// ============================================================================
// KINEMATIC INTEGRATION
// ============================================================================

void AttachmentManager::SetKinematicSolver(KinematicSolver* solver) {
    m_KinematicSolver = solver;
}

void AttachmentManager::ApplyHingeConstraints() {
    if (!m_KinematicSolver) return;
    
    for (const auto& hinge : m_Data.hinges) {
        RegisterHingeConstraint(const_cast<HingeInstance&>(hinge));
    }
}

void AttachmentManager::RemoveHingeConstraints() {
    // Would need to track constraint IDs to remove them
    // This is a simplified implementation
}

// ============================================================================
// SERIALIZATION
// ============================================================================

bool AttachmentManager::SaveToJSON(const std::string& filepath) const {
    // Simplified JSON serialization
    // Full implementation would use proper JSON library
    return false; // Placeholder
}

bool AttachmentManager::LoadFromJSON(const std::string& filepath) {
    // Simplified JSON deserialization
    return false; // Placeholder
}

// ============================================================================
// ANALYSIS
// ============================================================================

float AttachmentManager::CalculateTotalClampForce() const {
    float total = 0.0f;
    for (const auto& bolt : m_Data.bolts) {
        if (bolt.isInstalled) {
            total += bolt.spec.preload;
        }
    }
    return total;
}

float AttachmentManager::CalculateTotalWeldStrength() const {
    float total = 0.0f;
    for (const auto& weld : m_Data.welds) {
        total += weld.totalStrength;
    }
    return total;
}

bool AttachmentManager::IsAdequatelyFastened() const {
    // Simple check: has at least one attachment
    return !m_Data.bolts.empty() || !m_Data.welds.empty() || !m_Data.hinges.empty();
}

std::string AttachmentManager::GenerateAttachmentReport() const {
    std::ostringstream oss;
    oss << "=== ATTACHMENT REPORT ===\n\n";
    
    oss << "BOLTS: " << m_Data.bolts.size() << " total\n";
    for (const auto& bolt : m_Data.bolts) {
        oss << "  - " << bolt.spec.GetDisplayName() 
            << " at (" << bolt.GetWorldPosition().x << ", " 
            << bolt.GetWorldPosition().y << ", " 
            << bolt.GetWorldPosition().z << ")\n";
        oss << "    Torque: " << bolt.spec.torque << " Nm, "
            << "Preload: " << bolt.spec.preload << " N\n";
    }
    
    oss << "\nHINGES: " << m_Data.hinges.size() << " total\n";
    for (const auto& hinge : m_Data.hinges) {
        oss << "  - " << hinge.spec.GetDisplayName() << "\n";
        oss << "    Pivot: (" << hinge.pivotPoint.x << ", " 
            << hinge.pivotPoint.y << ", " << hinge.pivotPoint.z << ")\n";
        oss << "    Angle: " << hinge.currentAngle << " deg\n";
    }
    
    oss << "\nWELDS: " << m_Data.welds.size() << " total\n";
    for (const auto& weld : m_Data.welds) {
        oss << "  - " << weld.spec.GetDisplayName() << "\n";
        oss << "    Length: " << weld.totalLength << " mm, "
            << "Strength: " << weld.totalStrength << " N\n";
    }
    
    oss << "\nTotal Clamp Force: " << CalculateTotalClampForce() << " N\n";
    oss << "Total Weld Strength: " << CalculateTotalWeldStrength() << " N\n";
    
    return oss.str();
}

// ============================================================================
// PRIVATE HELPERS
// ============================================================================

SurfaceReference AttachmentManager::CreateSurfaceRef(
    uint32_t instanceId,
    const Geometry::Vector3& position,
    const Geometry::Vector3& normal,
    float offset
) {
    SurfaceReference ref;
    ref.instanceId = instanceId;
    ref.worldPosition = position;
    ref.surfaceNormal = normal;
    ref.offset = offset;
    ref.u = 0.5f;
    ref.v = 0.5f;
    ref.snapTarget = SurfaceReference::SnapTarget::None;
    return ref;
}

Geometry::Vector3 AttachmentManager::SurfaceToWorld(
    const SurfaceReference& surface,
    const Geometry::Vector3& instancePosition,
    const Geometry::Vector3& instanceRotation
) const {
    // Simplified transformation
    return surface.worldPosition + surface.surfaceNormal * surface.offset;
}

Geometry::Vector3 AttachmentManager::FindNearestSnapPoint(const Geometry::Vector3& position) const {
    // Placeholder for edge/vertex snapping
    // Would need mesh geometry data
    return position;
}

void AttachmentManager::RegisterBoltConstraints(BoltInstance& bolt) {
    // Bolt adds rigidity between clamped parts
    // Could register with kinematic solver for detailed analysis
}

void AttachmentManager::RegisterHingeConstraint(HingeInstance& hinge) {
    if (!m_KinematicSolver) return;
    
    // Create a revolute joint constraint
    // This connects instanceA and instanceB at the hinge pivot
    
    // Get instance states (would need access to workshop)
    // Create ConcentricMate at hinge pivot
    // Register with kinematic solver
}

// ============================================================================
// PORT SNAP PLACEMENT (assignment 15.003)
//
// The frame alignment below is the tested PR #19 snap (src/Mechanical/
// Snap.cpp at 94dedc1a in the pinned history, SZM Forge, MIT): shortest-arc
// rotation of the moving axis onto the engagement direction, a signed twist
// about that direction to align reference directions, then translation that
// coincides the origins, with residuals reported rather than assumed. The
// port frames here are first composed into the world frame from each
// occurrence's world pose (the hierarchy composition of AssemblyGraph), the
// delta is computed once in world coordinates, and the snapped pose is
// delta * current pose. Commit/undo follows PR #19 PlacementHistory: refuse
// incompatible or unacknowledged previews, store the previous pose, restore
// the stored pose on undo, bound the stack and count drops.
// ============================================================================

namespace {

constexpr double kPortSnapPi = 3.14159265358979323846;

// Shortest-arc rotation taking unit `from` onto unit `to`. Ported from
// Snap.cpp, including its anti-parallel fix: the 180-degree axis is built
// from `to` (perpendicular to it), never from `from x X`, which is a no-op
// flip for axis-aligned vectors.
Eigen::Matrix3d PortSnapRotationBetween(const Eigen::Vector3d& from,
                                        const Eigen::Vector3d& to,
                                        bool& ok) {
    ok = true;
    const double dot = from.dot(to);
    if (dot > 1.0 - 1e-12) return Eigen::Matrix3d::Identity();
    if (dot < -1.0 + 1e-12) {
        Eigen::Vector3d candidate = to.cross(Eigen::Vector3d::UnitX());
        if (candidate.norm() < 1e-6) candidate = to.cross(Eigen::Vector3d::UnitY());
        if (candidate.norm() < 1e-6) {
            ok = false;
            return Eigen::Matrix3d::Identity();
        }
        return Eigen::AngleAxisd(kPortSnapPi, candidate.normalized()).toRotationMatrix();
    }
    Eigen::Vector3d axis = from.cross(to);
    const double axisNorm = axis.norm();
    if (axisNorm < 1e-12) {
        ok = false;
        return Eigen::Matrix3d::Identity();
    }
    return Eigen::AngleAxisd(std::atan2(axisNorm, dot), axis / axisNorm).toRotationMatrix();
}

double PortSnapRotationAngle(const Eigen::Matrix3d& rotation) {
    const double cosine = std::clamp((rotation.trace() - 1.0) * 0.5, -1.0, 1.0);
    return std::acos(cosine);
}

bool PortSnapPoseFinite(const Eigen::Isometry3d& pose) {
    return pose.matrix().allFinite();
}

double PoseMaxAbsDiff(const Eigen::Isometry3d& a, const Eigen::Isometry3d& b) {
    return (a.matrix() - b.matrix()).cwiseAbs().maxCoeff();
}

std::string PortSnapFormatDouble(double value) {
    std::ostringstream out;
    out << std::setprecision(17) << value;
    return out.str();
}

std::string PortSnapPoseJson(const Eigen::Isometry3d& pose) {
    std::ostringstream out;
    out << "{\"rotation\":[";
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            if (row != 0 || col != 0) out << ',';
            out << PortSnapFormatDouble(pose.matrix()(row, col));
        }
    }
    out << "],\"translation_m\":["
        << PortSnapFormatDouble(pose.translation().x()) << ','
        << PortSnapFormatDouble(pose.translation().y()) << ','
        << PortSnapFormatDouble(pose.translation().z()) << "]}";
    return out.str();
}

} // namespace

Eigen::Isometry3d ToIsometry3d(const SZM::Transform& transform) {
    Eigen::Matrix4d matrix = Eigen::Matrix4d::Identity();
    for (int col = 0; col < 4; ++col) {
        for (int row = 0; row < 4; ++row) {
            matrix(row, col) = static_cast<double>(transform.matrix[col * 4 + row]);
        }
    }
    return Eigen::Isometry3d(matrix);
}

SZM::Transform ToSceneTransform(const Eigen::Isometry3d& pose) {
    SZM::Transform out{};
    for (int col = 0; col < 4; ++col) {
        for (int row = 0; row < 4; ++row) {
            out.matrix[col * 4 + row] = static_cast<float>(pose.matrix()(row, col));
        }
    }
    return out;
}

AttachmentManager::PortSnapPreview AttachmentManager::PreviewPortSnap(
    const PortSnapRequest& request,
    const Eigen::Isometry3d& baseWorldPose,
    const Eigen::Isometry3d& movingWorldPose) const
{
    return PreviewPortSnap(request, baseWorldPose, movingWorldPose, PortSnapOptions{});
}

AttachmentManager::PortSnapPreview AttachmentManager::PreviewPortSnap(
    const PortSnapRequest& request,
    const Eigen::Isometry3d& baseWorldPose,
    const Eigen::Isometry3d& movingWorldPose,
    const PortSnapOptions& options) const
{
    PortSnapPreview preview;
    preview.BaseInstanceId = request.BaseInstanceId;
    preview.MovingInstanceId = request.MovingInstanceId;
    preview.BasePortId = request.BasePortId;
    preview.MovingPortId = request.MovingPortId;
    preview.PreviousMovingPose = movingWorldPose;
    preview.SnappedMovingPose = movingWorldPose;

    const auto refuse = [&preview](const std::string& diagnostic) {
        preview.Valid = false;
        preview.CanCommit = false;
        preview.NeedsAcknowledgement = false;
        preview.Diagnostic = diagnostic;
        return preview;
    };

    if (request.BaseInstanceId == 0 || request.MovingInstanceId == 0
        || request.BaseInstanceId == request.MovingInstanceId
        || request.BasePortId.empty() || request.MovingPortId.empty()) {
        return refuse("E_PORT_SNAP_REFERENCE: a snap needs two distinct occurrences and named ports on both.");
    }
    if (!PortSnapPoseFinite(baseWorldPose) || !PortSnapPoseFinite(movingWorldPose)) {
        return refuse("E_PORT_SNAP_FRAME: occurrence world poses must be finite.");
    }
    if (!std::isfinite(options.originToleranceM) || options.originToleranceM <= 0.0
        || !std::isfinite(options.axisToleranceRad) || options.axisToleranceRad <= 0.0) {
        return refuse("E_PORT_SNAP_TOLERANCE: snap tolerances must be positive and finite.");
    }

    const MatePortFrame& basePort = request.BasePort;
    const MatePortFrame& movingPort = request.MovingPort;
    const double baseAxisNorm = basePort.LocalAxis.norm();
    const double movingAxisNorm = movingPort.LocalAxis.norm();
    const double baseRefNorm = basePort.LocalReferenceAxis.norm();
    const double movingRefNorm = movingPort.LocalReferenceAxis.norm();
    if (!basePort.LocalOriginMeters.allFinite() || !movingPort.LocalOriginMeters.allFinite()
        || !basePort.LocalAxis.allFinite() || !movingPort.LocalAxis.allFinite()
        || !basePort.LocalReferenceAxis.allFinite() || !movingPort.LocalReferenceAxis.allFinite()
        || baseAxisNorm <= 1e-12 || movingAxisNorm <= 1e-12
        || baseRefNorm <= 1e-12 || movingRefNorm <= 1e-12) {
        return refuse("E_PORT_SNAP_DEGENERATE_FRAME: each port needs a finite origin, axis and reference direction.");
    }

    // Compose both part-local port frames into the world frame, once.
    const Eigen::Vector3d baseOriginW = baseWorldPose * basePort.LocalOriginMeters;
    const Eigen::Vector3d movingOriginW = movingWorldPose * movingPort.LocalOriginMeters;
    const Eigen::Vector3d baseAxisW = (baseWorldPose.rotation() * basePort.LocalAxis).normalized();
    const Eigen::Vector3d movingAxisW = (movingWorldPose.rotation() * movingPort.LocalAxis).normalized();
    const Eigen::Vector3d baseRefW = (baseWorldPose.rotation() * basePort.LocalReferenceAxis).normalized();
    const Eigen::Vector3d movingRefW = (movingWorldPose.rotation() * movingPort.LocalReferenceAxis).normalized();

    // 1. Rotation: bring the moving axis onto the engagement direction.
    const Eigen::Vector3d targetDirection = options.parallelAxes ? baseAxisW : -baseAxisW;
    bool axisOk = true;
    Eigen::Matrix3d total = PortSnapRotationBetween(movingAxisW, targetDirection, axisOk);
    if (!axisOk) {
        return refuse("E_PORT_SNAP_DEGENERATE_FRAME: the rotation between port axes is undefined.");
    }

    // 2. Twist about the target axis (PR #19 step 2, verbatim signs).
    bool twistUnconstrained = false;
    if (options.alignReference) {
        const Eigen::Vector3d baseRefProjectedRaw = baseRefW - baseAxisW * baseRefW.dot(baseAxisW);
        const Eigen::Vector3d movingRefRotated = total * movingRefW;
        const Eigen::Vector3d movingRefProjectedRaw =
            movingRefRotated - targetDirection * movingRefRotated.dot(targetDirection);
        if (baseRefProjectedRaw.norm() > 1e-9 && movingRefProjectedRaw.norm() > 1e-9) {
            const Eigen::Vector3d baseRefProjected = baseRefProjectedRaw.normalized();
            const Eigen::Vector3d movingRefProjected = movingRefProjectedRaw.normalized();
            const double cosine = baseRefProjected.dot(movingRefProjected);
            const double sine = movingRefProjected.cross(baseRefProjected).dot(targetDirection);
            const double twist = std::atan2(sine, cosine);
            // Signed angle about the target axis: rotating the projected
            // moving reference by +twist about targetDirection lands it on
            // the base reference in world coordinates (independent frame
            // recomputation in the test fixture confirms the sign; PR #19's
            // extra negation was for its part-local convention).
            const double applied = twist;
            total = Eigen::AngleAxisd(applied, targetDirection).toRotationMatrix() * total;
            preview.Notes.push_back("twist about the port axis applied: " +
                                    PortSnapFormatDouble(applied) + " rad");
        } else {
            twistUnconstrained = true;
            preview.Notes.push_back("a reference direction is parallel to its axis; twist left unconstrained");
        }
    }
    preview.TwistUnconstrained = twistUnconstrained;

    // 3. Translation: coincide the origins after rotation (delta in world).
    Eigen::Isometry3d delta = Eigen::Isometry3d::Identity();
    delta.linear() = total;
    delta.translation() = baseOriginW - total * movingOriginW;
    preview.SnapDelta = delta;
    preview.SnappedMovingPose = delta * movingWorldPose;

    // 4. Report residuals honestly from the snapped pose, never assumed.
    const Eigen::Vector3d movedOrigin = preview.SnappedMovingPose * movingPort.LocalOriginMeters;
    preview.ResidualOriginM = (movedOrigin - baseOriginW).norm();
    const Eigen::Vector3d movedAxis =
        (preview.SnappedMovingPose.rotation() * movingPort.LocalAxis).normalized();
    preview.AxisDotAfter = movedAxis.dot(baseAxisW);
    const double targetDot = std::clamp(movedAxis.dot(targetDirection), -1.0, 1.0);
    preview.ResidualAxisRad = std::acos(targetDot);
    preview.DeltaTranslationM =
        (preview.SnappedMovingPose.translation() - movingWorldPose.translation()).norm();
    preview.DeltaRotationRad = PortSnapRotationAngle(
        preview.SnappedMovingPose.rotation() * movingWorldPose.rotation().transpose());
    preview.Notes.push_back("residual axis angle " + PortSnapFormatDouble(preview.ResidualAxisRad) +
                            " rad, origin offset " + PortSnapFormatDouble(preview.ResidualOriginM) + " m");
    preview.Valid = true;

    // Fit gate (14.002 seat verdicts): the moving side decides first.
    SeatSnapDecision movingDecision = SeatSnapDecisionForInstance(request.MovingInstanceId);
    SeatSnapDecision baseDecision = SeatSnapDecisionForInstance(request.BaseInstanceId);
    const SeatSnapDecision* deciding = &movingDecision;
    if (movingDecision.eligibility == SeatSnapEligibility::Unchecked
        && baseDecision.eligibility != SeatSnapEligibility::Unchecked) {
        deciding = &baseDecision;
    }
    if (baseDecision.eligibility == SeatSnapEligibility::Blocked) deciding = &baseDecision;
    preview.FitCode = deciding->code;
    preview.FitDetail = deciding->detail;
    preview.InspectorLine = SeatInspectorLineForInstance(request.MovingInstanceId);
    if (preview.InspectorLine.empty()) {
        preview.InspectorLine = SeatInspectorLineForInstance(request.BaseInstanceId);
    }

    const bool withinTolerance = preview.ResidualOriginM <= options.originToleranceM
        && preview.ResidualAxisRad <= options.axisToleranceRad;
    const bool fitBlocked = movingDecision.eligibility == SeatSnapEligibility::Blocked
        || baseDecision.eligibility == SeatSnapEligibility::Blocked;
    const bool fitAllowed = movingDecision.eligibility == SeatSnapEligibility::Allowed
        && baseDecision.eligibility == SeatSnapEligibility::Allowed;

    if (fitBlocked) {
        preview.Diagnostic = "E_SEAT_FIT_BLOCKED: " + deciding->code + ": " + deciding->detail;
        return preview;
    }
    if (!withinTolerance) {
        preview.Diagnostic = "E_PORT_SNAP_RESIDUAL: snapped ports miss the placement tolerance (origin " +
                             PortSnapFormatDouble(preview.ResidualOriginM) + " m, axis " +
                             PortSnapFormatDouble(preview.ResidualAxisRad) + " rad).";
        return preview;
    }
    if (twistUnconstrained) {
        preview.Diagnostic = "E_PORT_SNAP_TWIST_UNCONSTRAINED: rotation about the port axis is not "
                             "determined by the supplied reference directions.";
        return preview;
    }
    if (fitAllowed) {
        preview.CanCommit = true;
    } else {
        // NeedsConfirmation (transition / zero endpoint) or Unchecked: never
        // a silent commit, always an explicit acknowledgement.
        preview.NeedsAcknowledgement = true;
    }
    return preview;
}

std::vector<AttachmentManager::PortSnapPreview> AttachmentManager::PreviewPortSnapCandidates(
    uint32_t baseInstanceId,
    const std::vector<std::pair<std::string, MatePortFrame>>& basePorts,
    uint32_t movingInstanceId,
    const std::vector<std::pair<std::string, MatePortFrame>>& movingPorts,
    const Eigen::Isometry3d& baseWorldPose,
    const Eigen::Isometry3d& movingWorldPose) const
{
    return PreviewPortSnapCandidates(baseInstanceId, basePorts, movingInstanceId, movingPorts,
                                     baseWorldPose, movingWorldPose, PortSnapOptions{});
}

std::vector<AttachmentManager::PortSnapPreview> AttachmentManager::PreviewPortSnapCandidates(
    uint32_t baseInstanceId,
    const std::vector<std::pair<std::string, MatePortFrame>>& basePorts,
    uint32_t movingInstanceId,
    const std::vector<std::pair<std::string, MatePortFrame>>& movingPorts,
    const Eigen::Isometry3d& baseWorldPose,
    const Eigen::Isometry3d& movingWorldPose,
    const PortSnapOptions& options) const
{
    std::vector<PortSnapPreview> previews;
    previews.reserve(basePorts.size() * movingPorts.size());
    for (const auto& [basePortId, baseFrame] : basePorts) {
        for (const auto& [movingPortId, movingFrame] : movingPorts) {
            PortSnapRequest request;
            request.BaseInstanceId = baseInstanceId;
            request.MovingInstanceId = movingInstanceId;
            request.BasePortId = basePortId;
            request.MovingPortId = movingPortId;
            request.BasePort = baseFrame;
            request.MovingPort = movingFrame;
            previews.push_back(PreviewPortSnap(request, baseWorldPose, movingWorldPose, options));
        }
    }
    return previews;
}

void AttachmentManager::RegisterPortSnapPose(uint32_t instanceId, const Eigen::Isometry3d& pose) {
    if (instanceId == 0 || !PortSnapPoseFinite(pose)) return;
    m_PortSnapPoses[instanceId] = pose;
}

bool AttachmentManager::HasPortSnapPose(uint32_t instanceId) const {
    return m_PortSnapPoses.find(instanceId) != m_PortSnapPoses.end();
}

bool AttachmentManager::GetPortSnapPose(uint32_t instanceId, Eigen::Isometry3d& outPose) const {
    const auto found = m_PortSnapPoses.find(instanceId);
    if (found == m_PortSnapPoses.end()) return false;
    outPose = found->second;
    return true;
}

AttachmentManager::PortSnapCommitResult AttachmentManager::CommitPortSnap(
    const PortSnapPreview& preview,
    bool acknowledgeMarginal,
    RigidBodyState* movingState)
{
    PortSnapCommitResult result;
    const auto refuse = [&result](const std::string& detail) {
        result.Committed = false;
        result.Detail = detail;
        return result;
    };

    if (!preview.Valid) {
        return refuse(preview.Diagnostic.empty()
                          ? "E_PORT_SNAP_INVALID: the preview carries no valid snap to commit."
                          : preview.Diagnostic);
    }
    if (!preview.CanCommit && !(preview.NeedsAcknowledgement && acknowledgeMarginal)) {
        if (preview.NeedsAcknowledgement) {
            return refuse("E_PORT_SNAP_NEEDS_ACKNOWLEDGEMENT: " + preview.FitCode + ": " +
                          preview.FitDetail + " (confirm explicitly to snap)");
        }
        return refuse(preview.Diagnostic.empty()
                          ? "E_PORT_SNAP_BLOCKED: the preview does not allow a commit."
                          : preview.Diagnostic);
    }
    if (movingState != nullptr && movingState->ID != preview.MovingInstanceId) {
        return refuse("E_PORT_SNAP_REFERENCE: the supplied body state belongs to a different occurrence.");
    }
    if (!HasPortSnapPose(preview.MovingInstanceId)) {
        if (movingState == nullptr) {
            return refuse("E_PORT_SNAP_NO_POSE: the moving occurrence has no registered pose; "
                          "register one first so undo has an anchor.");
        }
        RegisterPortSnapPose(preview.MovingInstanceId, movingState->Transform);
    }
    Eigen::Isometry3d currentPose = Eigen::Isometry3d::Identity();
    GetPortSnapPose(preview.MovingInstanceId, currentPose);
    if (PoseMaxAbsDiff(currentPose, preview.PreviousMovingPose) > 1e-9) {
        return refuse("E_PORT_SNAP_STALE_PREVIEW: the moving occurrence moved since this preview; "
                      "preview the snap again before committing.");
    }

    PortSnapRecord record;
    record.RecordId = m_PortSnapNextId++;
    record.BaseInstanceId = preview.BaseInstanceId;
    record.MovingInstanceId = preview.MovingInstanceId;
    record.BasePortId = preview.BasePortId;
    record.MovingPortId = preview.MovingPortId;
    record.PreviousPose = preview.PreviousMovingPose;
    record.SnappedPose = preview.SnappedMovingPose;
    record.SnapDelta = preview.SnapDelta;
    record.FitCode = preview.FitCode;
    record.FitDetail = preview.FitDetail;
    record.ResidualOriginM = preview.ResidualOriginM;
    record.ResidualAxisRad = preview.ResidualAxisRad;

    m_PortSnapPoses[preview.MovingInstanceId] = preview.SnappedMovingPose;
    if (movingState != nullptr) movingState->Transform = preview.SnappedMovingPose;
    m_PortSnapUndo.push_back(record);
    m_PortSnapRedo.clear();
    while (m_PortSnapUndo.size() > kPortSnapCapacity) {
        m_PortSnapUndo.pop_front();
        ++m_PortSnapDropped;
    }
    ++m_PortSnapRevision;

    result.Committed = true;
    result.RecordId = record.RecordId;
    result.Detail = "snapped " + preview.MovingPortId + " (occurrence " +
                    std::to_string(preview.MovingInstanceId) + ") onto " + preview.BasePortId +
                    " (occurrence " + std::to_string(preview.BaseInstanceId) + "): " +
                    preview.FitCode;
    return result;
}

bool AttachmentManager::UndoPortSnap(std::string* summary) {
    if (m_PortSnapUndo.empty()) return false;
    const PortSnapRecord record = m_PortSnapUndo.back();
    m_PortSnapUndo.pop_back();
    m_PortSnapPoses[record.MovingInstanceId] = record.PreviousPose;
    m_PortSnapRedo.push_back(record);
    ++m_PortSnapRevision;
    if (summary != nullptr) {
        *summary = "undid port snap " + std::to_string(record.RecordId) + " (" +
                   record.MovingPortId + " -> " + record.BasePortId + ")";
    }
    return true;
}

bool AttachmentManager::RedoPortSnap(std::string* summary) {
    if (m_PortSnapRedo.empty()) return false;
    const PortSnapRecord record = m_PortSnapRedo.back();
    m_PortSnapRedo.pop_back();
    m_PortSnapPoses[record.MovingInstanceId] = record.SnappedPose;
    m_PortSnapUndo.push_back(record);
    while (m_PortSnapUndo.size() > kPortSnapCapacity) {
        m_PortSnapUndo.pop_front();
        ++m_PortSnapDropped;
    }
    ++m_PortSnapRevision;
    if (summary != nullptr) {
        *summary = "redid port snap " + std::to_string(record.RecordId);
    }
    return true;
}

std::string AttachmentManager::PortSnapRecordsToJson() const {
    std::ostringstream out;
    out << "{\"port_snaps\":[";
    bool first = true;
    for (const PortSnapRecord& record : m_PortSnapUndo) {
        if (!first) out << ',';
        first = false;
        out << "{\"record_id\":" << record.RecordId
            << ",\"base_instance\":" << record.BaseInstanceId
            << ",\"base_port\":\"" << record.BasePortId << "\""
            << ",\"moving_instance\":" << record.MovingInstanceId
            << ",\"moving_port\":\"" << record.MovingPortId << "\""
            << ",\"previous_pose_m\":" << PortSnapPoseJson(record.PreviousPose)
            << ",\"snapped_pose_m\":" << PortSnapPoseJson(record.SnappedPose)
            << ",\"snap_delta_m\":" << PortSnapPoseJson(record.SnapDelta)
            << ",\"fit_code\":\"" << record.FitCode << "\""
            << ",\"fit_detail\":\"" << record.FitDetail << "\""
            << ",\"residual_origin_m\":" << PortSnapFormatDouble(record.ResidualOriginM)
            << ",\"residual_axis_rad\":" << PortSnapFormatDouble(record.ResidualAxisRad)
            << '}';
    }
    out << "]}";
    return out.str();
}

} // namespace SZM::Assembly
