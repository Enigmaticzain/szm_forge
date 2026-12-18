#pragma once

#include <vector>
#include <memory>
#include <optional>
#include <mutex>
#include <cstdint>
#include <limits>
#include <string>

namespace SZM::Geometry { class SolidBody; }

namespace SZM::Assembly {

    // ----------------------------------------------------------------
    //  AABB — axis-aligned bounding box
    // ----------------------------------------------------------------
    struct AABB {
        double MinX, MinY, MinZ;
        double MaxX, MaxY, MaxZ;

        [[nodiscard]] bool Intersects(const AABB& o, double tol) const {
            return (MinX <= o.MaxX + tol && MaxX >= o.MinX - tol) &&
                   (MinY <= o.MaxY + tol && MaxY >= o.MinY - tol) &&
                   (MinZ <= o.MaxZ + tol && MaxZ >= o.MinZ - tol);
        }
    };

    enum class MaterialType : uint8_t {
        Metal,
        Plastic,
        Rubber_Compressible,  ///< Allowed to overlap Metal (simulates gasket compression)
        Fluid_Volume          ///< Conforms to container — overlaps expected
    };

    struct PartInstance {
        uint32_t                                     InstanceID;
        AABB                                         BoundingBox;
        MaterialType                                 Material;
        std::shared_ptr<SZM::Geometry::SolidBody>   Geometry;
    };

    struct ClashVolume {
        uint32_t                                     PartA_ID;
        uint32_t                                     PartB_ID;
        double                                       InterferenceVolume;  ///< [m³]
        std::shared_ptr<SZM::Geometry::SolidBody>   IntersectionMesh;    ///< Highlight geometry
    };

    // ----------------------------------------------------------------
    //  Contact classification report (job 10.013)
    //
    //  Qualifies one named occurrence pair after it has been transformed
    //  into world space: classification state, exact minimum distance when
    //  the tessellated geometry allows it, intersection volume when the
    //  boolean yields a closed solid, the numeric tolerance applied, the
    //  representation measured and the units of every number.
    // ----------------------------------------------------------------
    enum class ContactState : uint8_t {
        Separated,      ///< minimum distance greater than the tolerance
        Touching,       ///< contact within the tolerance, no penetration found
        Intersecting,   ///< positive common volume, or penetration probe hit
        Indeterminate   ///< geometry unavailable to decide (kept visible)
    };

    enum class DistanceMethod : uint8_t {
        TriangleMesh,   ///< exact triangle/triangle surface distance (m)
        AABBBounds      ///< bounding-box lower bound (m, approximate)
    };

    struct ContactRow {
        uint32_t                PartA_ID = 0;
        uint32_t                PartB_ID = 0;
        ContactState            State = ContactState::Indeterminate;
        double                  MinDistance_m = 0.0;        ///< exact unless DistanceApproximate
        double                  Tolerance_m = 0.0;          ///< linear tolerance applied [m]
        std::optional<double>   InterferenceVolume_m3;      ///< std::nullopt = unavailable
        std::string             VolumeNote;                 ///< why volume is unavailable
        DistanceMethod          Method = DistanceMethod::AABBBounds;
        bool                    DistanceApproximate = true;
    };

    struct ContactReport {
        std::string             Representation;   ///< "triangle_mesh_solid"
        std::string             LengthUnit;       ///< "m"
        std::string             VolumeUnit;       ///< "m3"
        double                  Tolerance_m = 0.0;
        std::vector<ContactRow> Rows;
    };

    [[nodiscard]] inline const char* ToString(ContactState state) {
        switch (state) {
            case ContactState::Separated:    return "separated";
            case ContactState::Touching:     return "touching";
            case ContactState::Intersecting: return "intersecting";
            case ContactState::Indeterminate:return "indeterminate";
        }
        return "indeterminate";
    }

    // ----------------------------------------------------------------
    //  InterferenceChecker
    // ----------------------------------------------------------------
    class InterferenceChecker {
    public:
        InterferenceChecker() = default;

        /**
         * @brief Run a static clash-detection pass over all part instances.
         *
         * Pipeline per pair:
         *   1. Material interaction rule (escape fast for rubber/fluid)
         *   2. AABB broad phase (cheap math)
         *   3. Boolean Intersection narrow phase (hooks Module 120.2)
         *
         * Outer loop is parallelised with std::jthread (C++20).
         *
         * @param assemblyNodes  Flat list of all part instances to check
         * @param toleranceEpsilon  Overlap tolerance [m] (default 0.01 mm)
         */
        [[nodiscard]] std::vector<ClashVolume> RunStaticCheck(
            const std::vector<PartInstance>& assemblyNodes,
            double toleranceEpsilon = 1e-5
        );

        /**
         * @brief Classify every material-allowed pair into separated /
         * touching / intersecting (job 10.013).
         *
         * Per pair: AABB broad phase prunes anything beyond @p searchLength_m;
         * with geometry on both sides the exact triangle-mesh minimum distance
         * is computed, a closed boolean common volume is used when available,
         * and contact candidates without a usable volume are decided by an
         * inward solid-interior probe. Rows always retain both instance IDs,
         * the applied tolerance, the representation and the units; unavailable
         * volume or geometry stays visible instead of being guessed.
         *
         * @param assemblyNodes   Placed instances (bounding boxes in world space)
         * @param tolerance_m     Linear classification tolerance [m]
         * @param searchLength_m  Pairs with an AABB gap beyond this are not reported
         */
        [[nodiscard]] ContactReport ClassifyContacts(
            const std::vector<PartInstance>& assemblyNodes,
            double tolerance_m = 1e-5,
            double searchLength_m = std::numeric_limits<double>::max()
        );

    private:
        [[nodiscard]] bool IsOverlapAllowed(MaterialType a, MaterialType b) const;

        [[nodiscard]] std::optional<ClashVolume> NarrowPhaseBoolean(
            const PartInstance& a,
            const PartInstance& b
        );
    };

} // namespace SZM::Assembly
