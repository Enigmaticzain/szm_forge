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

## Cleanup batch 3 — folder naming and placement (2026-12-08)

Restore point: 01ec4673050d1b47bb5f8c9ba3a04b2523cbda41. Reorganized legacy material without deleting its content: old_versions → archive/legacy-desktop-ui; temp_offline_extract → archive/recovered-ui-snapshot; upgrades → archive/imported-code; visualization new → experimental/visualization-ui; szm-autonomous-offline-system → experimental/autonomous-ai-ui; webp_frames and root demonstration files → archive/hackathon-demo; raw code, code2 and code 3 → archive/imported-code/raw-bundles/bundle-01.txt through bundle-03.txt; original extraction scripts → archive/imported-code/tools. Four old text reports moved to docs/history/legacy-ai or legacy-ui. The archived scripts are historical only. Original blob identities are preserved except the legacy UI index updated for its new location. Repaired five broken external_projects symlinks to actual codes/code 4..8 trees and updated the import-layout verifier so it no longer requires retired TypeScript modules. Keep the vendor trees and live app paths stable while current feature branches are active. Added read-only repository layout audit and path reference report for later active desktop rename. Full application build, package and smoke must pass before promoting.

Follow-up: repaired two more absolute workstation-only links (external/fastapi and external/three.js); layout verification now checks all nine vendor aliases plus the five external_projects aliases, and a vendor inventory documents stable names. No upstream source tree changed.

## Cleanup batch 4 — active desktop UI path migration candidate (2026-12-08)

The root folder formerly called `new ui/` is now `desktop-ui/`. Reference inventory: developer-tooling run 48078796052. Updated CMake, native UI lookup, web backend, frontend utilities, Linux and Windows packaging, bundle paths, smoke tests, scoped tooling/tests, CI, ignores and active guides. Historical evidence reports retain original paths. The old global text-rewriting scrub.py is archived, not promoted. Layout audit rejects stale active path references and broken aliases. Require exact combined full desktop and packaged smoke, integration and tooling gates before promotion. Reconcile active feature branches based on the old name with reviewed path-aware merges, never copy a whole old UI tree over desktop-ui/.
