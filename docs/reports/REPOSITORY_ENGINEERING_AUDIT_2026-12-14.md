# Repository engineering audit and handoff — 2026-12-14

**Status:** engineering work in progress; this is a dated, evidence-backed audit, not a release, merge, or cleanup approval.

> **Snapshot chronology:** The detailed body below preserves its original `2026-12-14T02:41:55Z` branch/PR capture and worktree state. The machine-readable inventory was refreshed at `2026-12-14T05:33:19Z` (73 branches, 52 PRs, 34 open), including new stacked PRs #51 and #52. A later path-organization batch moved loose helpers, fixtures, demo media, imported bundles and the offline UI snapshot into role-specific directories; it reduced the tracked direct root tree from 102 entries (39 directories, 63 files) to 71 (37 directories, 34 files) while retaining the content. Those paths and local validation are summarized in [repository hygiene](../development/REPOSITORY_HYGIENE.md). The linked inventory is still the 05:33 remote snapshot, not final-head CI evidence. Use the [current status report](CURRENT_STATUS.md) and refresh the inventory before remote actions; do not read the original snapshot prose below as current state.

## Snapshot and scope

- Assigned work branch: `arena/b8e94723-szm-forge`; baseline `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. A fetch confirmed `origin/main` at the same SHA. The task branch had no remote head or PR at the start of this work.
- GitHub inventory captured at `2026-12-14T02:41:55.716186+00:00` using paginated branch/PR endpoints, per-PR detail/check/review queries, and exact-SHA GitHub compare requests. Full machine-readable evidence is in [BRANCH_PR_INVENTORY_2026-12-14.json](BRANCH_PR_INVENTORY_2026-12-14.json). This post-push point-in-time snapshot includes draft PR #50 at head `e512205bee1c96bfaa46d0d48159c733dbb542a8`; its 14 visible checks were pending. Re-run `python3 scripts/forge_dev.py inventory --github --compare --format json --output PATH` before acting.
- Local tracked tree at the baseline contains 184,089 entries: 184,087 file blobs and two gitlinks; tracked blob bytes total 4,064,951,390. `codes/` accounts for 182,426 blobs and 4,018,802,241 bytes. There are 4,425 blob-object groups with 21,551 repeated path occurrences; Git already deduplicates identical blobs, so these counts are **not** claimed as repository-storage savings. `force_push.sh` and `push.sh` are byte-identical disabled fail-closed entry points (same SHA-256); neither was executed.
- `external/glfw` and `external/imgui` are pinned gitlinks, uninitialized in this checkout. No submodule was downloaded or initialized.
- At the original 02:41 audit point, active native C++, React desktop, CAD/AI services, dashboard, assets, tests, and path layout were preserved and no source tree was relocated. The later root-path organization is documented separately in [REPOSITORY_HYGIENE.md](../development/REPOSITORY_HYGIENE.md); this older statement does not describe the final tree.

## Remote branch reconciliation

The remote branch endpoint returned 71 branches. GitHub's direct base-to-head comparisons classify them as 15 diverged, 32 ahead, 23 behind, and one identical to `main`. These are ancestry counts, not quality or cleanup decisions. The conservative classifications in the JSON inventory preserve all branch histories:

| Classification | Count | Disposition |
|---|---:|---|
| Active development (including stacked PR heads) | 27 | Preserve; review exact PR diff, checks, dependencies, and owner. |
| Active stack base for open PRs | 1 | `integration/release-candidate-2026-12-13` is the base for PRs #45 and #47; preserve it. |
| Blocked by checks/conflict | 5 | PR heads #19, #22, #39, #49, and #50; preserve and investigate. |
| Unassociated unique changes | 10 | No PR is associated with the branch head; identify owner and intent before any cleanup. |
| No unique commits vs `main` | 10 | Potential stale-reference candidates only; verify recovery/dependent references and obtain owner approval before cleanup. |
| Closed-PR branches with unique work | 3 | Preserve unique commits and recovery value. |
| Closed-without-merge branches with no unique commits vs `main` | 2 | Owner review only; do not delete automatically. |
| Post-merge branch with unique work | 1 | Preserve; inspect commits added after the merge. |
| Already integrated | 11 | Preserve history; any branch cleanup needs a separate owner decision. |
| Permanent baseline (`main`) | 1 | Keep as the repository authority; the branch API reports it unprotected. |

The 10 branches with unique changes but no PR associated with their head are: `arena/31110945-szm-forge`, `arena/53dbd695-szm-forge`, `arena/7af0cbe0-szm-forge`, `arena/d1bde831-szm-forge`, `arena/ff641187-szm-forge`, `feat/roadmap-00a-06a`, `feature/mechanical-attachments-precision-placement`, `integration/full-desktop-continuation`, `recovery/plan-06-grounded-ai`, and `release/full-desktop-stable`. The separate stack base `integration/release-candidate-2026-12-13` is not in that list because it is referenced by #45/#47.

The 10 branches with no commits unique from `main` are shown below as **review-only deletion candidates**, not as a safe-to-delete or approved deletion list. The current snapshot reports zero associated PRs, zero open PR dependents, and `protected=false` for each; owner intent, untracked recovery references, and other external refs still require confirmation.

| Branch | Exact head SHA | Compare ahead / behind | Associated PRs | Protected |
|---|---|---:|---|---|
| `arena/1e8bd304-szm-forge` | `4fd5f86ee9c50a3df0693af5a050169fa1cb0bfb` | 0 / 94 | none | false |
| `arena/4837937c-szm-forge` | `6e2a1077e764030fc93433d51fe6e74e9badcb45` | 0 / 109 | none | false |
| `arena/56452ae9-szm-forge` | `4305e861ebef6a02ec35b1bc89a5d499d2219db3` | 0 / 94 | none | false |
| `arena/b542ccbc-szm-forge` | `a13e79f04cf90c48a44556b0d0ba9665ca156d49` | 0 / 78 | none | false |
| `arena/bcaac371-szm-forge` | `47dd0046e35ff8ed4673fc82e92bc736260212f8` | 0 / 92 | none | false |
| `arena/bf7e9fb9-szm-forge` | `f2c84037225398b13c4f8db845440a729d4fac85` | 0 / 93 | none | false |
| `arena/c4164d50-szm-forge` | `13afdb1ab1b57ff063914d33ced7b9f3cc8e89ed` | 0 / 93 | none | false |
| `arena/c5180c44-szm-forge` | `3c22483ab9c2777956da27b0527d6e0444fa6775` | 0 / 94 | none | false |
| `recovery/plan-01-unified-project` | `42f9d0a62ffb5b1f36e242c6cc5bc8e0af2ec71d` | 0 / 75 | none | false |
| `refactor/arch-cleanup` | `ac252689b9c8e5f13a1bb447ad109980a2c12d7d` | 0 / 132 | none | false |

No branch was deleted. Require an owner/repository-maintainer confirmation and repeat the compare/reference checks immediately before any deletion.

## Pull requests and dependencies

There are 50 PRs: 32 open and 18 closed, including 12 merged. PRs #24–48 are all open drafts; 24 show only successful visible checks and #39 has four failing checks. PR #49 (`arena/43769201-szm-forge` → `main`) is open and non-draft, with `mergeable_state=unstable`, 4 successful, 2 failing, and 2 pending checks; the full-app build and React frontend checks failed while two `verify-stack` jobs were in progress. This task's draft PR #50 targets `main` at head `e512205bee1c96bfaa46d0d48159c733dbb542a8`; its `mergeable_state=unstable` and 14 visible checks were pending. PRs #44–48 report `mergeable_state=clean`, which is not proof that required checks or approvals passed. `reviewDecision` is not reported and `latestReviews` is empty for #24–50; this is not evidence of required-review approval. Check rollups do not identify which checks an administrator requires.

The table's ahead/behind column is GitHub's direct exact-SHA compare. The separate `changed_files` count is the PR review scope. In particular, #46's direct compare reports 2 ahead / 107 behind because its base/head ancestry differs; its GitHub PR three-dot diff is one file (+159/−0). Do not substitute the direct ancestry count for the PR diff.

| PR | Title | Head SHA | Base branch | Files | Additions / deletions | Direct compare ahead / behind | Visible checks | Review decision |
|---:|---|---|---|---:|---:|---:|---|---|
| #24 | Assignment 001: record candidate integration baseline | `84a01c3931a1` | `main` | 16 | +1,008 / 0 | 2 / 0 | 6 pass, 0 fail | not reported |
| #25 | Assignment 007: mixed-unit baseline (blocked on 003/005) | `3ca83fb14cdb` | `main` | 2 | +118 / 0 | 1 / 0 | 6 pass, 0 fail | not reported |
| #26 | Reject dangling project joints and recover historical v1 files | `ebbcb20ca6e2` | `main` | 4 | +169 / −6 | 1 / 0 | 6 pass, 0 fail | not reported |
| #27 | Assignment 002: independent metrology pack for the bolted plate | `ff5dd6d7b5e7` | `main` | 14 | +1,512 / 0 | 1 / 0 | 8 pass, 0 fail | not reported |
| #28 | Assignment 012: preliminary M8 and material traceability | `4a110c345d7d` | `main` | 11 | +217 / −16 | 1 / 0 | 6 pass, 0 fail | not reported |
| #29 | Assignment 014: editable exact plate extrusion (prerequisite gates pending) | `64234e3628f6` | `main` | 5 | +480 / −9 | 2 / 0 | 7 pass, 0 fail | not reported |
| #30 | 016: Verify box mass, units and placed inertia on OCCT and triangulated paths | `df860764cf11` | `main` | 3 | +341 / −27 | 1 / 0 | 6 pass, 0 fail | not reported |
| #31 | CAD: reconcile BOM masses by material and geometry | `37819c080577` | `main` | 4 | +259 / −62 | 1 / 0 | 6 pass, 0 fail | not reported |
| #32 | Assignment 010: persist CAD documents and expose revision conflicts | `48fe9156b5a9` | `main` | 23 | +2,931 / −121 | 7 / 0 | 7 pass, 0 fail | not reported |
| #33 | Assignment 017: Represent thread geometry and nominal mating limits | `4e0439f4b238` | `main` | 9 | +811 / −112 | 1 / 0 | 6 pass, 0 fail | not reported |
| #34 | Assignment 009: route standard-part exports by representation | `13de1f73a80e` | `main` | 8 | +814 / −253 | 1 / 0 | 6 pass, 0 fail | not reported |
| #35 | 006 · Repair physical dimensions on DXF import (F01) | `8dff299cb581` | `main` | 20 | +2,737 / −153 | 1 / 0 | 8 pass, 0 fail | not reported |
| #36 | fix(cad): compute assembly bounds in the world frame (#018 / F05) | `3db8206d0f62` | `main` | 12 | +1,801 / −26 | 6 / 0 | 7 pass, 0 fail | not reported |
| #37 | Assignment 015: datum-referenced plate clearance hole (prerequisites pending) | `a9474cdccfae` | `main` | 8 | +1,029 / −94 | 1 / 0 | 6 pass, 0 fail | not reported |
| #38 | 004: Qualify exact CAD kernel runtime and capability probe | `e844ec377e68` | `main` | 8 | +895 / −14 | 1 / 0 | 6 pass, 0 fail | not reported |
| #39 | feat(assembly): two-plate bolted joint (task 020) | `45d3082f1464` | `main` | 24 | +5,364 / −1 | 3 / 0 | 2 pass, 4 fail | not reported |
| #40 | Assignment 003: integrate reviewed USD and M8 thread repairs | `0764efa49a6f` | `main` | 16 | +641 / −23 | 7 / 0 | 7 pass, 0 fail | not reported |
| #41 | feat(sketch): constrain plate sketch in real units (013) | `0cdae32b83af` | `main` | 15 | +3,429 / −338 | 1 / 0 | 6 pass, 0 fail | not reported |
| #42 | Assignment 011: expose only buildable catalogue combinations (F08) | `5e00958cb8de` | `main` | 17 | +7,737 / −97 | 6 / 0 | 8 pass, 0 fail | not reported |
| #43 | Assignment 005: canonical part and revision contract with shared fixture | `61b8e4414fbc` | `main` | 12 | +2,124 / −6 | 1 / 0 | 6 pass, 0 fail | not reported |
| #44 | Release integration: reproducible desktop launch and assignments 001–010 | `9a6577cbde10` | `main` | 290 | +24,193 / −602 | 43 / 0 | 10 pass, 0 fail | not reported |
| #45 | Release repair: harden candidate 2026-12-13 (28 scoped fixes) | `56e23a34bd31` | `integration/release-candidate-2026-12-13` | 53 | +3,094 / −463 | 28 / 0 | 8 pass, 0 fail | not reported |
| #46 | Gate 150 assignments on reviewed inputs and fix exact metrology checks | `76fb563503c2` | `fix/release-candidate-hardening-2026-12-13` | 1 | +159 / 0 | 2 / 107 | 2 pass, 0 fail | not reported |
| #47 | fix: F11/F12 sketch extrusion unit validation and geometry checks | `c4f1164e5205` | `integration/release-candidate-2026-12-13` | 217 | +4,571 / −839 | 32 / 0 | 7 pass, 0 fail | not reported |
| #48 | Validate physical sketch joins in CAD and the editor, and replay the downloaded build | `86967f4b900b` | `recovery/fix-f11-f12-2026-12-13` | 17 | +784 / −273 | 3 / 0 | 5 pass, 0 fail | not reported |
| #49 | Assignment 007: normalize mixed-unit viewport operations | `90cefe8c4efd` | `main` | 29 | +2,607 / −192 | 2 / 0 | 4 pass, 2 fail, 2 pending | not reported |
| #50 | chore(governance): add repository tooling and controls | `e512205bee1c` | `main` | 41 | +8,779 / −75 | 1 / 0 | 0 pass, 0 fail, 14 pending | not reported |

Stack edges inferred from base/head refs: PR #46 targets #45's head branch; PR #48 targets #47's head branch. PRs #45 and #47 both target `integration/release-candidate-2026-12-13`, which has no PR as its own head. Other task prerequisites described in titles/bodies (for example #25's stated 003/005 blockers) are semantic dependencies and are not inferred from branch ancestry; confirm them against the task owner/registry before dispatch. A separate assignment board on an unmerged branch is proposed, not the canonical registry on this baseline.

## Recommended PR integration order — review plan only

1. Review PR #50 independently against `main` because it changes repository governance and CI. It remains a draft with pending checks at the captured head; merge only after exact-head checks/reviews and explicit release-owner approval. This agent did not merge it.
2. PRs #45 and #47 are sibling candidates to the same release-candidate base. Test and review their combined tree before promoting either. If the release owner accepts the stack, #46 follows #45 and #48 follows #47, with each dependent PR retested against the exact parent head.
3. Confirm PR #25's stated task prerequisites with the task owner; its title says it depends on Assignments 003 and 005 (#40 and #43), so do not promote #25 ahead of those gates without explicit evidence.
4. Keep PR #49, #19, #22, and #39 blocked until their failures, pending/canceled checks, or conflicts are resolved on exact heads. Review PR #44 as a separate main-based candidate; do not combine it with the release-candidate stack by inference.

This is a dependency-based review order, not merge authority. Green checks, draft state, or branch classifications do not authorize promotion.

## Branch deletion and PR closure disposition

The 10 no-unique-commit branches listed above are the only review-only deletion candidates supported by this snapshot: each is 0 commits ahead of `main`, has no associated PR or open PR dependent, and is reported unprotected. This is not sufficient authority to delete; confirm the owning user, recovery references, and current exact head immediately before any proposed cleanup. No deletion was performed. All 10 branches with unassociated unique commits, all three closed-PR branches with unique work, the post-merge unique branch, and the `integration/release-candidate-2026-12-13` stack base remain preserved.

All 32 open PRs in the snapshot have at least one commit ahead of their exact base; there is no zero-unique-commit open PR closure candidate. In particular, do not close blocked PRs #19, #22, #39, #49, or #50 based on failed, pending, canceled, or unknown checks. PRs #7–10 and #12–13 are already closed without merge and retain unique branch work; keep their recovery history. No PR closure was performed.

## Checks, runs, and release evidence

- PR #44 head `9a6577cbde105abc64bcfb2ba58d53b1cbfa9362`: full build run [48995066528](https://github.com/Enigmaticzain/szm_forge/actions/runs/48995066528) succeeded. Current PR rollup: 10 visible checks pass.
- PR #45 head `56e23a34bd31f726063f13ae99ca53b97a2b7509`: 8 visible checks pass. Its change includes pinned submodule checks, separate Python runtime environments, exact/mesh CAD tests, packaging and smoke checks; no local full build of that PR was run here.
- PR #46 head `76fb563503c29277b20ba2ddcad1519dbd7ddc5c`: 2 visible checks pass; GitHub's three-dot diff is `REPAIR.md` only. No review approval is reported.
- PR #47 head `c4f1164e520521d271626fa5faa396a608f6cd13`: 7 visible checks pass now. An earlier full build [49142674442](https://github.com/Enigmaticzain/szm_forge/actions/runs/49142674442) failed at “Verify Python services and isolated CAD backends”; failure logs could not be retrieved, so root cause remains unknown.
- PR #48 head `86967f4b900bfefca1635a841a4810d6dd13e23f`: 5 visible checks pass. Full build [49174704825](https://github.com/Enigmaticzain/szm_forge/actions/runs/49174704825) succeeded; a `release.json` on the separate, unmerged `arena/ff641187-szm-forge` planning branch names review base `56e23a34bd31f726063f13ae99ca53b97a2b7509`, approved base `86967f4b900bfefca1635a841a4810d6dd13e23f`, tree `a47ff477d175814a097c3e418a10571e999038ce`, run `49174704825`, and artifact `16702560457`. That record is scoped to tested Linux and excludes hardware/device/dataset reservations, cold install without source, graphical restart after rollback, and an exact OCP rerun on a real-libGL host. It is branch-local evidence, not stable-release approval on `main`.
- PR #49 head `90cefe8c4efdf56005e0a13f707a79502b4985d6` is 2 commits ahead / 0 behind `main`, with 29 files in its three-dot diff. The captured rollup shows full build [49199221125](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199221125) failed; React frontend job [49199236289](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199236289) failed; two `verify-stack` jobs [49199236267](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199236267) and [49199221143](https://github.com/Enigmaticzain/szm_forge/actions/runs/49199221143) were still in progress. Build C++ and Python checks passed in the visible rollup. Root causes and final pending statuses were not established in this snapshot; keep #49 open and investigate the exact head.
- Draft PR #50 was created at `2026-12-14T02:41:13Z` against default branch `main`, using exact baseline SHA `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41` and initial pushed head `e512205bee1c96bfaa46d0d48159c733dbb542a8`. Its post-push snapshot at 02:41:55Z shows all 14 visible checks pending, including developer tooling, the full-app build, integration checks, frontend/Python jobs, and Plan 04 verification. No review decision was reported; do not infer authorization from the draft or `mergeable_state=unstable`. The live PR URL is [#50](https://github.com/Enigmaticzain/szm_forge/pull/50).
- The two previously unpolled runs completed successfully at head `964ae541af9d3df0ad54c062a90423988cde2d09` on `arena/ff641187-szm-forge`: [49193345034 integration](https://github.com/Enigmaticzain/szm_forge/actions/runs/49193345034) and [49193345043 full build](https://github.com/Enigmaticzain/szm_forge/actions/runs/49193345043). The head branch has no associated PR in the snapshot.
- PR #39's four failing contexts are Full App Build, two `verify-stack` jobs, and Build C++ Engine at head `45d3082f1464d7022eca22586be49a957657e97e`. Runs [48956677752](https://github.com/Enigmaticzain/szm_forge/actions/runs/48956677752), [48956677793](https://github.com/Enigmaticzain/szm_forge/actions/runs/48956677793), and [48956680883](https://github.com/Enigmaticzain/szm_forge/actions/runs/48956680883) identify the failing steps, but not the root cause. Keep #39 draft and blocked until investigated.
- PR #19 also has a failing full build ([48086437420](https://github.com/Enigmaticzain/szm_forge/actions/runs/48086437420)). PR #22 has a cancelled full build ([48080042986](https://github.com/Enigmaticzain/szm_forge/actions/runs/48080042986)); a cancelled check is not a pass. UI/E2E failures on earlier #44 heads are [48985632518](https://github.com/Enigmaticzain/szm_forge/actions/runs/48985632518), [48985632564](https://github.com/Enigmaticzain/szm_forge/actions/runs/48985632564), [48992373871](https://github.com/Enigmaticzain/szm_forge/actions/runs/48992373871), and [48992378420](https://github.com/Enigmaticzain/szm_forge/actions/runs/48992378420); later #44 head run #48995066528 passed. Do not treat earlier failures as current-head failures without matching the SHA.
- `gh run view --json jobs` exposed failing step names for the cited runs. `gh run view --log-failed` returned EOF for the historical failures, so detailed error logs/root causes remain **unknown**, not resolved.

## Security, governance, and remaining blockers

- The GitHub branch API reports `main.protected=false`; detailed ruleset/branch-protection access returned 403. `.github/CODEOWNERS` added in this work is only a review signal; only a repository administrator can configure and verify enforcement. The full-build release job now names a `release` environment, but required reviewers/allowed tags must still be configured and verified by an administrator. Repository `security_and_analysis` metadata was not available in the earlier API response.
- `SECURITY.md`, `CONTRIBUTING.md`, issue forms, a PR template, central agent adapters, and safe branch/commit/PR/release guidance were added in the task work. GitHub Actions now specify read-only contents permissions except a separate tag-release job, and action references are pinned to the commit SHAs resolved from their upstream tags during this audit. Runtime tests in the actual agent clients have not been run.
- A pattern-only scan of the baseline's tracked generated bundles found 5 AWS-access-key-shaped matches in `new ui/dist/index.html` and 2 in `webui/dist/index.html`. Values were withheld; context was opaque/minified or base64/WASM-like; authenticity is **unverified**. Do not paste values into issues or logs. A maintainer should assess with authorized secret-scanning/provider audit tools before packaging or publication; no rotation conclusion is supported here.
- Local Python service tests remain blocked because `pytest` is not installed. CMake/CTest are unavailable, and frontend dependencies are absent (`node_modules` not present at the inspected UI roots). Full C++/desktop/AppImage, Python service, UI/Vitest/Playwright, and integration builds were not run locally. Historical hosted passes are SHA- and scope-specific.
- No owner authorization is recorded for merging, stable release, destructive cleanup, remote branch deletion, or history changes. Do not perform any of those actions.

## Next assignments and accountable owners

These are recommendations for the repository/release owner to assign; no one is auto-assigned by this snapshot.

| Next work | Suggested owner | Blocker / exit evidence |
|---|---|---|
| Configure and verify `main` required checks/reviews, CODEOWNERS enforcement, protected tag rules, and the `release` environment reviewers | Repository administrator | Admin access; publish the exact ruleset and tested workflow behavior. |
| Diagnose the visible failures on PRs #19, #39, and #49; decide whether PR #22 needs a rerun | Each PR owner with Plan 00/release integration owner | Failure logs/root cause and fresh checks on the exact heads; canceled is not pass. |
| Reconcile task #007 / PR #25's stated #003/#005 prerequisites with the current task owner | Plan/task owner | Record semantic dependencies and status transition in the canonical issue/PR before dispatch; branch ancestry alone does not encode this gate. |
| Privately assess the seven generated-bundle AWS-key-shaped matches | Security/release owner | Authorized scanner/provider audit; confirm false positive or rotate/revoke if authenticated. Do not copy values into issues or logs. |
| Review the open draft release stack #44–48 and the separate `arena/ff641187-szm-forge` planning/approval records | Release owner and independent reviewer | Verify combined tree, exact bases, tests, artifact provenance, scope caveats, and approval authority; no automatic promotion. |
| Triage the 10 unassociated unique branches and 10 no-unique branches | Branch owners/maintainer | Identify purpose, dependent refs, recovery value, and next PR; no branch deletion without explicit approval. |
| Independently review draft PR #50 on its exact pushed head | Repository maintainer/assigned reviewer | Confirm final head, diff, checks, ownership, and target; no merge authorization is implied. |

## Work delivered on this task branch

- Added a standard-library developer tool for read-only diagnostics, scoped check previews, canonical-roadmap task listing, safe local-link/agent-config/disabled-helper validation, and paginated read-only GitHub branch/PR inventory with compare, check, review, and stack-dependency evidence.
- Added focused unit tests; central contribution/security/agent workflow documentation; thin Copilot/Cursor/Windsurf/Continue/Kiro/Claude/Gemini/Roo/Qoder adapters; and removed machine-specific repository paths from Claude/Qoder graph hooks and the tracked Gemini MCP backup.
- Added issue/PR templates and CODEOWNERS, expanded the developer CI gate, pinned 23 GitHub Action uses to full commit SHAs, reduced workflow token permissions, aligned integration Node.js to 22, validated `merge_ref` via an environment variable/ref check, and isolated tag-release write permission.
- Added release/rollback guidance and a dated path-preserving hygiene record. No application source/features, vendor trees, submodule pins, generated bundles, or assets were deleted or moved.

## Verification and next safe action

At the latest local check point: `python3 -m unittest scripts.test_forge_dev -v` passed 25 tests; `python3 scripts/forge_dev.py validate` passed 16 canonical Markdown files, 108 relative links, 12 JSON configurations, and 23 pinned GitHub Action references; `forge_dev.py check repo --run` passed. JSON, first-party shell scripts, and the Claude/Qoder hook command syntax checks passed without executing hooks. Temporary `js-yaml` parsing accepted all 10 workflow and issue-template YAML files, and `@actions/expressions` parsed all 18 embedded workflow expressions. The checkout-depth expression evaluated to `1` for an empty `merge_ref` and `0` for a non-empty branch name. These checks do not cover all workflow schema or runner behavior: dedicated `actionlint` and GitHub-hosted workflow validation remain outstanding. Re-run checks after any final edits. Local heavyweight/product checks above remain blocked or not run.

At the inventory capture, this task was committed and pushed as `e512205bee1c96bfaa46d0d48159c733dbb542a8`, with draft PR #50 open to `main`; its 14 visible checks were pending. This is a snapshot, not a claim about their current state or approval. Re-fetch the current PR head and check rollup before acting. Next: let GitHub validate workflow/schema and runner behavior, resolve any failures on the exact head, and obtain independent review. Keep the PR draft until its scope, evidence, dependencies, and owner authorization are reviewed. Do not merge it to `main` or treat green checks as release authority.
