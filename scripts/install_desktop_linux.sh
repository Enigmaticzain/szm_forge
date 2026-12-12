#!/usr/bin/env bash
# Install a packaged SZM Forge bundle for the current user (Linux x86_64).
#
#   scripts/install_desktop_linux.sh dist/szm-forge-linux-x86_64.tar.gz [--prefix DIR] [--no-desktop-entry]
#
# Each install goes to <prefix>/releases/<git-sha>/ and <prefix>/current is
# switched atomically, so the previous release stays available for rollback:
#   ln -sfn <prefix>/releases/<old-sha> <prefix>/current
# The desktop entry runs <prefix>/current/run-desktop.sh, which works from any
# working directory and needs neither the source checkout nor npm.
# No other launcher, profile or application data is modified.
set -euo pipefail

archive=""
prefix="${XDG_DATA_HOME:-$HOME/.local/share}/szm-forge-app"
desktop_entry=1
while [[ $# -gt 0 ]]; do
  case "$1" in
    --prefix) prefix="$2"; shift 2 ;;
    --no-desktop-entry) desktop_entry=0; shift ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) archive="$1"; shift ;;
  esac
done
[[ -f "$archive" ]] || { echo "usage: $0 BUNDLE.tar.gz [--prefix DIR] [--no-desktop-entry]" >&2; exit 2; }

if [[ -f "${archive}.sha256" ]]; then
  (cd "$(dirname "$archive")" && sha256sum -c "$(basename "$archive").sha256") >/dev/null \
    || { echo "Checksum mismatch for $archive" >&2; exit 1; }
fi

stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
tar -C "$stage" -xzf "$archive"
bundle="$stage/szm-forge"
[[ -x "$bundle/SZM_Forge" && -f "$bundle/ui/index.html" ]] || { echo "Not an SZM Forge bundle: $archive" >&2; exit 1; }
(cd "$bundle" && sha256sum -c SHA256SUMS >/dev/null) || { echo "Bundle contents fail SHA256SUMS" >&2; exit 1; }

sha="$(sed -n 's/^source_git_sha=//p' "$bundle/BUILD-IDENTITY.txt")"
[[ -n "$sha" ]] || sha="unknown-$(date -u +%Y%m%d%H%M%S)"
release="$prefix/releases/$sha"
if [[ -e "$release" ]]; then
  echo "Release $sha already installed at $release"
else
  mkdir -p "$prefix/releases"
  mv "$bundle" "$release"
fi
ln -sfn "$release" "$prefix/current.new"
mv -T "$prefix/current.new" "$prefix/current"
echo "Installed $sha -> $prefix/current"

if [[ "$desktop_entry" -eq 1 ]]; then
  apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  mkdir -p "$apps"
  cat > "$apps/szm-forge-release.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=SZM Forge
Comment=Installed release (switch versions via $prefix/current)
Exec=$prefix/current/run-desktop.sh
TryExec=$prefix/current/run-desktop.sh
Icon=application-x-executable
Terminal=false
Categories=Science;Engineering;
StartupNotify=true
EOF
  echo "Desktop entry: $apps/szm-forge-release.desktop"
fi
