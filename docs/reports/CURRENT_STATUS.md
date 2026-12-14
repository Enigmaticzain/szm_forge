# Current project and repository status

**Inventory snapshot:** `2026-12-14T06:11:26.077042Z` (UTC), from the read-only GitHub inventory. It records 64 branches, 52 PRs (34 open, 18 closed), and PR #50 at `9f66fe9a04206c78d641039db5a2a5e6cc097819`; it is a point-in-time inventory, not a claim about live check state. **Latest verified PR checks:** on exact head `4803ba57eb934c2399c047600596cb9cc587e68c`, all nine summarized check rows passed after rerunning the initially failed full-app job; release publishing was skipped. The initial attempt's desktop smoke step exited 28, while the targeted rerun passed both desktop and packaged-AppImage smoke. The initial failure's cause remains undetermined because hosted logs/artifacts could not be retrieved. PR #50 remains open and draft against `main`, mergeable/clean with no review decision. This is evidence, not release, merge, certification, or administrative approval.

## Executive status

- **Product:** active engineering prototype. The roadmap remains in progress; feature presence, a demo, one passing test, or one successful build does not establish end-to-end engineering capability. SZM Forge is not a certified design or safety tool.
- **Canonical execution plan:** [December 7 roadmap](../../agent_plans/roadmap_2026-12-07/plan.md), [execution and ownership](../../agent_plans/roadmap_2026-12-07/EXECUTION.md), and [baseline gates](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md). Older plans/reports remain historical context, not a second assignment registry.
- **Integration authority:** `main` remains at `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. PR [#50](https://github.com/Enigmaticzain/szm_forge/pull/50) is open and draft against `main`; the latest verified exact head is `4803ba57eb934c2399c047600596cb9cc587e68c`, where all nine summarized hosted check rows pass after a failed-job rerun and release publishing is skipped. GitHub reports `MERGEABLE`/`CLEAN`, with no review decision. Passing visible checks are not independent review, owner approval, or confirmation of required-check policy; keep the PR draft and verify the exact live head before any promotion.
- **No promotion:** no code was merged to `main`, no release was created, and no history was rewritten. Eleven branch refs with merged PRs and no unique commits/dependents were deleted after exact ref/PR/compare checks; no PR was closed or merged by this work.

## Repository structure and source organization

The tracked direct root tree now has **71 entries: 37 directories and 34 files**, down from **102: 39 directories and 63 files** at the task baseline. Counts use `git ls-files`, exclude `.git`, and count each top-level directory once. The 31-entry reduction is relocation/organization, not source or asset deletion.

The path batch preserved the archived bundle contents, all 91 files of the offline UI snapshot (including the unique `ProjectStudio.tsx`), and the retained media. Root `server.py` moved to `scripts/dev_server.py` and its tests/import were updated; diagnostics and fixtures were categorized; audio/video moved under `assets/demo-media/`; historical bundles and notes moved under `docs/history/`; and obsolete root-era helpers moved under `scripts/archive/`. Bundle analyzers now resolve repository-relative archive paths, and the bundle integrator is dry-run by default with explicit `--write` required to modify `src/`.

The configured active source roots (`src/`, `new ui/`, `ai_service/`, `cad_service/`, `webui/`, and standalone site packages) remain stable because a full path migration would affect build, packaging, launch, and cross-service contracts. Root `CMakeLists.txt`, the referenced `CMakeLists_AutoBuild.txt`, launch/build entry points, agent instructions, legal/security policies, and repository configuration remain at the root.

### Final tracked root tree

```text
Directories (37):
.agents/ .claude/ .continue/ .cursor/ .data/ .gemini/ .github/ .kiro/ .planning/ .qoder/ .roo/
agent_plans/ ai_service/ assets/ cad_service/ codes/ config/ data/ docker/ docs/ experimental/
external/ external_projects/ generated/ machine_data/ new ui/ notebooks/ old_versions/ scripts/ src/
szm-autonomous-offline-system/ tests/ training/ upgrades/ visualization new/ website/ webui/

