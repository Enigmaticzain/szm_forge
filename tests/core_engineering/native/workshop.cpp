// Each invocation is a new OS process. Only serialized application files cross the boundary.
#include "Workshop3D/WorkshopManager.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace fs = std::filesystem;
using namespace SZM;
using namespace SZM::Workshop3D;

static void require(bool ok, const char* reason) {
    if (!ok) throw std::runtime_error(reason);
}

static std::string read(const fs::path& path) {
    std::ifstream stream(path);
    require(stream.good(), "missing fixture");
    return {std::istreambuf_iterator<char>(stream), std::istreambuf_iterator<char>()};
}

static void write(const fs::path& path, const std::string& text) {
    std::ofstream stream(path);
    require(bool(stream << text), "cannot write fixture");
}

int main(int argc, char** argv) try {
    if (argc != 3) return 2;
    const fs::path dir(argv[2]);
    const std::string action(argv[1]);
    auto& engine = SimulationEngine::GetInstance();
    engine.Init();
    auto& app = WorkshopManager::GetInstance();
    app.Init((dir / "no-examples").string());
    const auto path = (dir / "workshop").string();
    if (action == "save") {
        auto part = app.GetPartLibrary().CreatePart("板");
        auto props = part->GetProperties();
        props.material = "MAT-AL-6061-T6";
        props.density = 2700;
        props.mass = 0.15712345f;
        props.description = "plate fixture";
        part->SetProperties(props);
        part->GetVertices() = {{0,0,0},{0.02,0,0},{0,0.01,0}};
        part->GetIndices() = {0,1,2};
        part->GetNormals() = {{0,0,1},{0,0,1},{0,0,1}};
        part->CalculateBounds();
        auto assembly = app.GetActiveAssembly();
        const auto a = app.AddPartToActiveAssembly(part->GetID(), {0,0,0}, "left");
        const auto b = app.AddPartToActiveAssembly(part->GetID(), {0.123456789012345,0,0}, "right");
        assembly->GetInstance(b)->SetScale({1,2,3});
        assembly->GetInstance(b)->SetVisible(false);
        assembly->AddConstraint(a, b, "fixed");
        const auto discarded = assembly->AddInstance(part);
        assembly->RemoveInstance(discarded);
        app.SetSelectedPart(part->GetID());
        app.SetSelectedInstance(b);
        app.UpdateVisualization("", Graphics::Heatmap::Mode::Temperature);
        require(app.SaveWorkshop(path), "save native project");
        const auto id = part->GetID();
        const auto owner = assembly->GetID();
        std::ofstream out(dir / "expected");
        out << id.high << ' ' << id.low << ' ' << owner.high << ' ' << owner.low << ' '
            << a << ' ' << b << ' ' << discarded;
    } else {
        UUID id{}, owner{};
        uint32_t a{}, b{}, discarded{};
        std::ifstream in(dir / "expected");
        require(bool(in >> id.high >> id.low >> owner.high >> owner.low >> a >> b >> discarded), "expected IDs");
        require(app.LoadWorkshop(path), "cold read");
        auto assembly = app.GetActiveAssembly();
        auto part = app.GetSelectedPart();
        auto instance = app.GetSelectedInstance();
        require(assembly && assembly->GetID() == owner && assembly->GetInstanceCount() == 2, "assembly ID");
        require(part && part->GetID() == id && app.GetPartLibrary().GetPartByName("板") == part, "part identity");
        require(instance && instance == assembly->GetInstance(b) && instance->GetPart() == part &&
                assembly->GetInstance(a) && assembly->GetInstance(a)->GetPart() == part, "shared occurrences");
        require(instance->GetPosition().x == 0.123456789012345 && instance->GetScale().z == 3 &&
                !instance->IsVisible() && app.GetVisualizationMode() == Graphics::Heatmap::Mode::Temperature, "state");
        require(part->GetMass() == 0.15712345f && part->GetProperties().density == 2700 &&
                part->GetProperties().material == "MAT-AL-6061-T6", "material");
        require(assembly->GetConstraints().size() == 1 &&
                assembly->GetConstraints()[0] == std::make_tuple(a,b,std::string("fixed")), "joint");
        const auto entity = app.GetSceneEntityForInstance(a);
        const auto& mesh = engine.GetScene()->GetComponent<SceneGraph::MeshComponent>(entity);
        require(mesh.vertices.at(1).x == 0.02 && mesh.indices.at(2) == 2 && mesh.normals.at(2).z == 1, "scene geometry");
        require(part->GetBBoxMax().x == 0.02, "restored bounds");

        if (action == "reopen") {
            require(app.SaveWorkshop(path), "second save");
        } else {
            require(action == "challenge", "unknown action");
            const fs::path root(path);
            auto failLoad = [&](const fs::path& file, const std::string& broken) {
                auto saved = read(file);
                write(file, broken);
                require(!app.LoadWorkshop(path), "corrupt file accepted");
                require(app.GetActiveAssembly() == assembly && app.GetSelectedPart() == part &&
                        app.GetSelectedInstance() == instance && app.GetSceneEntityForInstance(a) == entity,
                        "discarded live work on failed read");
                write(file, saved);
            };
            auto library = root / "parts/parts.tsv";
            const auto rows = read(library);
            auto first = rows.find('\n') + 1;
            failLoad(library, rows + rows.substr(first));
            failLoad(library, rows.substr(0,first) + "x" + rows.substr(first+1));
            failLoad(library, rows.substr(0,first));
            failLoad(library, rows.substr(0,rows.size()-3));
            auto state = root / "workshop.state";
            failLoad(state, read(state) + "selected_instance=9999\n");
            auto manifest = root / "assemblies/assemblies.tsv";
            auto text = read(manifest);
            auto pos = text.rfind('\t');
            auto begin = text.rfind('\t', pos-1)+1;
            auto file = manifest.parent_path() / text.substr(begin,pos-begin);
            const auto data = read(file);
            failLoad(file, data + "CONSTRAINT|1|55|fixed\n");
            failLoad(file, data + data.substr(data.find("INSTANCE|")));
            failLoad(file, data + "INSTANCE|nan|bad\n");
            failLoad(manifest, text + text.substr(text.find('\n')+1));
            // Legacy metadata-only TSV and pre-scale/visibility assembly.
            std::string legacy;
            for (auto start : {size_t(0), first}) {
                auto end = rows.rfind('\t',rows.find('\n',start));
                legacy += rows.substr(start,end-start) + '\n';
            }
            auto legacyPath = dir / "legacy";
            fs::create_directories(legacyPath);
            write(legacyPath / "parts.tsv", legacy);
            PartLibrary old;
            require(old.LoadLibrary(legacyPath.string()) && old.GetPart(id) &&
                    old.GetPart(id)->GetVertices().empty(), "legacy metadata");
            const auto header = data.substr(0,data.find('\n')+1);
            const auto partId = rows.substr(first,32);
            write(legacyPath / "old.asm", header + "INSTANCE|1|" + partId + "|plate|1|2|3|0|0|0\n");
            Workshop3D::Assembly copy("legacy");
            require(copy.LoadFromJSON((legacyPath / "old.asm").string(),old) &&
                    copy.GetInstance(1)->GetPosition().y == 2 && copy.GetInstance(1)->GetScale().z == 1, "legacy pose");
            part->GetIndices()[0] = 99;
            require(!app.SaveWorkshop(path) && read(library) == rows && read(file) == data, "invalid save replaced files");
            part->GetIndices()[0] = 0;
            require(app.SetupSimulation() == 2, "workshop material resolution");
            const auto* component = engine.GetComponent(app.GetSimulationComponentForInstance(a));
            require(component && component->materialId == "MAT-AL-6061-T6" &&
                    component->density == 2700 && component->yieldStrength == 276e6f, "catalog properties");
            auto props = part->GetProperties();
            props.material = "unknown steel grade";
            part->SetProperties(props);
            require(!app.RunSimulation(0.01f) && !app.SetupSimulation() &&
                    !app.GetSimulationComponentForInstance(a), "silent material substitution");
            require(assembly->AddInstance(part) > discarded, "recycled occurrence ID");

            // A second import with the same label must not evict a live part.
            auto& parts = app.GetPartLibrary();
            const auto other = parts.CreatePart("板");
            require(other && other != part && parts.GetPart(id) == part && !parts.GetPartByName("板"),
                    "part label overrode identity");
            require(!parts.RegisterPart(std::make_shared<Part>(*part)) && parts.GetPart(id) == part,
                    "conflicting UUID rebound");
            auto& assemblies = app.GetAssemblyManager();
            const auto second = app.CreateAssembly(assembly->GetName());
            require(!second.IsNull() && !assemblies.GetAssemblyByName(assembly->GetName()), "assembly label ambiguity");
            const auto names = (dir / "same-names").string();
            require(app.SaveWorkshop(names) && app.LoadWorkshop(names), "same labels must round trip");
            require(assemblies.GetAssembly(second) && assemblies.GetActiveAssembly()->GetID() == owner &&
                    parts.GetPart(other->GetID()) && app.GetSelectedInstance() &&
                    parts.GetPart(id) == app.GetSelectedInstance()->GetPart() &&
                    !parts.GetPartByName("板"), "duplicate labels changed identity");
            auto renamed = parts.GetPart(other->GetID())->GetProperties();
            renamed.name = "spare";
            parts.GetPart(other->GetID())->SetProperties(renamed);
            assemblies.GetAssembly(second)->SetName("spare assembly");
            require(parts.GetPartByName("板") == parts.GetPart(id) &&
                    parts.GetPartByName("spare") == parts.GetPart(other->GetID()) &&
                    assemblies.GetAssemblyByName("spare assembly") == assemblies.GetAssembly(second) &&
                    app.SaveWorkshop(names), "renamed label kept a stale index");
        }
    }
    app.Shutdown();
    engine.Shutdown();
    std::cout << "WorkshopManager " << action << " passed\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << "Workshop failure: " << e.what() << '\n';
    return 1;
}
