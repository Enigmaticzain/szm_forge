# Continue SZM Forge from GitHub

**Start here if the previous agent is gone.** The project can be run with Git, Python 3.12 and any capable coding agent. GitHub CLI adds live PR discovery. No prior conversation or model subscription is needed.

[New-agent onboarding](../development/AGENT_ONBOARDING.md) · [Working agreement](../../AGENTS.md) · [Project knowledge and research](../engineering/PROJECT_MEMORY.md) · [Execution plan](../../agent_plans/README.md) · [Open PRs](https://github.com/Enigmaticzain/szm_forge/pulls) · [Defects](../engineering/DEFECTS.md) · [Owner decisions](../../agent_plans/record.json)

## Give this to a new agent

> Read AGENTS.md and docs/development/AGENT_ONBOARDING.md from current main, then docs/reports/README.md. Check the live board, existing branches, earlier returns and review comments. Continue my assigned task on its issued or explicitly agreed revision. If I provide a custom task with no ID, match it to existing work or clarify an authorized maintenance scope; do not substitute another task. If I ask to continue the execution plan without an ID, identify the next unclaimed eligible work in the current batch and coordinate one writer per ID. Publish an early checkpoint and keep the report on the same PR current. Verify the actual workflow, record what failed and leave the next safe action. Preserve existing work and never approve your own submission.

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
| Several PRs claim one ID | Compare ancestry and evidence. Give one owner the surviving work. Preserve unique fixes and review history before any owner cleanup. |
| A check fails or a receipt is missing | Continue the affected ID. Keep the last valid product and preserve the error. A structural check alone cannot issue a new product. |

### The transition from the old schedule

The [previous scheduling work](https://github.com/Enigmaticzain/szm_forge/pull/115) is incorporated into the [single plan](../../agent_plans/README.md). It keeps original IDs, adds 21 independent replay jobs and groups work by dependencies. **105 sets** comprise nine historical sets, 48 worker batches and 48 integrations. There are 252 worker IDs and 48 integration IDs. The 14 legacy acceptances remain separate. The cap of 24 is a maximum, not a quota. Later batches narrow as prerequisites converge.

The [Set 11 recovery map](../engineering/reviews/SET_11.md) assigns the remaining 10B checks to current workers and the 11B reviewer. Set 11 uses the existing worktree base `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. The [download evidence](10B.001/progress.md) refers to the original build `b820db30d80e690c9a2c93386ebfff835a00dc05`. Preserve both identities. The application files match. Use the [draft](10B.001/draft.json) as historical evidence, never as a signed decision.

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

Commit code and supporting evidence first. Test that commit. Use `stamp` to record the tested HEAD, then make a report-only commit. For a checkpoint without code changes, stamp the current revision. A stamp records identity and runs no product tests.

```sh
python3 -B "$CONTROL/scripts/returns.py" stamp ID
python3 -B "$CONTROL/scripts/returns.py" check ID
git add -- docs/reports/ID/return.json
git commit -m "Record ID progress and next action"
```

Follow the [scope guard and handoff checks](../../AGENTS.md#handoff), including `--scope docs/reports/ID`. Push the task branch. Target main or an approved integration branch containing the current controls. The product base can be older than that destination. Start the draft PR title with `[ID]` followed by a description. Include its exact base and head in the PR. Repeat after reproduction, significant changes, a blocker and before session limits. **A local file is invisible to the next agent until pushed.** Preserve partial work without secrets, private data, unlicensed materials or machine-specific scratch paths.

A stopped task can document a `not-run` check with the reason and next step. Leave it in draft. A ready submission needs passing evidence, no outstanding failed or unrun checks and no missing mandatory checks. The [PR check](../../.github/workflows/agent-return.yml) verifies the record, title, revisions and changes since testing. It cannot verify a physical observation or prevent a direct push by an administrator. Reviewers must reject missing evidence and inspect any skipped test.

## Publish a combined handoff

1. The [GitHub workflow](../../.github/workflows/forge-dispatch.yml) watches main and PR returns. Its `forge-next` artifact contains an active prompt for each open assignment and a status matrix. The plan remains the authority. A ready PR is for independent review, a blocked return requires repair. Neither is approval.
2. The integration agent reconciles every worker return, recovers missing changes, reruns independent controls, resolves shared files once and includes the reviewed worker reports in the combined revision. Use the issued input as `base`. Keep `working` or `blocked` until the checks pass. Test the combined commit and stamp the B return. Record all outstanding qualification limits.
3. Merge the reviewed integration PR through the existing process with the tested commit retained in main’s history. The regular ready B return supplies the next working SHA. The GitHub workflow regenerates the packet. Run `--next --live` at any time to reconstruct it without waiting for Actions.
4. Preserve the published B return permanently. Use a separate PR such as `[ops-qualify-11b]` with its own `docs/reports/ops-qualify-11b/return.json` for later qualification. Never re-stamp an earlier batch to add evidence. Store incomplete formal evidence in `draft.json`. Use `--template NB` for the independent qualification record. Publish `handoff.json` only with a valid contiguous chain, independent proof, platform checks and actual owner decisions where required. Formal qualification and the final release still require this evidence.

The last three workers are `65.001` in batch 55 for regression, `66.001` in 56 for two clean builds and rollback, and `67.001` in 57 for owner review of the frozen bytes. Complete each B check in sequence through **57B**. Publication requires actual owner authorization.
