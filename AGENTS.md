# SZM Forge | How we work

**Imagine Further. Build the Future.**

SZM Forge is an engineering workbench for people who design, build and maintain machines. We want an inventor with a modest laptop to ask **“What happens if I change this part?”**, try it before spending money on hardware, and see why the answer is trustworthy.

Our goal is **one editable project through the life of a machine**. Design parts, constrain assemblies, simulate duty cycles, compare alternatives, prepare for manufacture and connect the as-built machine to measurements, maintenance and life estimates. The desktop, AI assistant and immersive views should agree on the machine, revision and result.

Forge is an **active engineering prototype**. The [vision](docs/engineering/PRODUCT_VISION.md) guides what to build. [Qualification](docs/engineering/QUALIFICATION.md) determines what we can claim today.

**People and AI agents start here.** This file governs how we work. For React application design work, also follow the permanent [UI/UX guidelines](docs/development/UI_UX_GUIDELINES.md): centralized light/dark tokens, reusable workspace primitives, real-state controls, accessibility, low-spec rendering, and browser validation. For work already started, first open [the reporting and recovery guide](docs/reports/README.md) and [project knowledge](docs/engineering/PROJECT_MEMORY.md). The [single plan](agent_plans/README.md) gives the order. Your assignment defines the outcome, scope and checks.

