#pragma once

/**
 * @file TwoPlateJoint.hpp
 * @brief Assignment 020 — the first two-plate bolted joint.
 *
 * User outcome: place a bolt, washer and nut through aligned clearance holes
 * on two 6 mm plates using reusable port and mate commands, preview the
 * transform, commit with stable occurrence IDs, and reopen without drift.
 *
 * Scope (the acceptance checks of the assignment):
 *   - Two 6 mm-thick plates (default fixture 100 x 60 x 6 mm), each carrying a
 *     centred 9.0 mm M8 medium-series clearance hole (ISO 273).
 *   - A right-hand M8 x 1.25 bolt with washer and right-hand nut.
 *   - The joint is modelled as a ported-03B Revolute joint (axial lock, twist
 *     free) on the two hole-axis ports — 5 constraints over one free body,
 *     1 honest remaining DOF (spin about the bolt axis), matching physics of
 *     a single clearance-hole bolt with a tightened nut. Seating faces are
 *     checked separately (face-to-face anti-parallel).
 *
 * Deliberately out of scope: CAD kernel, mesh export, world-frame bounds
 * (assignment 018), default-CAD-kernel re-open (assignment 015) — see report.
 *
 * Conventions:
 *   - All public quantities are in **millimetres** at the module boundary;
 *     internals convert to SI (metres) for the 03B machinery.
 *   - Plate local frame: origin at the hole centre on the BOTTOM face (the
 *     minimum-z face); +Z points INTO the plate material (up the stack).
 *     For the base plate (stack bottom) the mating face is the TOP face
 *     (z = thicknessMm); for the moving plate (stack top) the mating face
 *     is the BOTTOM face (z = 0).
 *   - The mating face port axis points OUT of the plate material through the
 *     mating face (base +Z, moving -Z) so the two faces are anti-parallel.
 *   - Hardware is modelled as occurrence frames, not geometry.
 *
 * Persistence: a joint document is a JSON file (version 1) recording the
 * spec, the committed poses of every occurrence, the stable occurrence IDs,
 * an optional recoverable diagnostics list, and dependency order. Loading
 * verifies structure and stability; VerifyJointOnReopen re-derives the
 * transform and fails loudly on drift.
 */

#include <Eigen/Dense>
#include <Eigen/Geometry>

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

#include "Mechanical/Joints.hpp"
#include "Mechanical/Ports.hpp"
#include "Mechanical/Snap.hpp"

