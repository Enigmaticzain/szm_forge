// World-frame assembly bounds — acceptance checks for assignment 018.
//
// Reproduces, on the native assembly module, the same fixtures the extended
// `/cad/assembly-report` publishes from the CAD service:
//   1. two 10 mm cubes centred at x = 0 and 100 mm span x = -5..105 mm (110 mm);
//      reversing insertion order yields identical bounds;
//   2. a 20 x 10 x 5 mm block rotated 90 deg about Z exchanges X/Y extents and
//      keeps its volume;
//   3. linear and polar pattern occurrences are measured at their placed
//      positions, not at the source item position.
//
// Pure header + AABB (no Eigen, no OCC), so it builds in the lightweight
// CTest profile.
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <vector>

#include "Assembly/WorldBounds.hpp"
#include "Geometry/MathTypes.hpp"

namespace {

int g_failures = 0;

void Check(bool condition, const char* what) {
    if (!condition) {
        std::cerr << "  FAIL: " << what << "\n";
        ++g_failures;
    }
}

bool Near(double a, double b, double tol = 1e-9) {
    return std::abs(a - b) <= tol;
}

SZM::Geometry::AABB BoxAround(double cx, double cy, double cz,
                              double sx, double sy, double sz) {
    SZM::Geometry::AABB box;
    box.Expand({cx - sx / 2.0, cy - sy / 2.0, cz - sz / 2.0});
    box.Expand({cx + sx / 2.0, cy + sy / 2.0, cz + sz / 2.0});
    return box;
}

bool SameBox(const SZM::Geometry::AABB& a, const SZM::Geometry::AABB& b) {
    return Near(a.Min.x, b.Min.x) && Near(a.Min.y, b.Min.y) && Near(a.Min.z, b.Min.z) &&
           Near(a.Max.x, b.Max.x) && Near(a.Max.y, b.Max.y) && Near(a.Max.z, b.Max.z);
}

SZM::Geometry::AABB TotalOf(const std::vector<SZM::Assembly::Placement>& placements,
                            const std::vector<SZM::Geometry::AABB>& localBoxes) {
    std::vector<SZM::Assembly::OccurrenceBounds> measured;
    const std::vector<std::vector<SZM::Geometry::Vector3>> noVertices;
    return SZM::Assembly::MeasureOccurrences(placements, localBoxes, noVertices, measured);
}

} // namespace

