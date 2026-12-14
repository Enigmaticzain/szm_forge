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

## Directory-role classification refresh — 2026-12-14

The baseline root contained 102 entries excluding `.git` (39 directories and 63 files). The current navigation and alias work adds files only below existing directories; it does not move or delete application code or reduce the root entry count. The tracked-tree inventory at the task PR head `e4df09db1e44cf8d3b82e22f50e53faf4570fec7` contained 184,107 entries (184,105 blobs plus two submodule gitlinks). Counts describe paths and uncompressed blobs, not repository download size. See [`CURRENT_STATUS.md`](../reports/CURRENT_STATUS.md) for the corresponding tracked-tree counts and captured GitHub state.

| Area | Tracked inventory at the task PR head | Role and disposition |
|---|---:|---|
| `src/` | 539 blobs / 3,549,168 bytes | Native C++ modules. Root CMake has light/full-desktop source sets; keep source and acceptance tests. |
| `new ui/` | 192 blobs / 14,808,791 bytes | Active React/Vite desktop UI, referenced by build/package configuration. Keep current path until a complete, reviewed rename/build/launch migration passes. |
| `ai_service/` | 183 blobs / 5,811,670 bytes | Python service, routes, solvers, data, evidence, and tests. Optional package/runtime availability is separate. |
| `cad_service/` | 4 blobs / 132,764 bytes | Distinct CAD service tree; relationship to native and Python surfaces must be traced per contract. |
| `webui/` | 67 blobs / 6,720,965 bytes | Separate React dashboard and Node/Express backend. Do not assume shared project state with the desktop UI. |
| `website/` | 19 blobs / 104,961 bytes | Separate Vite site package; deployment ownership was not established. |
| `visualization new/` | 25 blobs / 288,107 bytes | Standalone Vite project; no default native build/release ownership was established. Retain pending review. |
| `szm-autonomous-offline-system/` | 9 blobs / 160,662 bytes | Separate Vite project; not promoted into the active desktop surface. |
| `experimental/` | 3 blobs / 11,458 bytes | Includes the isolated CAD contract; its README explicitly lists what it does not implement. Keep it labeled experimental. |
| `generated/` | 4 blobs / 1,456 bytes | Timestamped generated CNC source and metadata/spec examples. No default CMake/test consumer was established by the path audit; retain as provenance/reference until generation is reproducible. |
| `temp_offline_extract/` | 91 blobs / 1,615,871 bytes | Prior comparison found 45 blobs identical to active UI, 45 differing blobs, and one `ProjectStudio.tsx` absent from active UI. Preserve unique work pending source/provenance/reference review. |
| `old_versions/` | 36 blobs / 698,135 bytes | README identifies superseded UI snapshots. Historical, not a current build authority. |
| `upgrades/` | 24 blobs / 180,441 bytes | Imported code-drop files plus application map/summary; retain until duplicates, unique changes, source provenance, and call sites are reviewed. |
| `codes/` | 182,426 blobs / 4,018,802,241 bytes | Large third-party/reference source collection. Every listed top-level package has local root license/notice metadata, but no complete license/version audit is claimed. See [`codes/README.md`](../../codes/README.md). |
| `external/` | 12 blobs / 1,541,176 bytes plus submodule gitlinks | Tracked GLAD source, aliases, and GLFW/ImGui gitlinks. See [`external/README.md`](../../external/README.md). |
| `external_projects/` | 6 blobs / 908 bytes | README plus five alias links into `codes/code 4` through `codes/code 8`; the actual trees remain under `codes/`. |

### Alias repair and archive-test correction

A targeted path audit found eight dangling symbolic links. Their tracked source trees already existed under `codes/`, so the aliases were corrected without moving, copying, or editing vendor source:

- `external/fastapi` → `../codes/fastapi-master`
- `external/three.js` → `../codes/three.js-dev`
- `external/flecs` → `../codes/flecs-master` (the former `flecs-main` target did not exist)
- `external_projects/{bullet3,sofa,simpylc,freecad,calculix_examples}` → `../codes/code 4` … `../codes/code 8`

