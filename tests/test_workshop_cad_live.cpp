// End-to-end smoke test against a running bridge and a 10 mm block with a through hole.
#include "Workshop3D/CADImporter.hpp"
#include "Workshop3D/WorkshopSceneSync.hpp"
#include "Workshop3D/WorkshopMeshRender.hpp"
#include <cmath>
#include <iostream>

int main(int argc, char** argv) {
    if (argc != 2) { std::cerr << "Usage: test_workshop_cad_live drilled_block.step\n"; return 2; }
    auto part = SZM::Workshop3D::CADImporter::ImportSTEP(argv[1]);
    if (!part || part->GetIndices().empty() || std::abs(part->GetBBoxMax().x - part->GetBBoxMin().x - 0.01) > 1e-6) {
        std::cerr << "CAD import did not produce the expected 10 mm mesh\n"; return 1;
    }
    SZM::SceneGraph::Scene scene;
    SZM::Workshop3D::WorkshopSceneSync sync;
    auto assembly = std::make_shared<SZM::Workshop3D::Assembly>("test");
    auto id = assembly->AddInstance(part);
    sync.Sync(scene, assembly);
    auto entity = sync.EntityFor(id);
    if (!scene.GetRegistry().valid(entity)) return 1;
    const auto& mesh = scene.GetComponent<SZM::SceneGraph::MeshComponent>(entity);
    if (mesh.vertices.size() != part->GetVertices().size() || mesh.indices != part->GetIndices()) return 1;
    if (mesh.indices.size() <= 36) { std::cerr << "Expected complex geometry, not a box\n"; return 1; }
    SZM::Workshop3D::WorkshopRasterizer raster(200, 200);
    const auto& transform = scene.GetComponent<SZM::SceneGraph::TransformComponent>(entity);
    SZM::Workshop3D::WorkshopMeshCamera camera{{0,0,0}, 0, 0, 70000, 100, 100};
    SZM::Workshop3D::RasterizeSceneMesh(raster, mesh, transform, camera, 0xffffffff, 0, 8, 16, 24);
    if (raster.ColorAt(100,100) != 0 || raster.ColorAt(140,100) == 0) {
        std::cerr << "Rasterized geometry does not show the through hole\n"; return 1;
    }
    std::cout << "Imported and rasterized " << mesh.indices.size() / 3 << " triangles with visible through hole\n";
    sync.Clear(scene);
}
