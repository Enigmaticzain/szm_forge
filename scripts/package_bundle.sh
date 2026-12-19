#!/usr/bin/env bash
# Package the full Linux app from build-tree artifacts and a Git-tracked runtime allowlist.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="${PROJECT_ROOT}/build-final"
DASHBOARD_DIR=""
OUTPUT_DIR="${PROJECT_ROOT}/dist"
ARCHIVE_NAME="szm-forge-linux-x86_64.tar.gz"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build-dir) BUILD_DIR="$2"; shift 2 ;;
    --dashboard-dir) DASHBOARD_DIR="$2"; shift 2 ;;
    --output-dir) OUTPUT_DIR="$2"; shift 2 ;;
    --name) ARCHIVE_NAME="$2"; shift 2 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

resolve_from_root() {
  case "$1" in
    /*) printf '%s\n' "$1" ;;
    *) printf '%s/%s\n' "$PROJECT_ROOT" "$1" ;;
  esac
}
BUILD_DIR="$(resolve_from_root "$BUILD_DIR")"
OUTPUT_DIR="$(resolve_from_root "$OUTPUT_DIR")"
if [[ -z "$DASHBOARD_DIR" ]]; then
  DASHBOARD_DIR="$BUILD_DIR/webui"
else
  DASHBOARD_DIR="$(resolve_from_root "$DASHBOARD_DIR")"
fi

if [[ "$ARCHIVE_NAME" == */* || -z "$ARCHIVE_NAME" ]]; then
  echo "Error: --name must be a filename, not a path." >&2
  exit 2
fi
BINARY="${BUILD_DIR}/SZM_Forge"
UI_DIR="${BUILD_DIR}/ui"
OUT_ARCHIVE="${OUTPUT_DIR}/${ARCHIVE_NAME}"
OUT_CHECKSUM="${OUT_ARCHIVE}.sha256"

if [[ ! -x "$BINARY" ]]; then
  echo "Error: compiled binary not found at $BINARY" >&2
  exit 1
fi
for required in "$UI_DIR/index.html" "$UI_DIR/build-info.json" "$DASHBOARD_DIR/index.html"; do
  if [[ ! -f "$required" ]]; then
    echo "Error: missing build-tree frontend artifact: $required" >&2
    exit 1
  fi
done
case "$DASHBOARD_DIR/" in
  "$BUILD_DIR/"*) ;;
  *) echo "Error: dashboard must be built under the selected build directory, not from tracked webui/dist." >&2; exit 1 ;;
esac

if ! git -C "$PROJECT_ROOT" rev-parse --verify HEAD >/dev/null 2>&1; then
  echo "Error: packaging requires a Git checkout." >&2
  exit 1
fi
source_sha="$(git -C "$PROJECT_ROOT" rev-parse HEAD)"
source_status="$(git -C "$PROJECT_ROOT" status --porcelain --untracked-files=all)"
if [[ -n "$source_status" ]]; then
  echo "Error: refusing to package a dirty source tree; commit or resolve these paths first:" >&2
  printf '%s\n' "$source_status" >&2
  exit 1
fi

# Verify the UI manifest against the actual build bytes and the exact source SHA.
python3 - "$UI_DIR/index.html" "$UI_DIR/build-info.json" "$source_sha" <<'PY'
import hashlib, json, sys
index_path, manifest_path, source_sha = sys.argv[1:]
with open(index_path, 'rb') as f:
    actual = hashlib.sha256(f.read()).hexdigest()
with open(manifest_path, encoding='utf-8') as f:
    manifest = json.load(f)
if manifest.get('git_sha') != source_sha:
    raise SystemExit(f"Desktop UI commit {manifest.get('git_sha')!r} != source {source_sha!r}")
if manifest.get('dirty') is not False:
    raise SystemExit(f"Desktop UI was built dirty: {manifest.get('dirty')!r}")
if manifest.get('index_html_sha256') != actual:
    raise SystemExit('Desktop UI build-info.json does not match the built index.html bytes')
PY

mkdir -p "$OUTPUT_DIR"
if [[ -e "$OUT_ARCHIVE" || -e "$OUT_CHECKSUM" ]]; then
  echo "Error: refusing to overwrite existing package artifact(s): $OUT_ARCHIVE" >&2
  exit 1
fi

STAGE_PARENT="$(mktemp -d "${TMPDIR:-/tmp}/szm-forge-package.XXXXXX")"
trap 'rm -rf -- "$STAGE_PARENT"' EXIT
BUNDLE_DIR="${STAGE_PARENT}/szm-forge"
mkdir -p "$BUNDLE_DIR"

printf '==> Staging bundle from clean source SHA %s\n' "$source_sha"
cp "$BINARY" "$BUNDLE_DIR/SZM_Forge"
chmod 755 "$BUNDLE_DIR/SZM_Forge"
mkdir -p "$BUNDLE_DIR/ui" "$BUNDLE_DIR/webui/dist"
cp -a "$UI_DIR/." "$BUNDLE_DIR/ui/"
cp -a "$DASHBOARD_DIR/." "$BUNDLE_DIR/webui/dist/"

