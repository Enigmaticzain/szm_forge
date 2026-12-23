# SZM Forge continuation · 23 December 2026

Continuation of [PR #152](https://github.com/Enigmaticzain/szm_forge/pull/152)
(`arena/84603e4b-szm-forge`, head `18238c075`, base
`d460619d3b59452c34334a6e7846a3cb313b80fb`). That work was merged
into this branch unchanged (merge commit `7876453b1`) and preserved
with attribution; everything below is additional repair on top.

A review of head `55a51ae15` then found ten defects in the ownership,
rights, CI and return work. Section 2b lists each one with its result
before and after the repair. An independent audit of the result
(`5430495ce`) found one more defect, in section 2c. An independent review of
`7405598ad` confirmed that repair and found two dispatcher defects, in
section 2d. Where this report and an older statement differ, sections 2b to
2d apply.

The state of all 25 Set 11 PRs is in
[SET11_RECONCILIATION.md](SET11_RECONCILIATION.md).

[#154](https://github.com/Enigmaticzain/szm_forge/pull/154) contains the full
history of #152 and #153 and supersedes both. The corrections in section 2d
are commits directly on top of its head `7405598ad`. They are in
[#155](https://github.com/Enigmaticzain/szm_forge/pull/155), which targets the
branch of #154, because that session could push only to its own branch. #154
has them once its branch is moved forward, see section 12.

## 1. Previous repository condition

- 168 branches, 65 open PRs (52 drafts) — re-verified by API on
  23 Dec 2026, matching the historical figures exactly.
- `main` had no branch protection; Set 11 active; PR #152 was a
  draft containing fixes F29–F34, none merged.
- No claim/lease system: duplicate PRs existed for 11.004,
  11.005, 11.006, 11.010 and 10B.001.

## 2. Problems discovered (beyond PR #152)

1. **Independent review bypass:** `finish.py::approval()` accepted
   any distinct GitHub APPROVED review on the exact head, and the
   post-merge path did the same. A return with C2 `not-run` — or
   worse, self-filled `pass` — could reach ELIGIBLE/DONE with no
   evidence covering the mandatory reviewer measurement.
2. **Asset rights:** invalid dependency hashes, missing dependency
   owners, and explicit `null` dependency collections left assets
   bundleable; SPDX/attribution/owner changes did not invalidate a
   cached approval.
3. **Dev server:** `StartDevServer` slept 5 s and reported success
   if the child had not exited — a live-but-wrong server counted.
4. **Concurrency:** 50 simultaneous dispatchers all returned the
   same 24 assignments (no ownership mechanism existed).
5. **Maintenance gaps:** no health dashboard, no reviewer routing,
   no duplicate/abandoned detection outside manual audits; 25–26
   broken Markdown links, 265 tracked binaries, vendored
   `codes/` (182,420 files) unscanned.

## 2b. Second review of PR #153: before and after

The same reproduction ran on `55a51ae15` and on the repaired code.

| # | Reproduction | Before | After |
|---|---|---|---|
| 1 | Two repositories, one bare remote, default `claims.py claim 11.001` | Both succeed | First exit 0, second exit 3 |
| 2 | `--backend git --remote origin` in both | Both "already exists", 0 refs on the remote | First exit 0, second exit 3, ledger on the remote |
| 3 | 11.003 and 11.004 claim `src/shared.cpp` after reading the same inventory | Both succeed | One succeeds, one overlap conflict |
| 4 | Heartbeat of A delayed past a transfer to B | A becomes owner again | A refused, B stays owner |
| 5 | Token in the shared record and in `list` | Present | Absent. Only a verifier is shared, and `list` omits that too |
| 6 | 11.001 published, 11.002 claimed | Advances to 11B | Batch 11 stays open, nothing issued |
| 7 | Dependency owner null, owner blank, evidence, revision or path null | Redistribution allowed in all 5 | Blocked in all 5 |
| 8 | Ownership, dashboard and readiness tests in CI | In no workflow | `Developer tooling checks`, jobs `tooling` and `regressions` |
| 9 | `return.json` tested revision | Predates 23 changed paths | Stamped on the last commit before the return. Only `return.json` changes after it |

`scripts/test_bench_profile.py` also ran in no workflow. It does now.

The first GitHub run of the new job found an eleventh defect that the
cloud machine's older Git hid. Git 2.56 records a push by URL in the
matching remote's tracking refs. In a checkout with a mirror refspec
(`+refs/*:refs/*`) that left a ref to a deleted temporary object, and
`git for-each-ref` failed. Ordinary clones were not affected. Claims now
exclude their ref from tracking, with a regression for any Git version.
The job also shows its first failures directly on the PR.

**Cause of 2.** The old store created an empty temporary repository
and ran `git push origin` inside it, where `origin` does not exist. It
then reported every failed push as an existing claim.

## 2c. Audit of `5430495ce`: ready work without a claim (F35)

| Reproduction | Before | After |
|---|---|---|
| The ledger holds 11.001. Two fresh clones stamp 11.002 `ready` without a claim | Both accepted | Both refused, no receipt written |
| `returns.py pr` on both | Both accepted | Both refused, also as drafts |

**Cause.** `require_owner()` refused only a known conflict. "Nobody holds
a claim" and "ownership was never checked" both passed, and no later step
looked at ownership.

**Repair.**

- A `ready` worker or integration return needs a live claim held by that
  checkout. The PR check, dispatch and `finish.py` need it too.
- `stamp` checks ownership and writes a receipt in one ledger change:
  assignment, session, holder, branch, base, tested revision. The same
  receipt goes into `return.json`. It contains no token.
- The receipt stays after release, transfer and expiry, so a PR gives the
  same result later. It must match the ledger and the PR branch exactly.
- One submission per assignment. Separate work is refused unless it
  continues the recorded revision or names it with `--replaces`.
- `working` and `blocked` reports need no claim, also when ownership is
  unavailable. Returns already on `main` stay valid. `ops-` returns need
  no claim, because a maintainer integrates them.
- The prompts, `TRANSFERABLE_ASSIGNMENTS.md`, the laptop prompt and
  `claims.py` said in places that agents may continue with open PRs as
  the record. All now say: stop. Prompts issued while ownership is not
  activated are marked `PREVIEW ONLY`.
- `git clone --shared <checkout>` makes a private checkout the `origin`.
  Claims would have gone to a ledger that nobody else sees. They are now
  refused with the address to set.

**Effect on open PRs.** Numbered PRs have no receipt yet. Once this is on
`main`, a `ready` one is refused until the owner activates the ledger and
its agent claims the ID for the same branch and stamps again. #148
(11.010) is the only Set 11 PR marked ready for review.

## 2d. Review of `7405598ad`: dispatch accepted refused work (F36, F37)

Both reproductions use a real batch of 24 workers with 23 returns on main.
11.002 is claimed, tested, stamped, pushed and released on `arena/owner`.

| Reproduction | Tool | Before | After |
|---|---|---|---|
| F36: same commit and receipt on `arena/sibling`, only that PR is open | `returns.py pr` | Refused | Refused |
| | Dispatch | `ready`, issues 11B.001 | `wrong-branch`, batch 11 stays open |
| | `finish.py` | Refused | Refused |
| F37: product change pushed after the stamp | `returns.py pr` | Refused | Refused |
| | Dispatch | `ready`, issues 11B.001 | `untested-changes`, batch 11 stays open |
| | `finish.py` | Accepted the evidence | `REPAIR`, names the changed file |

**Cause.** Each tool had its own idea of a valid submission. Dispatch
compared the receipt with the ledger, but it did not know the PR's branch
and never looked at the history.

**Repair.**

- `returns.inspect_pr` is now the only rule. The PR check, dispatch and
  `finish.py` all call it.
- PR discovery reads branch, repository, target, draft state and title.
  Dispatch fetches the exact head and compares it with the tested revision.
  Only `return.json` may differ.
- Evidence that cannot be read is `unverified`. It never starts an
  integration and is not counted against the worker.
- Each refusal says what to do next and names the recorded branch, tested
  revision and holder, so finished work is continued and not repeated.
- Text from a PR is reduced to safe characters and marked as data, because
  agents read the recovery briefs.

**Still accepted:** submissions after release, transfer and expiry, a commit
that changes only the return, and an edit that was undone.

**Lifecycle audit.** Eight further gaps of the same kind are repaired and
listed under F38 in [DEFECTS.md](../../engineering/DEFECTS.md). A `blocked`
return from this repository still closes the batch for the integrator. That is
the existing design.

**Limit.** A tool cannot tell whether the reviewer of a `[C2]` row was a
different person. #148 is an example.

## 3. Repairs implemented

| Area | Change |
|---|---|
| Review enforcement | `returns.review_tags()` covers *every* reviewer row (pass or not-run); `validate_independent_record()` requires structured per-criterion evidence (assignment, head, distinct reviewer, procedure, expected, observed, verdict) whenever mandatory criteria exist; `finish.approval()` rejects generic approvals for such tasks both before and after merge; drafts return `REVIEW` (review may begin) but never integrate. Legacy flat records still work only when no mandatory criteria exist. |
| Asset rights | Mandatory root/dependency metadata (path, valid hash, owner, revision, evidence, kind, rights, valid SPDX) forces `unknown` for every action; explicit `null`/non-list dependency collections are unreadable and block; `approval_fingerprint()` now covers canonical full metadata (SPDX, custom terms, attribution, ownership, content, dependencies, order-insensitively) so any such change invalidates the cache; `read_packaging_manifest` rejects explicit nulls; SimReady `redistribute` now also requires a valid SPDX licence via the shared validator. |
| Dev server | Bounded polling (default 30 s, `SZM_UI_DEV_TIMEOUT_SECONDS`) against HTTP 200 **plus** `<title>SZM Forge</title>` + `<div id="root">`; pre-start busy-port refusal; early-exit detection; missing Vite binary fails before fork; timeout kills only the owned PID. Process-specific shutdown preserved. |
| Ownership | `scripts/claims.py`: one ledger at `refs/claims/ledger` holds every claim with its write scope. Each change is validated against the exact revision it read and pushed with a lease on that revision, so a stale operation is validated again or refused. Paths are normalized, and equal, nested, case and Unicode variants conflict. Git on `origin` is the default, a local file must be named explicitly and nothing falls back to it. Network, sign-in, permission, configuration and damaged-ledger failures are separate errors (exit 5), never conflicts (exit 3). A lost reply is recognised by its operation ID. |
| Credentials | 256-bit random token per claim, kept in `.git/szm-ownership/credentials.json` (0600). The ledger stores a SHA-256 verifier bound to assignment and session, compared in constant time. No command prints or accepts a token. A transfer uses a verifier made by the receiver. |
| Dispatch | `plan.py` reads ownership for `--next`, `--set`, `--resume`, `--prompt` and the new `--launch`, and stops if it cannot be read. Claimed work is an outstanding dependency. Workers and the integration of a batch exclude each other. A `ready` return needs a live claim and a recorded receipt (section 2c) and must pass the PR check (section 2d). `finish.py --integrate` waits for active workers, and `DONE` closes the claim. |
| Asset metadata | Mandatory fields must be text with content before any conversion, for the asset and for dependencies at any depth. Null rights or licence fields count as unreadable, not absent. |
| Maintenance | `scripts/health_dashboard.py`: returns, duplicate PRs, broken links, secret patterns (placeholder defaults excluded), binaries, dependency pin conflicts, claims summary, deterministic `suggest_reviewer()`. |
| Transferability | `docs/engineering/TRANSFERABLE_ASSIGNMENTS.md`: lifecycle, CLOUD/LAPTOP only, 16 required assignment fields, claim/review/recovery procedures. |
| Laptop | `docs/reports/ops-readiness-2027-continuation/LAPTOP_PROMPT.md` (self-contained; supersedes the #152 version). |

## 4. Recovered work

- All 15 PR #152 commits, merged verbatim (`7876453b1`).
- Duplicate pairs classified, not merged/closed/deleted: canonical
  (newer) #149/#147/#146/#148/#142 kept; older blocked checkpoints
  #121/#122/#123/#126/#141 retained as evidence. No branch, PR or
  return was deleted or merged in this session — that needs the
  maintainer's authorization (see §12).

## 5. Tests performed and actual results

Run on a clean checkout of the tested commit with `codes/` excluded, as
in CI, and with an `origin` that does not exist. No test can therefore
have contacted the production repository.

| Command | Result |
|---|---|
| The 9 test files as reviewed at `55a51ae15`, unmodified, against the repaired code | 135 passed, 1 failed as intended. See below |
| The same 9 files with the new regressions | 394 passed |
| Workflow job `tooling`: 10 unittest modules | 88 passed |
| Workflow job `regressions`: ownership, dispatch, submissions | 82 passed |
| Workflow job `regressions`: submission eligibility (new) | 26 passed |
| Workflow job `regressions`: readiness, asset rights, bench profile | 354 passed, 0 skipped |
| `test_repo_guard`, `test_workshop_identity` (other workflows) | 33 passed |
| `repo_guard.py --base d460619d3` | 0 findings |

The four workflow rows and the last test row are 583 distinct tests: the 556
reviewed ones and 27 new ones. The first two rows are from the earlier round.

Two of the 556 changed. `test_completion_tool_checks_open_submissions_only`
and `test_dispatch_does_not_treat_an_unowned_result_as_submitted` used made-up
PR heads. They now use real commits and a PR identity and keep their checks.

**Eligibility scenarios** (`scripts/test_eligibility.py`, 26 tests): real
clones, a real ledger and only GitHub's replies simulated. One test asks all
three tools about each case and requires the same answer. On `7405598ad` the
module fails. With each of 20 guards removed in turn it fails too.

**Live check without writing.** The repaired dispatcher ran on the 25 open
Set 11 PRs in the sparse checkout that `forge-dispatch.yml` uses. It finished
in 6.5 s, kept batch 11 open and marked its output as a preview.

The one reviewed test that fails unmodified,
`test_workflow_on_an_isolated_product`, expected an unclaimed 11.004 to be
accepted as `ready`. That is the audited defect. The test now claims 11.004
first and keeps its other checks. Its event also names the PR branch, as
GitHub's does.

**Submission scenarios** (`scripts/test_submissions.py`, 28 tests, separate
clones and processes, PR check run with the workflow's own script):
unclaimed and duplicate submissions, copied and edited evidence, wrong
branch, transfer, transfer during the write, expiry, 8 simultaneous
agents, interrupted stamp, replacement agent, integration after every
worker released, unavailable and not activated ownership, blocked
reports, and returns from before the rule. 13 guards were removed in
turn, and the tests failed every time.

**Clones.** The same suites passed in a `git clone --shared` of the
working checkout and in a clean clone from GitHub, 556 tests each, with
nothing changed in the clone and no ledger created on GitHub. The
regressions also cover local, reference and worktree checkouts.

**Checks from the earlier round.** These were not repeated on this
revision.
The new metadata tests fail 72 times on the reviewed
`permissions.py`. Each of eight guards was removed in turn (revision
lease, scope check, lost-reply detection, owner check, activation gate,
integration wait, release at `DONE`, stamp check) and the tests failed
every time.

`resume.sh` was run against an isolated remote with that revision as
`main`. The owner resumed 11.004, a second checkout was refused, and
`next` issued the other 23 assignments.

## 6. Concurrency verification

[bench_concurrency.py](bench_concurrency.py) starts 50 separate
processes, each in its own clone with its own copy of the tools.
Results from the cloud machine are in
[bench_concurrency.json](bench_concurrency.json).

| Scenario | Outcome | All finished in |
|---|---|---|
| 50 agents, one assignment | 1 owner, 49 conflicts | 5.1 s |
| 50 assignments in 25 pairs that share files | 25 owners, 25 conflicts, 0 overlaps | 11.8 s |
| 50 assignments, separate files | 50 owners. 50 heartbeats at once also succeed | 17.2 s |
| 25 transfers racing 25 heartbeats of the old owners | 25 transferred, 0 old owners restored. 50 later attempts by old owners all refused | 12.7 s |
| Abandoned claim, 49 agents after expiry | 1 new owner, 48 conflicts, old owner refused | 5.3 s |
| 49 separate assignments, smart HTTP, 300 ms added per exchange | 49 owners | 86.9 s |
| 25 overlapping pairs, smart HTTP, 20% of exchanges cut | 7 owners, 4 conflicts, 39 told "unavailable". After recovery 25 owners, 0 overlaps, 0 lost or false claims | 13.2 s |

No private token appeared in any Git object on the remote or in any
output that was searched (the 50 separate and the interrupted claims).

Every change goes through one ledger, so simultaneous claims queue. One
claim took 2.7 s with 300 ms per exchange, and the last of 49 took
87 s. A `ready` stamp adds one more change to the same queue. Start large batches in waves. An agent that waits 180 s gets exit
5 and has no claim.

## 7. Scalability and GitHub

- PR #152's dispatch benchmark (preserved): 10,400 assignments,
  140.8 s → 12.5 s for published-return checks.
- GitHub compatibility checked without writing: reading the ledger ref
  works with and without sign-in, and GitHub accepted a dry-run push to
  `refs/claims/ledger` with a lease. The repository has no rulesets.
- **Not proven:** a real write to that ref on GitHub, its speed there,
  and rate limits at 200 assignments a week. The first real write is
  the activation, which needs the owner.

## 8. PR and branch reconciliation status

Live recheck 23 Dec 2026, 11:35 UTC: 170 branches, 67 open PRs, 53 drafts.
[SET11_RECONCILIATION.md](SET11_RECONCILIATION.md) covers all 25 Set 11 PRs,
the four duplicates and the three assignments without a PR. Main points:

| PR | Assignment | Verified status |
|---|---|---|
| #135 | 11.014 | **Needs repair** — ready return contains a `skip` row and lacks all four rows of its brief. CI itself is green except the expected `Publish verified tag release` skip. |
| #140 | 11.020 | **Needs repair** — return has none of the four rows of its brief, and it replayed open PR #92 instead of the issued product. |
| #148 | 11.010 | **Needs repair + independent replay** — `tooling` fails on its head (repaired here by F29); C2 row is self-filled `pass`; no recorded ownership. |
| #146 | 11.006 | **Blocked** — `verify-stack` fails; C2 `not-run`; status `blocked`; return uses main as its base. |
| #150 | 11.002 | **In progress** — status `working`; C2 `not-run`. |
| #152 | ops-readiness-2027 | Draft, merged here for continuation; awaits maintainer review. |

**Superseded by #154:** #152 (head `18238c075`) and #153 (head
`55a51ae15`). Both heads are ancestors of #154, so nothing in them is
missing from it. They are still open. Closing them is an owner decision.

Duplicate pairs: see §4. Nothing was merged, closed or deleted.

## 9. Exact implementation and tested SHAs

- Base: `d460619d3b59452c34334a6e7846a3cb313b80fb` (main)
- PR #152 head incorporated: `18238c07532b87296e519ebcf402972b77d9ade1`
- Merge of PR #152: `7876453b1d0105de0d32319cdbf918ea867e0049`
- Reviewed head of PR #153: `55a51ae1551a560c5a5de2306d93df1bfb60e195`
- Ownership and rights implementation: `41d00abaf605d0191a7448e9ed16114fa4b70b1b`,
  completed by the commits up to the tested revision
- Reviewed head before section 2d: `7405598ad45a8a7f2d9316f081391bcd2df8624a`
- Tested revision: the `tested` field of [return.json](return.json). It
  is the commit that contains this report.

## 10. Actual main integration status

**Not integrated.** Nothing was merged to `main`. The complete history
is on branch `arena/b1393e08-szm-forge` in
[#154](https://github.com/Enigmaticzain/szm_forge/pull/154), as the owner
asked for one consolidated PR against `main`. The corrections of section 2d
are on `arena/b0d95472-szm-forge` (#155) until step 1 of section 12.
`finish.py` routes `ops-` work to a maintainer in any case.

## 11. Remaining external blockers

- Independent review of #154 by a person or another agent. It is
  requested on the PR and cannot be self-approved. The repository has one
  collaborator account, so GitHub cannot assign a second reviewer.
- Set 11 test package expires **17 January 2027, 20:43 UTC**
  (laptop prompt, step 2).
- `main` still has no branch protection (owner action).

## 12. Remaining owner-only decisions

1. Move #154 forward to the head of #155. This keeps the reviewed commit ID,
   and GitHub then marks #155 as merged. Merge #154 into `main` after
   independent review, then close #152 and #153 as superseded.

   ```sh
   git fetch origin arena/b0d95472-szm-forge
   git push origin FETCH_HEAD:refs/heads/arena/b1393e08-szm-forge
   ```
2. Protect `main`; require the existing checks.
3. Approve the #152 cleanup proposal (42 archive tags, 33 PR
   closures) — none executed here.
4. Decide #22, #118, #151 (rights / conflicts).
5. Activate shared ownership once this is on `main`:
   `claims.py activate --authorized-by NAME`. Until then production
   claims and `ready` numbered submissions are refused. Plan the merge
   and the activation together, or Set 11 cannot deliver in between.
6. Keep the full build on every `arena/**` push? Move `codes/`
   and root clutter (22 MB pitch deck) out of Git?

## 13. Laptop prompt

[docs/reports/ops-readiness-2027-continuation/LAPTOP_PROMPT.md](LAPTOP_PROMPT.md)

## 14. Cloud readiness verdict

**IMPLEMENTED, AWAITING REVIEW.** The repairs in §2b, §2c and §3 are
implemented and tested. They are not on `main` until a maintainer
merges them after independent review.

## 15. Overall 2027 readiness verdict

**IN PROGRESS, not ready to scale yet.** Ownership holds with 50
separate processes and checkouts, but it is not activated in
production and has never written to GitHub. #154 is unmerged,
`main` is unprotected, and 10B/11B integration still runs strictly
serially. After activation, start with a few agents and compare claim
times with §6 before dispatching 20 to 50.

**Limits of the ownership layer.** Anyone with push access can edit the
ledger, including receipts, so it coordinates cooperating agents and does
not stop a malicious one. A PR that changes files of a numbered assignment
under an `ops-` title is not detected. A maintainer has to see that. It reserves the paths an agent declares and cannot see
undeclared edits. It assumes clocks within 5% of the lease (at most
2 minutes) of each other.

## Requirement classifications

| Requirement | Status | Evidence |
|---|---|---|
| Preserve PR #152 work | VERIFIED | Merge `7876453b1`, 15 commits unchanged |
| Review enforcement (§3) | IMPLEMENTED, AWAITING REVIEW | `returns.validate_independent_record`, `finish.approval`; tests in `scripts/test_finish.py` |
| Asset rights (§4) | IMPLEMENTED, AWAITING REVIEW | `permissions.py`, SimReady gate; `tests/test_asset_permissions.py` |
| Dev-server readiness (§5) | IMPLEMENTED, AWAITING REVIEW | `ReactUIManager.cpp`; 6 headless fixtures passed |
| Concurrent ownership (§6) | IMPLEMENTED, AWAITING REVIEW | `scripts/claims.py`; `scripts/test_ownership.py`, `scripts/test_ownership_dispatch.py`, §6 |
| Ownership of ready submissions (§2c) | IMPLEMENTED, AWAITING REVIEW | `returns.check_ownership`, `claims.submit`; `scripts/test_submissions.py` |
| GitHub reconciliation (§7) | IN PROGRESS | Live counts re-verified; no merges/closes (owner authorization required) |
| Permanent maintenance (§8) | IMPLEMENTED, AWAITING REVIEW | `health_dashboard.py` + tests; reviewer routing |
| 2027 scale (§9) | IN PROGRESS | Concurrency + index benches done; live API/serial-batch limits unmeasured |
| Transferable assignments (§10) | IMPLEMENTED, AWAITING REVIEW | `docs/engineering/TRANSFERABLE_ASSIGNMENTS.md` |
| Completion policy (§11) | IMPLEMENTED, AWAITING REVIEW | Enforced in `finish.py`/`returns.py` (see §3) |
| Laptop-only work (§12) | LAPTOP REQUIRED | `LAPTOP_PROMPT.md` in this folder |
| Production ownership ledger | OWNER AUTHORIZATION REQUIRED | `claims.py activate`; first real GitHub write unproven |
| Physical desktop verification | LAPTOP REQUIRED | Laptop prompt step 4–6 |
