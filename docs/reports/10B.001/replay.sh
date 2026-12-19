#!/usr/bin/env bash
# Run on the Linux reference laptop from a current checkout. No pushes or approvals.
set -euo pipefail
umask 077
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$root"
case "$#" in
  0|1) ;;
  *) echo 'Usage: bash docs/reports/10B.001/replay.sh [extracted-download-directory]' >&2; exit 2 ;;
esac
[[ "$(uname -s)-$(uname -m)" == Linux-x86_64 ]] || {
  echo 'Use Linux x86_64 for this specific candidate.' >&2
  exit 2
}
candidate=b820db30d80e690c9a2c93386ebfff835a00dc05
run=50378905011
ui=5319ecf66bc6d504b97442b4c7d81365aad42bc566fd0271fd902a15c002f1c0
git merge-base --is-ancestor "$candidate" origin/main || {
  echo 'Fetch full origin/main history. The tested build must be present.' >&2
  exit 2
}
work=$(mktemp -d /tmp/szm-10B.XXXXXXXX)
echo "Private replay folder: $work"
mkdir "$work/download" "$work/scripts"
# Use only the matching tracked tools. Avoid local edits or an older installer.
for name in install_desktop_linux.sh smoke_downloaded_release.sh verify_workshop_identity.py; do
  git show "$candidate:scripts/$name" >"$work/scripts/$name"
done
if [[ $# == 0 ]]; then
  gh run download "$run" --repo Enigmaticzain/szm_forge \
    --name szm-forge-linux-x86_64 --dir "$work/download"
else
  for name in szm-forge-linux-x86_64.tar.gz szm-forge-linux-x86_64.tar.gz.sha256 SZM_Forge-x86_64.AppImage; do
    cp -- "$1/$name" "$work/download/$name"
  done
fi
cd "$work/download"
sha256sum -c - <<'DIGESTS' | tee "$work/checksums.txt"
b4e4c1a6b27f3aee1590c71d85a8c5e57729e683e6362904b38ebd4e322003bd  szm-forge-linux-x86_64.tar.gz
dbed09d50283add15b67f79ebbcf458552b03ff51715a37d607cf9238ccd9f6e  szm-forge-linux-x86_64.tar.gz.sha256
1fa74423a9aa56c2812d77531769bc00b4cdf0fa6f4c6544d3f2fc62ae9cf072  SZM_Forge-x86_64.AppImage
DIGESTS
archive="$PWD/szm-forge-linux-x86_64.tar.gz"
python3 -I -B "$work/scripts/verify_workshop_identity.py" \
  --candidate-sha "$candidate" --build-id "$candidate" \
  --declared-ui-digest "$ui" --package "$archive" \
  --extract-dir "$work/identity" --json | tee "$work/identity.json"
bash "$work/scripts/smoke_downloaded_release.sh" "$archive" "$candidate" 2>&1 | tee "$work/reinstall.log"
echo "Archive replay passed. Continue the 10B.001 interactive checks. Evidence is under $work."
echo "No approval was recorded. Review logs for private paths before sharing."
