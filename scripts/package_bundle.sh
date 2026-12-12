#!/usr/bin/env bash
# Package the built SZM Forge full application (Desktop + WebUI + AI + CAD)
# into a compact, self-contained tarball (~15 MB) ready to run on Linux x86_64.

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="${PROJECT_ROOT}/build-final"
OUTPUT_DIR="${PROJECT_ROOT}/dist"
ARCHIVE_NAME="szm-forge-linux-x86_64.tar.gz"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build-dir)
      BUILD_DIR="$2"
      shift 2
      ;;
    --output-dir)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --name)
      ARCHIVE_NAME="$2"
      shift 2
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

# Resolve relative paths against PROJECT_ROOT
[[ "$BUILD_DIR" != /* ]] && BUILD_DIR="${PROJECT_ROOT}/${BUILD_DIR}"
[[ "$OUTPUT_DIR" != /* ]] && OUTPUT_DIR="${PROJECT_ROOT}/${OUTPUT_DIR}"

BINARY="${BUILD_DIR}/SZM_Forge"
if [[ ! -x "$BINARY" ]]; then
  echo "Error: compiled binary not found at $BINARY" >&2
  exit 1
fi

# The desktop UI must be the bundle CMake built for *this* binary
# (<build>/ui with its build-info.json), never a committed or stale dist.
for req in "${PROJECT_ROOT}/webui/dist/index.html" "${BUILD_DIR}/ui/index.html" "${BUILD_DIR}/ui/build-info.json"; do
  if [[ ! -f "$req" ]]; then
    echo "Error: missing built frontend artifact: $req" >&2
    exit 1
  fi
done

STAGE_PARENT="$(mktemp -d)"
trap 'rm -rf "$STAGE_PARENT"' EXIT

BUNDLE_DIR="${STAGE_PARENT}/szm-forge"
mkdir -p "$BUNDLE_DIR"
mkdir -p "$OUTPUT_DIR"

echo "==> Staging SZM Forge bundle..."
cp "$BINARY" "${BUNDLE_DIR}/SZM_Forge"
chmod +x "${BUNDLE_DIR}/SZM_Forge"

# Built React frontends. The desktop UI sits next to the executable (ui/),
# which is where SZM_Forge looks first; the dashboard keeps its own dist.
mkdir -p "${BUNDLE_DIR}/webui/dist" "${BUNDLE_DIR}/ui"
cp -a "${PROJECT_ROOT}/webui/dist/." "${BUNDLE_DIR}/webui/dist/"
cp -a "${BUILD_DIR}/ui/." "${BUNDLE_DIR}/ui/"

# Engineering knowledge base read by the desktop API (resolved next to the
# executable, so the bundle works from any working directory).
mkdir -p "${BUNDLE_DIR}/data"
cp -a "${PROJECT_ROOT}/data/knowledge" "${BUNDLE_DIR}/data/knowledge"

# Node.js integration backend (production dependencies only)
mkdir -p "${BUNDLE_DIR}/webui/backend"
cp "${PROJECT_ROOT}/webui/backend/server.js" "${BUNDLE_DIR}/webui/backend/"
cp "${PROJECT_ROOT}/webui/backend/package.json" "${BUNDLE_DIR}/webui/backend/"
if [[ -f "${PROJECT_ROOT}/webui/backend/package-lock.json" ]]; then
  cp "${PROJECT_ROOT}/webui/backend/package-lock.json" "${BUNDLE_DIR}/webui/backend/"
fi
(
  cd "${BUNDLE_DIR}/webui/backend"
  if [[ -f package-lock.json ]]; then
    npm ci --omit=dev --ignore-scripts >/dev/null
  else
    npm install --omit=dev --ignore-scripts >/dev/null
  fi
)

# Python CAD & AI services (excluding caches, tests, generated outputs)
mkdir -p "${BUNDLE_DIR}/cad_service" "${BUNDLE_DIR}/ai_service"
cp -a "${PROJECT_ROOT}/cad_service/." "${BUNDLE_DIR}/cad_service/"
rsync -a \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  --exclude '.pytest_cache' \
  --exclude '.ruff_cache' \
  --exclude 'geometry_output' \
  --exclude 'evidence' \
  --exclude 'tests' \
  "${PROJECT_ROOT}/ai_service/" "${BUNDLE_DIR}/ai_service/"

# Runtime assets & config
if [[ -d "${PROJECT_ROOT}/assets" ]]; then
  cp -a "${PROJECT_ROOT}/assets" "${BUNDLE_DIR}/assets"
fi
if [[ -d "${PROJECT_ROOT}/config" ]]; then
  cp -a "${PROJECT_ROOT}/config" "${BUNDLE_DIR}/config"
fi

# Launcher: Desktop App
cat > "${BUNDLE_DIR}/run-desktop.sh" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
exec ./SZM_Forge "$@"
EOF
chmod +x "${BUNDLE_DIR}/run-desktop.sh"

# Launcher: Full Web Stack (CAD Kernel + AI Service + Unified Web Server)
cat > "${BUNDLE_DIR}/run-web.sh" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

VENV_DIR="${ROOT}/.venv"
PYTHON_BIN=""
for candidate in python3.12 python3.13 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v "$candidate")"
    break
  fi
done

if [[ -z "$PYTHON_BIN" ]]; then
  echo "Error: Python 3 is required for ai_service and cad_service." >&2
  exit 1
fi
if ! command -v node >/dev/null 2>&1; then
  echo "Error: Node.js is required for webui/backend/server.js." >&2
  exit 1
fi

if [[ ! -x "${VENV_DIR}/bin/uvicorn" ]]; then
  echo "==> First-run Python environment setup in ${VENV_DIR}..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
  "${VENV_DIR}/bin/pip" install --upgrade pip >/dev/null
  "${VENV_DIR}/bin/pip" install \
    fastapi uvicorn pydantic python-multipart \
    numpy scipy networkx trimesh shapely manifold3d
fi

if [[ "${1:-}" == "--install-only" ]]; then
  echo "Python environment ready at ${VENV_DIR}"
  exit 0
fi

PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

CAD_PORT="${CAD_PORT:-8010}"
AI_PORT="${AI_PORT:-8001}"
WEB_PORT="${PORT:-8000}"

echo "==> Starting CAD Kernel on :${CAD_PORT}..."
PYTHONPATH="${ROOT}:${ROOT}/ai_service" "${VENV_DIR}/bin/uvicorn" cad_service.main:app --host 0.0.0.0 --port "$CAD_PORT" &
PIDS+=($!)

echo "==> Starting AI Service on :${AI_PORT}..."
(
  cd "${ROOT}/ai_service"
  exec "${VENV_DIR}/bin/uvicorn" main:app --host 0.0.0.0 --port "$AI_PORT"
) &
PIDS+=($!)

echo "==> Starting Unified Web Backend on :${WEB_PORT}..."
echo "    Dashboard:   http://localhost:${WEB_PORT}/"
echo "    3D Workshop: http://localhost:${WEB_PORT}/workshop3d/"
PORT="$WEB_PORT" \
AI_SERVICE_URL="http://127.0.0.1:${AI_PORT}" \
CAD_SERVICE_URL="http://127.0.0.1:${CAD_PORT}" \
node "${ROOT}/webui/backend/server.js" &
PIDS+=($!)

wait -n "${PIDS[@]}"
EOF
chmod +x "${BUNDLE_DIR}/run-web.sh"

# Quick README inside bundle
cat > "${BUNDLE_DIR}/README.txt" << 'EOF'
SZM Forge — Prebuilt Full Application Bundle
=============================================

1. Desktop Application (ImGui + OpenGL + WebView):
     ./run-desktop.sh

2. Full Web Platform (Dashboard + 3D Workshop + AI Service + CAD Kernel):
     ./run-web.sh
   Then open:
     http://localhost:8000/            (Industrial Intelligence Platform)
     http://localhost:8000/workshop3d/ (Workshop 3D Studio)

   Requirements for web mode: Node.js (>=18) and Python 3 (first run installs
   FastAPI/CAD Python packages into local .venv/).
EOF

# Identity of what is being shipped: native commit, UI manifest and checksums.
(
  cd "$BUNDLE_DIR"
  {
    echo "source_git_sha=$(git -C "$PROJECT_ROOT" rev-parse HEAD 2>/dev/null || echo unknown)"
    echo "source_dirty=$([[ -n "$(git -C "$PROJECT_ROOT" status --porcelain --untracked-files=no 2>/dev/null)" ]] && echo 1 || echo 0)"
    echo "packaged_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } > BUILD-IDENTITY.txt
  sha256sum SZM_Forge ui/index.html ui/build-info.json > SHA256SUMS
)

OUT_ARCHIVE="${OUTPUT_DIR}/${ARCHIVE_NAME}"
tar -C "$STAGE_PARENT" -czf "$OUT_ARCHIVE" "szm-forge"
sha256sum "$OUT_ARCHIVE" > "${OUT_ARCHIVE}.sha256"

echo "==> Bundle created: ${OUT_ARCHIVE}"
ls -lh "$OUT_ARCHIVE" "${OUT_ARCHIVE}.sha256"
