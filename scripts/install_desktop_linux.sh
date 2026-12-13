#!/usr/bin/env bash
# Install a verified Linux bundle under a versioned prefix without touching
# other launchers or application profiles.
set -euo pipefail

archive=""
checksum_file=""
prefix="${XDG_DATA_HOME:-$HOME/.local/share}/szm-forge-app"
desktop_entry=1
while [[ $# -gt 0 ]]; do
  case "$1" in
    --prefix) [[ $# -ge 2 ]] || { echo "--prefix needs a directory" >&2; exit 2; }; prefix="$2"; shift 2 ;;
    --checksum) [[ $# -ge 2 ]] || { echo "--checksum needs a file" >&2; exit 2; }; checksum_file="$2"; shift 2 ;;
    --no-desktop-entry) desktop_entry=0; shift ;;
    -h|--help)
      sed -n '2,11p' "$0"
      echo "usage: $0 BUNDLE.tar.gz [--checksum FILE] [--prefix DIR] [--no-desktop-entry]"
      exit 0
      ;;
    *)
      if [[ -n "$archive" ]]; then echo "Unexpected extra argument: $1" >&2; exit 2; fi
      archive="$1"; shift
      ;;
  esac
done
[[ -n "$archive" && -f "$archive" ]] || { echo "usage: $0 BUNDLE.tar.gz [--checksum FILE] [--prefix DIR] [--no-desktop-entry]" >&2; exit 2; }
[[ -n "$checksum_file" ]] || checksum_file="${archive}.sha256"
[[ -f "$checksum_file" ]] || { echo "Required checksum sidecar not found: $checksum_file" >&2; exit 1; }

expected_hash="$(python3 - "$checksum_file" <<'PY'
import re, sys
from pathlib import Path
raw = Path(sys.argv[1]).read_bytes()
lines = raw.splitlines()
if len(lines) != 1 or not lines[0]:
    raise SystemExit('Malformed SHA-256 sidecar (expected one non-empty line)')
line = lines[0]
if len(line) < 67 or not re.fullmatch(rb'[0-9a-fA-F]{64}', line[:64]):
    raise SystemExit('Malformed SHA-256 sidecar digest')
if line[64:66] not in (b'  ', b' *') or not line[66:]:
    raise SystemExit('Malformed SHA-256 sidecar filename field')
# The recorded name is advisory only; the supplied archive bytes are hashed
# directly so moved and renamed archives remain verifiable.
print(line[:64].decode('ascii'))
PY
)" || { echo "Malformed SHA-256 sidecar: $checksum_file" >&2; exit 1; }
actual_hash="$(sha256sum -- "$archive" | awk '{print $1}')"
if [[ "${actual_hash,,}" != "${expected_hash,,}" ]]; then
  echo "Checksum mismatch for supplied archive: $archive" >&2
  exit 1
fi

case "$prefix" in *$'\n'*|*$'\r'*|*'"'*|*\\*|*'%'*) echo "Invalid prefix path." >&2; exit 2 ;; esac
prefix="$(realpath -m "$prefix")"
check_root="$(mktemp -d "${TMPDIR:-/tmp}/szm-install-check.XXXXXX")"
release_stage=""
desktop_stage=""
cleanup() {
  [[ -n "$release_stage" && -d "$release_stage" ]] && rm -rf -- "$release_stage"
  [[ -n "$desktop_stage" && -f "$desktop_stage" ]] && rm -f -- "$desktop_stage"
  [[ -d "$check_root" ]] && rm -rf -- "$check_root"
}
trap cleanup EXIT

python3 - "$archive" <<'PY'
import pathlib, sys, tarfile
archive = sys.argv[1]
seen = set()
with tarfile.open(archive, 'r:gz') as bundle:
    members = bundle.getmembers()
    if not members:
        raise SystemExit('Archive is empty')
    for member in members:
        name = member.name
        trimmed = name[:-1] if member.isdir() and name.endswith('/') else name
        path = pathlib.PurePosixPath(trimmed)
        parts = trimmed.split('/')
        if ('\\' in trimmed or path.is_absolute() or not parts or parts[0] != 'szm-forge'
                or any(part in {'', '.', '..'} for part in parts)):
            raise SystemExit(f'Unexpected or unsafe archive path: {name!r}')
        normalized = str(path)
        if normalized in seen:
            raise SystemExit(f'Duplicate archive path: {name!r}')
        seen.add(normalized)
        if not (member.isdir() or member.isfile()):
            raise SystemExit(f'Archive links/devices/special files are not allowed: {name!r}')
        if member.mode & 0o6000:
            raise SystemExit(f'Setuid/setgid archive mode is not allowed: {name!r}')
