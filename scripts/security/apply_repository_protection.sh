#!/usr/bin/env bash
# Apply the proposed branch protection / ruleset for this repository.
#
# Owner-only action. Defaults to a dry run that prints what would change and
# validates the JSON payloads; --apply is required to actually call the API.
#
# Usage:
#   scripts/security/apply_repository_protection.sh                # dry run
#   scripts/security/apply_repository_protection.sh --apply        # apply ruleset
#   scripts/security/apply_repository_protection.sh --apply --classic
#   scripts/security/apply_repository_protection.sh --show         # current state
#
# Requires: gh (authenticated as the repository owner with admin:repo scope).
# Rollback: see docs/security/ADMIN_SETUP_CHECKLIST.md.
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ruleset_file="$repo_root/security/branch-protection/main-ruleset.json"
classic_file="$repo_root/security/branch-protection/main-branch-protection.json"

apply=false
classic=false
show=false
for arg in "$@"; do
  case "$arg" in
    --apply) apply=true ;;
    --classic) classic=true ;;
    --show) show=true ;;
    -h|--help) sed -n '2,20p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

command -v gh >/dev/null || { echo "gh is required" >&2; exit 2; }
command -v python3 >/dev/null || { echo "python3 is required" >&2; exit 2; }

repo="$(gh repo view --json nameWithOwner --jq .nameWithOwner)"
echo "repository: $repo"

payload="$ruleset_file"
if $classic; then payload="$classic_file"; fi
python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$payload"
echo "payload validated: ${payload#"$repo_root"/}"

if $show || ! $apply; then
  echo "--- current rulesets ---"
  gh api "repos/$repo/rulesets" --jq '.[] | "\(.id)\t\(.name)\t\(.enforcement)"' || true
  echo "--- current branch protection (main) ---"
  gh api "repos/$repo/branches/main/protection" 2>/dev/null | head -c 2000 || \
    echo "(not available to this token; expected when protections are unset or token lacks admin)"
fi

if ! $apply; then
  cat <<EOF

Dry run only. To apply, the repository owner runs:

  scripts/security/apply_repository_protection.sh --apply$( $classic && echo ' --classic')

Before applying, confirm:
  * the required check names match the workflows that actually run
    ("Repository security policy", "Security regression tests");
  * a break-glass path exists (administrator bypass / enforcement off for admins);
  * the change is recorded in docs/security/SECURITY_DASHBOARD.md.
EOF
  exit 0
fi

if $classic; then
  gh api --method PUT "repos/$repo/branches/main/protection" --input "$payload"
else
  gh api --method POST "repos/$repo/rulesets" --input "$payload"
fi
echo "applied. Verify with: gh api repos/$repo/rulesets --jq '.[].name'"
