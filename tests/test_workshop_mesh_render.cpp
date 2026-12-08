#include "Workshop3D/WorkshopMeshRender.hpp"
#include <stdexcept>

static void check(bool value) { if (!value) throw std::runtime_error("mesh render test failed"); }
static bool anyPixel(const SZM::Workshop3D::WorkshopRasterizer& raster) {
    for (int y=0; y<raster.Height(); ++y)
        for (int x=0; x<raster.Width(); ++x)
            if (raster.ColorAt(x,y)) return true;
    return false;
}
int main() {
    using namespace SZM;
    using namespace SZM::Workshop3D;
    WorkshopMeshCamera camera{{0,0,0}, 0, 0, 120, 32, 32};
    SceneGraph::MeshComponent mesh;
    mesh.vertices = {{-1,-1,0}, {1,-1,0}, {0,1,0}};
    mesh.indices = {0,1,2};
    SceneGraph::TransformComponent transform;
    WorkshopRasterizer initial(64,64);
    RasterizeSceneMesh(initial, mesh, transform, camera, 0xffffffff, 0,8,16,24);
    check(initial.ColorAt(32,32) != 0 && initial.ColorAt(60,32) == 0);
    transform.position = {1,0,0};
    WorkshopRasterizer moved(64,64);
    RasterizeSceneMesh(moved, mesh, transform, camera, 0xffffffff, 0,8,16,24);
    check(moved.ColorAt(52,32) != 0 && moved.ColorAt(20,32) == 0);
    transform.position = {0,0,-6}; // entirely behind the near plane
    WorkshopRasterizer behind(64,64);
    RasterizeSceneMesh(behind, mesh, transform, camera, 0xffffffff, 0,8,16,24);
    check(!anyPixel(behind));
    transform.position = {0,0,0};
    mesh.vertices = {{-0.3,-0.3,-6}, {0.5,-0.5,-4}, {0,0.5,-4}};
    WorkshopRasterizer crossing(64,64);
    RasterizeSceneMesh(crossing, mesh, transform, camera, 0xffffffff, 0,8,16,24);
    check(anyPixel(crossing));
    mesh.indices = {0,1,999};
    WorkshopRasterizer invalid(64,64);
    RasterizeSceneMesh(invalid, mesh, transform, camera, 0xffffffff, 0,8,16,24);
    check(!anyPixel(invalid));
}
