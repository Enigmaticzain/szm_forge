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

## Cleanup batch 1 — generated build cache and runtime outputs

Restore point: `6261d559d08d517aafddfbe0aa18792a7026ec85` (original files remain in Git history). Removed tracked `build2/` (161 files, 9,749,339 bytes) and seven root runtime outputs (128,953 bytes): ai_bridge.log, bridge_error.log, build_err.log, clang_err.log, forge_out.log, forge_pid.txt, szm_forge.log. Total 168 files / 9,878,292 uncompressed bytes. Root CMake retrieves nlohmann/json v3.11.3 and cpp-httplib v0.14.3 through FetchContent; build2 contains their old generated download/build trees and CTest configuration. Reviewed current CMake, launch/build scripts, packaging and imported-code layout script. launch-auto.sh writes ai_bridge.log as output, not input. Existing log/PID ignores remain; /build2/ is explicitly ignored. Full clean CI required before promotion. No Git history rewrite; this reduces the checkout, not necessarily clone history size.

Deferred: temp_offline_extract has 45 identical active-UI blobs, 45 differing blobs and one ProjectStudio.tsx absent from active UI; retain until unique work and references are reviewed. Preserve codes/, external_projects/, module trees, old_versions, media, and tracked desktop bundle until dependency/usage evidence supports a separate cleanup. No branch deletions in this commit.

## Cleanup batch 2 — age and dependency review (2026-12-08)

Cutoff: last Git modification before 2026-09-08. All ten module_* folders last changed 2026-07-17 (60 files, 81434 bytes). Checked direct Git tree contents, root CMake target paths, both React tsconfig include scopes, package manifests, Vite config and code-bundle scripts. Code search did not find named module paths but is not exhaustive. Standalone prototypes are retired from checkout with exact original links in [historical index](../history/README.md). Full clean build/packaged smoke required.

Root Markdown: 13 historical files (12 July 17; machine learning July 26). Eight redundant Legendary AI build/delivery/index/summary docs removed; five historical design/status docs relocated. Two newer November 12 specs/reports relocated to architecture/reports, not removed. Four July UI reports under docs/ reviewed: three detailed reports relocated; redundant summary removed. Geometry guide (Aug 25) retained because it describes active engineering service. 43 legacy technical plans retained because current crosswalk/contract references remain. Exact previous files are available at pre-cleanup SHA cafbe1346eb45384df89dac510650664a2e7056e.

All relocations preserve exact original blobs. Historical links and code examples may describe their original checkout layout. No active source path, dependency, license, test or current roadmap renamed. Review remaining nested historical materials separately; age alone is not grounds for deletion.

## Read-only inventory snapshot — 2026-12-14

Measured against baseline commit `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` with `git ls-tree -r -l -z HEAD`; no file contents were moved or deleted.

| Area | Evidence | Disposition |
|---|---|---|
| Whole Git tree | 184,089 entries: 184,087 blobs and 2 submodule gitlinks; 4,064,951,390 bytes of tracked blob content | Keep; use this count only as a snapshot, not an approval to compact history |
| `codes/` | 182,426 blobs; 4,018,802,241 tracked bytes; root CMake and optional dependency lookup references remain | Keep and review licenses/upstream revisions per dependency; no broad vendor cleanup |
| Identical blobs | 4,425 shared blob-object groups and 21,551 repeated path occurrences | Already shared by Git's object store; no claim of repository-storage savings and no duplicate-path deletion |
| `external/glfw`, `external/imgui` | Two pinned gitlinks at `7482de6071d21db77a7236155da44c172a7f6c9e` and `a31071573b34d7b7e2e9e23857070e1f881b4ade`; both uninitialized in this checkout | Keep pins; do not initialize/download as a side effect |
| `new ui/dist/`, `webui/dist/` | Tracked generated bundles participate in application packaging/launch; 5 and 2 AWS-access-key-shaped patterns respectively | Keep pending reproducible-build and provenance review; values were not emitted and authenticity is unknown; do not publish a credential conclusion from pattern matches |
| `temp_offline_extract/` | 91 files; prior comparison found 45 blobs identical to active UI, 45 differing blobs, and a `ProjectStudio.tsx` not present in active UI | Review and preserve unique work; no deletion/relocation |
| `old_versions/`, `upgrades/`, `visualization new/` | 36, 24, and 25 tracked files respectively; historical or unclear runtime/reference role | Retain until callers, assets, provenance, and restore paths are reviewed |
| Root build/launch variants | Multiple tracked CMake/build/launch entry points with references in current guides and desktop configuration | Keep; consolidate only in a separate traced, tested PR |
| `force_push.sh`, `push.sh` | Identical SHA-256 `93d283d443f48e7a2962c7115c339d01f33b170b514a0178599d1eac97ff1ad5`; both are disabled fail-closed helpers that exit 2 | Keep as disabled historical entry points; do not run or restore the former implementation |
| `build2/` | Historical generated tree was removed in a prior documented cleanup; no new action in this snapshot | Do not rewrite history; preserve ignore rules and prior restore-point record |

No cleanup, path migration, submodule initialization, branch deletion, force-push, or history rewrite was performed for this snapshot. See the [dated repository engineering audit](../reports/REPOSITORY_ENGINEERING_AUDIT_2026-12-14.md) and its [paginated branch/PR inventory](../reports/BRANCH_PR_INVENTORY_2026-12-14.json) for the remote reconciliation and remaining blockers.
