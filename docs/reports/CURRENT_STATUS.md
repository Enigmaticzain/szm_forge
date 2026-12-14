# Current project and repository status

**Snapshot:** 2026-12-14T05:33:19.909147+00:00 (UTC). This is an evidence summary, not a release, certification, merge, cleanup, or administrative approval. Refresh the linked GitHub inventory and verify exact SHAs/checks before acting.

## Executive status

- **Product:** active engineering prototype. The current product roadmap remains in progress. A source directory, UI screen, route, benchmark, or successful build is not by itself proof of an end-to-end engineering capability. This repository is not a certified design or safety tool.
- **Canonical execution plan:** [December 7 roadmap](../../agent_plans/roadmap_2026-12-07/plan.md), [execution and ownership](../../agent_plans/roadmap_2026-12-07/EXECUTION.md), and [baseline gates](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md). The December 6 plan and older numbered plans remain context/crosswalk, not a second current assignment registry.
- **Integration authority:** default branch `main` is at `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` in the captured inventory. The current governance/tooling PR #50 is a **draft** against that base. The inventory capture at `2026-12-14T05:33:19Z` predates the navigation/repository-organization changes in this PR; its #50 head and checks describe `e4df09d…` and do not validate the subsequent changes. Draft status and green checks do not authorize merge.
- **No remote cleanup or promotion:** no branch deletion, PR closure/merge, history rewrite, release, or administrative permissions change was performed as part of this audit.

## Repository inventory and architecture

At the captured PR #50 head, the tracked root contained **102 paths: 39 directories and 63 files**, excluding `.git`. The navigation changes add files under existing directories and no top-level path. The tracked tree at the PR #50 head `e4df09d…`, before these changes, contained **184,107 entries: 184,105 blobs and two submodule gitlinks**. These are pre-change tracked-tree counts and exclude all subsequent changes in this PR. These are path/object counts, not repository download size. `codes/` accounts for **182,426 blobs and 4,018,802,241 bytes of uncompressed blob content**; do not treat this as approval to trim vendor trees or rewrite history.

| Area | Classification and evidence |
|---|---|
| `src/`, root `CMakeLists.txt` | Native C++ application/modules; actual source sets vary by light/full-desktop CMake options. CMake/CTest were unavailable in the audited local environment. |
| `new ui/` | Active React/Vite desktop UI referenced by build/package workflows. Path contains a space. UI dependencies and Playwright browser were not installed locally at capture. PR #22's proposed `desktop-ui/` rename remains unintegrated because its full-app run was cancelled before packaging verification. |
| `ai_service/`, `cad_service/` | Separate Python engineering/CAD service surfaces. A service route or adapter does not establish that optional external engines are installed or validated. |
| `webui/`, `website/`, `visualization new/`, `szm-autonomous-offline-system/` | Distinct front-end/package surfaces. Their relationship, deployment status, and shared state must be proved per workflow; do not merge or rename by name similarity. |
| `tests/`, `scripts/`, `.github/workflows/` | Engineering tests, developer helpers, CI, and packaging. Evidence is scoped to exact commits and commands. |
| `codes/`, `external/`, `external_projects/` | Vendor/reference snapshots, links, and pinned submodules. Preserve per-tree notices. Alias repairs and path policy are documented in [`codes/README.md`](../../codes/README.md), [`external/README.md`](../../external/README.md), and [`external_projects/README.md`](../../external_projects/README.md). |
| `old_versions/`, `upgrades/`, `temp_offline_extract/`, `experimental/`, `code`/`code2`/`code 3` | Historical, imported, temporary, or experimental material. Retain until unique content, references, licensing, and restoration value are reviewed. No source tree was moved or deleted in this audit. |

See the [system/source overview](../architecture/SYSTEM_OVERVIEW.md), [repository map](../development/REPOSITORY_MAP.md), and [hygiene inventory](../development/REPOSITORY_HYGIENE.md) for path-by-path evidence and boundaries.

## GitHub branches and pull requests

The read-only inventory captured **73 branches**, **52 total PRs**, **34 open PRs**, and **18 closed PRs**. The previous `2026-12-14T02:41:55Z` capture showed 71 branches, 50 PRs, and 32 open. Owner-authored PRs #51 and #52 appeared by the refreshed 05:33 UTC capture; this task did not create, close, merge, or delete any remote branch/PR. Full exact head/base SHAs, direct compare counts, per-PR changed-file counts, dependencies, check rollups, visible reviews, and conservative branch classifications are in [`BRANCH_PR_INVENTORY_2026-12-14.json`](BRANCH_PR_INVENTORY_2026-12-14.json). The inventory is a point-in-time snapshot; the code only infers stack edges from PR base branch names, not semantic engineering prerequisites.

