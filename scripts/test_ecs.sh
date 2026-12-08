#!/usr/bin/env bash
# Build and run the Plan 06 (EnTT ECS) test suites without CMake.
#
# The core suite only needs the EnTT headers and src/Scene, so it works in a
# minimal checkout. The bridge suite additionally needs httplib + nlohmann/json
# (present under build2/_deps after a CMake configure, or installed system-wide).
#
# Usage:
#   ./scripts/test_ecs.sh                 # core suite (+ bridge when deps exist)
#   ./scripts/test_ecs.sh --core-only     # skip the SimulationEngine bridge
#   CXX=clang++ ./scripts/test_ecs.sh
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

CXX="${CXX:-g++}"
OUT_DIR="${OUT_DIR:-build-ecs}"
mkdir -p "$OUT_DIR"

CORE_ONLY=0
for arg in "$@"; do
    case "$arg" in
        --core-only) CORE_ONLY=1 ;;
        *) echo "Unknown option: $arg" >&2; exit 2 ;;
    esac
done

# --- EnTT include dir -------------------------------------------------------
ENTT_INCLUDE=""
for candidate in \
    "$ROOT_DIR/external/entt/single_include" \
    "$ROOT_DIR/codes/entt-main/single_include" \
    "$ROOT_DIR/external/entt"; do
    if [ -f "$candidate/entt/entt.hpp" ]; then
        ENTT_INCLUDE="$candidate"
        break
    fi
done

if [ -z "$ENTT_INCLUDE" ]; then
    echo "error: EnTT headers not found (expected external/entt/single_include or codes/entt-main/single_include)" >&2
    exit 1
fi

echo "== EnTT headers: $ENTT_INCLUDE"

CXXFLAGS=(-std=c++20 -O2 -g -Wall -Wextra -Wpedantic -Isrc -I"$ENTT_INCLUDE")

# --- Core suite -------------------------------------------------------------
echo "== Building ECS core suite"
"$CXX" "${CXXFLAGS[@]}" \
    tests/ecs/test_ecs_core.cpp \
    src/Scene/Scene.cpp \
    src/Scene/SceneSystems.cpp \
    src/Scene/ComponentCatalog.cpp \
    -o "$OUT_DIR/ecs_core_test"

echo "== Running ECS core suite"
"$OUT_DIR/ecs_core_test"

# --- Bridge suite -----------------------------------------------------------
if [ "$CORE_ONLY" -eq 1 ]; then
    exit 0
fi

HTTPLIB_DIR=""
JSON_INCLUDE=""
for candidate in "$ROOT_DIR/build2/_deps/cpp_httplib-src" "$ROOT_DIR/build/_deps/cpp_httplib-src"; do
    if [ -f "$candidate/httplib.h" ]; then HTTPLIB_DIR="$candidate"; break; fi
done
for candidate in "$ROOT_DIR/build2/_deps/nlohmann_json-src/include" "$ROOT_DIR/build/_deps/nlohmann_json-src/include"; do
    if [ -f "$candidate/nlohmann/json.hpp" ]; then JSON_INCLUDE="$candidate"; break; fi
done

if [ -z "$HTTPLIB_DIR" ] || [ -z "$JSON_INCLUDE" ]; then
    echo "== Skipping bridge suite (httplib / nlohmann_json not found under build2/_deps)"
    exit 0
fi

echo "== Building SimulationEngine bridge suite"
"$CXX" "${CXXFLAGS[@]}" -I"$HTTPLIB_DIR" -I"$JSON_INCLUDE" \
    tests/ecs/test_ecs_bridge.cpp \
    src/Scene/Scene.cpp \
    src/Scene/SceneSystems.cpp \
    src/Scene/ComponentCatalog.cpp \
    src/Simulation/SimulationEngine.cpp \
    src/Simulation/Scheduler.cpp \
    src/Simulation/CouplingManager.cpp \
    src/Simulation/BridgeClient.cpp \
    src/Materials/MaterialDatabase.cpp \
    -pthread \
    -o "$OUT_DIR/ecs_bridge_test"

echo "== Running SimulationEngine bridge suite"
"$OUT_DIR/ecs_bridge_test"

# --- REST API suite ---------------------------------------------------------
echo "== Building ECS REST API suite"
"$CXX" "${CXXFLAGS[@]}" -I"$HTTPLIB_DIR" -I"$JSON_INCLUDE" \
    tests/ecs/test_ecs_api.cpp \
    src/Scene/Scene.cpp \
    src/Scene/SceneSystems.cpp \
    src/Scene/ComponentCatalog.cpp \
    src/Simulation/SimulationEngine.cpp \
    src/Simulation/Scheduler.cpp \
    src/Simulation/CouplingManager.cpp \
    src/Simulation/BridgeClient.cpp \
    src/Materials/MaterialDatabase.cpp \
    src/WebAPI/EcsApi.cpp \
    -pthread \
    -o "$OUT_DIR/ecs_api_test"

echo "== Running ECS REST API suite"
"$OUT_DIR/ecs_api_test"
