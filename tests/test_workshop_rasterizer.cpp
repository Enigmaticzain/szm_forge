#include "Workshop3D/WorkshopRasterizer.hpp"
#include <stdexcept>

static void check(bool value) { if (!value) throw std::runtime_error("rasterizer test failed"); }
int main() {
    using Raster = SZM::Workshop3D::WorkshopRasterizer;
    constexpr uint32_t red = 0xff0000ff, blue = 0xffff0000;
    Raster raster(32, 32);
    // The second triangle crosses the first: neither a single depth order nor
    // a painter's average-depth sort can draw this overlap correctly.
    raster.DrawTriangle({2,2,2}, {30,2,8}, {2,30,8}, red);
    raster.DrawTriangle({2,2,5}, {30,2,5}, {2,30,5}, blue);
    check(raster.ColorAt(3,3) == red);
    check(raster.ColorAt(24,3) == blue);
    check(raster.ColorAt(31,31) == 0);
    Raster reversed(32,32);
    reversed.DrawTriangle({2,30,5}, {30,2,5}, {2,2,5}, blue);
    reversed.DrawTriangle({2,30,8}, {30,2,8}, {2,2,2}, red);
    for (int y=0; y<32; ++y) for (int x=0; x<32; ++x)
        check(reversed.ColorAt(x,y) == raster.ColorAt(x,y));
    // Triangles completely outside the viewport must not write or overflow.
    reversed.DrawTriangle({-1e30,-1e30,1}, {-1e30,-5,1}, {-5,-1e30,1}, red);
}
