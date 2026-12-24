#!/usr/bin/env bash
# Linux headless replay after scripts/bootstrap_ci_env.sh. No desktop or devices.
set -eu
cd "$(dirname "$0")/../../.."
test -d build-ci-lightweight
cmake --build build-ci-lightweight --target test_fea_static_benchmark test_simulation_tet4_job --parallel 2
ctest --test-dir build-ci-lightweight --no-tests=error --output-on-failure -R '^test_(fea_static_benchmark|simulation_tet4_job)$'
out=$(mktemp -d build-ci-lightweight/native-audit.XXXXXXXX)
flags=(-std=c++20 -pthread -Isrc -Iexternal/entt/single_include -I.native-deps/json-3.11.3/include
       -I.native-deps/eigen-3.4.1 -DSZM_USE_ENTT=1 -ffunction-sections -fdata-sections -Wl,--gc-sections)
for source in src/Workshop3D/{AssemblyManager,PartLibrary,WorkshopSceneSync,WorkshopManager,CADImporter}.cpp; do
    g++ "${flags[@]}" -c "$source" -o "$out/$(basename "$source").o"
done
sim=build-ci-lightweight/src/Simulation/libSZM_Simulation_Module.a
g++ "${flags[@]}" tests/test_workshop_scene_sync.cpp "$out"/*.o "$sim" -o "$out/scene"
"$out/scene"
echo "test_workshop_scene_sync passed (direct link)"
libs=$(pkg-config --libs libbrotlidec libbrotlienc zlib openssl)
g++ "${flags[@]}" tests/core_engineering/native/workshop.cpp "$out"/*.o "$sim" \
    build-ci-lightweight/src/{Input/libAppCore_Input_Event_Bus,FEA/libSZM_FEA_Module,Materials/libSZM_Materials_Module,Knowledge/libSZM_Knowledge_Module}.a \
    $libs -o "$out/restart"
for mode in save reopen challenge; do
    "$out/restart" "$mode" "$out"
done
g++ "${flags[@]}" -DSZM_MOCK_VISION=1 -Isrc/AI/MockOpenCV -I.native-deps/cpp-httplib-0.14.3 \
    tests/core_engineering/native/probe.cpp src/DigitalTwin/SensorTelemetry.cpp \
    src/WebAPI/FastAPIBridge.cpp src/WebAPI/TableProjectService.cpp \
    "$out"/*.o "$sim" build-ci-lightweight/src/{Input/libAppCore_Input_Event_Bus,FEA/libSZM_FEA_Module,Materials/libSZM_Materials_Module,Knowledge/libSZM_Knowledge_Module}.a \
    $libs -o "$out/probe"
PYTHONPATH=.:tests/core_engineering python3 -B tests/core_engineering/native/exchange.py "$out"
