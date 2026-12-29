# Transferable assignments (permanent)

Every assignment must be executable or resumable by **any** new capable
AI agent, with no knowledge of a previous conversation, tab or model.
If a process needs finding a particular previous AI, it is wrong.

## Lifecycle

```
CLAIM → UNDERSTAND → IMPLEMENT → SELF-REVIEW → TEST → REPAIR
→ RETEST → INDEPENDENT REVIEW → AUTHORIZED INTEGRATION
→ MAIN VERIFICATION → COMPLETED
```

A draft PR, a written report or passing local tests alone is never
final completion. Only `finish.py` returning `DONE` (verified on
main) verifies integration. The authorized integrator then records [branch cleanup](../development/REPOSITORY_GOVERNANCE.md#branch-and-pr-checklist). When the responsible agent cannot
continue, transfer the existing claim (`scripts/claims.py transfer`)
and preserve progress on the same PR/return.

## Execution environments — only two classifications

| Class | Use when |
|---|---|
| **CLOUD AI** (default) | Repository development, research, coding, automated tests, architecture, documentation, review and integration. |
| **LAPTOP AI** | Local machine files, installed software, physical devices, hardware measurements and machine-specific verification. |

Default to CLOUD AI whenever technically possible. Never require
laptop access for work that can be performed in the cloud.

## Every assignment must include

1. Assignment identity (ID, base SHA, target branch, PR if any)
2. Execution environment (CLOUD AI / LAPTOP AI)
3. Objective and acceptance requirements
4. Relevant repository context and existing implementation
5. Previous progress, commits and PRs, open review threads
6. Required skills and recommended sources (with rights/revisions)
7. Dependencies (assignments that must land first)
8. Exact modification scope (allowed paths)
9. Implementation instructions
10. Known mistakes and traps for this area
11. Testing instructions (commands, fixtures, expected/observed)
12. Independent review procedure (who, exact head, per-criterion
    procedure/expected/observed/verdict — see below)
13. Repair instructions (what to do on failure, never self-approve)
14. Integration procedure (`finish.py`, authorized integrator only)
15. Recovery instructions (resume command, checkpoint location)
16. Final delivery requirements (return.json fields, evidence links)

## Claiming

One ledger on the shared remote, `refs/claims/ledger`, records who owns
each assignment and which paths they may write. Every environment reads
the same ledger. First inspect the [live branch and PR checklist](../development/REPOSITORY_GOVERNANCE.md#branch-and-pr-checklist).
Set `TASK_BRANCH` to the existing PR head or recorded branch. Choose a new
name only for unclaimed work with no match. Run from clean current main.

```sh
# Reserve the ID and the scope in its brief, then print the prompt
python3 -B "$CONTROL/scripts/plan.py" --launch 11.001 --holder "<agent id>" --branch "$TASK_BRANCH"

python3 -B scripts/claims.py heartbeat 11.001 --session-id <session>   # before the 1 h lease ends
python3 -B scripts/claims.py release 11.001 --session-id <session>     # when you stop
python3 -B scripts/claims.py list
```

Use `plan.py --launch` for scheduled work. It rechecks live assignment PRs
before reserving. It cannot detect every unlabelled branch or overlapping
purpose. The lower-level `claims.py claim` only reserves ownership and paths.
Never use it to bypass a launch refusal.

| Exit | Meaning | What to do |
|---|---|---|
| 0 | You own it | Work |
| 2 | Plan or PR identity check failed | Read the refusal, reconcile existing work and retry on the correct branch |
| 3 | Another session owns the ID or an overlapping path | Take other work or ask that owner for a transfer |
| 4 | Your request was refused, for example you are a stale owner | Stop work on it and keep your branch |
| 5 | Coordination is unavailable: network, sign-in, permission, configuration, damaged ledger or not activated | Do not start. Fix the cause or retry |

Exit 5 never means that the work is free, and no command falls back to
local storage. Open PRs, drafts and local files do not replace a
reservation. Report the reason to the repository owner and stop. If the result of a write is unknown, repeat the same
command with the same `--session-id`.

**Dispatch.** `--next`, `--set`, `--resume`, `--prompt` and `--launch`
read the ledger. A claimed assignment is not issued again and keeps its
batch open. Integration cannot start while a worker is active.
`finish.py` closes the claim after it verifies the work on main.

## Submitting

A `ready` return of a numbered assignment, worker or integration, needs
live ownership. `returns.py stamp` checks it and records a receipt in the
same ledger write: assignment, session, holder, branch, base and tested
revision. It copies the receipt into the `ownership` field of
`return.json`. A receipt holds no token.

1. Claim the assignment for the branch you push.
2. Commit the tested work, then run `returns.py stamp <ID>` on that branch.
3. Commit only `return.json`, push, then release.

The PR check, dispatch and `finish.py` compare that field with the
ledger. The receipt stays there after release, transfer and expiry, so
the check gives the same answer later. `claims.py receipts` lists them.

All three use one rule. A `ready` PR counts as submitted when it comes from
the recorded branch of this repository, targets main, passes the PR check and
changed nothing but `return.json` after the tested revision. Otherwise the
batch stays open and dispatch shows why:

| State | What to do |
|---|---|
| `wrong-branch` | Reconcile the recorded submission with the existing PR, then retest and stamp on the agreed branch |
| `untested-changes` | Keep the commits, retest the head, claim and stamp again |
| `unowned` | Claim the ID for this branch and stamp the tested result again |
| `refresh-evidence` | Complete the missing criteria on the same PR |
| `wrong-source` | Have a maintainer reconcile the repository or target before launch |
| `refused` | Repair the PR until its required-return check passes |
| `draft` | Mark the PR ready for review, or set the return to `working` |
| `unverified` | Restore GitHub, history or ledger access and dispatch again. Do not repeat or restamp the work |
| `reconcile` | Two PRs claim the ID. Continue on one. The owner decides about the other |

| Case | Result |
|---|---|
| `ready` without a claim, or with an expired one | Refused by `stamp`, the PR check and dispatch |
| `ready` while ownership is unavailable or not activated | Refused |
| `working` or `blocked` without a claim | Accepted. It carries no receipt and proves no ownership |
| Any report while another session holds the claim | `stamp` refuses it |
| Second submission from separate work | Refused. Continue the recorded revision, or name it with `stamp --replaces <SHA>` to discard it on purpose. The earlier PR then stops passing |
| Return already on main from before this rule | Valid, unchanged |
| `ops-` maintenance return | No claim needed. A maintainer integrates it |

A numbered PR that was `ready` before this rule has no receipt. Claim it
for the same branch and stamp it again.

**Transfer.** The receiver runs `claims.py prepare <ID>` and sends the
printed session and verifier, which are safe to share. The owner runs:

```sh
python3 -B scripts/claims.py transfer <ID> --session-id <own> \
  --to-session-id <receiver> --to-holder "<agent id>" --to-verifier <verifier>
```

**Credentials.** The private token stays in
`.git/szm-ownership/credentials.json` (mode 0600) on the machine that
created it. The ledger holds a SHA-256 verifier of it. Never copy that
file into a PR, report or chat. If it is lost, wait for the lease to
end and claim again.

**Lost owners.** An expired claim is offered again after a short grace
period for clock differences (5% of the lease, at most 2 minutes). The
former owner is then refused. Continue the PR it left behind.

**Activation.** Until the repository owner activates the ledger,
production claims and ready submissions are refused, so no assignment may
start, resume or integrate. Prompts are marked as previews. `claims.py doctor` checks access without writing.

```sh
python3 -B scripts/claims.py activate --authorized-by "<repository owner>"   # owner only, once
```

Anyone with push access can write the ledger, so it prevents accidents
between cooperating agents. It is not a barrier against a malicious
collaborator. A clone made from a local checkout, such as
`git clone --shared <path>`, has that checkout as `origin`. Claims are
refused there until `origin` is the shared repository. `--backend file --store-path <file>` is for isolated
tests only.

## Independent review

Mandatory reviewer rows (`[Cn] A separate/different reviewer …`) may
stay `not-run` on a ready return so draft review can start, but
integration requires structured evidence per criterion: exact
assignment, exact head SHA, distinct reviewer, procedure, expected,
observed, verdict. A generic GitHub approval without that evidence
does not satisfy a mandatory criterion. Never fabricate a review,
never fill a reviewer row for your own work, never self-approve.

## Recovery

Work is recoverable from GitHub alone:

```sh
git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- <ID>
python3 -B scripts/returns.py show <ID> --github
python3 -B scripts/finish.py <PR number>
```

Keep one `docs/reports/<ID>/return.json` on the PR, publish an
early draft checkpoint, and record the next safe command even when
blocked. Interrupted work retains sufficient information in GitHub
for another agent to continue.