namespace SZM::Assembly {

enum class ThreadHand : std::uint8_t { RightHand, LeftHand };

[[nodiscard]] std::string ToString(ThreadHand hand);
[[nodiscard]] std::optional<ThreadHand> ThreadHandFromString(const std::string& text);

/** A plate as authored in the assembly frame. */
struct PlateSpec {
    std::string plateId = "plate";
    double widthMm = 100.0;      ///< X extent [mm]
    double heightMm = 60.0;      ///< Y extent [mm]
    double thicknessMm = 6.0;    ///< Z extent [mm]
    double holeDiameterMm = 9.0; ///< M8 medium-series clearance hole [mm]
    Eigen::Isometry3d pose;      ///< authored pose (identity = bottom face at z=0)
};

/** Hardware spec for the bolt/washer/nut group. */
struct HardwareSpec {
    std::string designation = "M8";
    double pitchMm = 1.25;
    double headDiameterMm = 13.0;   ///< ISO 4017 across-flats (reference only)
    ThreadHand boltHand = ThreadHand::RightHand;
    ThreadHand nutHand = ThreadHand::RightHand;
};

/** One occurrence of a part in the committed joint. */
struct JointOccurrence {
    std::string occurrenceId;   ///< stable, deterministic
    std::string partId;
    std::string role;           ///< "plate" | "bolt" | "washer" | "nut"
    double zMm = 0.0;           ///< plate: mating-face (stack interface) elevation; hardware: hole-centre elevation [mm]
    Eigen::Isometry3d pose;     ///< final (committed) pose
};

/** The two-plate joint document: persisted as JSON (version 1). */
struct JointDoc {
    int version = 1;
    std::string jointId;
    std::string type = "two_plate_bolt";
    std::string basePlateId;
    std::string movingPlateId;
    double placementToleranceMm = 0.05;
    HardwareSpec hardware;
    std::vector<PlateSpec> plates;   ///< [0]=base, [1]=moving (as AUTHORED, provenance)
    std::vector<JointOccurrence> occurrences;
    std::vector<std::string> dependencyOrder;   ///< stable ids referenced by occurrences
    std::vector<std::string> diagnostics;       ///< recorded at save time (recoverable)
};

/**
 * Pre-commit report. Hard issues (empty when valid) are deliberately
 * non-recoverable: the joint must not be committed. Diagnostics are
 * recoverable and non-fatal.
 */
struct JointReport {
    bool valid = false;
    std::vector<std::string> diagnostics;
    std::vector<std::string> hardIssues;
    SZM::Mechanical::Transform3 previewTransform;
    double residualFacePlaneMm = 0.0;
    double residualAxisAngleRad = 0.0;
    SZM::Mechanical::CompatibilityResult faceCompatibility;
    SZM::Mechanical::CompatibilityResult hardwareCompatibility;
    SZM::Mechanical::JointDiagnosis diagnosis;
    SZM::Mechanical::JointDiagnosis planarDiagnosis;
    bool canCommit = false;
    bool needsAcknowledgement = false;
    std::string Summary() const;
};

/**
 * Build the base and moving plate ports for the given specs (local frames).
 * The face ports are anti-parallel (face-to-face); the hole-axis ports are
 * parallel. Pure helper; does not mutate anything.
 */
SZM::Mechanical::PartDefinition MakePlatePart(const PlateSpec& plate, bool isBase);

/**
 * Preview the joint without committing: transform, compatibility, DOF.
 * Arrival is read-only. Diagnostics and hard issues follow the report's
 * semantics; if hard issue is empty, the joint is committable.
 */
JointReport PreviewJoint(const PlateSpec& base, const PlateSpec& moving,
                         const HardwareSpec& hardware,
                         double placementToleranceMm = 0.05);

/** Result of a commit attempt. */
struct CommitResult {
    bool committed = false;
    std::string status;        ///< "committed" | "rejected_incompatible" | ...
    std::string detail;
    JointDoc doc;              ///< committed doc when committed, else the failed doc
    JointDoc authoredDoc;      ///< pristine doc with the moving plate as authored
};

/**
 * Commit the joint. Verifies every hard rule, records stable occurrence IDs
 * and poses, and (on success) moves the moving plate by the preview transform.
 * On failure the returned doc is un-committed, carries the recorded reasons
 * and is suitable for intentional save (see SaveJointFile).
 */
CommitResult CommitJoint(const PlateSpec& base, const PlateSpec& moving,
                         const HardwareSpec& hardware,
                         bool acknowledgeMarginal = false,
                         double placementToleranceMm = 0.05);

/**
 * Save the joint document as JSON. Deterministic — same spec + same poses =
 * byte-identical file. Returns false with a descriptive error on failure;
 * no partial files are written.
 */
bool SaveJointFile(const JointDoc& doc, const std::string& path, std::string& error);

/**
 * Load a joint document from disk. Returns false on malformed input with a
 * diagnostic naming the field that failed; the caller must NOT commit over a
 * failed load (see VerifyJointOnReopen for the joint-specific check).
 */
bool LoadJointFile(const std::string& path, JointDoc& doc, std::string& error);

/**
 * Verify that a reopened doc still expresses a valid, drift-free joint:
 *   - structure validation passes (version, ids, finiteness, dependency order,
 *     occurrence references),
 *   - the moving plate's pose re-derives within tolerance (no drift),
 *   - every hard rule still holds at the re-derived pose (hardware, directions),
 *   - occurrence identities are preserved (the saved occurrence ids must
 *     re-derive to the identical ids derived from the current specs).
 * Returns true iff every check passes. On failure the doc is NOT to be used
 * as-is; the caller must fall back to the recovery path.
 */
bool VerifyJointOnReopen(const JointDoc& doc, double toleranceMm, std::string& error);

/**
 * Build the deterministic joint id (stable across sessions): derived from the
 * specs only, never from poses. Used by the doc, the occurrence ids and the
 * history/anchors.
 */
std::string JointIdFor(const PlateSpec& base, const PlateSpec& moving,
                       const HardwareSpec& hardware);

}  // namespace SZM::Assembly