Files (34):
.agent-skills.md .code-review-graphignore .codex .cursorrules .gitignore .gitmodules .mcp.json
.opencode.json .windsurfrules AGENTS.md CLAUDE.md CMakeLists.txt CMakeLists_AutoBuild.txt
CONTRIBUTING.md GEMINI.md README.md SECURITY.md build-unified.sh build.sh build_all.sh
build_and_run.sh force_push.sh install_and_run.sh launch-auto.sh launch-unified.sh launch.sh
opencode.json push.sh quick_start.bat quick_start.sh run_szm_forge.sh setup-integrations.sh
setup_kali.sh szm-forge.desktop
```

Use [README.md](../../README.md) as the navigation centre, [repository map](../development/REPOSITORY_MAP.md) for source ownership, [hygiene record](../development/REPOSITORY_HYGIENE.md) for relocation evidence, [scripts index](../../scripts/README.md), [imported-code archive index](../history/imported_code/README.md), and [demo-media inventory](../../assets/demo-media/README.md). The tracked offline UI snapshot is indexed from [old_versions/README.md](../../old_versions/README.md).

## Remote branches and pull requests

At the baseline/capture before cleanup, GitHub listed **73 branches, 52 PRs (34 open, 18 closed)**. The observed latest inventory at 06:11 lists **64 branches, 52 PRs (34 open, 18 closed)**. Eleven fully integrated task branches were deleted. Two new unassociated branches appeared after cleanup—`arena/a7c07816-szm-forge` (by 05:59) and `arena/4202e281-szm-forge` (by 06:11)—and both are preserved as unique work. The net branch change is **−9** (73→64), not an unobserved deletion of those new refs. No PR was closed or merged during this work. Full exact refs, PR heads/bases, changes, checks, reviews, dependencies, and classifications are in [`BRANCH_PR_INVENTORY_2026-12-14.json`](BRANCH_PR_INVENTORY_2026-12-14.json).

The eleven deleted refs were each verified immediately before deletion as unprotected, at the expected head SHA, with zero commits ahead of `main`, no open PR head/base dependency, and an associated merged PR whose head ref/SHA matched:

| Deleted branch | Merged PR |
|---|---:|
| `docs/forge-roadmap-2026-12-07` | #14 |
| `docs/forge-roadmap-plans-2026-12-06` | #5 |
| `feature/ai-vision-observation-machine-learning-system` | #2 |
| `feature/circuit-designer-chemistry-lab-views` | #1 |
| `infra/agent-resource-sharing` | #4 |
| `integration/forge-ai-safety` | #16 |
| `integration/forge-legacy-organization` | #20 |
| `integration/forge-repository-cleanup` | #18 |
| `integration/forge-unified-baseline` | #11 |
| `maintenance/forge-developer-experience` | #17 |
| `recovery/plan-10-gearbox` | #6 |

The two active stacked drafts [#51](https://github.com/Enigmaticzain/szm_forge/pull/51) and [#52](https://github.com/Enigmaticzain/szm_forge/pull/52) remain open on #48's stack and were not touched. The current branch and PR #50 remain intact. Other reported unresolved work includes #19 (one failing visible check), #22 (stacked UI rename; merge state unstable), #39 (four failing checks), and #49 (two failing checks). PR #47/#48 and their dependents remain stacked; passing visible checks are not independent approval or a merge authorization. `main`'s API protection state was reported as unprotected in the latest branch inventory; an administrator should verify rulesets and required checks.

## Validation evidence and limitations

### Local checks

- `python3 -m unittest scripts.test_forge_dev tests.test_dev_server -q`: **32 tests passed**. This includes the moved status service and tests for archived bundle paths, dry-run behavior, and brace diagnostics.
- `python3 scripts/forge_dev.py check repo --run`: **passed**. Repository validation checked 23 canonical Markdown documents, 227 relative links, 12 JSON configurations, and 23 pinned GitHub Actions after this status refresh.
- First-party Markdown scan: **337 files, zero missing/escaping local links**.
- `bash scripts/verify_imported_code_layout.sh`: **passed** (11 required C++ source paths, 60 archived TypeScript manifest markers, 14 external aliases).
- `python3 scripts/analyze_code_bundles.py`: inspected the three archived inputs (8,041 reported lines). `python3 scripts/integrate_code_bundles.py` completed its default dry-run (333 extracted sections; zero files created/updated). No active `src/` files were changed by that run.
- `python3 scripts/diagnostics/check_braces.py`: balanced for its default C++ input; this lightweight diagnostic is not a compiler check. `python3 -m py_compile` passed for moved/updated Python tools and tests. `python3 scripts/media/convert_webp.py --help` works without media dependencies.
- `git diff --check` passed.
- Focused Plan 04 verification: **21/21 reference benchmarks; 4/4 CLI negative controls; 118/118 C++ checks; both mutation checks killed**. The pytest suite was skipped because pytest is not installed; `tests/main_test.cpp` was skipped because `httplib` headers are missing. This is not a full application build/test.

CMake/CTest, pytest, Pillow, gTTS, ffmpeg/ffprobe, and the `new ui` npm dependency tree are unavailable locally. Media generation/conversion was not run. No submodule was initialized. Local limits are separated from hosted results.

### Hosted checks on the path-organization and handoff heads

On PR #50 head `9f66fe9a04206c78d641039db5a2a5e6cc097819`, `gh pr checks 50 --watch --interval 15` completed successfully: **9 summarized check rows passed**, including full Linux app build/package, C++ engine, React frontend, Python AI engine, Python/C++ validation, zero-dependency benchmarks, tooling, and stack/group verification. The `Publish tag release` job was **skipped**; no release was published. These results validate `9f66…` only.

On the subsequent exact head `4803ba57eb934c2399c047600596cb9cc587e68c`, eight check rows passed on their initial run; `Build Full App (Linux x86_64)` failed at `Smoke launch the full desktop application` with job exit code 28. The failed job was rerun on the same SHA (`gh run rerun 49225134893 --failed`) and completed successfully at `2026-12-14T06:32:15Z`: the full C++ build, CTest, desktop launch smoke, bundle/AppImage packaging, and packaged-AppImage smoke all passed. Final `gh pr checks 50` showed **all nine summarized rows passing** and `Publish tag release` skipped. The initial failure's exact cause is undetermined: GitHub exposed the step and exit code, but the hosted log/artifact download failed with EOF. No source files changed between the failure and rerun, so do not treat the first attempt as evidence of a confirmed source regression. At the time of the final query, PR #50 was open/draft against `main`, `MERGEABLE`/`CLEAN`, with no review decision. This was a same-SHA rerun; any newer PR head still needs its own check before promotion.

## Remaining owner actions / blockers

- The latest verified PR #50 check head is `4803ba57eb934c2399c047600596cb9cc587e68c`; verify the exact live head (including any newer documentation-only revision) and required-check policy before promotion. Obtain independent review and owner approval. Keep #50 draft; do not merge automatically.
- Full local CMake/CTest and pytest validation remain unavailable here; hosted full-app and Python checks passed on exact head `4803ba57…` after rerunning its initially failed full-app job. Run local equivalents in a provisioned environment if required.
- Verify `main` branch protection/rulesets, required checks, CODEOWNERS enforcement, protected tags, and release-environment approvals.
- Privately assess the seven AWS-access-key-shaped patterns previously found in generated UI bundles using authorized secret-scanning/provider tools. Authenticity remains unknown; values were not emitted.
- No first-party root `LICENSE` was found. Obtain owner/legal licensing decision before redistribution; complete package-specific provenance/version review for the large `codes/` collection.
- Preserve unique unassociated branch work, including the newly observed `arena/a7c07816-szm-forge`; do not bulk-delete no-unique/closed-with-unique references without current dependency and owner review.