PY

mkdir "$check_root/extract"
tar --no-same-owner --no-same-permissions -xzf "$archive" -C "$check_root/extract"
bundle="$check_root/extract/szm-forge"
[[ -d "$bundle" ]] || { echo "Bundle root szm-forge/ is missing." >&2; exit 1; }
for required in \
  SZM_Forge run-desktop.sh run-web.sh BUILD-IDENTITY.txt SHA256SUMS RUNTIME-FILES.txt \
  ui/index.html ui/build-info.json webui/dist/index.html \
  webui/backend/server.js webui/backend/ecsInspector.js \
  cad_service/main.py cad_service/requirements.txt cad_kernel/__init__.py cad_kernel/sketch.py \
  ai_service/main.py ai_service/requirements/base.txt \
  assets/splash/szm_forge_logo.ppm \
  machine_data/sample_cnc_mill.json machine_data/sample_cnc_mill_compact.json machine_data/sample_robot_arm.json; do
  if [[ ! -f "$bundle/$required" ]]; then
    echo "Bundle is incomplete; missing runtime file: $required" >&2
    exit 1
  fi
done
[[ -x "$bundle/SZM_Forge" && -x "$bundle/run-desktop.sh" && -x "$bundle/run-web.sh" ]] \
  || { echo "Bundle launch files are not executable." >&2; exit 1; }
if find "$bundle" -type l -print -quit | grep -q .; then
  echo "Extracted bundle unexpectedly contains a symlink." >&2
  exit 1
fi

(
  cd "$bundle"
  expected_files="$(cat RUNTIME-FILES.txt)"
  actual_files="$(find . -type f ! -name RUNTIME-FILES.txt ! -name SHA256SUMS -printf '%P\n' | LC_ALL=C sort)"
  if [[ "$expected_files" != "$actual_files" ]]; then
    echo "Runtime file manifest does not match extracted payload." >&2
    diff -u <(printf '%s\n' "$expected_files") <(printf '%s\n' "$actual_files") >&2 || true
    exit 1
  fi
  if grep -Eq '(^|/)(tests?|__pycache__|geometry_output)(/|$)|(^|/)(train|val|szm_unsloth_dataset)\.jsonl$|(^|/)\.env($|\.)|\.(pt|pth|safetensors|onnx)$' RUNTIME-FILES.txt; then
    echo "Forbidden test/output/credential/training payload found." >&2
    exit 1
  fi
  python3 - <<'PY'
import re
from pathlib import Path
expected = set(Path('RUNTIME-FILES.txt').read_text(encoding='utf-8').splitlines())
expected.add('RUNTIME-FILES.txt')
entries = set()
for line in Path('SHA256SUMS').read_text(encoding='utf-8').splitlines():
    match = re.fullmatch(r'([0-9a-fA-F]{64})  \./([^\n]+)', line)
    if not match:
        raise SystemExit(f'Malformed internal SHA256SUMS entry: {line!r}')
    name = match.group(2)
    if name in entries:
        raise SystemExit(f'Duplicate internal checksum path: {name!r}')
    entries.add(name)
if entries != expected:
    missing = sorted(expected - entries)
    extra = sorted(entries - expected)
    raise SystemExit(f'Internal SHA256SUMS file coverage mismatch: missing={missing!r}, extra={extra!r}')
PY
  sha256sum -c SHA256SUMS >/dev/null
)

read_identity_value() {
  local key="$1"
  local -a lines
  mapfile -t lines < <(grep -E "^${key}=" "$bundle/BUILD-IDENTITY.txt" || true)
  [[ "${#lines[@]}" -eq 1 ]] || return 1
  printf '%s\n' "${lines[0]#*=}"
}
source_sha="$(read_identity_value source_git_sha)" || { echo "Malformed BUILD-IDENTITY.txt source SHA." >&2; exit 1; }
[[ "$source_sha" =~ ^[0-9a-fA-F]{40}$ ]] || { echo "Malformed source Git SHA in BUILD-IDENTITY.txt." >&2; exit 1; }
[[ "$(read_identity_value source_dirty)" == "0" ]] || { echo "Refusing a package built from dirty tracked sources." >&2; exit 1; }
[[ "$(read_identity_value native_git_sha)" == "$source_sha" ]] || { echo "BUILD-IDENTITY native SHA mismatch." >&2; exit 1; }
[[ "$(read_identity_value ui_git_sha)" == "$source_sha" ]] || { echo "BUILD-IDENTITY UI SHA mismatch." >&2; exit 1; }
ui_sha="$(sha256sum "$bundle/ui/index.html" | awk '{print $1}')"
dashboard_sha="$(sha256sum "$bundle/webui/dist/index.html" | awk '{print $1}')"
[[ "$(read_identity_value ui_index_sha256)" == "$ui_sha" ]] || { echo "BUILD-IDENTITY UI byte hash mismatch." >&2; exit 1; }
[[ "$(read_identity_value dashboard_index_sha256)" == "$dashboard_sha" ]] || { echo "BUILD-IDENTITY dashboard byte hash mismatch." >&2; exit 1; }
env -u SZM_UI_DIST "$bundle/SZM_Forge" --verify-bundle "$source_sha" > "$check_root/verify-bundle.json" \
  || { echo "Native executable rejects the packaged UI identity." >&2; cat "$check_root/verify-bundle.json" >&2; exit 1; }