int main() {
    using SZM::Assembly::Placement;
    using SZM::Assembly::MakeRigidTransform;
    using SZM::Assembly::BoundsOfTransformedBox;
    using SZM::Geometry::AABB;

    std::cout << "[018] world-frame assembly bounds\n";

    // 1. Two 10 mm cubes at x = 0 and x = 100 mm.
    {
        const AABB cube = BoxAround(0, 0, 0, 10, 10, 10);
        std::vector<Placement> placements = {{0, 0, 0}, {100, 0, 0}};
        std::vector<AABB> boxes = {cube, cube};
        const AABB total = TotalOf(placements, boxes);
        Check(Near(total.Min.x, -5.0), "cube pair min x = -5 mm");
        Check(Near(total.Max.x, 105.0), "cube pair max x = +105 mm");
        Check(Near(total.Max.x - total.Min.x, 110.0), "cube pair width = 110 mm");

        std::vector<Placement> reversed = {{100, 0, 0}, {0, 0, 0}};
        std::vector<AABB> reversedBoxes = {cube, cube};
        Check(SameBox(total, TotalOf(reversed, reversedBoxes)), "bounds independent of insertion order");

        // A single part at the origin keeps its authored size.
        const AABB single = TotalOf({{0, 0, 0}}, {cube});
        Check(Near(single.Max.x - single.Min.x, 10.0), "single origin part width = 10 mm");
    }

    // 2. 20 x 10 x 5 mm block rotated 90 deg about Z.
    {
        const AABB block = BoxAround(0, 0, 0, 20, 10, 5);
        const AABB world = BoundsOfTransformedBox(block, MakeRigidTransform({0, 0, 0, 0, 0, 90}));
        const double ex = world.Max.x - world.Min.x;
        const double ey = world.Max.y - world.Min.y;
        const double ez = world.Max.z - world.Min.z;
        Check(Near(ex, 10.0, 1e-9), "rotated X extent = 10 mm");
        Check(Near(ey, 20.0, 1e-9), "rotated Y extent = 20 mm");
        Check(Near(ez, 5.0, 1e-9), "rotated Z extent = 5 mm");
        Check(Near(ex * ey * ez, 20.0 * 10.0 * 5.0), "rotated volume preserved");

        // Rotation about Z must not narrow a non-square part.
        const AABB tilted = BoundsOfTransformedBox(block, MakeRigidTransform({0, 0, 0, 0, 0, 45}));
        Check((tilted.Max.x - tilted.Min.x) > 20.0, "45 deg rotation widens X beyond authored 20 mm");
    }

    // 3. Pattern occurrences: linear bank and polar bolt circle.
    {
        const AABB cube = BoxAround(0, 0, 0, 10, 10, 10);
        std::vector<Placement> linear;
        for (int k = 0; k < 3; ++k) linear.push_back(Placement{k * 50.0, 0, 0});
        std::vector<AABB> boxes(linear.size(), cube);
        const AABB bank = TotalOf(linear, boxes);
        Check(Near(bank.Min.x, -5.0), "linear pattern min x = -5 mm");
        Check(Near(bank.Max.x, 105.0), "linear pattern max x = 105 mm");

        std::vector<Placement> polar;
        for (int k = 0; k < 4; ++k) {
            const double ang = k * M_PI / 2.0;
            polar.push_back(Placement{50.0 * std::cos(ang), 50.0 * std::sin(ang), 0, 0, 0,
                                      ang * 180.0 / M_PI});
        }
        std::vector<AABB> polarBoxes(polar.size(), cube);
        const AABB circle = TotalOf(polar, polarBoxes);
        Check(Near(circle.Min.x, -55.0), "polar pattern min x = -55 mm");
        Check(Near(circle.Max.x, 55.0), "polar pattern max x = 55 mm");
    }

    // 4. Every transformed vertex of a rotated part lies inside the reported box,
    //    and a placed part's box moves with it.
    {
        std::vector<SZM::Geometry::Vector3> vertices{{-10, -5, -2.5}, {10, -5, -2.5},
                                                     {10, 5, -2.5},  {-10, 5, -2.5},
                                                     {-10, -5, 2.5}, {10, -5, 2.5},
                                                     {10, 5, 2.5},   {-10, 5, 2.5}};
        std::vector<Placement> placements = {{30, -20, 7, 0, 0, 30}};
        std::vector<AABB> boxes = {BoxAround(0, 0, 0, 20, 10, 5)};
        std::vector<std::vector<SZM::Geometry::Vector3>> vertexSets = {vertices};
        std::vector<SZM::Assembly::OccurrenceBounds> measured;
        const auto envelope =
            SZM::Assembly::MeasureOccurrences(placements, boxes, vertexSets, measured);
        Check(envelope.IsValid(), "assembly envelope is valid");
        Check(measured.size() == 1, "one occurrence measured");
        const auto& world = measured.front().WorldBounds;
        const auto tf = MakeRigidTransform(placements.front());
        bool contained = true;
        for (const auto& v : vertices) {
            const auto p = tf.Apply(v);
            contained = contained && p.x >= world.Min.x - 1e-9 && p.x <= world.Max.x + 1e-9 &&
                        p.y >= world.Min.y - 1e-9 && p.y <= world.Max.y + 1e-9 &&
                        p.z >= world.Min.z - 1e-9 && p.z <= world.Max.z + 1e-9;
        }
        Check(contained, "every transformed vertex lies inside the world box");
        Check(Near((world.Min.x + world.Max.x) / 2.0, 30.0, 1e-9), "world box follows X placement");
        Check(Near((world.Min.z + world.Max.z) / 2.0, 7.0, 1e-9), "world box follows Z placement");
    }

    if (g_failures) {
        std::cerr << "[018] FAILED with " << g_failures << " failed check(s)\n";
        return EXIT_FAILURE;
    }
    std::cout << "[018] all world-frame bounds checks passed\n";
    return EXIT_SUCCESS;
}
