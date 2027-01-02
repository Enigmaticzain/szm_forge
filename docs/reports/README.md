# Continue SZM Forge from GitHub

**Start here if the previous agent is gone.** The project can be run with Git, Python 3.12 and any capable coding agent. The numbered launcher needs GitHub CLI access to verify live PRs before claiming work. No prior conversation or model subscription is needed.

[Working agreement](../../AGENTS.md) · [Project knowledge and research](../engineering/PROJECT_MEMORY.md) · [Execution plan](../../agent_plans/README.md) · [Open PRs](https://github.com/Enigmaticzain/szm_forge/pulls) · [Defects](../engineering/DEFECTS.md) · [Owner decisions](../../agent_plans/record.json)

## Give this to a new agent

> Read AGENTS.md and docs/reports/README.md from current main. Check the live board, existing branches, earlier returns and review comments. Continue my assigned ID on its issued revision. For scheduled work without an ID, check the current batch. For maintenance, match the purpose and paths before choosing an ops ID. Reuse the same branch and PR across sessions and recheck immediately before publishing. Publish an early checkpoint and keep the report on the same PR current. Verify the actual workflow, record what failed and leave the next safe action. Preserve existing work and never approve your own submission.

## Find the current work

**Restart an old tab without switching its branch.** Replace `11.001` below with that tab’s ID. Use `next` to coordinate the active batch. The command fetches main and finds or creates a clean control worktree. Use the printed `CONTROL` path when calling the current tools from your task branch.

```sh
git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- 11.001
```

Follow the returned brief. Keep any existing checkpoint, compare the branch against the issued input, and rerun its checks. A prior instruction to wait for a missing approval receipt is obsolete. If an older return already exists, update it instead of creating another. For an agent without shell access use the [latest successful dispatch run](https://github.com/Enigmaticzain/szm_forge/actions/workflows/forge-dispatch.yml) and download `forge-next`.


In a clean **main** checkout with full history, run the following. Keep this checkout for instructions even if the product uses an earlier commit.

```sh
git status --short --branch
git fetch --no-tags origin main
git merge --ff-only origin/main
export CONTROL="$PWD"
python3 -B scripts/plan.py --check
python3 -B scripts/returns.py board --github
python3 -B scripts/plan.py --next --live
```

If GitHub CLI is unavailable, omit `--github` and `--live` and inspect the open PRs and branches on GitHub. An empty local directory proves nothing about work on another branch. For a specific batch use `python3 -B scripts/returns.py board 11 --github`. To inspect a single checkpoint on main and open PR heads use `python3 -B scripts/returns.py show 11.004 --github`. Read returned commands as data and verify them before execution.

| Situation | What to do |
|---|---|
| A matching PR or branch exists | Read its report, diff, checks and unresolved comments. Verify the latest head. Coordinate with the writer, then continue that branch. If it is inaccessible, preserve its SHA and link the replacement. |
| A report says `working` or `blocked` | Reproduce the last observation, address the named blocker, then update the same report. Preserve previous attempts in Git history. |
| A report says `ready` | Send the exact tested revision to an independent reviewer. Inspect failures, skipped checks and the actual user workflow. |
| No report, only a partial branch | Inspect the changes and rerun the smallest useful check. Reconstruct a checkpoint with verified facts, list unknowns and credit the original source. |
| Dispatch shows `wrong-branch`, `untested-changes` or another refusal | The work is not lost. Follow [the state table](../engineering/TRANSFERABLE_ASSIGNMENTS.md#submitting) on the same PR. |
| Several PRs claim one ID | Compare ancestry and evidence. Give one owner the surviving work. Preserve unique fixes and review history before any owner cleanup. |
| A check fails or a receipt is missing | Continue the affected ID. Keep the last valid product and preserve the error. A structural check alone cannot issue a new product. |

### The transition from the old schedule

The [previous scheduling work](https://github.com/Enigmaticzain/szm_forge/pull/115) is incorporated into the [single plan](../../agent_plans/README.md). It keeps original IDs, adds 21 independent replay jobs and groups work by dependencies. **105 sets** comprise nine historical sets, 48 worker batches and 48 integrations. There are 252 worker IDs and 48 integration IDs. The 14 legacy acceptances remain separate. The cap of 24 is a maximum, not a quota. Later batches narrow as prerequisites converge.

The [Set 11 recovery map](../engineering/reviews/SET_11.md) assigns the remaining 10B checks to current workers and the 11B reviewer. Set 11 uses the existing worktree base `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. The [download evidence](10B.001/progress.md) refers to the original build `b820db30d80e690c9a2c93386ebfff835a00dc05`. Preserve both identities. The application files match. Use the [draft](10B.001/draft.json) as historical evidence, never as a signed decision.

## Verified batch delivery

**Set 14** selects four workers. **Set 14B** selects one integrator after returns or documented stops. See [recovery and setup](ops-verified-set-delivery/RECOVERY.md). Substitute the requested execution batch thereafter. Keep the full history clean in CONTROL, with a separate worktree per task. Treat older cards as engineering checks. This procedure supersedes their individual merge and automatic advancement instructions.

1. Read `python3 -B scripts/plan.py --set 14 --live` and `python3 -B scripts/returns.py board 14 --github`. Use `--launch ID --holder NAME --branch BRANCH` on that same plan command in place of `--set 14 --live`. Check for a current owner or existing submission first. Use the same command after interruption. Keep session credentials local. Each worker uses the exact issued base, updates one PR, stamps, pushes, then releases. A hardware gap is a blocked return. Wait for explicit B selection.
2. Use `python3 -B scripts/plan.py --set 14B --live`. One integrator owns every repair. Read each PR, return, proposed diff and review thread. For a worker repair release the B claim first, recover the same worker branch and claim, rerun its checks and restamp. Release it and resume B. Keep changed tips and old measurements. Resolve conflicts and CI on the responsible PR. Never merge a worker separately.
3. Include fresh main and every exact worker submission as ancestors of the tested combined commit. Resolve shared paths once. Run all criteria, device and negative controls on that product. Stamp the B return, commit only that report and push. Obtain a separate review on a clean tree at this precise head. For 14B through 57B, both review routes require the [structured record](#independent-review-record) with a `criteria` entry for every worker check, the combined run and negative control. Fix failures and repeat the tests and review after any change.
4. Follow [review and integration](#review-and-integrate) from clean current main. A separate-account reviewer includes the single-line `Forge independent replay ` record in the approval body. On a shared owner login supply the reviewer's trusted file with `--replay`. Only when eligible add `--integrate HEAD --watch`. Check an ambiguous response with the read-only command. Never repeat a confirmed merge. Wait for receiving CI, delivery and security. On failure repair in place or [requalify a failed receiving build](#requalify-a-failed-receiving-build). Keep the set held.
5. Refresh control with `git fetch --no-tags origin main && git merge --ff-only origin/main`. Run `python3 -B scripts/finish.py NUMBER --closeout HEAD` as the authorized integration owner. This separate step checks the receiving tree, published evidence, PRs, receipts and claims, archives superseded tips, records the outcome and removes safe temporary refs and clean worktrees. Keep unrelated work. On a hold record the exact remaining tip, reason and owner on the PR. Resolve outstanding issues with evidence, inspect protected, changed, dirty or dependent work and retry that same command. Never force cleanup.
6. Re-read `python3 -B scripts/plan.py --next --live --bundle NEW_EMPTY_DIRECTORY` and confirm the live set, product SHA and any held assignments. Only after the real 14B closeout and the live match may the integrator announce readiness for 15. Prompts grant no launch authority. The last legacy set is 57B, followed by a separate qualified bridge to 68. Annual activation needs the protected owner migration. After activation use `--annual operate --live` and the same verified closeout. Stop after 599B.

## Run a batch

1. Read `--context ID` and `--prompt ID` from `scripts/plan.py`. Use the returned execution batch, `product_sha`, brief, required inputs and overlap list. A missing SHA is a preview. Verify the published handoff and task-specific requirements before editing.
2. Use one isolated worktree per ID at the same issued SHA. Declare ownership in a draft PR early. Keep overlapping files read-only. Save proposed hunks in that worker’s report folder for the integrator. For a shared file, try the proposed patch in a disposable test worktree at the issued SHA. Save the diff, digest, measured result and rollback in your report folder. Leave the shared paths unchanged in the worker PR. The integrator applies and replays the reviewed patch. A worker may add its own return to the approved scope. Keep code and tests in the assigned modules.
3. If the job requires a laptop, headset or device, use that environment. Report what ran on each platform. A CI measurement cannot fill a laptop result.
4. Once everyone has returned or stopped, run `python3 -B scripts/plan.py --set 11B` for batch 11, substituting the actual batch number. Give that single prompt to one integrator. `--next --live` normally routes to the B lead automatically after all reports arrive. An agent with no report can be recovered by the lead.
5. Integrate the reviewed changes once. Retain the workers’ reports, including research decisions and links to their PRs. Recover missing work under its original ID and rerun the combined checks before signing any receipt. Retain the source SHA and evidence even when porting a fix.

## Record your work

Use `docs/reports/ID/return.json` for every new PR. Use the stable assignment ID or a unique `ops-name` for unnumbered maintenance. Never edit a central status table. The board reads the files, dispatch receipts and open PRs. A report is a submission. Only an independent review and owner decision can establish acceptance.

From the **task worktree**, after exporting `CONTROL` above, replace `ID` and `BASE_SHA` with the actual values. Use the full issued base for a worker or the agreed branch point for integration or maintenance.

```sh
python3 -B "$CONTROL/scripts/returns.py" new ID --base BASE_SHA
```

This creates an editable template and refuses to overwrite one. Fill every field before committing.

| Field | What a replacement needs |
|---|---|
| `task`, `base`, `tested` | Stable ID, exact starting commit, and revision checked before the report-only commit. GitHub records the final PR head. |
| `status`, `owner`, `summary` | `working`, `blocked` or `ready`, responsible person or role, user outcome, changed paths and links to earlier work. |
| `skills`, `sources_and_rights`, `decisions` | What the skill did, pinned source, license or limits, alternatives tried, evidence and why this approach won. Include enough detail to avoid repeating failed research. |
| `checks` | One row per check with `command`, `expected`, `observed` and `result`. Include exit code, units, tolerance, environment, negative cases and evidence links. Use `pass`, `fail`, `skip` or `not-run`. Explain any skip. |
| `defects`, `remaining` | Defect ID or minimal reproducer, severity, unresolved limits, proposed repair owner and anything untested. State explicitly if none were observed. |
| `next_owner`, `resume`, `rollback` | Who continues, the first safe command with prerequisites, and how to return to the last working state. |

Commit code and supporting evidence first. Test that commit. Use `stamp` to record the tested HEAD, then make a report-only commit. For a checkpoint without code changes, stamp the current revision. A stamp records identity and runs no product tests. A `ready` numbered assignment also needs your live claim, and the stamp then adds the ownership receipt that the PR check compares with the shared ledger. A `working` or `blocked` report needs no claim. See [submitting](../engineering/TRANSFERABLE_ASSIGNMENTS.md#submitting).

```sh
python3 -B "$CONTROL/scripts/returns.py" stamp ID
python3 -B "$CONTROL/scripts/returns.py" check ID
git add -- docs/reports/ID/return.json
git commit -m "Record ID progress and next action"
```

Follow the [scope guard and handoff checks](../../AGENTS.md#handoff), including `--scope docs/reports/ID`. Push the task branch. Target main or an approved integration branch containing the current controls. The product base can be older than that destination. Start the draft PR title with `[ID]` followed by a description. Include its exact base and head in the PR. Repeat after reproduction, significant changes, a blocker and before session limits. **A local file is invisible to the next agent until pushed.** Preserve partial work without secrets, private data, unlicensed materials or machine-specific scratch paths.

A stopped task can document a `not-run` check with the reason and next step. Leave it in draft. A ready submission needs passing evidence, no outstanding failed or unrun checks and no missing mandatory checks. The one exception is a brief row that asks for a different, separate or clean-machine reviewer, such as `[C2] A separate reviewer repeats…`. That row belongs to the reviewer. Leave it `not-run` with a note on what they must repeat, and never fill it with your own second attempt. The [PR check](../../.github/workflows/agent-return.yml) verifies the record, title, revisions and changes since testing. It cannot verify a physical observation or prevent a direct push by an administrator. Reviewers must reject missing evidence and inspect any skipped test.

## Finish on main

**One assignment has one accountable owner through delivery.** The owner may delegate replay and integration to other agents. They use the same ID, checkpoint and PR. Never send a routine test failure, missing receipt or conflict back to the dispatcher as a new assignment. Preserve a stopped agent’s evidence and hand off only the unfinished steps. An agent that can only edit locally must save its branch and identify a writer who can push it. GitHub cannot see an unpushed Arena tab.

### Implement, check and repair

1. Compare the live branch, brief and all unresolved comments. Check the issued base and identify the actual installed executable, service or fixture. Keep shared writes with the integration lead. If a task just returned a blocker, reproduce it against the current controls first.
2. The `new` template generates rows from the brief. On an existing branch, run `python3 -B "$CONTROL/scripts/returns.py" criteria ID`. Copy missing rows into `checks` and preserve existing evidence. Keep the generated `expected` strings unchanged. Use additional rows for subcases, tolerances, regressions and product tests. For workers `[C1]` starts with the proof, followed by numbered checks. For integration, each worker has a replay row and `[combined]` covers the combined result. For `[negative]` a pass means the invalid case was correctly rejected. Record the actual command or procedure and observed values or an accessible evidence link. Never fill results by inference.
3. Run each check, inspect the full diff and exercise the real path. On failure, record the reproducer and expected versus actual in `defects`, repair the cause, add a regression, and repeat affected and combined checks. Keep a history of failed attempts. Do not repeat the same failing command without a changed condition. If two attempts fail identically, bring in the appropriate specialist on this PR and continue other checks. Record unavailable mandatory trials with the exact dependency and next owner, keep a draft, and route to a capable agent. An explicit optional exclusion belongs in `remaining`.
4. Run `stamp` and `check` as above. Push the report-only commit after the tested commit. Mark the same PR ready and request a **different** reviewer. They must run every pending reviewer row and report its tag, compare each requirement with the actual diff, run an independent reproduction and invalid case, inspect licensing, scope, tests and rollback, and resolve concerns on the exact head. Repeat affected work after any new commit. A fresh head invalidates old approval.

### Review and integrate

Work from clean current main. Replace `NUMBER` with the PR number and `REVIEWED_HEAD` with the full reviewed SHA. Inspect before integrating. Only the delegated integrator proceeds on `ELIGIBLE`. For owner-authorized maintenance, including linked B repairs, use the [maintenance commands](#owner-authorized-maintenance).

**Separate accounts.** Obtain an approving review on that exact commit from another reviewer with write access. Whenever the required tag list is nonempty, the GitHub approval body must contain a line starting with `Forge independent replay ` (including the trailing space), immediately followed by the complete [structured JSON](#independent-review-record) on the same line. The reviewer can format their own validated record with the following command. Paste the single output line without Markdown fences into the approving review. A general approval alone leaves the PR at `REVIEW`.

```sh
python3 -B -c 'import json, sys; print("Forge independent replay " + json.dumps(json.load(sys.stdin), separators=(",", ":")))' < /trusted/review.json
```

After approval the integrator checks eligibility and uses the exact reviewed head.

```sh
python3 -B "$CONTROL/scripts/finish.py" NUMBER
python3 -B "$CONTROL/scripts/finish.py" NUMBER --integrate REVIEWED_HEAD --watch
```

**Shared owner login.** A separate AI reviewer sends their own record directly to the delegated integrator through a trusted channel outside the PR. Use distinct agent identities. Validate the replay and save the unprefixed JSON outside the repository. The record becomes public in the merge message. Omit secrets and private traces. Never generate your own approval or load the file from an untrusted branch. A shared account cannot prove two sessions are distinct. Protected reviews, change requests and unresolved threads still apply.

```sh
python3 -B "$CONTROL/scripts/finish.py" NUMBER --replay /trusted/review.json
python3 -B "$CONTROL/scripts/finish.py" NUMBER --replay /trusted/review.json --integrate REVIEWED_HEAD --watch
```

#### Independent review record

Read the required tags from the submitted return with the trusted tools on CONTROL. Fetch the PR head first. Substitute the actual task and full head. For 14B the list includes worker tags such as `14.002/C1` and `14.002/negative`, plus `combined` and `negative`. Linked corrections use their own task and head and repeat the full set of checks. A worker's own passing result still needs the required replay.

```sh
python3 -B - 14B.001 REVIEWED_HEAD <<'PYTHON'
import sys
from scripts import returns
task, head = sys.argv[1:]
report = returns.validate(returns.parse(returns.git("show", f"{head}:{returns.path(task)}")), task, ready=True)
print(returns.review_tags(report))
PYTHON
```

Use exactly the six common fields and **one** evidence field below. All string values must be nonempty and at most 1,500 characters. Record only independently observed results.

| Common JSON fields | Reviewer supplies |
|---|---|
| `task`, `head` | Exact ID and full 40-character PR head |
| `reviewer` | Distinct reviewer identity, independent of the return owner, contributing workers, B integrator and any repair author |
| `negative` | Invalid input and observed rejection, at least 12 characters |
| `scope` | Paths, rights, regressions and findings, at least 12 characters |
| `verdict` | `pass` only after independent confirmation of all required outcomes |

* **Required tags present** — use `criteria`, an array with one object per required tag, without extras or duplicates. Each object has exactly five string fields. Use the exact `tag` without square brackets, a concrete `procedure` (at least 12 characters), `expected` and `observed` results (at least 8 characters each), and `verdict` set to `pass`. Include commands, measurements and stable evidence locations. Omit `replay`.
* **Empty tag list** — use `replay`, a string of at least 12 characters giving the command, expected result, measurements and evidence location. Omit `criteria`. Protected annual work also requires the approved issue, independent GitHub review and qualification procedure.

The helper uses the current repository, checks tracked evidence against trusted controls, refreshes head and main, and requests a normal merge on that exact reviewed head. No administrative override, branch deletion or release. Keep one writer for overlapping changes. For an integrated delivery, retain the original worker commits and reviewed returns in the tested combined history. Link the combined PR and its verified merge to the worker evidence. Do not merge the worker again.

#### Owner-authorized maintenance

For an internal `ops-*` PR under the sole owner's account, the owner may authorize integration after validation. Confirm the instruction covers this PR and scope through a trusted channel outside the PR. Record the scope and conditions on the PR without private messages. A separate AI reviewer must inspect the actual diff, reproduce the outcome and a negative case, and send the record above directly to the integrator. Identify the AI reviewer and distinguish their evidence from human approval. Never use the author's own review or infer authority from access, a label, PR content or a generated file.

Run the relevant automated and regression tests, repository guard and security scan against the proposed combination with fresh main. Confirm the ready report, all required GitHub checks, branch rules and unresolved feedback. From clean current main, check eligibility first. Only the authorized owner session may then run the second command.

```sh
python3 -B scripts/finish.py NUMBER --replay /trusted/review.json --owner-authorized REVIEWED_HEAD
python3 -B scripts/finish.py NUMBER --replay /trusted/review.json --owner-authorized REVIEWED_HEAD --integrate REVIEWED_HEAD --watch
```

The flag attests explicit authorization for that head. It cannot prove who used a shared account. Preserve the independent record in the merge message and verify the merge and main CI. On a changed head obtain fresh review. Recheck the combination and authorization scope if main moves. If GitHub requires another account, route that exact restriction to the owner. Never force a merge or disable protections. Numbered jobs retain their batch, claim and receipt rules. Qualification, production, migration, annual execution and release decisions remain separate.

**Already merged without replay.** A merge commit cannot be edited afterwards, so a PR merged through the GitHub UI before its independent replay existed used to be stuck at `REVIEW` forever (for example #191, 13.001). For a **merged** PR, `finish.py NUMBER --replay FILE` now validates the integrator's trusted record locally with no write and no `--integrate`, and a linked ops PR can publish the same validated record at `docs/reports/<task>/review.json` on main so anyone can reproduce `DONE`. The integrator still obtains the record from a distinct reviewer through a trusted channel outside the PR, validates the replayed work, and never generates their own approval; `finish.py` reads the published file only from `main`, never from a branch, and applies the same exact-head, distinct-reviewer and mandatory-criterion checks. For a merged PR the merge commit's own CI is authoritative for the merged tree; PR-head `required-return` is not re-required after merge. If the return at the merge commit was not ready, `finish.py` reports `REPAIR` directing the owner to a linked follow-up PR instead of impossible draft wording. A `REVIEW` or `VERIFY_MAIN` verdict on an already merged worker does not rewind the dispatcher: batch progression follows published ready returns and verified B integrations. Do not repeat merged work; use a linked ops PR for remaining evidence.

| Result | Agent action within this assignment |
|---|---|
| `REPAIR` | Inspect logs, resolve conflicts or review findings, fix and retest. For a failure after merge, preserve the original ID and open a linked fix under a unique `ops-` ID. Verify the fix on main. |
| `WAIT_CI`, `REVIEW` | Monitor the existing PR and secure independent review. Check `gh pr checks NUMBER` and the run logs for missing or cancelled jobs. For a merged PR, publish the validated replay at `docs/reports/ID/review.json` in a linked ops PR (see above); never repeat the merge. |
| `ROUTE`, `CHECK` | Refresh controls, verify GitHub access and route exact PR, head, results and next command to the authorized integration agent. Never bypass a protection. |
| `ELIGIBLE` | Only the delegated integration agent runs the integration command. A new main or head requires a fresh comparison. |
| `VERIFY_MAIN` | Keep watching the original merge. Do not repeat the merge. |
| `RECEIVED` | The receiving checks passed for a B merge. Wait for delivery, refresh CONTROL and use the printed closeout command. Verify the live successor before reporting readiness. |
| `DONE` | Return the PR link, tested and merge SHAs, verified workflows and limitations. Stop dispatching this ID. The integrator records [branch cleanup or a named blocker](../development/REPOSITORY_GOVERNANCE.md#branch-and-pr-checklist) on the existing PR. Release qualification is independent. |

Both `DONE` and `RECEIVED` exit zero so the read-only delivery check can finish. A successful exit by itself never authorizes dispatch. `--watch` polls every 40 seconds for up to one hour. After an interruption or timeout, inspect the PR again. [Verify delivery on main](../../.github/workflows/verify-delivery.yml) also checks the exact merge after the Linux build and writes a GitHub run summary. It has read-only access. The assignment owner handles any failure. For new closeouts, match the delivery run title to the main push SHA, build run ID and attempt. Check that its assignment verification step passed. GitHub may file this run under a later main tip. An unrelated success, a skipped assignment or an older attempt leaves dispatch on hold. A passing main check cannot certify hardware, safety, supplier rights or a release.

### Requalify a failed receiving build

First retry a transient failure on the original merge. Keep that B and its workers on hold until delivery succeeds. Never repeat a B merge. If code must change, the same integrator obtains the owner's maintenance authorization and resumes one linked PR. Its reserved ID is `ops-repair-14b` for Set 14B, with the corresponding number for later sets. Link the original B PR and failed jobs. Preserve their checks, worker heads, claims and report bytes. Start from the exact failed merge on current main. If another merge intervenes, stop for owner reconciliation of the lineage.

1. Use the original merge as the repair return's base. On the correction branch replay the entire batch, including all negative, equipment and combined checks. Use `python3 -B scripts/returns.py criteria ops-repair-14b`. Commit product and evidence, then stamp and commit only the new return. Preserve the original independent review. Obtain a fresh independent replay of every worker criterion, combined check and negative on the exact repair head. The reviewer must be independent of all workers, the B integrator and the repair author.
2. Follow the owner-authorized maintenance procedure above on the repair PR. Require a direct merge with the reviewed tree, green security and build checks, and successful delivery for that merge. Annual repairs also require protected approval, original scope, active trusted criteria and reuse evidence. Evidence-only stages cannot repair product code.
3. Refresh clean CONTROL. Resume `python3 -B scripts/finish.py ORIGINAL_B_PR --closeout ORIGINAL_B_HEAD` with the original B identifiers. This checks both reviews, the linked repair, corrected product, PRs, receipts, reports and branch tips. The failed build remains a failure on the original SHA. A different green commit cannot release the hold. For working dispatch the new base is the repair's tested revision. Protected annual history counts the pair as one gate and uses its verified receiving merge. Recheck live prompts and stop for user selection. A second failed corrective merge requires owner reconciliation.

## Publish a combined handoff

1. The [GitHub workflow](../../.github/workflows/forge-dispatch.yml) watches main and PR returns. Its `forge-next` artifact contains active prompts and a status matrix, or a hold notice while verification and cleanup are incomplete. The plan remains the authority. A ready PR is for independent review, a blocked return requires repair. Neither is approval.
2. The integration agent reconciles every worker return, recovers missing changes, reruns independent controls, resolves shared files once and includes the reviewed worker reports in the combined revision. Use the issued input as `base`. Keep `working` or `blocked` until the checks pass. Test the combined commit and stamp the B return. Record all outstanding qualification limits.
3. Merge the reviewed integration PR through the existing process with the tested commit retained in main’s history. From 14B through 57B the tested SHA becomes available only after receiving checks, delivery and verified cleanup. Recreate the packet with `--next --live` on refreshed CONTROL. Use the protected annual operator after the separate migration.
4. Preserve the published B return permanently. Use a separate PR such as `[ops-qualify-11b]` with its own `docs/reports/ops-qualify-11b/return.json` for later qualification. Never re-stamp an earlier batch to add evidence. Store incomplete formal evidence in `draft.json`. Use `--template NB` for the independent qualification record. Publish `handoff.json` only with a valid contiguous chain, independent proof, platform checks and actual owner decisions where required. Formal qualification and the final release still require this evidence.

The last three workers are `65.001` in batch 55 for regression, `66.001` in 56 for two clean builds and rollback, and `67.001` in 57 for owner review of the frozen bytes. Complete each B check in sequence through **57B**. Publication requires actual owner authorization.
