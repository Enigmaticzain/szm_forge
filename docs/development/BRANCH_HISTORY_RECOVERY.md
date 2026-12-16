# Git history recovery snapshot — 2026-12-16

Snapshot commit: `9e88e14cb954b4e65eb4ad0f119684b81b984842`. Its 82 direct parents are the exact 74 live branch tips plus the eight earlier deleted branch tips. The snapshot has a minimal index tree rather than a duplicate product tree. No unaccepted feature is integrated into main by this archive.

- [Exact manifest](https://github.com/Enigmaticzain/szm_forge/blob/9e88e14cb954b4e65eb4ad0f119684b81b984842/branches.json)
- Intended durable tag: `archive/branch-snapshot-2026-12-16`. The temporary branch is retained until the tag identity is verified; see the owner archive workflow logs.
- Recovery: fetch the tag, read the manifest and create a new descriptive recovery branch from the exact SHA. For example, `git fetch origin refs/tags/archive/branch-snapshot-2026-12-16:refs/tags/archive/branch-snapshot-2026-12-16` then `git switch -c recovery/<name> <exact-sha>` in a clean checkout.

This archive preserves committed Git object history and file contents, not uncommitted local work, external submodule repos, LFS objects beyond their pointers, expiring CI artifacts, or cloud storage. Keep important external data in its appropriate storage. Do not delete archive refs or force-move tags. No main branch protection setting was changed.

## Maintenance rules

Eight already-integrated refs were removed in two prior lease-checked jobs (82 → 74). Remaining live refs stay until ancestry, PR dependency, historical references and active work are reviewed. The archive does not itself prove a branch is merged, or authorize overwriting a product tree. The single plan remains authoritative.
