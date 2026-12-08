#!/usr/bin/env bash
# Build and run the actual ImGui import/viewport panels without a window.
# Requires Linux, a running bridge on 8003 and a STEP block with a through hole.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "$#" -ne 1 ]; then echo "Usage: $0 /absolute/path/to/drilled_block.step" >&2; exit 2; fi
IMGUI_DIR=${IMGUI_DIR:-external/imgui}
ENTT_INCLUDE_DIR=${ENTT_INCLUDE_DIR:-external/entt/single_include}
HTTPLIB_INCLUDE_DIR=${HTTPLIB_INCLUDE_DIR:-/usr/include}
JSON_INCLUDE_DIR=${JSON_INCLUDE_DIR:-/usr/include}
for f in "$IMGUI_DIR/imgui.cpp" "$ENTT_INCLUDE_DIR/entt/entt.hpp" "$HTTPLIB_INCLUDE_DIR/httplib.h" "$JSON_INCLUDE_DIR/nlohmann/json.hpp"; do
    if [ ! -f "$f" ]; then echo "Missing $f; set IMGUI_DIR, ENTT_INCLUDE_DIR, HTTPLIB_INCLUDE_DIR and JSON_INCLUDE_DIR as needed." >&2; exit 1; fi
done
mkdir -p build/cad-headless-test
"${CXX:-c++}" -std=c++20 -O0 -ffunction-sections -fdata-sections -pthread -DIMGUI_ENABLE_TEST_ENGINE \
    -I src -I "$ENTT_INCLUDE_DIR" -I "$IMGUI_DIR" -I "$HTTPLIB_INCLUDE_DIR" -I "$JSON_INCLUDE_DIR" \
    tests/test_workshop_ui_live.cpp src/Workshop3D/WorkshopPanels.cpp src/Workshop3D/WorkshopManager.cpp \
    src/Workshop3D/CADImporter.cpp src/Workshop3D/WorkshopSceneSync.cpp src/Workshop3D/PartLibrary.cpp \
    src/Workshop3D/AssemblyManager.cpp src/CAD/CADIntegration.cpp src/Scene/Scene.cpp \
    src/Simulation/SimulationEngine.cpp src/Simulation/Scheduler.cpp src/Simulation/CouplingManager.cpp \
    src/Materials/MaterialDatabase.cpp src/FEA/CalculiXPipeline.cpp src/UI/UITooltipHelper.cpp \
    "$IMGUI_DIR/imgui.cpp" "$IMGUI_DIR/imgui_draw.cpp" "$IMGUI_DIR/imgui_widgets.cpp" "$IMGUI_DIR/imgui_tables.cpp" \
    -Wl,--gc-sections -o build/cad-headless-test/workshop_ui_live
build/cad-headless-test/workshop_ui_live "$1"
