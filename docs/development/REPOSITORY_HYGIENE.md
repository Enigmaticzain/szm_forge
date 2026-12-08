# Repository hygiene inventory

Initial inventory based on unified Git tree f21e91cd, before subsequent hardening. Sizes are uncompressed tracked blob sizes, not clone size or disk savings.

| Area | Evidence | Disposition |
|---|---|---|
| build2/ | 161 files, 9,749,339 bytes | Candidate for tracked build-output removal after reference/license checks |
| temp_offline_extract/ | 91 files, 1,615,871 bytes | Compare with current UI and preserve unique source/evidence |
| old_versions/ | 36 files, 698,135 bytes | Historical reference; do not assume unused |
| generated/ | 4 files, 1,456 bytes | Determine whether generated examples are test fixtures |
| webp_frames/ | 1 file, 18,985 bytes | Determine media/documentation references |
| Root log/PID files | runtime output tracked despite ignore rules | Candidate for removal once consumers are traced |
| codes/, external_projects/ | mixed vendor/reference trees | Dependency and upstream license/version inventory required |
| new ui/dist/ | desktop bundle path used by packaging/launch | Keep until clean-build packaging and launch independently pass |
| Old build/launch helpers and reports | multiple historical entry points | Consolidate after call-site and link audit |

## Cleanup acceptance

Record exact base SHA, paths and sizes, inbound references from CMake/imports/scripts/docs/workflows and license/provenance. Preserve unique work in Git history or reviewed archive. Remove only scoped, proven redundant paths in a dedicated PR; extend ignore rules to prevent recurrence; run clean clone/build and desktop/AppImage smoke when affected. No history rewriting, destructive cleanup commands, branch deletion or broad vendor removal.

The first navigation update keeps all existing source and assets. Historical README and agent material are retained under docs/history/. The goal is discoverability without breaking current work.
