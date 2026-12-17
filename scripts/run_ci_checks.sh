#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="${SZM_CI_BUILD_DIR:-$ROOT_DIR/build-ci-lightweight}"

echo "[1/5] Building and testing the lightweight C++ demo"
cmake -S "$ROOT_DIR" -B "$BUILD_DIR" -DCMAKE_BUILD_TYPE=Release -DSZM_BUILD_FULL_DESKTOP=OFF
cmake --build "$BUILD_DIR" --parallel "${SZM_BUILD_JOBS:-2}"
ctest --test-dir "$BUILD_DIR" --output-on-failure

echo "[2/5] Running backend integration tests"
npm --prefix "$ROOT_DIR/webui/backend" test -- --runInBand

echo "[3/5] Building the web dashboard"
npm --prefix "$ROOT_DIR/webui" run build

echo "[4/5] Running standard-parts catalogue contract (assignment 011)"
# Validates that every advertised catalogue option builds through the real CAD
# service. Needs the same Python dependencies the CAD service itself uses.
if python3 -c "import fastapi, trimesh, shapely, manifold3d" >/dev/null 2>&1; then
  PYTHONPATH="$ROOT_DIR" python3 -m pytest "$ROOT_DIR/tests/test_cad_catalog_contract.py" -q --tb=short
  npm --prefix "$ROOT_DIR/webui" run --silent test:catalog
else
  echo "::error::CAD service dependencies missing; catalogue contract cannot run" >&2
  exit 1
fi

echo "[5/5] Integration checks completed"
