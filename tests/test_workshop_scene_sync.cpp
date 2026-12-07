#include "Workshop3D/WorkshopSceneSync.hpp"
#include <stdexcept>

static void check(bool value) { if (!value) throw std::runtime_error("workshop scene sync failed"); }

int main() {
    using namespace SZM;
    SceneGraph::Scene scene;
    Workshop3D::WorkshopSceneSync sync;
    auto unrelated = scene.CreateEntity("unrelated");
    auto part = std::make_shared<Workshop3D::Part>("triangle");
    part->GetVertices() = {{0,0,0}, {0.01,0,0}, {0,0.01,0}};
    part->GetNormals() = {{0,0,1}, {0,0,1}, {0,0,1}};
    part->GetIndices() = {0,1,2};
    auto assembly = std::make_shared<Workshop3D::Assembly>("assembly");
    auto id = assembly->AddInstance(part);
    auto instance = assembly->GetInstance(id);
    instance->SetTransform({1,2,3}, {0,90,0});
    instance->SetScale({2,3,4});
    sync.Sync(scene, assembly);
    auto entity = sync.EntityFor(id);
    check(scene.GetRegistry().valid(entity));
    const auto& mesh = scene.GetComponent<SceneGraph::MeshComponent>(entity);
    check(mesh.vertices.size() == 3 && mesh.vertices[1].x == 0.01 && mesh.indices[2] == 2);
    auto& transform = scene.GetComponent<SceneGraph::TransformComponent>(entity);
    check(transform.position.x == 1 && transform.rotation.y == 90 && transform.scale.z == 4);
    instance->SetTransform({4,5,6});
    sync.Sync(scene, assembly);
    check(sync.EntityFor(id) == entity && scene.GetComponent<SceneGraph::TransformComponent>(entity).position.x == 4);
    assembly->RemoveInstance(id);
    sync.Sync(scene, assembly);
    check(!scene.GetRegistry().valid(entity) && sync.EntityFor(id) == SceneGraph::NullEntity);
    auto second = std::make_shared<Workshop3D::Assembly>("second");
    auto id2 = second->AddInstance(part);
    sync.Sync(scene, second);
    entity = sync.EntityFor(id2);
    check(scene.GetRegistry().valid(entity));
    sync.Clear(scene);
    check(!scene.GetRegistry().valid(entity) && scene.GetRegistry().valid(unrelated));
}
