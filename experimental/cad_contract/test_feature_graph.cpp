#include "FeatureGraph.hpp"

#include <cassert>
#include <cmath>
#include <iostream>
#include <limits>

using namespace SZM::CADContract;

static Feature makeFeature(const char* id, FeatureKind kind, std::vector<std::string> inputs = {}) {
    Feature f;
    f.id = id;
    f.kind = kind;
    f.inputs = std::move(inputs);
    return f;
}

int main() {
    FeatureGraph graph;
    graph.Add(makeFeature("sketch", FeatureKind::Sketch));
    auto extrusion = makeFeature("extrude", FeatureKind::Extrusion, {"sketch"});
    extrusion.parameters["length_mm"] = 12.0;
    graph.Add(extrusion);
    graph.Add(makeFeature("hole", FeatureKind::Hole, {"extrude"}));
    graph.Add(makeFeature("fillet", FeatureKind::Fillet, {"hole"}));

    assert(graph.Size() == 4);
    const auto order = graph.TopologicalOrder();
    assert(order.size() == 4);
    assert(order[0] == "sketch" && order[1] == "extrude");

    for (const auto& id : order) graph.MarkEvaluated(id, graph.Get(id).revision);
    assert(graph.IsEvaluationCurrent("fillet"));

    // A rendering surface cannot be promoted to an FEA volume mesh.
    const auto rev = graph.Get("fillet").revision;
    DerivedMeshStamp render{"fillet", rev, MeshPurpose::SurfaceRendering, false};
    assert(graph.IsMeshCurrent(render));
    assert(!graph.IsValidVolumeMeshForFEA(render));
    DerivedMeshStamp falseVolumeClaim{"fillet", rev, MeshPurpose::SurfaceRendering, true};
    assert(!graph.IsValidVolumeMeshForFEA(falseVolumeClaim));
    DerivedMeshStamp volume{"fillet", rev, MeshPurpose::VolumeFiniteElement, true};
    assert(graph.IsValidVolumeMeshForFEA(volume));

    // Stable feature IDs with revision-based downstream invalidation.
    graph.SetParameter("extrude", "length_mm", 20.0);
    assert(graph.Get("extrude").id == "extrude");
    assert(graph.Get("extrude").revision > 1);
    assert(!graph.IsEvaluationCurrent("extrude"));
    assert(!graph.IsEvaluationCurrent("fillet"));
    assert(!graph.IsMeshCurrent(render));
    assert(!graph.IsValidVolumeMeshForFEA(volume));
    for (const auto& id : order) graph.MarkEvaluated(id, graph.Get(id).revision);
    assert(graph.IsEvaluationCurrent("fillet"));

    // Topology refs retain an explicit owning feature and opaque persistent
    // topology token rather than storing a triangle/face array offset.
    Feature edgeFillet = makeFeature("edge_fillet", FeatureKind::Fillet, {"extrude"});
    edgeFillet.references.push_back({"extrude", TopologyKind::Edge, "edge:design-intent:outer-rim"});
    graph.Add(edgeFillet);
    const auto withReference = graph.TopologicalOrder();
    auto indexOf = [&](const char* id) {
        for (std::size_t i = 0; i < withReference.size(); ++i) if (withReference[i] == id) return i;
        return withReference.size();
    };
    assert(indexOf("extrude") < indexOf("edge_fillet"));

    bool rejectedMissingDependency = false;
    try { graph.Add(makeFeature("orphan", FeatureKind::Sweep, {"not-present"})); }
    catch (const std::invalid_argument&) { rejectedMissingDependency = true; }
    assert(rejectedMissingDependency);

    bool rejectedNaN = false;
    try { graph.SetParameter("extrude", "length_mm", std::numeric_limits<double>::quiet_NaN()); }
    catch (const std::invalid_argument&) { rejectedNaN = true; }
    assert(rejectedNaN);
    bool rejectedInfinity = false;
    try { graph.SetParameter("extrude", "length_mm", std::numeric_limits<double>::infinity()); }
    catch (const std::invalid_argument&) { rejectedInfinity = true; }
    assert(rejectedInfinity);

    std::cout << "CAD feature contract tests passed\n";
    return 0;
}
