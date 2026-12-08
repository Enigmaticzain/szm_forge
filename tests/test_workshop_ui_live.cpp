// Linux headless ImGui integration test. See scripts/test_cad_ui_headless.sh.
// It drives the real Workshop Library input/button against a running bridge.
#include "Workshop3D/WorkshopPanels.hpp"
#include "Workshop3D/WorkshopMeshRender.hpp"
#include <imgui_internal.h>
#include <iostream>
#include <stdexcept>
#include <unordered_map>

static std::unordered_map<ImGuiID, ImRect> rects;
static std::unordered_map<std::string, ImGuiID> labels;
void ImGuiTestEngineHook_ItemAdd(ImGuiContext*, ImGuiID id, const ImRect& rect, const ImGuiLastItemData*) { rects[id] = rect; }
void ImGuiTestEngineHook_ItemInfo(ImGuiContext*, ImGuiID id, const char* label, ImGuiItemStatusFlags) { if (label) labels[label] = id; }
void ImGuiTestEngineHook_Log(ImGuiContext*, const char*, ...) {}
static void check(bool value, const char* message) { if (!value) throw std::runtime_error(message); }

int main(int argc, char** argv) {
    if (argc != 2) { std::cerr << "Usage: test_workshop_ui_live drilled_block.step\n"; return 2; }
    ImGui::CreateContext();
    auto& io = ImGui::GetIO();
    io.DisplaySize = {1000, 800};
    io.DeltaTime = 1.0f / 60.0f;
    io.IniFilename = nullptr;
    unsigned char* pixels; int width, height;
    io.Fonts->GetTexDataAsRGBA32(&pixels, &width, &height);
    GImGui->TestEngineHookItems = true;
    auto& manager = SZM::Workshop3D::WorkshopManager::GetInstance();
    manager.Init("/no-code8-test-directory");
    try {
        SZM::Workshop3D::PartLibraryPanel library;
        SZM::Workshop3D::WorkshopViewportPanel viewport;
        auto frame = [&](SZM::IPanel& panel) {
            ImGui::NewFrame();
            ImGui::SetNextWindowPos({0,0}, ImGuiCond_Always);
            ImGui::SetNextWindowSize({700,700}, ImGuiCond_Always);
            panel.Draw();
            ImGui::Render();
            return ImGui::GetDrawData()->TotalVtxCount;
        };
        const int emptyVertices = frame(viewport);
        frame(library);
        auto click = [&](const char* text) {
            check(labels.count(text) && rects.count(labels.at(text)), "UI control not found");
            const auto p = rects.at(labels.at(text)).GetCenter();
            io.AddMousePosEvent(p.x, p.y);
            io.AddMouseButtonEvent(0, true); frame(library);
            io.AddMouseButtonEvent(0, false); frame(library);
        };
        click("Import Path");
        io.AddInputCharactersUTF8(argv[1]);
        frame(library);
        click("Import External Part");
        auto assembly = manager.GetActiveAssembly();
        check(assembly && assembly->GetInstanceCount() == 1, "UI import did not add an instance");
        auto instance = manager.GetSelectedInstance();
        check(instance && instance->GetPart()->GetIndices().size() > 36, "imported mesh is not the drilled part");
        auto* scene = SZM::SimulationEngine::GetInstance().GetScene();
        auto entity = manager.GetSceneEntityForInstance(manager.GetSelectedInstanceId());
        check(scene && scene->GetRegistry().valid(entity), "imported ECS entity missing");
        const auto& mesh = scene->GetComponent<SZM::SceneGraph::MeshComponent>(entity);
        check(mesh.indices == instance->GetPart()->GetIndices(), "ECS mesh does not match import");
        const int filledVertices = frame(viewport);
        check(filledVertices > emptyVertices + 500, "viewport did not draw imported mesh spans");
        std::cout << "UI import and viewport draw passed: " << mesh.indices.size()/3
                  << " triangles, " << filledVertices << " ImGui vertices\n";
        manager.Shutdown();
        ImGui::DestroyContext();
        return 0;
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        manager.Shutdown();
        ImGui::DestroyContext();
        return 1;
    }
}
