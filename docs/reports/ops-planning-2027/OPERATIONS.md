# SZM Forge annual operations

**Annual execution remains disabled.** Use the ordinary live dispatcher from current main for development. For the read-only planning view, check the date and `ownership.live_checked` before interpreting a row. The offline view preserves the 28 December checkpoint. Its failed and blocked observations remain attached to those revisions.

[Founder guide](../../../agent_plans/annual/guide.md) · [Recovery record](legacy/TRANSITION.md) · [Acceptance matrix](acceptance.json) · [Continuation](progress.json)

## Give an agent the brief and checklist

Every annual preview now includes the technology decision, measured result and branch instructions. Replace the example with a worker or integration ID and give the agent the complete output. See the [results guide](../../engineering/annual/RESULTS.md) for the searchable report and evidence helper. Issuance, ownership and acceptance still follow the [control procedure](#future-controlled-adoption).

```sh
python3 -B scripts/plan.py --annual prompt 78.002
python3 -B scripts/plan.py --annual results --html > ../forge-results.html
```

The [case map](../../engineering/annual/technology.csv) provides an operation to try even when specialist research is missing. The [trial record](technology-trials.json) distinguishes local measurements from annual delivery. The [updated transport rehearsal](rehearsal-reuse.json) uses 163 checks per full group, including one new mandatory row for each worker and B. Approvals and coverage in the rehearsal are synthetic.

## Agent checklist

**Preview only.** Follow current `AGENTS.md` and `docs/development/REPOSITORY_GOVERNANCE.md`. Work only on a live, authorized assignment. Replay and review roles stay read-only where the brief requires it.

1. **Find the owner and the code.** Before starting and again before publishing, check live PRs including drafts, branches, issues, claims and returns by ID, purpose and path. Resume the existing PR across retries and handoffs. Only `main` is permanent. For new authorized work use one writer, one temporary branch and one PR. Record scope and dependencies. Resolve competing claims through the integrator.
2. **Decide once per engineering case.** Trace the existing command to the saved result on the issued product. Reproduce the first gap. For a core worker, replace `78.002` with its ID in the command below. Review the effective sources, limitations and holds. Reuse the earlier decision across stages unless the dependency, rights, use or measured result changes. Keep each stage's own test.

   ```sh
   python3 -B docs/reports/ops-planning-2027/reconstruction/resolve.py --case 78.002
   ```

3. **Compare before building.** Try the existing Forge path first. Check `docs/engineering/REUSE.md`, `docs/engineering/SOURCES.md` and maintained upstream alternatives even when the resolver has no match. Prefer a public API with a small adapter. Adapt compatible source and its tests when that fits better. Test a difficult input and a rejection case. Compare integration and maintenance effort, runtime, memory, packaging and rollback. Share common engines through the integrator. Implement only the remaining gap and explain why the closest alternative fell short.
4. **Check rights before use.** Verify the revision, file, symbol, hash, dependency terms, notices and redistribution obligations. Review data, assets and weights separately. A comparison link grants no rights. Keep held material out.
5. **For a closed feature**, compare the cost of authorized behavior studies and independent implementation with other viable routes. Use permitted documentation and owned examples, vary one input, record outputs and limits, then implement independently from the specification. Never recover private source, copy restricted assets or bypass access controls. For read-only identification of an owned local build, follow `.agents/skills/szm-feature-reconstruction/SKILL.md` and pass the verified CLI path to `ReaAdapter(cli_entry=...)`. Inventory alone cannot prove parity.
6. **Return evidence on the same PR.** In `docs/reports/ID/return.json`, use `sources_and_rights` for provenance, permissions and notices, `decisions` for the choice and alternatives, and `checks` for reproducible expected and observed results. Name the application path and link earlier evidence. The independent reviewer replays the final head, including the rejection case. Resolve findings on this branch, rerun affected checks and renew review after changes. No self-approval.
7. **Finish through the integrator.** Workers preserve their branches. The authorized integrator carries reviewed worker heads into one B candidate and verifies the combined result, review threads, CI, security checks and protections. Complete the authorized merge through the approved finish procedure when all gates pass. Verify the merge and checks on actual `main`.
8. **Close the work.** The integrator records each tip and merge or successor on its PR, confirms preservation and checks for dependent PRs before deleting safe temporary branches. Archive superseded tips first. Close resolved work with evidence. If blocked, record the cause, next owner and exact resumption condition on the existing PR.

<!-- end checklist -->

### How to read a source match

The [resolver](reconstruction/REGISTER.md#resolve-a-work-order) found a specialist implementation reference for **320 of 1,040** core cases. Of the **720** without one, 130 still have an annual file comparison and 590 have neither. Start by looking for shared solutions across those cases. A gap in research does not establish a gap in Forge. The [rights register](reconstruction/intake.json) records no new grants. If historical objects are unavailable, use [the offline index](reconstruction/README.md) for discovery and leave unverified decisions open.

For example, in **78.002**, `cq_warehouse.thread.IsoThread` can help compare profile parameters. Check thread lead independently. Three turns at 1.5 mm pitch give 4.5 mm of travel with one start and 9 mm with two starts. Reject fractional starts. Record which API was actually used, which source served only as a comparison and what survived reopening.

The [branch checklist](../../development/REPOSITORY_GOVERNANCE.md#branch-and-pr-checklist) and [PR template](../../../.github/PULL_REQUEST_TEMPLATE.md) govern cleanup. The [GitHub ruleset files](../../../security/branch-protection/README.md) are proposals. Recheck live protection and automatic deletion separately. Preserve any branch needed by another open PR.

### Choose the reader by artifact

Use the [authorized inventory procedure](../../../.agents/skills/szm-feature-reconstruction/SKILL.md#reverse-engineer-anything) with the explicit verified CLI path. The service default still depends on a developer installation. The local check used rea-agents 7.1.0 on an owned executable. Treat an unsupported format as a reason to switch to a suitable reader. Keep the original and record the refusal.

| Input | Tested reader | Observation |
|---|---|---|
| Owned local executable | REA with an explicit entry | Inventory succeeded. A missing file was rejected. |
| Two STEP exports | CadQuery with Open CASCADE | REA reported an unsupported target on both. The CAD reader reopened valid solids at 36,000 and 72,000 mm³. |
| Two XZ sections | ezdxf | Each DXF reopened as one closed polyline. The 100 mm span stayed fixed while the thickness changed from 6 to 12 mm. |

To repeat the service example, create a 100 × 60 × 6 mm box with the local `POST /cad/documents` route. Export STEP through `POST /cad/export` and the XZ section at zero through `POST /cad/dxf/export`. Edit height to 12 mm with expected revision 1, try to restore the old spec using revision 1, and read the saved record again. Expect HTTP 409 for the stale edit and revision 2 on disk. Export the saved dimensions again and compare the reopened files with the values above. These observations describe existing application behavior. They cannot earn annual credit.

## Receiving checkpoint after the maintenance merges

The live audit recognizes the reviewed receiving fixes in #236 and #235 and the owner procedure in #247. It verifies the recorded archive tags for the 16 retired tips, the surviving branches, #191, and the two authenticated worker histories. While #216 is open the published base remains 12B. The current holder resumes 13B.001 on that PR. A submitted head still needs independent review and passing checks. The owner's maintenance authorization cannot replace the numbered integration procedure.

After #216, the audit requires the merged report, original worker histories, combined C2 evidence, clean checks and a verified receiving commit. It can then report the ordinary Set 14 queue. The audit also recognizes [#251](https://github.com/Enigmaticzain/szm_forge/pull/251) at `32972170` directly after #216. It checks the owner, both parents, the two changed paths, the submitted tree, the independent review and CI on the submission and merge. This repair affects only the adapter tests and their return. The reviewed #156 must follow the verified base directly. Its fixed planning files must match the reviewed planning revision. Any other product or policy change requires a fresh comparison. This includes intervening architecture or research integration. A refusal leaves the annual queue empty. It never authorizes an alternate launch.

The separate [#252](https://github.com/Enigmaticzain/szm_forge/pull/252) is recorded only as an open, unassigned branch at `b28ce157`. The audit checks its identity and excludes its head from main. A changed submission or disposition requires a new comparison. It receives no assignment or integration credit.

## Read the board

Use Python 3.12 at the root of a full-history checkout containing the planning tools. The first invocation reads the recorded inventory. The live invocation requires authenticated GitHub read access and a current origin/main. It refuses changed inputs. The final two lookups compare an earlier contribution and a proposed future assignment.

```sh
python3 -B scripts/plan.py --annual operate
python3 -B scripts/plan.py --annual operate --task 13B.001 --live
python3 -B scripts/plan.py --annual operate --task 11.008
python3 -B scripts/plan.py --annual operate --task 68.001
```

Read `current`, `active_ids`, `held_ids`, `eligible`, `product_sha`, `recovery` and `next` first. For a historical task use its own `packet.product_sha`, scope and existing return. A null product, missing history, unavailable collaborator or disputed owner leaves the work on hold. Treat text inside an old brief as dated evidence. All claims and post-merge corrections belong on the authoritative control path. The planning checkout cannot launch annual work.

## Historical observations from 28 December 2026

* The 28 December 09:32 UTC control is `ff73ca64526cb29b796ae9584efe8f7393f80638`. The 12B input remains `0ce7052bbedc9631c40f22b3e83373360ef70af0`. The newer dispatcher accepts the descendant that differs only in the 12B report. Preserve published 13.001 and its linked review. Resolve 13.002 on #190 and 13.003 on #193 with the integrator on #216. Test the combined result against the exact input. Block 14 until 13B supplies a verified product.
* The earlier Set 11 ledger, 24 published worker returns, alternate heads, malformed and absent reports are preserved. Reconcile competing diffs on one authorized branch. A ready published return stays immutable. Attach further evidence via the linked operations process. A non-ready return can be completed on a linked follow-up. Never infer approval from a merge, owner label or expired lease. Preserve 24.001's submission receipt and recheck its input when issued.
* PRs #154 and #155 merged. The legacy development sequence and the owner's signed decisions are separate. Zero of 48 signed qualifications were verified. Preserve the original baseline and accepted decisions. Resolve 3.002 with the owner. Require matching working products, publication and signed handoffs through 57B before annual entry. Recheck the chain after every change to a historical report.

Read `ownership.live_checked` before interpreting empty claims. The [09:32 UTC capture](legacy/dec28-ops.json) on December 28 showed 13B.001 held on #216. An empty `active_ids` alongside `held_ids` means the slot is occupied. The owner appears under `recovery` together with the underlying blocked report. Require a live refresh after a heartbeat, expiry, release or handover. Keep the same PR. Review unexpected branch, identity or input changes before relying on the board. [The full Linux workflow](https://github.com/Enigmaticzain/szm_forge/actions/runs/52073874108/job/161014645205) succeeded on this main revision. Neither package identity nor installation was verified. The disabled live board reads check runs for this exact main. Offline build status is unknown. `milestones.accepted_by_planned_week` attributes each verified gate to its planned cohort. It is empty today. It cannot measure elapsed production rate across delayed weeks.

[The independent review of #216](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346) failed. That review covers `49626091a`. Checkpoint `c89d4d75d` preserved the prior history and was blocked pending receipt recovery and fresh independent checks. See [the branch and ownership procedure](legacy/TRANSITION.md#blocked-workers-on-one-integration-pr). Keep the exact failed head on hold, resolve server receipt checks and duplicate references, and replay the TypeScript failure also seen on main. Keep Codex 4 independent. The [submitted maintenance fix](https://github.com/Enigmaticzain/szm_forge/pull/236) protects the existing 13.001 publication. The tested reader can expose the immediate successor only on a genuine qualifying merge and verified receipts. It cannot issue a claim.

## What can ship

The planning branch is ready for independent review. **Production activation and the annual rate commitment are withheld.** The [matrix](acceptance.json) covers 43 deliverables and 20 acceptance requirements. 48 rows have documented planning evidence, 12 are partial and three are blocked. [The disposition by ID](ACCEPTANCE.md) retains the original acceptance tests. The [replacement](replacement/independent.md) rebuilt every output and found the live recovery decision from repository instructions alone.

The [semantic review](semantic/README.md) screened all 1,040 cases and checked 10,980 rendered orders against their witnesses, scopes and prerequisites. The 10,400 core workers include 1,040 independent replay roles. There are also 48 monthly checks and 532 integration gates. The [reconstruction library](reconstruction/README.md) connects 19 guides, 107 pinned files and 75 discovery leads. Seventy-three reuse distinctions supplement the 14 near-duplicate comparisons and 520 paired trials. Specialist sign-off on each expanded job remains open. Require a new, measured engineering difference on the issued product. An unchanged rerun earns no implementation credit.

The [verification benchmark](scaling/README.md) replaces the 160-worker forecast under exhaustive history reservations. Batching preserves 63,095,400 mutable row observations using 3,160,215 GraphQL requests plus fresh reviewer permissions. Per-observation costs still grow with history. With 20, 24, 30 and 50 agents, 42 staffed hours per week and the illustrative 4,000-request budget, original service times and sampled page latency project 1,260, 1,280, 1,320 and 1,300 core completions. Recheck actual quotas and elapsed rates before committing. Original service-only scenarios remain in [scheduling](scheduling/README.md).

The [current cost model](scaling/COSTS.md) projects 1,300, 1,320, 1,360 and 1,320 core completions respectively with at most three pages in flight and separate reservation of the B gate. Plan a pilot around 30 qualified agents with a 20-writer pool and ten independent reviewers, never exceeding 24 active at once. This projects 26.15 per week. The production rate is unknown. Use the [external evidence procedures](closure/README.md) for all 15 open requirements.

## Index and incident recovery

The [real history sample](scaling/HISTORY.md) verifies six receiving histories. The [page replay](scaling/pages.json) exercises a moved main on the final page. A previously validated local prefix still needs new mutable observations. Use events only to wake the operator. Coalesce display requests, never authorization checks. Prefer reusable environments only after matching dependency and source identities. Order tests by impact while keeping the full required suite.

Protected resolution reads immutable gate bundles, fresh reviews, permissions, approval state, CI, branches and receipts. A changed dependency repeats verification through the end of the chain. Any failed read holds the result. Never use a cached success during an outage. For a denial record UTC, main and PR revisions, the first failed control and incident owner. Preserve branches and keyring separately from public evidence.

* Read local diagnostics with `python3 -B scripts/plan.py --annual operate --index-audit`. The journal under the control Git directory contains digests and counts. An absent journal proves nothing.
* In a separately authorized protected deployment, pause issuance and perform an independent pass with `python3 -B scripts/plan.py --annual operate --live --rebuild-index`. For damage or suspected tampering retain the entire private directory, obtain a fresh trusted full clone and compare the reconstructed gate sequence to protected main and current ledger. Never import an old cursor. Preserve revoked evidence in the incident report.
* Repeat after repair on the same branch. Require matching main, latest CI, current review, no competing writer and the same receiving tree. Discard interrupted decisions. If protection, ownership or service access is unavailable, leave the set closed. The [scaling notes](scaling/README.md) detail the observation window and full reconstruction limits.

## Future controlled adoption

The only operator entry is `scripts/plan.py --annual operate`. The adapter is proposed code in [adopt.py](adopt.py). Its exporter verifies the ownership source hashes, reconciles shared files and writes to a new disposable directory only. The branch contains no activation policy and changes no existing production claims. The verified path requires more than setting a flag.

1. After separate authorization, an independent maintainer reviews the isolated changes to `scripts/claims.py`, `scripts/returns.py` and `scripts/finish.py` against the then-current control. A changed source requires a fresh comparison, updated digest and replay. The ordinary claim command refuses new annual IDs. The isolated return workflow reads the issue pack from its trusted base. The finish hook re-resolves the reviewed combination before the existing merge procedure.
2. Require a clean full-history control checkout, enforced branch protection including administrators, stale review dismissal, strict required checks, a distinct qualified reviewer and an operational shared Git ledger. The captured main reported no branch protection. Check names against the actual workflows. The proposed classic settings alone are insufficient. Require the three PR security checks named in the [integration rules](../../../agent_plans/annual/integration.txt) and the two applicable checks on the main push. Do not change owner settings during rehearsal.
3. Stage the 532 issue files and disabled manifest externally. An authorized migration PR on the qualified lineage would include these reviewed artifacts and the adapter, binding `bridge` to qualified 57B, `activation_pr` to that PR and `enabled` to true. The migration must be independently reviewed on its exact head, merged by the owner with matching tree and successful receiving CI. Any product difference requires requalification. No such authorization has been recorded.
4. After activation only, use live mode with `--agents` and `--task` to inspect one current row. A reservation also requires `--launch`, `--holder` and `--branch` together. Use only entries in `eligible`. The reservation returns a session ID. Keep credentials in the local ownership keyring. Use the existing heartbeat, transfer and release procedures. One active set, one writer per ID, one original branch. Use a separate product checkout at the exact displayed SHA. Never change CONTROL while editing. Record failures, preserve failed commits, rerun dependent checks, stamp the tested SHA and submit only the return after testing. A duplicate, unresolved review or stale input blocks advancement.
5. Review workers independently at their exact heads. Release worker claims before B. Carry every worker head as an ancestor of one combined candidate, leaving the reviewed worker paths intact. Never merge workers separately. Open the B draft first. Retrieve its `bundle` and `bundle_path` from the live task board. Commit that object at that path before testing. Apply shared registrations only in approved integration scope. Replay all workers, adverse cases, full CI and the combined demonstration. Preserve the first divergence and return failures to the same ID. Release B before the independent decision.
6. Only the current, released and independently approved B may use the existing protected finish route. Require an ordinary merge with the prior input and reviewed head as parents, identical candidate and receiving trees, and verified receiving CI. Restart the operator after interruption. It rebuilds the accepted sequence from first-parent history, PRs and receipts. Unexpected main commits, missing evidence or changed approvals require reconciliation. For rollback, stop new reservations, preserve branches, reports and receipts and require an owner-reviewed corrective PR. Never reset published history or infer a new cursor.

## Disposable execution evidence

The [earlier exercise](rehearsal.json) and [current run](rehearsal-current.json) separate transport evidence from engineering work. Two consecutive sets used the real ownership manager with a disposable file store, Git commits, returns, combined ancestry and receiving checks. The historical bridge, 142 checklist rows per group, hosted CI and approval responses were synthetic. Only the following four controls executed actual application or research paths.

| ID | Observed result |
|---|---|
| 68.003 | Omitting the previous definition failed the density edit. The same ID repaired the projection. Reopening preserved shape 1 and material 2. |
| 68.017 | EXP-0241 root stress error fell from 16.67% to 0.0651%. The coarse solution fails the 0.1% budget despite correct tip displacement. |
| 69.003 | The stored resize survived a stale edit and another cold read. |
| 69.017 | Doubling reopened beam height reduced solved deflection from 0.000703125 m to 0.000087890625 m, matching the inverse-cube prediction. |

Both combinations rejected duplicate ownership, scope overlap, duplicate PRs, stale input, wrong receiving tree, changed review and failed checks. The replacement took over the original branch. History reconstruction exposed 69.001 then 70.001. Local integration took 2.216 and 2.236 seconds. Restart took 1.090 and 2.054 seconds. These timings exclude real authorship, hosted review and CI. The [independent pilot](pilot/README.md) separately records prior replacement and implementation work. Live end-to-end behavior remains unverified.

## Independent review

Use a new full-history clone of `Enigmaticzain/szm_forge`. Fetch main and the PR, compare the head with the submitted commit on #156 and inspect the change after the reported tested commit. It should touch only this assignment's return. Preserve local changes in any existing checkout. Use the historical fetch command in [MIGRATION.md](../../engineering/annual/MIGRATION.md) before the live checks. The legacy tools also print missing object fetch commands. A changed live input demands a new comparison. Do not overwrite the capture with an unchecked refresh.

```sh
git fetch --no-tags origin main refs/pull/157/head refs/pull/158/head refs/pull/160/head refs/pull/190/head refs/pull/191/head refs/pull/193/head refs/pull/216/head refs/pull/234/head refs/pull/235/head refs/pull/236/head refs/pull/251/head
git fetch --no-tags --no-write-fetch-head --refmap= origin f98a8e269c6f503c14d715c1042dbce4721043a2
git fetch --no-tags origin refs/pull/156/head
git switch --detach FETCH_HEAD
git rev-parse HEAD origin/main
R=docs/reports/ops-planning-2027
tested=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["tested"])' "$R/return.json")
git diff --name-only "$tested" HEAD
python3 -B scripts/returns.py check ops-planning-2027
python3 -B scripts/plan.py --check-plan
python3 -B scripts/plan.py --check
python3 -B scripts/plan.py --annual verify
python3 -B scripts/plan.py --annual audit
python3 -B scripts/annual_schedule.py --check
python3 -B "$R/scheduling/model.py" --check
python3 -B "$R/acceptance.py"
python3 -B "$R/test_acceptance.py"
python3 -B "$R/closure/check.py" --check
python3 -B "$R/closure/test_check.py"
python3 -B "$R/scaling/history.py" --check
python3 -B "$R/scaling/pages.py" --check
python3 -B "$R/scaling/optimize.py" --check
python3 -B "$R/scaling/test_optimize.py"
python3 -B "$R/current.py" --check
python3 -B "$R/legacy/receiving.py"
python3 -B "$R/scaling/compare.py" --check
python3 -B "$R/scaling/test_compare.py"
python3 -B "$R/combined/test_replay.py"
python3 -B "$R/reconstruction/register.py" --check
python3 -B "$R/reconstruction/test_register.py"
python3 -B "$R/reconstruction/resolve.py" --check
python3 -B "$R/reconstruction/test_resolve.py"
python3 -B "$R/replacement/cold.py" --board-only
for test in briefs skills; do python3 -B "$R/replacement/$test.py" --check; done
python3 -B "$R/reconstruction/index.py" --history --check
python3 -B "$R/reconstruction/test_index.py"
python3 -B -m unittest scripts.test_dispatch scripts.test_finish scripts.test_returns scripts.test_plan scripts.test_set_cycle scripts.test_forge_dev scripts.test_agent_handoff scripts.test_repo_guard scripts.test_annual scripts.test_simulate_annual scripts.test_annual_handoff scripts.test_annual_transition scripts.test_annual_semantics scripts.test_annual_schedule scripts.test_annual_runtime scripts.test_annual_index
python3 -B -m scripts.simulate_annual
python3 -B scripts/plan.py --annual handoff-live
python3 -B "$R/legacy/capture.py"
python3 -B "$R/legacy/replay.py"
python3 -B scripts/annual_transition.py --live
```

The earlier d396f27d5 planning run passed 138 tests, eight matrix tests and nine reconstruction tests. The 532 simulated integrations confer no approvals. The exact ID mapping, rejection tests and model assumptions are in [scheduling](scheduling/README.md). The earlier disposable combined workspace passed 187 tests. See [the return](return.json) for the refreshed results. Some suites overlap. Count each exercise separately.

```sh
src=$PWD
work=$(mktemp -d)
python3 -B scripts/plan.py --annual operate --stage "$work/staged"
python3 -B "$R/adopt.py" --combined "$work/combined"
cd "$work/combined"
export GIT_AUTHOR_NAME=Rehearsal GIT_AUTHOR_EMAIL=replay@localhost
export GIT_COMMITTER_NAME=Rehearsal GIT_COMMITTER_EMAIL=replay@localhost
python3 -B scripts/plan.py --check
python3 -B scripts/plan.py --annual verify
python3 -B scripts/plan.py --annual operate --task 13B.001
python3 -B -m unittest scripts.test_submissions scripts.test_claims scripts.test_ownership scripts.test_ownership_dispatch scripts.test_finish scripts.test_returns scripts.test_ci_coverage scripts.test_annual_semantics scripts.test_annual scripts.test_annual_handoff scripts.test_simulate_annual scripts.test_annual_transition scripts.test_annual_schedule scripts.test_annual_runtime scripts.test_annual_index
"$CAD_PYTHON" -B "$R/exercise.py" "$src" > "$work/replay.json"
cd "$src"
```

Repeat the export in fresh scratch using `python3 -B "$R/adopt.py" --combined --maintenance "$work/maintenance"`. Run the same checks there, including `python3 -B -m unittest scripts.test_dispatch`. The exporter recomputes the tree of #236 plus #235, compares the reviewed ID and three adapter source hashes and keeps all synthetic objects in that temporary checkout. Also run the [legacy receiving comparison](legacy/TRANSITION.md) from the planning clone. None of these tests supplies an approval.

Use an absolute `CAD_PYTHON` from the reviewed PR #160 CAD environment. Keep assertions enabled. The export borrows read-only Git objects for ancestry and has no remote. Keep the source clone available while testing. Compare the four observed values, all refusal cases, parent links and next IDs. Disposable SHAs and elapsed times vary. The security scan used a separate isolated export of the combined Git tree without vendored `codes/`. Run `python3 -B scripts/security/security_check.py scan --fail-on error` and `python3 -B -m unittest discover -s tests/security` there. The local run returned zero errors, 19 warnings and 94 passing tests. Retain warnings for maintainer review. The 19 portable reconstruction guides and the newer mandatory secure-development instructions have distinct roles.

## Specialist handoff on 28 December

The [isolated owner comparison](combined/README.md) covers main, architecture #157, research #158 at `801bf36b8`, repair #160 at `18867c4ae` and integrated candidate #234 at `20c50ff75`. The direct conflict remains. The owner candidate cleared the CAD checks and EXP-0231 on the combined tree. Use its replay instructions with both runtimes and the separate research environment. Stop on moved refs. Keep #216 separate.

[Current inventory](current.json) binds four source revisions and 48 replay obligations. The [latest six advisory comparisons](combined/SUPPLEMENT.md) retain their holds. The earlier [source register](reconstruction/REGISTER.md) preserves 395 partial research comparisons, 12 candidates, ten held selections and 623 gaps. Recheck the 120 affected worker briefs independently. No license or migration approval is implied.

## Earlier frozen specialist evidence

[PR #157](https://github.com/Enigmaticzain/szm_forge/pull/157) retains the architectural contracts at `0b025df5bba1f5231579585f610ba5debab4b39b`. [PR #158](https://github.com/Enigmaticzain/szm_forge/pull/158) at `d5606278c452f451328a0df5cd17a0c2a23e83b8` reports tested `741d32dc896a55ccba60fef42a09b7701f973100`. [PR #160](https://github.com/Enigmaticzain/szm_forge/pull/160) at `a32664bf323eac3d0cce969742111b00a366c751` reports tested `a3b04e798fd8895ff3c81ad4a42f5e406e7d4d61`. Both final diffs touch only their own return. The repair manifest pins product `19cd30637e7d2979ef071a75e4e3aeeaf98b75bf`. The intake checks its four inactive reservations, target, product ancestry and frozen contracts. No parallel engineering schema was introduced.

* At `0b1521e7c` the core suite passed 330 Python tests plus 77 subtests and five Node tests, then failed TS2353 and TS2339 in sketchModel.test.ts. The standalone Plan 04 integrity suite had 34 failures and eight passes. The targeted BOM and sketch suite passed 26 tests. Restart preserved stale history and restored 36,000 mm³ and 0.27 kg. Keep the [earlier arithmetic failure](repair-replay.md) as a negative control. 71B separately requires two 36,000 mm³ plates at 7,800 kg/m³ to produce 72,000 mm³ and 0.5616 kg. Reject incorrect finite totals independently.
* At `a32664bf3` the core script completed, including 382 Python tests, 77 subtests, five Node tests, type checks and JOB-01, JOB-02 and BOM restarts. The first integrity export lacked NetworkX, causing five drawing import failures. With the documented NetworkX 3.2 in isolated scratch, CAD passed 367 tests and 358 subtests. The mutually exclusive fallback was skipped with the kernel active and passed in a fresh process. The worker suite passed 163 tests. See the [owner environment and commands](https://github.com/Enigmaticzain/szm_forge/blob/a32664bf323eac3d0cce969742111b00a366c751/docs/reports/ops-core-repairs-2027/CONTINUE.md). Use separate processes for CAD and worker imports. Run `bash tests/core_engineering/run.sh`, then `PYTHONPATH="$scratch/cad-extras" bash tests/core_engineering/run_integrity.sh`. These are source checks on the candidate. Mixed-version migration, native installation, durability after power loss, actual devices, material provenance, zero-stress acceptance, continuous gear clearance, production AI edits and full project performance require separate evidence.
* At research `a3ea30104` all 100 experiments passed on both `87d74bdfa` and `0b1521e7c`. On `5cc2c222d` after #224, 99 passed. EXP-0273 expected the stored record to equal the entire HTTP response. The sole additional field was the computed mate report. [Independent diagnostic](research/lineage.py) verified revision 8, one write, 10 mm bore, socket-head replacement and exact HTTP reread. It rejected persistence of a computed view, a changed bore and false verification. Retain the failure and repeat the revised comparison for W01-10 and W04-08.
* At `d5606278c` all 46 environment manifests matched. Five comparator tests and the same 100 experiments passed on each of the two exports below. Six previously stored experiments were outdated on main after a CAD entry-point change. Full replay ran all cases. This comparison does not test a merged architecture deployment. The [current mapping](research/current.csv) offers 405 partial cases, 132 with both sources and experiments, 184 with source only and 89 with experiment only. Ten are withheld for method mismatch. There are 395 advisory cases, 645 without a usable selection, zero automatic qualifications and no target hardware evidence. For W37-11 use Inertia.mo and EXP-0251. Two N·m divided by 0.5 kg·m² gives 4 rad/s². After three seconds from rest require 12 rad/s, 18 rad and 36 J. Reject zero inertia and the historical thermal analogy.

Set `P` to the absolute [reviewed research environment](https://github.com/Enigmaticzain/szm_forge/blob/d5606278c452f451328a0df5cd17a0c2a23e83b8/docs/engineering/research/trials/products/README.md) Python executable. Run from the planning root with isolated scratch. Preview new inputs before executing any changed source.

```bash
set -eo pipefail
research=d5606278c452f451328a0df5cd17a0c2a23e83b8
main=ff73ca64526cb29b796ae9584efe8f7393f80638
repair=a32664bf323eac3d0cce969742111b00a366c751
diagnostic=$PWD/docs/reports/ops-planning-2027/research/lineage.py
for product in "$main" "$repair"; do
  tree=$(mktemp -d)
  git archive "$product" .data ai_service data src cad_kernel cad_service tests scripts agent_plans docs/architecture 'new ui/src' training/colab_finetune_workflow.py | tar -x -C "$tree"
  git archive "$research" docs/engineering/research docs/reports/ops-engineering-intelligence | tar -x -C "$tree"
  (
    cd "$tree"
    export HOME="$tree" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 SZM_CAD_DOCUMENT_DIR="$tree/private"
    "$P" -IB docs/engineering/research/trials/environment.py --check
    "$P" -B -m unittest docs.engineering.research.trials.lineage.checks
    "$P" -B -m docs.engineering.research.trials.revalidate > results.json
    "$P" -c 'import json,collections;print(collections.Counter(v["status"] for v in json.load(open("results.json"))["results"].values()))'
    if [ "$product" = "$main" ]; then "$P" -B - < "$diagnostic"; fi
  )
done
```