`external/README.md`, `external_projects/README.md`, and `codes/README.md` document the aliases, local license-file locations, and scope limits. `setup-integrations.sh` now agrees on the Flecs alias. `scripts/verify_imported_code_layout.sh` checks the actual targets and treats the 60 `module_*` records in `docs/history/imported_code/retired-typescript-bundle.txt` (formerly root `code 3`) as a preserved archive manifest; it no longer expects retired TypeScript prototypes to exist as active source files. This is a path/provenance check, not a C++ build or vendor test.

### Documentation and legal boundaries

A first-party Markdown-link scan (vendor trees excluded) found the historical relative-link breakage was concentrated in relocated pre-navigation documents and old report indexes. Links to files that still exist were corrected; links to absent source paths in the November workflow report are retained as code-form historical identifiers rather than misleading clickable links. The canonical current README/docs/architecture/status paths are checked by `python3 scripts/forge_dev.py validate`.

No first-party root `LICENSE` was present in the audited tree. Third-party license files remain with their respective source directories; this does not establish a license for SZM Forge itself. Owner/legal review is required before choosing a first-party license or redistributing a combined artifact. The original 05:33 inventory preceded the path organization recorded below; some loose scripts, demo media, and imported archive files have since been moved into role-specific directories without content deletion.

At that original read-only inventory point, no application source, vendor package, generated bundle, license, test evidence, submodule pin, branch, or history was deleted or relocated. No submodule was initialized and no remote cleanup was performed as part of that snapshot.

## Path organization batch — 2026-12-14 (after the 05:33 inventory)

This batch preserves the original tracked blobs while removing loose root-level material from the application entry-point area. Before/after counts use tracked direct root entries inferred from `git ls-files`, exclude `.git`, and count root folders once even though Git stores no directory objects:

| Snapshot | Direct root entries | Directories | Files/symlinks |
|---|---:|---:|---:|
| Baseline PR #50 tree before this batch | 102 | 39 | 63 |
| Working tree after this batch | 71 | 37 | 34 |

Moved material (with content preserved):

- Root `code`, `code2`, and `code 3` → `docs/history/imported_code/` with descriptive archive filenames and an index. Markdown references to the two bundle files were updated. The layout verifier now checks the archived manifest at its new path. Bundle-analysis scripts resolve the repository root from their own location; the optional integration tool defaults to a no-write inspection and requires `--write` to modify `src/`.
- `server.py` → `scripts/dev_server.py`; its test was renamed to `tests/test_dev_server.py` and imports the new module path. The service API and default host/port behavior are unchanged.
- Root diagnostic helpers → `scripts/diagnostics/`; the brace checker now derives its default C++ input from the repository root and accepts an explicit input path. The loose C++ sample and scene JSON → `tests/fixtures/`.
- Root audio/video/demo-frame assets → `assets/demo-media/`, grouped under `voiceover/` and `video/`. The media scripts use repository-relative defaults; video conversion requires an operator-supplied source WebP, which was not included in the checkout. These assets are presentation material, not build inputs or engineering evidence.
- Root generated-audio helpers → `scripts/media/`; archived root-era Python helpers → `scripts/archive/`; offline UI snapshot `temp_offline_extract/` → `old_versions/offline_ui_snapshot/` without dropping divergent or unique files.
- Four superseded root notes and an alternate legacy CMake text file → `docs/history/legacy-root-docs/` and `docs/history/legacy-build-configs/`.

No C++ module, active React/service source root, CMake target, third-party source, submodule, license, release artifact, test, or unique offline UI file was deleted. Active module roots and their configured paths remain stable because the cross-build/package migration has not yet been proven. The original point-in-time classifications above remain useful but must be read together with this later batch. Local tests and exact-head hosted checks are recorded in `CURRENT_STATUS.md` after publication.