[Start](#start-in-this-order) · [Find code](#find-the-right-place-to-work) · [Reuse](#choose-what-to-reuse) · [Skills](#use-skills-to-produce-evidence) · [Engineering](#protect-the-engineering-record) · [Budget](#work-within-the-budget) · [Proof](#prove-the-change) · [Team](#coordinate-the-work) · [Handoff](#handoff) · [Governance](#repository-governance-permanent)

## What good work looks like

Suppose a designer edits the bolt in the [M8 thread test](tests/test_thread_section.py) from **M8 × 1.25** to **M8 × 1.0**. What should happen?

- Preserve stable IDs. Track the new revision, profile angle, hand, fit, engagement, material and units. Show unknowns.
- For an ideal single-start thread, four turns advance 5 mm before the edit and 4 mm after it. Check direction separately. Flag a mating thread still at 1.25 mm as incompatible.
- Update the drawing and bill of materials. Invalidate only dependent results. Undo, redo, save, reopen and check the mate again.
- Pitch establishes travel per turn here. Preload and fatigue life need their own inputs, models and evidence.

**What changed, what depends on it, what stayed true, and how can someone else check?**

## Before creating a branch or PR

1. **Look up the work twice.** Check live PRs (including drafts), remote branches, issues, claims and returns before starting and immediately before publishing. Match the ID **and** the purpose and paths, including older titles. Use the [branch and PR checklist](docs/development/REPOSITORY_GOVERNANCE.md#branch-and-pr-checklist). Reviews, questions and read-only audits need no remote branch or PR.
2. **Resume by default.** Continue the existing branch, PR and return across retries, CI repairs, model switches and handoffs. Use `plan.py --launch` with the existing head branch for numbered work. If another writer owns it, obtain a transfer. If access is missing, results are incomplete or several candidates exist, preserve local edits and route the specific conflict to the integrator. Never publish a replacement just to get around a refusal or a provider-created branch.
3. **Publish once.** Only a distinct authorized change without an existing home needs a new remote branch and one PR. Check for a prior merge first. Skip empty, duplicate and no-change PRs. Keep updates, evidence, blockers and the next command on the same PR.
4. **Account for the branch.** After verified integration the authorized integrator records the final tip, merge or successor, and cleanup outcome on the PR. If it must stay open, identify the dependency, next owner and exact resumption condition. Resolve safe leftovers from your previous work before taking another assignment.

## When the user says “Set N” or “Set NB”

From Set 14 onward treat the message as selection of that single stage. From clean, full-history current main run `python3 -B scripts/plan.py --set N --live` or `python3 -B scripts/plan.py --set NB --live`. Follow [verified delivery](docs/reports/README.md#verified-batch-delivery) and [Set 14 recovery](docs/reports/ops-verified-set-delivery/RECOVERY.md). Resume active owners and the same PR on retries. For a worker set, delegate one agent per available assignment in isolated worktrees, respect laptop requirements and return their reports. Keep overlapping edits as proposals. For B, use one integrator and a separate independent reviewer. Wait for the user to select B. Only the B integrator merges the combined submission. On a repeated B request after merge, resume verification and cleanup on that PR. Once complete, print the next prompts and stop. Never select or launch the next stage for the user.

At 57B stop for qualification, the owner's decisions and separate migration. For 68 through 599B consult `python3 -B scripts/plan.py --annual operate --live` and use only an explicitly activated, protected matching stage. Annual previews never authorize work. Stop at 599B.

## Start in this order

**Resuming an existing tab or PR?** Preserve the local worktree. Replace `11.001` with your ID and run `git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- 11.001`. This uses current main in a separate control checkout if needed. Use the printed `CONTROL` path for tools. Execute the returned brief once. Continue the same branch and update its report, even if the last agent stopped before opening a PR.


**Identify the request.** For a review, report findings with evidence. For authorized maintenance, use the agreed base and scope. For scheduled work, use the issued ID. Check ownership, prior returns, open PRs and unresolved comments.

**Protect existing work.** Keep a clean control checkout of current main with full history for instructions and tools. Use a separate worktree for the product under test. Record your initial state.

```sh
git status --short --branch
git worktree list
git fetch --no-tags origin main
git rev-parse HEAD origin/main
python3 -B scripts/forge_dev.py doctor
```

If clean local `main` is behind, run `git merge --ff-only origin/main` there. Verify the hashes match. Preserve divergent work and use a fresh checkout if needed.

**Scheduled work only.** To find the next batch run `python3 -B scripts/plan.py --next --live`. For one assignment, replace `N.XXX` below with its ID, including the B for integration jobs like `11B.001`. Run from the control checkout.

```sh
python3 -B scripts/plan.py --check
python3 -B scripts/plan.py --context N.XXX
python3 -B scripts/plan.py --prompt N.XXX
```

- Verify the working base equals `product_sha` and required inputs exist. For an existing branch compare its changes with that revision. Preserve local edits and replay a clean baseline separately. The working revision is independent of owner acceptance. Set 11 carries the remaining 10B review inside its briefs. A preview or missing SHA allows preparation only. Never substitute `approved_product_sha`. Respect replay-only decisions.
- For a newer owner-supplied handoff, pass the same `--base FULL_HANDOFF_SHA` to both `--context` and `--prompt` for every worker.
- If the plan differs from `origin/main`, refresh clean main and retry. Only the owner regenerates a stale index. Report remaining refusals verbatim and stop affected work. Never restore retired plans.

**Before editing, name the test that decides success.** State reversible assumptions. Escalate conflicting requirements, missing authority and irreversible decisions.

> I own [task] on [base and branch]. I’ll change [paths] so [user] can [action]. I’ll compare [result] with [independent reference] within [tolerance or exact rule], test [failure case], and stay within [budget]. [Reviewer] will replay it.

## Find the right place to work

Follow the [repository map](docs/development/REPOSITORY_MAP.md) and [architecture contract](docs/engineering/ARCHITECTURE_CONTRACT.md). Trace one action from the running application through its command, authoritative state, calculation, display and saved record. Find the nearest test.

| Area | Inspect first |
|---|---|
| Desktop and installed build | `src/main.cpp`, `src/Core/Application.cpp`, `src/WebViewer/InstallLayout.cpp` |
| Workshop and saved projects | `new ui/src/ModernApp.tsx`, `new ui/src/store/ProjectContext.tsx`, `new ui/src/offline/projectPersistence.ts` |
| Geometry and assemblies | `cad_service/`, `src/Geometry/`, `src/Assembly/`, `src/WebAPI/FastAPIBridge.cpp` |
| Physics and AI | `ai_service/solvers/`, `src/FEA/`, `src/Physics/`, `ai_service/main.py` |
| Assets, digital twins and views | `ai_service/assets/`, `src/DigitalTwin/`, `new ui/src/workshop/` and the separate `webui/` dashboard |

Check [defects](docs/engineering/DEFECTS.md) and [feature evidence](docs/engineering/FEATURE_REGISTRY.md) against your revision. Reproduce the smallest failure. If the [optional graph](docs/development/AGENT_PORTABILITY.md) is missing or stale, try `git grep -n -F 'symbol' HEAD -- 'new ui/src'`. Read only relevant contracts, source, tests and their dependencies. Avoid loading entire archives, vendor trees, weights or report histories.

## Choose what to reuse

Protect correctness, user data, rights and reproducibility. Among viable options, minimize the cost to integrate, run, maintain and remove.

1. **Extend Forge.** Check commands, adapters, fixtures, branches and partial PRs. Reproduce promising work on the assigned base.
2. **Try a maintained library.** Check [sources](docs/engineering/SOURCES.md), [pinned implementations](docs/engineering/REUSE.md) and upstream documentation. Test a hard case first, such as a STEP round trip with Open CASCADE or a suspension sweep with Project Chrono. Adapt units, IDs and errors at the boundary.
3. **Adapt compatible code.** Pin the repository, commit, file, symbol and tests. Verify file hashes, licenses, dependencies and redistribution terms. Preserve notices and credit. Review code, weights, datasets, meshes and textures separately.
4. **Reconstruct permitted behavior.** Vary one input at a time in authorized examples. Record outputs, limits and unknowns. Write an independent specification and implementation. Never bypass access controls or retrieve private source.
5. **Implement what remains.** Explain why alternatives fell short. Deliver the smallest useful change through the supported application. Document major tradeoffs, migration and rollback.

### Use skills to produce evidence

Use the control checkout’s skills and the specialist in the brief. Read them manually if needed. Report what each helped verify. For missing tools, document a verified fallback and its limits or the exact blocker.

| Need | Skill and expected result |
|---|---|
| Recover or add a feature | Apply [Forge feature reconstruction](.agents/skills/szm-feature-reconstruction/SKILL.md) to each implementation job. Return a baseline, source decision, integrated result and a case that the system must reject. |
| Understand, repair or review code | [Explore](.claude/skills/explore-codebase/skill.md), [debug](.claude/skills/debug-issue/skill.md), [refactor](.claude/skills/refactor-safely/skill.md) or [review](.claude/skills/review-changes/skill.md). Identify callers, the first wrong value and affected tests. |
| Identify an installed artifact | Follow [Reverse Engineer Anything](.agents/skills/szm-feature-reconstruction/SKILL.md#reverse-engineer-anything) for read-only inventory of an owned, authorized local build. Compare hashes and build IDs. If unavailable, use manifests and supported readers and record the gap. |
| Explain a mechanism visually | Use [mechanical visualization](.agents/skills/anatomy-mechanical-visualization/SKILL.md). Drive the view from the same dimensions, axes and motion as the project. |
| Evaluate data or models | Use the [Hugging Face CLI](.agents/skills/hf-cli/SKILL.md), [datasets](.agents/skills/huggingface-datasets/SKILL.md) or [training](.agents/skills/huggingface-llm-trainer/SKILL.md) skill as applicable. Check model and dataset cards, terms, revision, size and held-out evaluation first. |
| Split work or manage limits | Use [resource sharing](.agents/skills/forge-agent-resource-sharing/SKILL.md). Assign distinct outputs, interfaces and reviewers. Prefer deterministic scripts for repeatable checks. |

For NVIDIA SimReady, start with [Forge’s offline bearing tests](tests/test_simready_manifest.py). They include a pinned Hugging Face manifest URL and rejection cases for bad hashes and missing rights. Check each dependency’s rights before reuse. A texture cannot establish alloy, density or strength. Report offline and live results separately.

## Protect the engineering record

- **One project.** Use stable IDs, typed commands and versioned schemas. Preserve units, frames, handedness and timestamps. Validate edits and support undo, migration and recovery. Separate editable geometry from derived meshes.
- **Reproducible results.** Bind each result to an input revision. Record constraints, material sources, solver settings and versions. Check convergence and conservation where applicable. Support cancellation. Reject stale results. Show uncertainty and missing inputs.
- **Accountable AI.** Cite project entities and evidence. Treat imported text and tool output as untrusted. Preview edits, check permission and revision, obtain required confirmation, validate and provide undo. Never run unreviewed generated code, expose raw observations or invent measurements.
- **Physical limits.** Separate measured, calculated and predicted values. Keep calibration and evaluation data independent. A simulation or virtual inspection cannot certify safety, authorize equipment control or establish safe operating life.

## Work within the budget

Keep core workflows free and locally usable. Default to two local build jobs. Measure runtime, memory and disk where relevant. Make expensive work optional and cancellable. Disclose approximations and their effect on accuracy.

Follow the [quick start](docs/development/QUICKSTART.md). Pre-approved setup covers local virtual environments, pinned requirements in them, `npm ci` in project packages, `source scripts/bootstrap_agent_env.sh` and `bash scripts/bootstrap_ci_env.sh`. Stubs support only the documented checks. Install missing pinned dependencies or record the exact blocker.

Use existing CI. Obtain approval before heavy installations, large downloads, training, paid APIs or new cloud jobs, including Colab and Kaggle. Check [resource limits](docs/engineering/RESOURCE_BUDGET.md), [compute options](docs/agent-resource-sharing/README.md), privacy and licensing. Never upload private projects or secrets, bypass quotas or silently switch to a paid provider.

## Prove the change

Choose the applicable [validation levels](docs/engineering/VALIDATION_FRAMEWORK.md) before implementation. Keep a small reproducible fixture and an independent reviewer. Run the brief’s checks plus affected regressions.

| Claim | Evidence required |
|---|---|
| A defect is fixed | Reproduce it on the baseline, pass the same case after the change, and exercise a neighboring case. Record the first affected revision, severity, owner and retest. |
| An engineering value is correct | Give the independent calculation, published reference or measured dataset, assumptions, units, expected and observed values, error and justified tolerance. Check a boundary or invalid input. |
| A workflow works | Use the normal entry point, change a value, inspect dependent results, save and reopen in a fresh process. Verify a failed or cancelled edit leaves the last valid state intact. |
| A package or device works | Verify the exact build, UI and artifact hashes. Test a clean profile, missing optional services, reinstall and rollback. Use the named hardware for device claims. |
| Documentation or tooling is ready | Follow its commands from a clean checkout, check links and paths, and test a failure mode. Ensure the instructions match the actual tool. |

`python3 -B scripts/forge_dev.py check ui` **prints** commands. Add `--run` to execute them. Choose the relevant profile with `check --help`. Inspect the first failing step, fix the cause and rerun the relevant checks. Never relax tolerances, suppress failures or replace an unavailable solver with plausible output.

## Coordinate the work

**Own each assignment through delivery.** Read [Finish on main](docs/reports/README.md#finish-on-main). The original agent maps every requirement to evidence, self-reviews, repairs failures and reruns checks, coordinates independent replay and remains responsible through integration and main verification. Resume the existing PR, even after an interruption. Keep a named replacement for missing access. The dispatcher must never assign a second implementation of published work.

**Every future brief** uses the same plan generator and completion procedure. Write a measurable `**Prove**` line, numbered independent acceptance checks, a failure control, dependencies, exclusive scope, device requirements, reuse sources, rights and relevant regression IDs. Regenerate with `python3 -B scripts/plan.py --index` and run `--check` plus the tooling tests. Avoid a second plan or separate per-job signoff paperwork.

**Execute one batch at a time.** Use the execution batch in `--context`. Job IDs stay fixed even when their prefix differs from the batch. For example, `67.001` runs in batch 57. An unlocked preview grants no working revision. Follow the owner’s selection and **Perform with AI on your laptop** labels. The CLI prints prompts without launching agents or granting approval.

- **Workers.** One writer per ID, one [task branch](docs/development/REPOSITORY_CONSOLIDATION.md#naming-and-lifecycle) per job. Continue existing handoffs. Use the same SHA and disjoint write paths. When scopes overlap, keep proposed hunks in your own report directory. Only the integrator applies shared edits. Never edit owner records. Propose shared edits in the assigned report. Record unrelated defects there with revision, reproducer, impact and proposed repair owner.
- **Integrators.** Batches 10–57 each have a follow-up. For example, run `python3 -B scripts/plan.py --set 11` for workers. Once all return or stop, run `python3 -B scripts/plan.py --set 11B` for one integrator. Recover gaps, resolve overlaps, test the combined revision and publish reviewed evidence. Resume failed B jobs in place. Once all workers return, `--next --live` issues the integration brief. Merge the reviewed reports with the tested combined commit in history. The next batch automatically uses the B return’s `tested` SHA. The separate qualification evidence does not delay development.
- **Reviewers.** Independently replay each exact candidate, challenge an assumption and check a failure case. Return failures to the same ID with a reproducer. Never approve your own work.
- **Release owner.** Controls shared registrations, CMake, CI, schemas, units, the integrated SHA, [acceptance](agent_plans/record.json), promotion and release. Batches 2–56 require combined acceptance. Batch 57 requires separate release signoff. Finish the delivery audit at 57B.

## Handoff

**Dependabot** uses the [dependency validation rules](docs/development/REPOSITORY_GOVERNANCE.md#dependency-validation) in the same required-return check. Only verified bot updates qualify. All security, build, compatibility and maintainer review requirements remain in force.

**Every new agent PR must leave a usable record.** Apply the [branch and PR checklist](docs/development/REPOSITORY_GOVERNANCE.md#branch-and-pr-checklist) before publishing. Put `[ID]` first in the PR title. For unnumbered maintenance use a unique `[ops-name]`. Keep one `docs/reports/ID/return.json` with the work on its branch. This exact path is allowed in addition to your assigned scope. Run `python3 -B "$CONTROL/scripts/returns.py" new ID --base BASE_SHA` from the task worktree, then follow the [report and recovery procedure](docs/reports/README.md). Publish a draft checkpoint early, after reproduction and before stopping. Push updates to that PR. Record the next safe command even when blocked. A reviewer must be able to continue with GitHub alone.

Inspect the complete diff, including renamed, deleted and untracked paths. Stage only approved files. Exclude secrets, local `.env` files, private logs, caches, installed dependencies, generated output, weights and unreviewed data. Scan content for secrets as well as checking filenames. Use [private reporting](SECURITY.md) for sensitive findings.

After committing, run these in the task worktree. Set `CONTROL` to the absolute path of clean current main so older products use current helpers. Replace placeholders and repeat `--scope` for each approved path.

```sh
git diff --check BASE_SHA HEAD
python3 -B "$CONTROL/scripts/repo_guard.py" --base BASE_SHA --head HEAD --scope OWNED_PATH
python3 -B "$CONTROL/scripts/agent_handoff.py" --task TASK_ID --base BASE_SHA --target APPROVED_TARGET
```

Use `--scope-only` on the guard only for products predating the policy files. Full integrated CI remains mandatory. Never weaken the guard. Push to the existing task branch. Update its PR in place. Open a draft against the approved target only when the live check confirms the task has no PR. Keep the bracketed ID even on auto-named branches.

**Complete the [handoff](docs/development/VALIDATION_AND_HANDOFF.md) so another person can resume.**

- **Outcome** — task, changed behavior, owner, reviewer, exact base and head, branch, target, paths and PR.
- **Proof** — skill action, source revision and rights, fixture, commands, exit codes, expected and observed values, limits, CI and artifact links.
- **Remaining work** — failures, skips, unrun checks, assumptions, risks, rollback, next owner and exact resume command.

Checkpoint after reproduction and before hitting a resource limit. Continue until the criteria pass or a real blocker is documented. Date each [status](docs/engineering/FEATURE_REGISTRY.md#status-vocabulary). **Implemented** means the code exists. **Integrated** means the application reaches it. **Verified** means the stated checks passed reproducibly for that scope.

### Protect other people’s work

- Use existing modules. New top-level folders, parallel applications, stores or planning systems need a reviewed architecture change. Preserve tracked files and provenance. Review dependencies before deletion.
- Never bulk-stage, reset or clean existing worktrees, remove locks, change global Git settings, force-push or use historical bulk-push helpers.
- Workers must never delete branches, self-approve or enable repository auto-merge. The owner delegates integration of in-scope numbered work through `scripts/finish.py` to an authorized agent after independent review, passing checks and conflict resolution. **Authorized integration agents own routine integration and cleanup end-to-end** — merging reviewed work, verifying it on `main`, archive-tagging superseded branch tips before any deletion, deleting merged/superseded branches whose preservation is verified, closing superseded PRs/issues with evidence, and removing obsolete worktrees — and must not indefinitely defer those routine steps to the repository owner. The owner retains maintenance and policy authorization, release decisions, repository settings and protections, security-scanning configuration and large-file exceptions.
- Changes to this agreement, shared contracts, workflows or acceptance records require a separately scoped, owner-authorized PR and independent review.

## Repository governance (permanent)

The detailed, audited rules live in [repository governance](docs/development/REPOSITORY_GOVERNANCE.md). This section is the binding summary; if the two disagree, this file wins and the governance doc must be fixed in the same change. Completing a task includes implementation, verification, integration, documentation **and cleanup** — an unverified claim of completion is not completion.

**Sole-owner review.** The owner may authorize a maintenance or policy merge conditional on successful technical validation. Use a different AI reviewer for independent code review and replay on the final head. Identify AI work accurately. Never self-approve, manufacture evidence, count the owner's direction as independent review or ask for another human unless GitHub or a specific gate requires one. Verify the ready return, scope, invalid cases, relevant automated and regression tests, security scans, CI and review threads. Recheck the current base and all GitHub protections before merging. Changed heads require fresh review. Follow the [owner procedure](docs/reports/README.md#owner-authorized-maintenance). No authority over releases, qualification, migration, security exceptions or annual execution is implied.

**Before starting any task:** read this file and the governance doc; check the latest `main`; search existing issues, pull requests and branches for the same work (`gh issue list`, `gh pr list`, `git ls-remote --heads origin`, `git grep`); reuse existing modules before writing new ones; name the affected components, their owners and the test that decides success. If the work already exists elsewhere, continue that branch/PR — never implement a duplicate in parallel.

**Branch naming and lifecycle.** `main` is the only permanent branch. Temporary branches use `feat/<feature-name>`, `fix/<bug-name>`, `refactor/<component-name>`, `docs/<topic>`, `test/<component-name>`, `research/<technology-name>` or `chore/<task-name>` (a dotted assignment ID may prefix the name, e.g. `feat/2.001-mixed-unit-viewport`). Hosted agents that force an autogenerated `arena/<id>-szm-forge` branch must put the task ID and purpose in the PR title and record branch and SHA in the report; do not create a second branch just to rename it. Every temporary branch has one owner, one purpose and one PR, and is deleted after its PR merges once no open PR depends on it and its tip is recorded. Branches with unique unmerged commits are never deleted by age or prefix alone.

**Coordination across agents.** One writer per issue/assignment. Claim work visibly: an assigned issue or an open draft PR with the `[ID]` title, declared write paths and dependencies (`Depends on #NN`). Before starting, check for overlapping claims; if scopes overlap, keep proposed hunks in your own report directory and let the integrator apply shared edits. Never overwrite, revert, rename or delete another agent's unmerged work without first reading its report and PR. Unfinished work must be discoverable: draft checkpoint PR + `docs/reports/ID/return.json` + exact next command, even when blocked.

**Issues and labels.** Use only the maintained label taxonomy: `bug`, `feature`, `research`, `performance`, `security`, `technical-debt`, `documentation`, `architecture`, `agent-ready`, `blocked`, `owner-required`, `priority:critical`, `priority:high`, `priority:medium`, `priority:low` (plus GitHub defaults retained for compatibility). Close an issue only with evidence on `main` or a linked merged PR; consolidate duplicates with a link to the survivor; never close a genuine unresolved issue to improve counts.

**Before completing any task:** review the full diff (renames/deletions included); run the relevant tests, lint, type checks and builds and report failures honestly (`passed`/`failed`/`skipped`/`not run`); remove temporary and debugging artifacts; update existing docs instead of creating duplicates; open or update the one PR for the task and link its issue. **After integration:** confirm the change and green checks on `main`, delete the merged branch when safe, close resolved issues with references, and remove obsolete worktrees. If integration is blocked, record the exact blocker — affected components, cause, required solution, dependencies and next action — in the PR report. Do not abandon undocumented branches or PRs.

**Automation.** Repository hygiene (`repository-guard`) and the PR branch-name/duplicate-assignment/large-file checks in `.github/workflows/repository-governance.yml` (logic in the unit-tested `scripts/repository_governance_check.py`) are warnings or gates as documented there: a later-created same-base duplicate assignment claim fails (earlier/legacy claims and stacked PRs against a different base only warn), large-file exceptions require a justification plus maintainer approval and can never silently self-authorize, and GitHub API or pagination failures fail loudly instead of reporting zero problems. The weekly inventory is report-only and must never auto-close issues or auto-delete branches; when its API data is incomplete it says so and fails. Repository settings (automatic head-branch deletion, branch protection, security scanning) remain owner-controlled — see the exact owner-only steps in the governance doc (§8); everything routine that is not in that list belongs to the authorized integrator. Never bypass a failing check, commit secrets or generated artifacts, or add a root-level directory without a reviewed architecture change.

**Agent completion lifecycle (every agent, every task, in order):** (1) **Discover** existing work — issues, PRs, branches, returns for this assignment; (2) **Claim** an authorized assignment visibly (issue/PR title, owner, write paths); (3) **Reuse** the existing task branch/PR if one exists — switching model, account or provider means resuming, never duplicating; (4) **Implement** within scope and architecture; (5) **Validate** with the deciding tests plus regressions, honestly reported; (6) **Update** the existing PR and its `return.json` continuity record; (7) **Independent review** — never self-approve; (8) **Integrate** through the authorized integrator (`scripts/finish.py` flow); task workers do not merge unauthorized changes, and integrators must actively finish integration and cleanup rather than leaving completed work as open PRs or deferring routine integration/cleanup to the repository owner — completing steps (8)–(12) for reviewed work is the integrator's job, not an owner follow-up; (9) **Verify on `main`** (change present, checks green); (10) **Clean up** — delete the merged branch when safe (no open-PR dependency, tip recorded or archive-tagged), archive-tag superseded tips before deleting their branch refs, close superseded PRs with evidence, and remove obsolete worktrees; (11) **Close** resolved issues with implementation references; (12) **Record** remaining blockers exactly (blocker, dependencies, owner, resumption condition). Keep the states distinct and never conflate them: **implemented** (code exists) ≠ **independently verified** (reviewer replayed it) ≠ **integrated** (on `main`, checks green) ≠ **fully closed** (cleanup done, issues closed, records updated). One active assignment = one responsible owner = one authoritative branch = one PR. If a provider forces an autogenerated branch, record the assignment identity on it and consolidate safely afterward instead of starting a parallel implementation.