# Bind the actual executable-adjacent Workshop tree to the source build.
python3 -B "$PROJECT_ROOT/scripts/write_workshop_identity.py" "$UI_DIR" "$BUNDLE_DIR" "$source_sha"

# This allowlist is derived only from Git-tracked source/assets. It explicitly
# excludes tests, generated geometry, caches, user state and training records.
python3 "$PROJECT_ROOT/scripts/package_runtime_manifest.py" "$PROJECT_ROOT" > "$STAGE_PARENT/runtime-source-files.txt"
while IFS= read -r relative_path; do
  [[ -n "$relative_path" ]] || continue
  destination="$BUNDLE_DIR/$relative_path"
  mkdir -p "$(dirname "$destination")"
  cp -p "$PROJECT_ROOT/$relative_path" "$destination"
done < "$STAGE_PARENT/runtime-source-files.txt"

# Install only the Node production dependency graph from the locked package.
(
  cd "$BUNDLE_DIR/webui/backend"
  npm ci --omit=dev --ignore-scripts --no-audit --no-fund >/dev/null
)
# Keep the locked production dependency graph and license notices, not its test,
# type-check, documentation or cache artifacts. This also removes npm .bin shims.
python3 "$PROJECT_ROOT/scripts/prune_node_runtime.py" "$BUNDLE_DIR"

# Reject any unexpected symlink before producing an archive. Runtime manifests
# and checksums cover regular files exactly; paths never resolve outside bundle.
if find "$BUNDLE_DIR" -type l -print -quit | grep -q .; then
  echo "Error: runtime payload contains a symlink; bundle paths must be self-contained." >&2
  exit 1
fi

cp "$PROJECT_ROOT/scripts/run_desktop_bundle.sh" "$BUNDLE_DIR/run-desktop.sh"
cp "$PROJECT_ROOT/scripts/run_web_bundle.sh" "$BUNDLE_DIR/run-web.sh"
chmod 755 "$BUNDLE_DIR/run-desktop.sh" "$BUNDLE_DIR/run-web.sh"
cat > "$BUNDLE_DIR/README.txt" <<'EOF'
SZM Forge — portable Linux x86_64 bundle

Desktop:
  ./run-desktop.sh
  This uses an SZM Forge-owned XDG profile, separate from other installs.
  To keep two desktop instances' embedded APIs separate, use:
    SZM_API_PORT=18000 ./run-desktop.sh

Web platform (Node dashboard, Workshop 3D, AI and CAD services):
  ./run-web.sh
  The default service binds are loopback only: dashboard :8000, AI :8001, CAD :8010.
  Set PORT, AI_PORT and CAD_PORT to distinct free ports to run alongside another app.
  First run creates separate exact-CAD and AI Python environments in the user profile.

The SHA256SUMS manifest covers all payload files except itself. The adjacent
archive .sha256 checks transfer integrity; neither checksum is a digital
signature or proof of publisher identity. Verify the source and release channel
before trusting the bundle.
EOF

ui_sha="$(sha256sum "$BUNDLE_DIR/ui/index.html" | awk '{print $1}')"
dashboard_sha="$(sha256sum "$BUNDLE_DIR/webui/dist/index.html" | awk '{print $1}')"
cat > "$BUNDLE_DIR/BUILD-IDENTITY.txt" <<EOF
source_git_sha=$source_sha
source_dirty=0
native_git_sha=$source_sha
ui_git_sha=$source_sha
ui_index_sha256=$ui_sha
dashboard_index_sha256=$dashboard_sha
packaged_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)
EOF

# Verify the staged executable resolves this exact exe-adjacent UI before it is
# archived. The verifier is headless and performs no data writes.
env -u SZM_UI_DIST "$BUNDLE_DIR/SZM_Forge" --verify-bundle "$source_sha" >/dev/null

(
  cd "$BUNDLE_DIR"
  find . -type f ! -name RUNTIME-FILES.txt ! -name SHA256SUMS -printf '%P\n' | LC_ALL=C sort > RUNTIME-FILES.txt
  find . -type f ! -name SHA256SUMS -print0 \
    | LC_ALL=C sort -z \
    | while IFS= read -r -d '' file; do sha256sum "$file"; done > SHA256SUMS
)

tar -C "$STAGE_PARENT" -czf "$OUT_ARCHIVE" szm-forge
(
  cd "$OUTPUT_DIR"
  sha256sum "$ARCHIVE_NAME" > "${ARCHIVE_NAME}.sha256"
)
echo "==> Bundle created: $OUT_ARCHIVE"
ls -lh "$OUT_ARCHIVE" "$OUT_CHECKSUM"
