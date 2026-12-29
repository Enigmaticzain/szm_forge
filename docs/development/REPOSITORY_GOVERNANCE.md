# Repository governance — permanent working system

**Audit and establishment date:** 2026-12-26 · **Audited `main`:** `7eba4da4d17e317cf725381fb25022b128dc5ca4` ("Merge pull request #187")
**Canonical entry point:** root [`AGENTS.md`](../../AGENTS.md) (binding summary in its *Repository governance* section). This document is the detailed, audited reference behind that summary. If the two disagree, `AGENTS.md` wins and this document must be fixed in the same change. The owner record in [`agent_plans/record.json`](../../agent_plans/record.json) and the [single execution plan](../../agent_plans/README.md) remain authoritative for scheduled engineering work; this document governs *how* work is coordinated, integrated and cleaned up, for humans and AI agents alike.

Completing a task means implementation **plus** verification, integration, documentation and cleanup. An unverified implementation is never "complete".

---

## 1. Audit snapshot (before cleanup, 2026-12-26)

| Area | Finding |
|---|---|
| Branches | **204** remote branches: `main`, 155 hosted-agent `arena/<id>-szm-forge`, 48 other named branches |
| Open pull requests | **56** (42 draft, 14 ready-for-review). 4 target a non-`main` base (stacked chains) |
| Open issues | **2** genuine issues (#101, #107); both blocked on integration of their fix PRs, neither resolved on `main` |
| Labels | Only the 9 GitHub defaults existed; no project taxonomy |
| Agent instructions | Strong existing system: canonical `AGENTS.md` (171 lines) with provider stubs (`CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `.cursor/rules/00-szm-forge.mdc`, `.continue/rules/szm-forge.md`, `.kiro/steering/code-review-graph.md`, `.cursorrules`, `.windsurfrules`, `.agent-skills.md`) — **all verified to reference `AGENTS.md`**. Skills under `.agents/skills/` and `.claude/skills/` |
| CI/automation | 15 workflow files on `main`: repository hygiene/guard, agent continuity (required return), integration, pipeline, full build, verify-stack, verify-delivery, forge dispatch, developer tooling, external solvers, plan04, plate extrusion, root consolidation, plus 2 inert dated owner one-shots (2026-12-16, exact-`before`-SHA guarded — they can never run again). GitHub also lists 3 active workflows (`Repository path inventory`, `Exact uploaded package replay`, `Set 2 independent qualification replay`) whose files are **not** present at the audited SHA — see §8 |
| Root directory | 23 top-level directories plus many loose scripts. One clear defect: a 22 MiB presentation binary with spaces and an em-dash in its filename at the root |
| Tracked tree | 185,148 files; `codes/` alone holds 182,426 files of pinned third-party snapshots (Babylon.js, PyTorch, React, three.js, …). Repository size ≈ 1.7 GiB. This is a provenance/size decision for the owner (§9), **not** something to delete casually |
| Repository settings | `delete_branch_on_merge` **off**; no visible branch protection (protection API returns 403 to this session's integration token); no `.github/dependabot.yml` |

### What was already good (preserved, not reinvented)

`AGENTS.md` as the single canonical agreement; provider files as thin stubs pointing at it (no contradictory copies — the one intentional duplication is the identical legacy pair `.cursorrules`/`.windsurfrules`, whose filenames are required by those tools and which `scripts/repo_guard.py` requires to exist); issue forms (bug/feature/task-assignment), PR template with continuity/evidence sections, `CODEOWNERS`, `SECURITY.md`, the read-only `repo_guard.py` hygiene CI, the single-plan dispatch system (`scripts/plan.py`, `scripts/returns.py`, `scripts/finish.py`, `docs/reports/`), and `docs/development/REPOSITORY_CONSOLIDATION.md` / `REPOSITORY_HYGIENE.md` histories. No `.github/instructions/` directory was created: Copilot's canonical file already exists at `.github/copilot-instructions.md`, and a second copy would create the contradiction risk this system exists to prevent.

## 2. Branch audit and disposition

Method: every branch **not** referenced by an open PR (head or base) was compared with audited `main` via `main...<tip>` (`ahead_by`). `ahead_by == 0` proves the tip is an ancestor of `main` — every commit is reachable from `main`, so deleting the ref loses no work. Full machine-readable evidence: [`branch-prune-manifest-2026-12-26.json`](branch-prune-manifest-2026-12-26.json).

| Class | Count | Disposition |
|---|---:|---|
| `main` | 1 | Permanent. Never deleted |
| Referenced by an open PR (head or base) | 59 refs | **Preserved** until their PRs are integrated/closed by the owner flow |
| Fully merged, unreferenced (`ahead_by == 0`) | **88** | **Deleted 2026-12-26** under explicit owner instruction (cleanup task §§3, 12), lease-guarded at the audited SHAs recorded in the manifest, after the manifest was committed. Recreating any of them is `git push origin <recorded-sha>:refs/heads/<branch>` |
| Unique unmerged work, unreferenced (`ahead_by` 1–9) | **57** | **Preserved untouched.** Listed in §2.1; each needs an owner disposition (integrate via PR, replay-compare against `main`, or archive) — never bulk-delete by age or prefix |

After cleanup: **204 → 116 branches** (1 permanent `main` + 58 PR-referenced + 57 unique-preserved; the 59th PR-referenced name is `main` itself as a base). Future protection: enable automatic deletion of merged head branches (§8, owner setting) so this class cannot re-accumulate.

**Continued cleanup (same day, PR #188 follow-up).** All 57 preserved branches were re-compared file-by-file against `main` (per-file blob SHAs; [`branch-archive-addendum-2026-12-26.json`](branch-archive-addendum-2026-12-26.json)): **36 are evidence-only** (handoff/return/planning files, zero product-code diffs vs `main`) — each was archive-tagged at its exact tip (`archive/2026-12-26/<branch-slug>` refs, pushed and verified before deletion, recovery recorded in the addendum) and its branch ref then deleted lease-guarded at the recorded SHA. **21 carry unique code diffs and remain preserved untouched** with per-branch dispositions in the addendum (UI redesign, supplier index, asset permissions, sketch profiles, component library, mechanical attachments, Set 9 handoff, external-solver verification, roadmap/grounded-AI recovery, portability/integration candidates, qualification scripts — integrator/owner disposition per branch; never bulk-delete). Branch arithmetic: 117 remote branches at the start of continued cleanup (116 audited-set + PR #188's branch) → **81** after archiving (36 deleted). No branch naming a pinned product (pins are SHAs in `agent_plans/record.json`, not branch names) was affected.

### 2.1 Preserved unique branches needing owner disposition

> **Updated by continued cleanup:** the 36 evidence-only branches formerly listed here are now archived + deleted (see resolution note in §2 and the addendum). The 21 code-bearing branches below remain preserved. Exact per-branch SHAs, file comparisons and recovery methods are in the [archive addendum](branch-archive-addendum-2026-12-26.json) — use it instead of re-inventorying.

Code-bearing branches that deserve a decision first:

- `arena/00e7f7dc-szm-forge` — supplier index (`ai_service/assets/supplier_index.py` + tests/fixtures)
- `arena/7bc4d887-szm-forge` — asset permissions (`ai_service/assets/permissions.py` + tests/fixtures)
- `arena/8e5ff406-szm-forge` — sketch profiles (`new ui` geometry + `src/Geometry/Sketch/`)
- `arena/d1bde831-szm-forge` — UI workstation redesign (large; compare against current `new ui/`)
- `arena/53dbd695-szm-forge` — 3D component library docs + sample models
- `feature/mechanical-attachments-precision-placement` — `src/Assembly/AttachmentManager.*`, `src/Workshop3D/Attachment*`
- `set-9-combined-handoff` — Set 9 combined handoff (`cad_service/`, `dxfImport`, DXF fixture)
- `arena/31110945-szm-forge` — external-solver verification (a workflow of this name now exists on `main`; diff before disposition)
- `feat/roadmap-00a-06a`, `recovery/plan-06-grounded-ai` — older roadmap/product work
- `integration/full-desktop-continuation`, `release/full-desktop-stable`, `maintenance/agent-portability-2026-12-07`, `arena/integration-2026-12-07`, `arena/integration-plan04-2026-12-07`, `cursor/engineering-stack-integration` — integration/portability candidates largely superseded by `main`; verify per-file ancestry before deleting
- `review/set-2-qualification-2026-12-16`, `integration/batch-10-product` — qualification/product candidates tied to the single plan

Exact SHAs and ahead-counts for all 57 are in the manifest JSON (`preserved_unique_branches_NonActive`).

## 3. Pull-request audit (56 open)

Every open PR was inventoried (head/base, draft state, check conclusions). Nothing was merged or closed by this cleanup: under `AGENTS.md`, task workers do not self-merge, and most PRs sit on issued product SHAs that require replay against current `main` before integration. Inventories are not merges — the groups below are the integration order for the owner/integrator.

| Group | PRs | Disposition |
|---|---|---|
| Stacked chains (non-`main` base) | #48 (→`recovery/fix-f11-f12-2026-12-13`), #73 (→`arena/43769201-szm-forge`), #154→#155 chain, #157 (`work`→`main`)→#160 (→`work`) | Integrate in chain order (#154 before #155; #157 before #160); do not retarget casually — bases carry the issued product |
| Ready for review (non-draft, labelled `agent-ready`) | #154, #155, #118, #106, #103, #102, #100, #99, #98, #97, #94, #83, #81, #79 | Independent replay against current `main`, then finish-on-main flow (`scripts/finish.py`). #106 and #118 currently have failing checks (see below) — fix on their branches first |
| Draft ops/planning/research evidence | #159, #158, #156, #153, #152, #151, #144, #120, #119 | Maintainer review as policy/research records; merge only as reviewed ops changes |
| Draft replay/checkpoint records (Set 11 / 10B) | #149, #147, #142, #141, #133, #132, #124, #123, #122, #121, #108 | Evidence returns; keep open until their replay completes or the integrator supersedes them. #108/#121–#124/#132/#133 are labelled `blocked` |
| Older draft feature/integration | #105, #104, #96, #95, #93, #92, #90, #89, #88, #85, #82, #80, #78, #39, #37, #22, #19, #15 | Compare against current `main`/single plan when their set is scheduled; preserve unique fixtures (see `REPOSITORY_CONSOLIDATION.md` history) |

Failing checks at audit time (may be stale — re-run on the PR head before review):
#39 `Build C++ Engine`, `Build Full App`, `verify-stack` · #19, #93, #106 `Build Full App` (+ #93 React) · #118 `repository-guard`, `required-return` · #160 `Python + C++ validation`, `verify-group2`.

**Consolidation outcomes (continued cleanup, 2026-12-26 — verified, evidence-linked):**

- **Closed as superseded (6), branches retained until integrators delete them:** #121 → #149 and #123 → #147 (prior returns byte-identical by blob SHA in the successors: `2442d00b…`, `1842998d…`); #152/#153 → #154→#155 stack (strict ancestry, compare ahead/behind = 2/0, 9/0, 4/0); #100 and #106 (every file exists on `main` in evolved form; 27/27 local tests pass on the `main` tree — see §11). Authoritative candidates now singular per assignment: 11.004=#149, 11.005=#147, readiness=#154 then stacked #155 (note #154 is `dirty` vs `main` — integrator conflict-resolution/replay on the issued base before merge, not a direct merge).
- **10B.001 (#141/#142):** #141 authoritative (working return); #142's unique `project-file.spec.ts` tightening (blob-verified absent from #141 and `main`) must be recovered onto #141 and its return restamped before #142 closes — exact steps commented on both PRs. Neither merges directly (replay per single plan).
- **Architecture/core (#157→#160):** preserved in stack order; #160 blockers = failing validation checks + replay on current issued product SHA; #157 first. Details commented on both.
- **Deck (#118):** exact fixes commented (bracket title + return, deck to `docs/presentations/` — never `assets/`, which ships in the bundle per `package_runtime_manifest.py`; reconcile with the deck relocated by #188). #118 remains the candidate; labelled `documentation, agent-ready`.
- Open PR count after closures: **51** (56 audited − 6 closed + PR #188). Remaining PRs are genuine active/blocked work with named next owners in their comments — not inventory entries.

## 4. Issue audit (2 open — both genuinely unresolved)

| Issue | Labels applied 2026-12-26 | Why it stays open |
|---|---|---|
| #101 (10.009 recovery snapshots) | `bug`, `blocked`, `owner-required`, `priority:high` | PR #100 fixes the scoped regression, but full 10.009 acceptance needs the owner-provided combined Set 9 handoff and unit-tag replay. Next step: owner supplies/confirms that handoff, then replay #100 |
| #107 (F22 non-finite placements) | `bug`, `agent-ready`, `priority:high` | Fix verified on candidate PR #106 but **not on `main`**; close condition is integration. Next step: independent replay of #106 (fix its failing Full App build first), then finish-on-main |

No duplicates exist among open issues. No issue was closed to improve counts.

**Update (continued cleanup):** both issues were narrowed with verified evidence. #107 — service-side close conditions now verified on `main` (27/27 tests, §11); the sole remaining condition is installed-UI replay evidence, so it is now also `blocked` on that integrator step. #101 — scoped fix verified on `main`; sole remaining gap is the owner-provided Set 9 handoff + unit-tag replay (preserved branch `set-9-combined-handoff`). Both stay open with exact resumption conditions in their comments.

## 5. Label taxonomy (created 2026-12-26)

`bug` · `feature` · `research` · `performance` · `security` · `technical-debt` · `documentation` · `architecture` · `agent-ready` · `blocked` · `owner-required` · `priority:critical` · `priority:high` · `priority:medium` · `priority:low`. GitHub defaults (`enhancement`, `duplicate`, `help wanted`, `good first issue`, `invalid`, `question`, `wontfix`) are retained for compatibility. Applied at establishment: #101, #107 (above); all 14 ready PRs → `agent-ready`; checkpoint/blocker-titled draft PRs → `blocked` (applied via REST API; `gh pr edit` currently fails on this repo due to the Projects-classic GraphQL deprecation).

## 6. Permanent rules (summary — binding text in AGENTS.md)

- **Before:** read `AGENTS.md` + this doc; fetch `main`; search issues/PRs/branches/code for existing work; one writer per task; declare owner, write paths, dependencies and the deciding test.
- **Branch names:** `feat/<feature-name>`, `fix/<bug-name>`, `refactor/<component-name>`, `docs/<topic>`, `test/<component-name>`, `research/<technology-name>`, `chore/<task-name>` (dotted-ID prefixes allowed). Hosted `arena/*` branches are exempt from renaming — the PR title carries the task ID instead. One purpose, one owner, one PR per branch; delete after merge when safe.
- **During:** stay in existing architecture; no new root directories or duplicate modules/docs without reviewed justification; no secrets, generated artifacts, weights or large datasets; no new dependencies without necessity; never bypass failing checks.
- **Before completing:** full-diff review; run tests/lint/types/builds and report `passed/failed/skipped/not run` honestly; update existing docs; one PR per task linked to its issue; remove temp artifacts.
- **After integration:** confirm on `main` with green checks; delete the merged branch when safe; close resolved issues with references; remove obsolete worktrees. Blocked? Record exact blocker (components, cause, solution, dependencies, next action) — never abandon undocumented work.
- **Coordination:** claim visibly (assigned issue or draft PR), check overlaps before starting, never touch another agent's unmerged work without reading its report/PR, checkpoint early with `docs/reports/ID/return.json` so any agent can resume from GitHub alone.
- **Lifecycle (12 steps, binding text in AGENTS.md):** discover → claim → reuse existing branch/PR → implement → validate → update PR + return → independent review → integrator merges (`finish.py` flow; workers never self-approve/merge unauthorized work, integrators must actively complete integration + cleanup) → verify on `main` → delete merged branch/remove worktrees → close resolved issues → record blockers exactly. States are distinct and never conflated: *implemented* ≠ *independently verified* ≠ *integrated* ≠ *fully closed*. One assignment = one owner = one authoritative branch = one PR; provider-forced branch names are consolidated afterward, never duplicated in parallel.

### Branch and PR checklist

Use current GitHub data. Historical counts and archive manifests describe earlier snapshots. In a checkout of this repository, run the following before starting and again before publishing. A connected GitHub client can read the same data. Follow every page. A failed lookup leaves the answer unknown.

```sh
git status --short --branch
git worktree list
git fetch --no-tags origin main
git ls-remote --heads origin
gh api --paginate 'repos/Enigmaticzain/szm_forge/pulls?state=open&per_page=100' --jq '.[] | [.number,.title,.draft,.head.repo.full_name,.head.ref,.head.sha,.base.ref] | @tsv'
gh api --paginate 'repos/Enigmaticzain/szm_forge/issues?state=open&per_page=100' --jq '.[] | select(.pull_request == null) | [.number,.title] | @tsv'
```

Compare the task ID, paths, purpose, earlier merges, reports and review threads. For numbered work check the [shared ledger](../engineering/TRANSFERABLE_ASSIGNMENTS.md#claiming) and run `python3 -B scripts/plan.py --resume ID --live` from clean current main with the assigned ID.

| Live result | Next action |
|---|---|
| Existing PR or branch | Reuse it with the current owner's agreement or transfer. Push fixes to that head. If a branch has no PR, inspect its tip and history before deciding whether a PR is needed. |
| Published or already integrated work | Verify the result on main. Report a no-op without creating a remote ref. Search for an existing follow-up before proposing any distinct repair. |
| Multiple candidates, forced provider branch or no write access to the original | Preserve all tips. Compare changes and tests, name one surviving PR and route missing deltas to its owner. Keep an unneeded provider branch unpublished where possible. Report any remote leftover to the integrator. |
| No match and a distinct approved change | Use one writer, one stable ID, one temporary branch and one draft. Refresh the inventory immediately before creating it. If another agent published meanwhile, resume that PR. |
| Blocked or interrupted | Update the same return and PR with evidence, exact blocker, next owner and resume command. When blocked before starting, report in the existing task or session. Avoid empty checkpoint PRs. |

**After a merge or combined batch**, the integrator checks every contributing PR, including drafts. Verify the change and checks on main. Compare the current remote tip with the reviewed SHA and confirm its ancestry or recover and test every unique delta. Check head **and base** references, active claims, dependent work, protection and release pins. Keep changed, uncertain, protected or needed refs. Verify archive tags for superseded or closed-unmerged tips before any authorized deletion. Recheck the SHA at deletion and verify the remote result. Record the PR, original tip, verified merge or successor, and `deleted`, `already absent` or `retained (reason, owner, next action)` in the existing PR. Never make a separate cleanup PR for that record. A verified merge alone says nothing about remote branch removal.

## 7. Automation established or changed (2026-12-26)

| Mechanism | Change |
|---|---|
| `.github/dependabot.yml` | Weekly version updates, at most two active per configured directory. Group patch updates within each directory. Keep security updates separate and enabled. |
| `.github/workflows/repository-governance.yml` | **New, then strengthened (independent-review pass).** PRs to `main`: non-blocking branch-name warning (canonical prefixes + `arena/*` exemption); **duplicate-assignment enforcement** — a PR created *later* than another open PR claiming the same `[ID]`/`[ops-name]` against the *same* base **fails** (the earlier claim, including pre-enforcement legacy PRs, warns only; stacked chains against a different base warn only, since they are legitimate); and a large-file gate over **added + modified** files (warning >5 MiB, fail >10 MiB, rename-aware) whose exceptions in `.github/governance-file-exceptions.txt` require a ≥20-character justification, are announced as warnings on every use, and whose **new** entries fail without maintainer approval (CODEOWNER approval or the `maintainer-approved` label) — a PR cannot silently exempt its own files. Logic lives in the unit-tested `scripts/repository_governance_check.py` (`scripts/test_repository_governance_check.py`). Weekly schedule + manual dispatch: **report-only per-item inventory** — duplicate assignment groups, stale (>30 d) PRs, blocked PRs, preserved-code branches and true orphan branches listed individually; never auto-closes or auto-deletes, but **fails loudly with an `INVENTORY INCOMPLETE` heading** if any GitHub API page fails, pagination (20×100) is exhausted, or the preserved-branch manifest is unreadable — an incomplete fetch is never reported as zero problems |
| `repository-hygiene.yml` + `scripts/repo_guard.py` | Strengthened (continued cleanup + independent review): mirrored provider adapters must stay identical (`CLAUDE.md`≡`GEMINI.md`, `.cursorrules`≡`.windsurfrules`) — divergence now fails the guard, with unit tests (`scripts/test_repo_guard.py`). The review pass wired `adapter_pair_problems` into `main()` (it was unit-tested but previously never called) and added exceptions-file format validation (`parse_exceptions`: justification required, `*`/absolute/`..` paths and duplicates rejected). Existing gates unchanged (caches, credential paths, unreviewed new roots, adapter presence + canonical `AGENTS.md` reference). Recommended as a required check in §8 |
| `owner-prune-2026-12-16.yml`, `owner-archive-2026-12-16.yml`, `scripts/owner_prune_merged.py`, `scripts/owner_archive_snapshot.py` | **Removed.** Inert one-shots guarded by exact historical `before` SHAs; the only references were self-references. Their content remains in Git history at `7eba4da4d…`; the 2026-12-16 prune manifest is retained as a historical record |
| Issue forms / PR template | Unchanged — already complete |
| `.github/CODEOWNERS` | Explicit maintainer-review lines for the governance surfaces (`governance-file-exceptions.txt`, `repository-governance.yml`, `repo_guard.py`, `repository_governance_check.py`) on top of the existing `* @Enigmaticzain` signal; enforcement needs the §8 ruleset |
| `.gitignore` | Added credential patterns (`.env.*` with example exceptions, keys/certs) and large-artifact patterns (`*.safetensors`, `*.onnx`, `*.7z`) |

### Dependency validation

The base revision of `scripts/returns.py pr` checks the GitHub bot account ID, login and type for both the PR author and event sender. The repository and target must match, and the diff must modify existing regular files in one maintained ecosystem directory. Only pinned action revision substitutions, pip version changes and npm manifest or lockfile maintenance qualify. A human update of a bot branch needs a fresh Dependabot event. Branch names, labels and titles alone grant no exemption.

The continuity check verifies scope. The maintainer must review lockfile contents, provenance, compatibility, action pins and upstream changes, then check CI and security results before integration. Keep major and minor upgrades separate from patch groups. Split incompatible patches. The routine PR limit does not limit security updates. Do not close outstanding updates just because a group was configured.

## 8. Integrator responsibilities vs owner-only GitHub settings

**Routine work is the authorized integration agent's responsibility, not the owner's.** Once work is independently reviewed with passing checks, the integrator completes it end-to-end: merge through the authorized workflow, verify on `main`, archive-tag superseded/closed-PR branch tips at their exact SHAs and verify the tags *before* deleting branch refs, delete merged/superseded branches whose preservation is verified, close superseded PRs/issues with evidence links, recover valuable unique code from preserved branches into authoritative candidates (with tests) or document why it is superseded/inappropriate, and remove obsolete worktrees. Deferring these routine steps back to the repository owner is itself a governance failure. The owner retains the settings below, maintenance and policy authorization, release decisions and large-file exception approval.

**Sole-owner maintenance and policy review.** A clear owner instruction can authorize the designated integrator to merge a scoped PR after technical validation. Keep the instruction separate from independent AI review. A different reviewer must examine the exact head, test both success and failure, check scope, rights and rollback, and deliver their own evidence directly. Identify the reviewer as AI. A shared login or a return cannot establish independence. Follow [the maintenance procedure](../reports/README.md#owner-authorized-maintenance) for the ready return, security scans, automated and regression tests, review threads, CI and an ordinary history-preserving merge. Retest against advancing main. Never substitute a replay for a required GitHub approval. Settings, security exceptions, product acceptance, migration, annual execution and release retain their own gates.

**Owner-only settings (exact steps — API-blocked for agents).** This session's token receives `403 Resource not accessible by integration` for repository-settings and branch-protection endpoints, so the following were **not** changed by the agent. They are safe, reversible, and recommended in this order:

1. **Auto-delete merged branches.** Repo home → **Settings → General → "Automatically delete head branches"** → tick the checkbox. (Enables `delete_branch_on_merge`; prevents merged-branch re-accumulation. Stacked PRs are unaffected because GitHub only deletes the merged head.) **Pre-check performed 2026-12-26:** pinned product references are commit SHAs (`agent_plans/record.json`), not branch names; no workflow hard-depends on a temporary branch's existence — the only branch-named push trigger is `root-consolidation.yml` on the already-deleted `maintenance/forge-root-navigation` (inert; its PR path triggers still work), and `szm_forge_pipeline.yml` uses patterns (`main`, `integration/**`). Safe to enable; optionally delete that one inert trigger line in a follow-up.
2. **Protect `main`.** **Settings → Branches → Add classic branch protection rule** (or **Settings → Rules → Rulesets → New ruleset → New branch ruleset**, target `main`): require a pull request before merging; require status checks (start with `Repository hygiene` / *repository-guard* and `Agent continuity` / *required-return*; add `SZM Forge Integration Checks` once its runtime is acceptable); block force pushes; block deletions. Do **not** require 1 approval while the owner is the sole maintainer unless you add collaborators — that would lock the owner out of their own reviewed flow. Do not bypass required checks.
3. **Security scanning (free on public repos).** **Settings → Code security and analysis** (newer UI: **Settings → Security → Code security**): enable *Secret scanning*, *Push protection*, *Dependabot alerts*, *Dependabot security updates* (pairs with §7 config), *Private vulnerability reporting* (already linked from `SECURITY.md`), and *CodeQL* (or add a `codeql` workflow under Actions). Review any existing alerts before tightening further.
4. **Stale workflow registrations.** **Settings → Actions → General** / the Actions sidebar: confirm whether `Repository path inventory`, `Exact uploaded package replay` and `Set 2 independent qualification replay` are still listed without workflow files at `main`; disable any that are (§1).
5. **Code-owner review for governance surfaces.** Keep CODEOWNERS and the existing exception controls. When an independent eligible code owner is available, require approval from a code owner for `.github/governance-file-exceptions.txt`, `.github/workflows/repository-governance.yml`, `scripts/repo_guard.py` and `scripts/repository_governance_check.py` (already named in `.github/CODEOWNERS`). Until a ruleset enforces it, the large-file check additionally fails new exception entries that lack maintainer approval or the `maintainer-approved` label.

**Integrator-owned (not owner follow-ups):** unique-branch dispositions (§2.1) — for each branch, recover valuable unique code into an authoritative candidate with tests and integrate it, or archive-tag the exact tip, verify preservation, and delete the branch ref with the per-file evidence recorded. Never bulk-delete by age.

## 9. Repository structure decisions

- **Moved (blob-identical):** root presentation `SZM Forge — Flagship Pitch Deck (1).pptx` (22 MiB, spaces/em-dash in name) → [`docs/presentations/SZM-Forge-Flagship-Pitch-Deck.pptx`](../../docs/presentations/SZM-Forge-Flagship-Pitch-Deck.pptx). First placed under `assets/`, then corrected during continued cleanup: `scripts/package_runtime_manifest.py` includes **every** tracked file under `assets/` in the portable bundle/AppImage, and the 22 MiB deck there pushed the Full App build past its 45-minute timeout (all steps green through packaging; AppImage smoke cancelled — main runs pass). `docs/` is excluded from the bundle, so the deck belongs with documentation, not runtime assets — a permanent lesson now also encoded in the large-file gate message. No code, docs or workflows referenced the old root path (verified by search). Note PR #118 adds a *different* deck — reconcile the two decks at integration, don't keep both blindly (instructions commented on #118).
- **Deliberately not moved:** root build/launch helpers (`build.sh`, `launch*.sh`, `quick_start.*`, …) and loose files (`test.cpp`, `scene_test.json`, `server.py`, …) are referenced by docs/history and the layout candidate in `REPOSITORY_LAYOUT_CANDIDATE.md`; cosmetic moves without a consumer audit would break references. Revisit only with the call-site audit described there.
- **Deferred owner decision — `codes/` vendor snapshots (182,426 files):** options are (a) keep as pinned reference snapshots (status quo), (b) convert each used tree to a submodule under `external/` (two submodules already exist for glfw/imgui), or (c) remove unused trees after a license/provenance inventory. Each used tree needs its upstream revision + license recorded first (`docs/engineering/SOURCES.md`, `REUSE.md`). Until then, agents must not treat `codes/` as product source or copy from it without the reuse rules in `AGENTS.md`.

## 10. Health targets (ongoing)

| Metric | Target | At audit (before) | After this cleanup |
|---|---|---:|---:|
| Permanent branches | 1 (`main`) | 1 | 1 |
| Fully merged leftover branches | 0 | 88 | **0** (until re-accumulation; §8.1 prevents it) |
| Unnecessary/abandoned branches | 0 | 57 unique unreferenced (preserved pending disposition, §2.1) | **21** code-bearing preserved with documented dispositions (addendum); 36 evidence-only archived + deleted. 21 honestly remain for owner/integrator decisions |
| Duplicate/resolved-but-open issues | 0 | 0 duplicates; 2 open, both genuinely unresolved | 2 (narrowed with verified evidence; exact resumption conditions recorded) |
| Open pull requests | Only genuine active work | 56 | **51** (6 superseded closed with evidence §3; all remaining have named next owners/blockers in comments; none merged dishonestly) |
| Contradictory agent instructions | 0 | 0 (verified §1) | 0 — governance summary added to `AGENTS.md` only |
| Exposed secrets | 0 | None found by guard patterns (guard is not a full scanner — enable §8.3) | `.gitignore` hardened |
| Unverified merges | 0 | 0 by this cleanup | 0 |

## 11. Validation performed for this establishment

Run on the governance branch against base `7eba4da4d…` (exact results recorded in the PR):

- `python3 -B -m unittest scripts.test_repo_guard -v` — 8 tests OK initially; **11 tests OK** after the adapter-pair strengthening (continued cleanup)
- `PYTHONPATH=<cad deps> python3 -B -m unittest tests.test_finite_placements tests.test_cad_document_recovery` on the `main` tree — **27 tests OK** (evidence for #100/#106 supersession and #107/#101 narrowing; deps installed only into a throwaway target dir, nothing vendored)
- Per-file blob-SHA comparison of all 57 preserved branches vs `main`, and of PRs #121/#149, #123/#147, #141/#142, #100, #106 file sets — results in the [archive addendum](branch-archive-addendum-2026-12-26.json) and §3 consolidation outcomes
- Dry-run of the upgraded weekly-inventory logic against the live repository (surfaces duplicate claims, blocked/stale lists, orphan + preserved branches individually) and of the duplicate-title/large-file steps — all before enabling in CI
- `python3 -B scripts/plan.py --check` — OK (252 assignments / 105 sets verified)
- `python3 -B scripts/repo_guard.py --base 7eba4da4d… --head HEAD --scope …` for every touched path — see PR
- YAML parse of `.github/dependabot.yml` and `.github/workflows/repository-governance.yml`; local dry-run of the weekly-inventory `jq` filter
- `git diff --check` — clean; PPTX blob hash identical before/after move (`e7f942ca…`)
- GitHub-side: 14 taxonomy labels created/verified; #101/#107 labelled + triage comments posted; 21 PRs labelled (`agent-ready`/`blocked`); branch deletions verified by post-delete branch count and open-PR ref check

Not run (honest limits): full C++/UI builds (no product code changed); secret-scanning/CodeQL (owner settings, §8.3); weekly inventory (schedule-only — first run fires the Monday after merge, or trigger manually via `workflow_dispatch`; logic dry-run locally instead, above). Build Full App on PR #188 initially cancelled at its 45-minute timeout with the deck under `assets/` (bundle inclusion, §9); after relocating the deck to `docs/presentations/` the PR must show it green before the owner merges — the `return.json` records this honestly rather than claiming a pass.
