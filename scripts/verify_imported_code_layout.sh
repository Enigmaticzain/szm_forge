#!/usr/bin/env bash
set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root_dir"

echo "[check] validating core C++ source placement ..."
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

echo "[check] validating the archived retired TypeScript import bundle ..."
python3 - <<'PY'
from pathlib import Path
import re

manifest = Path("docs/history/imported_code/retired-typescript-bundle.txt")
if not manifest.is_file():
    raise SystemExit(f"[error] missing archived import manifest: {manifest}")

entries = []
for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines():
    if not line.startswith("===== FILE: "):
        continue
    raw_path = line[len("===== FILE: "):-len(" =====")]
    path = raw_path.lstrip("/")
    parts = Path(path).parts
    if (not parts or ".." in parts
            or not re.fullmatch(r"module_[A-Za-z0-9_-]+", parts[0])):
        raise SystemExit("[error] retired TypeScript bundle contains a non-archival or unsafe path marker")
    entries.append(path)

if not entries:
    raise SystemExit("[error] retired TypeScript bundle contains no archived module markers")
print(f"[ok] preserved {len(entries)} retired module_* manifest entries; no active extraction is expected.")
PY

echo "[check] validating external aliases into tracked codes/ trees ..."
declare -A external_links=(
  ["external/babylon"]="../codes/Babylon.js-master"
  ["external/entt"]="../codes/entt-main"
  ["external/fastapi"]="../codes/fastapi-master"
  ["external/flecs"]="../codes/flecs-master"
  ["external/mayo"]="../codes/mayo-develop"
  ["external/platformio"]="../codes/platformio-core-develop"
  ["external/plotly"]="../codes/plotly.py-main"
  ["external/tensorflow"]="../codes/tensorflow-master"
  ["external/three.js"]="../codes/three.js-dev"
)

for link in "${!external_links[@]}"; do
  [[ -L "$link" ]] || { echo "[error] not a symlink: $link"; exit 1; }
  target="$(readlink "$link")"
  [[ "$target" == "${external_links[$link]}" ]] || {
    echo "[error] $link points to '$target' (unexpected target)"
    exit 1
  }
  [[ -d "$link" ]] || { echo "[error] $link target does not resolve to a directory"; exit 1; }
done

echo "[check] validating optional project aliases for codes/code 4..code 8 ..."
declare -A project_links=(
  ["external_projects/bullet3"]="../codes/code 4"
  ["external_projects/sofa"]="../codes/code 5"
  ["external_projects/simpylc"]="../codes/code 6"
  ["external_projects/freecad"]="../codes/code 7"
  ["external_projects/calculix_examples"]="../codes/code 8"
)

for link in "${!project_links[@]}"; do
  [[ -L "$link" ]] || { echo "[error] not a symlink: $link"; exit 1; }
  target="$(readlink "$link")"
  [[ "$target" == "${project_links[$link]}" ]] || {
    echo "[error] $link points to '$target' (unexpected target)"
    exit 1
  }
  [[ -d "$link" ]] || { echo "[error] $link target does not resolve to a directory"; exit 1; }
done

echo "[ok] active C++ paths, archived import manifest, and external source aliases are present."
