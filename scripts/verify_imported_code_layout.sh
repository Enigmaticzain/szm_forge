#!/usr/bin/env bash
set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root_dir"

echo "[check] validating core placement from code/code2 ..."
required_cpp_paths=(
  "src/Core/Application.hpp"
  "src/Input/InputManager.cpp"
  "src/Graphics/GraphicsContext.hpp"
  "src/UI/UIManager.cpp"
  "src/Data/SceneGraph.hpp"
  "src/Math/ConstraintSolver.cpp"
  "src/Geometry/SolidBody.cpp"
  "src/Materials/MaterialDatabase.cpp"
  "src/Assembly/KinematicSolver.cpp"
  "src/Physics/CollisionDetection.cpp"
  "src/FEA/LinearSolver.cpp"
)

for path in "${required_cpp_paths[@]}"; do
  [[ -f "$path" ]] || { echo "[error] missing: $path"; exit 1; }
done

echo "[check] historical TypeScript prototypes retired; not part of the active build"

echo "[check] validating external project links for code4..code8 ..."
declare -A links=(
  ["external_projects/bullet3"]="code 4"
  ["external_projects/sofa"]="code 5"
  ["external_projects/simpylc"]="code 6"
  ["external_projects/freecad"]="code 7"
  ["external_projects/calculix_examples"]="code 8"
)

for link in "${!links[@]}"; do
  [[ -L "$link" ]] || { echo "[error] not a symlink: $link"; exit 1; }
  [[ -d "$link" ]] || { echo "[error] broken link: $link"; exit 1; }
  target="$(readlink "$link")"
  [[ "$target" == "../codes/${links[$link]}" ]] || {
    echo "[error] $link points to '$target' (expected '../codes/${links[$link]}')"
    exit 1
  }
done


echo "[check] validating vendored dependency aliases ..."
declare -A vendor_links=(
  ["external/babylon"]="Babylon.js-master"
  ["external/entt"]="entt-main"
  ["external/fastapi"]="fastapi-master"
  ["external/flecs"]="flecs-master"
  ["external/mayo"]="mayo-develop"
  ["external/platformio"]="platformio-core-develop"
  ["external/plotly"]="plotly.py-main"
  ["external/tensorflow"]="tensorflow-master"
  ["external/three.js"]="three.js-dev"
)
for link in "${!vendor_links[@]}"; do
  [[ -L "$link" && -d "$link" ]] || { echo "[error] broken vendor alias: $link"; exit 1; }
  [[ "$(readlink "$link")" == "../codes/${vendor_links[$link]}" ]] || {
    echo "[error] unexpected vendor alias target: $link"; exit 1;
  }
done

echo "[ok] imported code layout is valid."