manifest_hash="$(sha256sum "$bundle/SHA256SUMS" | awk '{print $1}')"
release_id="${source_sha}-${manifest_hash:0:16}"
mkdir -p "$prefix/releases"
release="$prefix/releases/$release_id"
if [[ -e "$release" ]]; then
  if [[ ! -d "$release" ]]; then echo "Release identity conflicts with a non-directory: $release" >&2; exit 1; fi
  if ! (cd "$release" && sha256sum -c SHA256SUMS >/dev/null); then
    echo "Existing release $release_id is corrupted; refusing to reuse or activate it." >&2
    exit 1
  fi
  if ! cmp -s "$bundle/SHA256SUMS" "$release/SHA256SUMS"; then
    echo "Existing release identity collision for $release_id; refusing to overwrite." >&2
    exit 1
  fi
  env -u SZM_UI_DIST "$release/SZM_Forge" --verify-bundle "$source_sha" > "$check_root/existing-verify.json" \
    || { echo "Existing release fails native/UI identity validation." >&2; exit 1; }
else
  release_stage="$(mktemp -d "$prefix/releases/.staging.XXXXXX")"
  cp -a "$bundle" "$release_stage/szm-forge"
  if ! (cd "$release_stage/szm-forge" && sha256sum -c SHA256SUMS >/dev/null); then
    echo "Staged installed payload failed its manifest." >&2
    exit 1
  fi
  env -u SZM_UI_DIST "$release_stage/szm-forge/SZM_Forge" --verify-bundle "$source_sha" > "$check_root/staged-verify.json" \
    || { echo "Staged executable rejects the UI identity." >&2; exit 1; }
  mv "$release_stage/szm-forge" "$release"
  rmdir "$release_stage"
  release_stage=""
fi

if [[ -e "$prefix/current" && ! -L "$prefix/current" ]]; then
  echo "Refusing to replace non-symlink current path: $prefix/current" >&2
  exit 1
fi
if [[ -L "$prefix/current" ]]; then
  old_target="$(readlink -f "$prefix/current" 2>/dev/null || true)"
  case "$old_target" in
    "$prefix"/releases/*) ;;
    *) echo "Refusing to replace current symlink outside this release prefix." >&2; exit 1 ;;
  esac
fi

apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
if [[ "$desktop_entry" -eq 1 ]]; then
  mkdir -p "$apps"
  prefix_key="$(printf '%s' "$prefix" | sha256sum | cut -c1-12)"
  desktop_path="$apps/szm-forge-candidate-${prefix_key}.desktop"
  if [[ -e "$desktop_path" ]] && ! grep -Fxq "X-SZM-Forge-Prefix=$prefix" "$desktop_path"; then
    echo "Refusing to overwrite an unrelated desktop entry: $desktop_path" >&2
    exit 1
  fi
  desktop_stage="$(mktemp "$apps/.szm-forge-candidate-${prefix_key}.XXXXXX")"
  cat > "$desktop_stage" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=SZM Forge (Candidate)
Comment=Installed release $release_id; existing processes require restart to change builds
X-SZM-Forge-Prefix=$prefix
Exec="$prefix/current/run-desktop.sh"
TryExec="$prefix/current/run-desktop.sh"
Icon=application-x-executable
Terminal=false
Categories=Science;Engineering;
StartupNotify=true
EOF
fi

current_new="$prefix/current.new.$$"
ln -s "$release" "$current_new"
mv -Tf "$current_new" "$prefix/current"
if [[ "$desktop_entry" -eq 1 ]]; then
  mv -f "$desktop_stage" "$desktop_path"
  desktop_stage=""
  echo "Desktop entry: $desktop_path"
fi
echo "Installed release $release_id at $release. New launches use current; already-running processes keep their loaded build."
if [[ -n "${old_target:-}" ]]; then echo "Previous release remains available at $old_target for rollback."; fi