### Branch classifications in the captured snapshot

| Classification | Count | Safe next step |
|---|---:|---|
| Active development | 24 | Preserve; review exact diff, owner, checks, and dependencies. |
| Active development (stacked PR) | 6 | Preserve stack order; do not merge a child before its base. |
| Active stack base | 1 | Preserve while open dependents exist. |
| Unassociated unique changes | 10 | Identify intent and owner; preserve. |
| No unique commits versus default | 10 | Review recovery references and owner intent; not an automatic deletion list. |
| Blocked by checks or conflict | 4 | Diagnose exact head, pending check, or conflict; preserve while unresolved. |
| Closed-PR branches with unique work | 3 | Preserve unique changes/history. |
| Closed without merge / owner review | 2 | Preserve until recovery value is reviewed. |
| Post-merge unique work | 1 | Inspect commits added after the merge; preserve. |
| Already integrated | 11 | Preserve history; any branch cleanup requires a separate owner decision. |
| Permanent baseline | 1 | Keep `main` as the integration authority. |

### Selected open PR gates

| PR | Observed state at capture | Disposition |
|---:|---|---|
| [#21](https://github.com/Enigmaticzain/szm_forge/pull/21) | 207 proposed renames; its visible checks passed. | Review the alias/layout portions against current source; do not accept the obsolete TypeScript extraction checks without the archival distinction now documented in the layout verifier. |
| [#22](https://github.com/Enigmaticzain/szm_forge/pull/22) | 193 proposed renames; dependent on #21. The full-app job was cancelled at the 45-minute limit while UI build/test was running. | Keep separate; package/launch verification is incomplete. Do not bulk-move the desktop UI. |
| [#19](https://github.com/Enigmaticzain/szm_forge/pull/19) | One visible failing check. | Preserve; diagnose on its exact head. |
| [#39](https://github.com/Enigmaticzain/szm_forge/pull/39) | Four visible failing checks. | Preserve; failure details/root cause require the PR owner and CI logs. |
| [#47](https://github.com/Enigmaticzain/szm_forge/pull/47) / [#48](https://github.com/Enigmaticzain/szm_forge/pull/48) | Stacked release/approval work; PR #47's dispatcher tests pass, but its schedule remains HOLD and lacks a verified crosswalk to current roadmap ownership. | Keep on hold; F11/F12 and independent F13 packaged-build replay remain gates. Do not dispatch its unapproved cards. |
| [#49](https://github.com/Enigmaticzain/szm_forge/pull/49) | Two visible failures; the failed-job logs/artifacts were unavailable and exact cause remains unknown. | Preserve; investigate and rerun the exact head. |
| [#51](https://github.com/Enigmaticzain/szm_forge/pull/51) | One commit / two files, based directly on PR #48's head; all three visible checks now pass and GitHub reports a clean mergeable state. No review decision was reported. | Preserve as a stacked draft. Review the open-sketch guard/tests on the exact head and coordinate shared `cad_service/main.py` ownership; do not merge independently of #48. |
| [#52](https://github.com/Enigmaticzain/szm_forge/pull/52) | Two commits / 19 files, based directly on PR #48's head; both visible `verify-stack` checks pass, mergeable state clean, no review decision reported. | Preserve as an active stacked draft. Review the agent-coordination plan and file scope on the exact head; coordinate with #48 before promotion. |
| [#50](https://github.com/Enigmaticzain/szm_forge/pull/50) | Draft to `main`; at head `e4df09db1e44cf8d3b82e22f50e53faf4570fec7`, 41 changed files and 11 visible successful/neutral/skipped checks, no visible failures/pending checks. Requiredness and review approval were not reported. | Continue as draft while navigation/audit changes are validated; obtain independent review. No merge authorization is implied. |

Of the 34 open PRs, the inventory classified 30 as active development/draft review and four as blocked by failing, incomplete, or pending checks/conflict. Of the 18 closed PRs, 12 are reported merged and six closed without merge. Other open PRs are not automatically safe because their visible checks pass. The inventory does not establish which checks are required, whether all reviewers approved, or whether a proposal is semantically complete. GitHub reported `main` as unprotected in the branch API; branch-protection/ruleset details were not available to this audit. An administrator must verify enforcement.

## Validation evidence and local limitations

### Locally observed

- `python3 -m unittest scripts.test_forge_dev -v`: **26 tests passed** after the new navigation/link-parser checks.
- `python3 scripts/forge_dev.py validate`: **19 canonical Markdown documents, 210 relative links, 12 JSON configurations, and 23 pinned GitHub Action references**; policy checks passed. `python3 scripts/forge_dev.py check repo --run` also passed on the current worktree.
- Environment observed by `python3 scripts/forge_dev.py doctor`: Python 3.11.2, Node.js 22.22.3, npm 10.9.8, and g++ 12.2.0. CMake, CTest, pytest, and Chromium/Playwright browser cache were not present. The checkout is shallow and `external/glfw` / `external/imgui` submodules are uninitialized.
- The previous `scripts/verify_imported_code_layout.sh` failed on `module_010_1/index.ts`, a retired TypeScript prototype absent from the active source tree. The revised checker now passes: 11 active C++ paths, 60 safe archived `module_*` manifest records, and all 14 tracked source aliases resolve. This is layout evidence, not a native build.
- `python3 scripts/verify_plan04_physics.py --jobs 2 --out /tmp/szm-forge-plan04-status.json`: **PASS in 23.5s** for 21/21 Python reference benchmarks, 4/4 CLI negative controls, 118/118 C++ Plan 04 checks, and both mutation checks killed. Pytest was skipped because pytest is not installed; `tests/main_test.cpp` was skipped because `httplib` headers are missing. Product UI, service, native CMake, and packaging validation have not been rerun locally in this environment.

A repository-wide first-party Markdown scan (336 files, excluding vendor/submodule/build output while including the repository's vendor/alias index READMEs) reports **zero missing or escaping local links**. The canonical navigation/architecture/current-status set is additionally enforced by `forge_dev validate`.

### Hosted evidence at the captured PR #50 head

The current inventory reported 11 visible successful/neutral/skipped checks and no visible failures or pending checks on `e4df09d…`. These included the [Full App Build & Release Linux job](https://github.com/Enigmaticzain/szm_forge/actions/runs/49200318971/job/151356163064), developer tooling, integration checks, React build, Python AI service, and Plan 04 validation. The full-app workflow on branch pushes runs the C++/UI/Python gates, desktop smoke, and bundle/AppImage packaging/smoke; this result is attached to `e4df09d…`, not to later commits. A skipped publish-tag job is not a release; check requiredness, job details, artifacts, and review approval independently.

### Security and provenance blockers

- A prior pattern-only scan found **seven AWS-access-key-shaped strings in tracked generated bundles** (`new ui/dist/` and `webui/dist/`). Their authenticity is unknown; no values were emitted. This is not a confirmed credential finding. A security/release owner should privately use authorized secret-scanning/provider tools to determine whether they are false positives or require rotation/revocation.
- No first-party root `LICENSE` was found in the audited root. Third-party package licenses remain in their source trees. The owner/legal reviewer must select and document first-party project licensing before redistribution; do not infer a license from dependencies.
- The large `codes/` source trees do not have repository submodule pins for their contents. Folder suffixes are not commit hashes. Exact upstream versions/provenance and nested notices require a dedicated package-by-package review before vendoring or publishing artifacts.

## Recommended next assignments

| Assignment | Suggested owner | Exit evidence |
|---|---|---|
| Re-run and independently review draft PR #50 after documentation/path work | Repository maintainer / reviewer | Exact head, full checks, required-review state, accurate PR summary; leave draft until approved. |
| Verify `main` branch rules, required checks, CODEOWNERS enforcement, protected tags, and release-environment reviewers | Repository administrator | Readable ruleset/policy and tested enforcement. Admin API access was unavailable here. |
| Diagnose #19, #39, #49 and decide whether #22 needs a new packaged-build run | Each PR owner + release/Plan 00 owner | Root cause, scoped diff review, fresh exact-head checks and artifact smoke. |
| Resolve PR #47's HOLD gates and crosswalk to current batch IDs/owners | Release and task owners | F11/F12 evidence, independent F13 packaged-build replay, exact approved base, explicit assignments. |
| Privately assess the seven generated-bundle patterns | Security/release owner | Authorized scanner/provider result; no pattern values in issues, logs, or public reports. |
| Review root first-party license and vendor snapshot provenance | Repository owner/legal + dependency owners | Approved first-party license decision and package-specific upstream SHA/license/notice manifest. |
| Triage unassociated and no-unique remote branches | Branch owners/maintainer | Purpose, dependent refs, recovery value, and explicit owner decisions; no automatic deletion. |
