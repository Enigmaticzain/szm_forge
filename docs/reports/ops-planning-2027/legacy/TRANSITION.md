# Legacy development and the 2027 preview

## December 28 receiving check at 09:32 UTC

**Leave 13B.001 with the existing integrator.** The [December 28 delta](dec28-ops.json) over the previous two captures records 233 PRs, 69 open, 81 merged, 83 closed without merge and 70 branch heads. Main remained at `ff73ca645`, unprotected. On the captured ledger #216 held the only lease. Its last submitted report was blocked. The dispatcher therefore returned no available IDs. A lease heartbeat, expiry or release changes occupancy only. The two live reads must agree. No session ID or claim credential is exported.

* The published 12B product is still `0ce7052bbedc9631c40f22b3e83373360ef70af0`. The failed #216 revision `49626091a` cannot be received. Preserve the active branch, fix history and independent review with the assigned team. Read the [failure evidence](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346).
* Preserve 25 retired branch tips and all previous PR heads. The 24 merged Set 11 worker reports have 21 closed alternatives and no open PRs. #141 now has a working return. #218 and #228 have blocked checkpoints. Their previous incomplete evidence is retained under `prior`. None of these advances a gate. The #231 receipt remains distinct from a lease.
* [#235](https://github.com/Enigmaticzain/szm_forge/pull/235) at `7e08cd0c8` changes branch reuse, finish guidance and the Dependabot return scope. [#236](https://github.com/Enigmaticzain/szm_forge/pull/236) at `364353a95` supplies the focused control fix in maintenance scope. Both require independent review. The [research supplement](../combined/SUPPLEMENT.md) accounts for #158 at `801bf36b8`. Check [the other owner inputs](../combined/README.md) separately.

### Blocked workers on one integration PR

[The #216 owner reported](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8145539114) the worker receipt gap. The [new blocked checkpoint](https://github.com/Enigmaticzain/szm_forge/commit/c89d4d75de0dfed71af9950aab5ab4522a39ad76) tested `bb61aa2f9`. Its three carried reports match the original #191, #190 and #193 blobs. The last two are blocked. Neither the earlier ready copies without authenticated submissions nor the new blocked reports qualify. This comparison gives no verdict on the product repair. Only a later independently reviewed revision can qualify.

The isolation test combines this exact checkpoint with each maintenance tree. It runs the existing `claims.py` reservation command with the plan's real scope exclusions and `returns.py stamp` on the three original branch names inside a temporary repository. It uses one in-memory store, three independent private keyrings and synthetic reports. No new production reservation mechanism is introduced. The first run combines #236 with #216 into tree `2a995868e`. The second adds #235 and yields `326e5419c`. Both retain the earlier failed revision in history.

For a separately authorized recovery, use this sequence. **No action below is authorized by this report.**

1. While 13B.001 is held, the current integrator alone preserves and checkpoints the existing PR. No worker may claim the batch. Arrange a controlled pause with the owner before releasing the gate. Preserve all heads and failure evidence. Check main, the ledger, open PRs and the issued input again at each handover.
2. Only after release and explicit assignment back to a named worker, that worker uses the existing claim path documented by `returns.require_owner`. Use `claims.py claim` from the clean authoritative control checkout with the original task, actual holder, exact PR branch, PR number and issued 12B base. Keep the default scope exclusions. Check `claims.py show` and verify the current branch and ID before editing. Stop for conflicts, a changed head or an ambiguous owner. This is recovery of a returned ID. Do not start a new batch or duplicate PR.
3. Use #190 on `arena/64f9eae6-szm-forge` for 13.002 and #193 on `arena/1c4cd734-szm-forge` for 13.003. Retain the original reports and revisions in history. Verify on the repaired input, including required negative cases. Each worker must stamp its own return while holding the corresponding credential and make a report-only commit on that branch. Preserve the issued 12B product, allowing only the reviewed publication for 13.003. Obtain fresh independent review and release the worker claim after submission. A lead's session cannot stamp another worker's return.
4. Once the worker claims are released, resume the gate on #216, carry both authenticated PR heads as ancestors of its combined tested commit and keep #191 byte-identical. Recheck receipts and obtain the independent 13.003 C2 replay on the combined revision. Require a new gate stamp, checks and independent review. Receive only this one integration PR. Do not advance from the three individual reports.

Any intermediate branch movement or worker claim invalidates this dated inventory. Use the authoritative control tools for the authorized repairs. The planning reader intentionally stops on unreviewed intermediate changes. Once #216 genuinely merges, the reader accepts the original three PR identities with verified descendant heads and ownership, as described below.

### Verify the submitted correction

Run from the planning checkout with complete history. The first command below adds objects to the local clone. No checkout of a product PR or live reservation is needed.

```sh
set -eu
git fetch --no-tags origin main refs/pull/190/head refs/pull/191/head refs/pull/193/head refs/pull/216/head refs/pull/235/head refs/pull/236/head
python3 -B scripts/annual_transition.py --control-patch | git patch-id --stable
git diff ff73ca64526cb29b796ae9584efe8f7393f80638 364353a95621fe79927d197e252227661a716b80 -- scripts | git patch-id --stable
r=docs/reports/ops-planning-2027
work=$(mktemp -d)
python3 -B "$r/legacy/receiving.py" > "$work/proof.json"
cmp "$r/legacy/receiving.json" "$work/proof.json"
python3 -B scripts/annual_transition.py --live
```

Both patch IDs must match. The command now exports the tested maintenance diff, including its tests. There is no independent patch generator. Dispatch and receiving share `returns.worker_input`. The only alternate input is the exact #187 report publication, on full original history, for 13.001 and 13.003. Its complete delta is the pinned regular 12B report. 13.002 and 13B.001 still require the issued base. The receiver checks each carried row against the tested history and preserves the published 13.001 bytes and review.

The [isolated proofs](receiving.json) use the submitted #236 and the independently reconstructed #236 plus #235 tree `81db83b51`. Each rejects 22 adverse cases including an unmerged correction, unreviewed policy changes, the historical failure and missing or stale authority. Synthetic successes have no standing. The live reader recognizes only the pinned policy profiles. Before #216, a maintenance merge must match the exact expected tree and contain the original PR head. Once #216 arrives, the receiving first parent must contain the adopted correction. Reviewed policy and protected paths must agree through the receiving history. Any changed control bytes or unsupported merge shape require a new independent comparison. Follow the automatic continuation procedure below.

## December 27 continuation check at 22:36 UTC · historical

**Hold 13B.001 on #216.** Main remains `ff73ca64526cb29b796ae9584efe8f7393f80638`. The [delta](dec27-ops.json) extends the [08:37 capture](dec27.json) to 231 PRs, 83 open, 81 merged, 67 closed without merge and 93 heads. #156 was `d396f27d5`, #157 remained `0b025df5b`, #158 moved to `694cb7d66`, #160 to `18867c4ae` and draft #234 appeared at `20c50ff75`. Main still has no enforced protection. No ledger movement, active claims, new worker reports, signed handoffs or release eligibility were observed. Re-read GitHub and the ledger before relying on this capture.

[Independent review of #216](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346) failed on `49626091ad992ff7d7ea64bb15790cba5416b7ab`. Preserve that checkpoint. The combined replay found five asset permission test failures, a duplicate identity accepted with HTTP 200 and a TypeScript failure in `mixedUnitBaseline.test.ts` also seen on main. Leave repairs and fresh review with the assigned owner and reviewer. The verifier rejects this exact failed revision even if someone subsequently merges it.

### Control mismatch and independent rehearsal

The dispatcher accepts 13.001 and 13.003's report-only base after #233. The receiving validator still requires literal equality in both `carried` and `require_batch`. The latter would reject **already published** 13.001 on the next development advance. Keep 13.001's blob `3fdca93a7daca4e00628875fb28e945aebc03fb6` and independent review unchanged.

Run these commands with the full main history available. The first prints an unapplied proposal for the control owner. The second uses a temporary repository with no remote, an in-memory claims store and synthetic hosted responses. It reads historical objects from this checkout and writes its synthetic objects only to that temporary repository.

```sh
python3 -B scripts/annual_transition.py --control-patch
python3 -B docs/reports/ops-planning-2027/legacy/receiving.py
```

The proposed correction permits the exact 12B return-only descendant `7eba4da4d17e317cf725381fb25022b128dc5ca4` of `0ce7052bbedc9631c40f22b3e83373360ef70af0` for workers 13.001 and 13.003 only. It checks ancestry on main and the complete changed path list. The gate and 13.002 retain strict inputs. The [rehearsal](receiving.json) exercises the unchanged failure, correction, bad reviews, missing evidence, changed ownership and receipt rejection. Synthetic outcomes confer no product or review credit. No main code is changed here.

### Automatic read-only continuation

1. After the correction is independently reviewed and adopted on main and #216 receives a genuine merge, refresh full `origin/main`. Run `python3 -B scripts/annual_transition.py --live` or `python3 -B scripts/plan.py --annual operate --live`. Offline output remains a dated snapshot.
2. The reader requires the reviewed control bytes on both the first parent and current main. It allows #190, #193 and #216 to advance on their existing branches, preserves earlier submissions, permits additional merged ops PRs with verified ancestry and rechecks the full inventory. A changed specialist branch, unrelated PR, policy change, absent history or unsupported merge shape stops automatic continuation. Reconcile and review the changed inputs, then replay from the trusted capture.
3. Verify the exact second parent, identical receiving tree, merge ancestry, successful PR and push checks including security, independent approval and `finish.follow` reaching DONE. Only report additions or changes may follow the merge in the automatic path. Require live submission receipts for 13.002, 13.003 and 13B, their immutable input and tested history, published 13.001 and its existing replay, plus structured independent 13.003 C2 evidence on the combined tested revision or gate head in `docs/reports/13.003/review.json` on main. A linked evidence-only ops PR can publish this review.
4. The reader runs the actual dispatcher against committed main reports, checks open PR identities and compares a second remote inventory. At most the immediate successor appears. In the fixture, batch 14 contains 14.001, 14.002, 14.003 and 15.001. Preserve earlier work and use the verified gate's **tested** revision in each recovery packet. This result grants no claim, assignment, annual activation or historical qualification. Every one of the 48 signed handoffs remains independently required.

## December 27 control replay at 08:37 UTC

**Resume 13B.001 on #216. Annual issuance remains disabled.** At 08:37 UTC main was `ff73ca64526cb29b796ae9584efe8f7393f80638`. The [capture](dec27.json) records 230 PRs with heads, targets, draft flags and closure or merge times. It covers 82 open, 81 merged and 67 closed without merge. Each of the 91 branch heads other than main matched a PR at the same ref and SHA. Keep the earlier Set 11 alternates as historical evidence. Main's branch API reported no protection, enforcement off and no applicable rules. #227 added defensive policies. Neither that merge nor a successful check proves branch protection.

The shared ledger at `e007bdd6b53ad14374e99e73c0623db563efbc90` had no active claims. Its expired lease for 24.001 and the submission receipt for #231 have different roles. The ownership validator matched the PR's recorded submission with the ledger. Preserve that branch and its evidence. The receipt survives expiry and confers no fresh ownership, batch input or release authority.

Retrieve the 03:32 UTC capture at `5cc2c222dbda18180f8c05571dd58a9a0303f378` with `git show 1426b9efc5b6fc83c629b563a42e9621f02adf75:docs/reports/ops-planning-2027/legacy/dec27.json`. It recorded two wrong bases, no ownership receipts and 21.001 coverage gaps. Since then #232 added post-merge review records for 11.006, 13.001 and 21.001 and normalized symbols in criteria. #233 now accepts a descendant on main when the entire nonempty diff is under docs/reports. The only change from 12B's tested product to `7eba4da4d17e317cf725381fb25022b128dc5ca4` is `docs/reports/12B.001/return.json`. The current dispatcher accepts both previously disputed inputs. This affects routing only. Recheck the exact combined history and required inputs before claiming integration.

The previous 03:25 UTC capture on main `87d74bdfa2f33cd3582ba32a1b3a93b7569efb97` remains available with `git show db63dab271e597f5074fac2dce4228a3d8b732ee:docs/reports/ops-planning-2027/legacy/dec27.json`. Only #224 changed status. Its unchanged head `a25497cd213dd4982f6613d7dd4620ffc49d3d42` merged at 03:28:21 UTC and added the 35th main return. The published 17.001 report matches the PR blob and still says working. This assignment belongs to batch 15. Its merge supplies neither a 13B handoff nor a batch 15 input.

| Stage | Published development evidence | Disposition |
|---|---|---|
| 10B | #114 package evidence and open #141 / #142 | Reconcile both retained checkpoints. The original package and Set 11 issued source remain distinct. No signed 10B handoff exists. |
| 11B | #186 published `fcfdfb336094e53809d519bae8647dc63e094a1d` | Preserve all 24 main worker returns, 24 merged worker PRs, 15 closed without merge and six still open. Compare #149, #147, #122, #124, #132 and #133 with the combined result. Keep #181 and prior alternate evidence. #180's original return failed validation. Preserve its corrected main version separately. |
| 12B | #187 published `0ce7052bbedc9631c40f22b3e83373360ef70af0` | Keep five main worker returns and closed #182–185. #182 lacks its own return. The combined report supplies the development revision for 13. |
| 13 and 13B | #191 merged, #190, #193 and #216 open | Preserve published 13.001. The dispatcher accepts the report-only differences for 13.001 and 13.003. Both 13.002 and 13.003 remain blocked. Resume the existing 13B integrator on #216 to recover those blockers on the issued 12B revision. Its own blocked checkpoint cannot supply a new product. |
| 14 and 15 | #218, #219, #220, #222, #226 and #228 open, #217, #223 and #224 merged | No 13B product. #218 lacks a return, 14.002 and 17.001 remain working, and 21.001 now meets normalized criteria. #228 reports blocked and contains an invalid check result. Keep each branch and repair the record before use. |
| 16 | #229, #230 and #231 open | Preserve 18.001, 19.001 and 24.001. Recheck on the actual issued input once available. |

The two development advances follow the repository dispatcher and published return bytes. **Zero of 48 signed handoffs** exist. The older owner record still starts its unresolved work at 3.002. Preserve the 14 baseline outcomes and 28 prior accepted decisions. Do not award qualification for merged changes or author labels. Require the complete 10B through 57B publication and qualification checks below before migration.

#154 and #155 merged into main at their revised PR heads `e594c7be50d0e08ff629979be3645b65f185d3d2` and `02f9540c3c3b2daed9ab864a644ad69f37260ba4`. The ownership implementation is now present on main. #156 remained a draft at `534e4340d0a28c7eef06442cd15be605967133e0`. #157 at `0b025df5bba1f5231579585f610ba5debab4b39b` and #158 at `d5606278c452f451328a0df5cd17a0c2a23e83b8` target main. #160 at `a32664bf323eac3d0cce969742111b00a366c751` targets #157's work branch. The 03:32 capture retains earlier research and repair heads. #195–199 also advanced independently.

### Replay and refresh

Run in this branch with Python 3.12. The first three commands work offline. The next two inspect pinned Git objects. Fetch the pinned main history and missing PR heads first. The live dispatcher and return classifier use only the reviewed dispatch, claims and returns modules at the fixed main SHA in a temporary directory. The live check needs full main history and authenticated read access through Git and gh.

```sh
python3 -B scripts/plan.py --annual operate --task 13B.001
python3 -B scripts/annual_transition.py
python3 -B -m unittest scripts.test_annual_transition
python3 -B docs/reports/ops-planning-2027/legacy/replay.py
python3 -B docs/reports/ops-planning-2027/legacy/capture.py
python3 -B scripts/annual_transition.py --live
```

Expect 13B with one published and two blocked workers. The integration lead also reports blocked. The live replay compares GitHub identities, branches, rules and the ownership ref, checks the ancestry of #154, #155, #227, #232, #233 and all 31 merged task PRs from 10B onward, and reads main's return and handoff blobs into an isolated temporary directory. Forge's development and qualification functions run on those exact bytes even if the planning checkout predates main. It checks the 35 published reports separately from the 71 PRs identified from 10B and subsequent assignments. Before the receiving transition, only #156 may advance on its recorded branch. A new control revision needs review before changing the pinned modules. Rerun `capture.py --refresh` to print a new proposal for review. Keep the previous capture and reconcile changed evidence before trusting a new snapshot. Never issue work based on cached status.

The feature reconstruction and code exploration steps traced `plan.py`, `dispatch.working`, `returns.require_batch` and `set_cycle.history` through direct Git source inspection. The earlier live code stopped at #180. The original seven tests include a locally missing worker whose published bytes still verify, a changed main, missing worker or integration evidence, duplicates, ledger drift and a fabricated annual brief. The [December 25 checkpoint](set11.json) and its [44-return classifier replay](replay.py) remain independent of the current control. The following historical directions apply only to the earlier revision.

## December 24 record at d460619d3

**The December 24 decision was to continue Set 11.** At the 24 December 2026 UTC read, the [dispatcher](../../../../scripts/dispatch.py) had a development input for 11 and no later published integration. The oldest pending [owner review](../../../../agent_plans/record.json) was 3.002. **Zero of 48** required integration handoffs were present on main. A new calendar year changes none of these facts.

| Identity | Revision | Use |
|---|---|---|
| Control on main | `d460619d3b59452c34334a6e7846a3cb313b80fb` | Current tools, briefs and historical decisions |
| Set 11 development | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` | Continue each worker on the issued input |
| Set 10 package | `b820db30d80e690c9a2c93386ebfff835a00dc05` | Verify the actual installed bytes, identity, rollback and measurements |

## How to reproduce the decision

At the earlier revision, run from the planning checkout with Python 3.12. The first two commands run offline. The third reads GitHub through `gh` and Git and requires current full main history. None issues a prompt, touches a production claim, changes an owner record or performs a merge.

```sh
python3 -B scripts/annual_transition.py
python3 -B -m unittest scripts.test_annual_transition
python3 -B scripts/annual_transition.py --live
```

Exit zero means the evidence is consistent. Expect `development` 11, `dependency_verified` false and `annual` preview only. The [audit](../../../../scripts/annual_transition.py) verifies the [300 dispositions](transition.csv), exact card dependencies, accepted replay flags, retired aliases and inherited Set 10 coverage against the existing plan. The offline result describes the [capture](current.json). Live mode checks open PR identifiers, heads, branches, targets, draft states, Set 11 IDs, remote heads, main protection settings and the published integration chain. Only the planning PR's own changing head may advance on its recorded branch. Review that revision independently. A missing response or drift stops the live check. Reconcile changed evidence in a reviewed update. Never substitute a cached pass.

The [five tests](../../../../scripts/test_annual_transition.py) passed here and with #155 in the [disposable combined export](../ACCEPTANCE.md). Include `SECURITY.md`, the legacy directory and both transition scripts when reproducing that export. A missing reference index in the initial isolated test was corrected by copying the repository's reviewed `REUSE.md` into the fixture. The test repository has no network remote. It creates synthetic commits and a local tracking ref, runs `plan.working_products`, `plan.handoffs` with publication checks, and exercises the normal scheduler. Only the synthetic complete 10B–57B chain reaches the end of legacy development. Missing 10B, unsigned or mismatched development, unpublished evidence, missing owner links and changed final package bytes cannot clear the dependency. Even the positive case stays a preview. A separate proposed PR adding its own 68.001 brief and return fails the trusted-base check. This proves routing and validation behavior only. The fixture contains no real measurements, approvals or verified identities.

## What to do with the 300 assignments

1. Preserve the 14 historical baseline outcomes separately. Keep 28 accepted worker decisions replay-only, including 3.001 on #73. Retain their original evidence even if a newer branch claims the same result. Keep ten retired aliases 58B–67B retired.
2. Reconcile the 15 earlier outstanding workers with the [review through Set 7](../../../engineering/reviews/SET_7.md), #84 and the combined Set 9 source `3cf23cb9059df6066145b50d64f2f23224df7cdf`. Start with 3.002 and its mixed-unit failure. Recover evidence from #78–83 and #85 for section, service, dependency invalidation, connected workflow, offline budget, contact and recovery work. The release owner records credit in order only after checking the combined result. Resume only unfinished checks or repairs.
3. Carry the [24 Set 10 checks](../../../engineering/reviews/SET_10.md) and 10B through Set 11 and 11B. Preserve the source table including branch-only inputs, #109–111 and the [existing package evidence](../../10B.001/progress.md). Compare the later heads of #88–90, #92–100, #102–106 and #108 to the ported changes. Apply each unique change once. Keep both 10B proposals, #141 for live manifest evidence and #142 for isolated diagnostics and the autosave test. The draft receipt has no approval value.
4. Resolve the 24 Set 11 workers below. One 11B integrator carries all reports and the tested history, replays disputed, missing and changed cases on the combined candidate, and records failures under the original IDs. A blocked worker can trigger recovery when all have returned. It cannot pass integration. Only a ready published combined return with every required worker and a new tested descendant on main supplies the development input to 12.
5. Retain the 207 later assignments in execution order. Each batch uses the prior reviewed combined revision. Keep 65.001, 66.001 and 67.001 in batches 55, 56 and 57 for independent regression, rebuild and rollback, and frozen-artifact review. The 252 workers and 48 integrators occupy 57 worker batches and 48 integration batches. The cap of 24 workers says nothing about approval capacity.

## Set 11 recovery at the refreshed heads

Twenty-five PRs cover 21 workers. The 19 blocked, three working and three ready labels are author reports. The [capture](current.json) records each exact head, tested SHA, base, status and prior #155 classification. Re-reading every return at the pinned heads reproduced all 25 base, tested and status triples in [#155's reconciliation](https://github.com/Enigmaticzain/szm_forge/blob/3b01700acc9011ff5fc75ecf3849823bdae68638/docs/reports/ops-readiness-2027-continuation/SET11_RECONCILIATION.md). **None has a verified ownership submission here.** Keep one writer per ID and the [specific independent check for every worker](../../../engineering/reviews/SET_11.md). Restrict 11.004–024 to their report folders.

| Workers | Preserve and continue |
|---|---|
| 11.001, .016, .018 | No matching PR or remote report directory. Recover original local work before assigning any replacement. Continue the package plate, MuJoCo and glTF checks respectively. |
| .002, .003 | Preserve #150 registry, routes and tests and #134 starter verifier and tests. Complete independent C2 and downloaded-package replay respectively. |
| .004 | Compare #149 with its retained #121 checkpoint. Repeat C2 on the issued source. |
| .005 | Compare #147 with #123. Complete browser and independent mixed-unit checks. |
| .006 | Retain #146 and #122. #146 used main as its input and its checks failed. Replay the mate changes on the issued source and repair the failing verification. |
| .007, .008, .009 | Continue #136, #124 and #138. Compare #124 with the separate diagnostic at `arena/432b2126-szm-forge` head `f98a8e269c6f503c14d715c1042dbce4721043a2`. Keep both sources of evidence. |
| .010 | Compare #148 with #126. #148 has the expected rows but disputed independent evidence, failing CI and no ownership receipt in #155. Preserve its test proposal and independently repeat STEP. |
| .011–.013 | Resume #139, #130 and #132 for fallback, BOM and gearbox replay. |
| .014, .020 | #135 skips evidence and #140 lacks required rows. Recheck manifest rights and material separation even though both returns say ready. |
| .015, .017, .019, .021 | Continue #125, #129, #131 and #127 for USD, SDF, nested permissions and supplier controls. |
| .022–.024 | Keep #133, #137 and #128 for identity, offline budget and interrupted-save checks on the reference installation. |

The four proposed continuations are review priorities. The owner must compare both diffs, credit retained contributions and designate the writer before any cleanup. Keep the [conversation links](README.md) and alternate checkpoint. The read-only call to `plan.next_stage(jobs, plan.working_products(jobs), live=True)` on the existing dispatcher and the isolated matrix replay both returned all 24 in batch 11, with four conflicts, three local-work checks, two evidence refreshes, two working and thirteen blocked. A recovery packet never authorizes a duplicate implementation.

## Pending dependencies and security

PR and branch head checks were repeated at 12:00 UTC after #158 and #160 changed. Rollups and thread counts below use the earlier 06:58 UTC snapshot. The [original inventory](../github.json) still accounts for 68 open PRs and 171 branch heads. The five additions in [current.json](current.json) bring this to 73 and 176. The paginated open-pull API and `git ls-remote --heads origin` agreed. A read-only GraphQL pass on every branch's `docs/reports` tree found 26 Set 11 locations, the 25 PR heads and the alternate .008 branch. A large query timed out and smaller pages of eight succeeded. Review-thread pages were complete with zero unresolved threads. Ten check rollups failed, including #146 and #148. These are dated observations. Refresh checks, conversations and ownership before using a head.

- Preserve earlier #15 AI evaluation, #19 assembly, #22 desktop path, #37 datum, #39 joint and #48 sketch work. Compare it with accepted outcomes and the installed path before porting gaps. Keep #118 presentation work separate from engineering proof. Compare #119 and #144 guidance against the current working agreement.
- #120 supplies research and #151 proposes analysis tooling. Keep source, license and vendor review separate from implementation. Review #159 guidance after checking the current local skill set.
- Git ancestry confirms #152 and #153 feed #154 at `7405598ad45a8a7f2d9316f081391bcd2df8624a`. #155 at `3b01700acc9011ff5fc75ecf3849823bdae68638` still targets #154's branch. Preserve both histories, the [F36–F38 controls](README.md#why-154-alone-cannot-gate-adoption), return protection, attribution and independent review. Review and test the combined stack before adoption. Main still lacks its claim manager.
- #156 is this planning review. #157 at `0b025df5bba1f5231579585f610ba5debab4b39b` owns proposed engineering contracts. #158 at `8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e` supplies the expanded research map. #160 at `a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8` targets #157's `work` branch. Its [candidate replay](../repair-replay.md) extends the earlier baseline at 6de89d968. Keep the [70B–73B reservations](../../../engineering/annual/MIGRATION.md). Verify the earlier nine native failures, both HTTP controls and the new 71B arithmetic finding on the actual receiving build. Preserve the repair owner's work.
- Preserve the [security policy](../../../../SECURITY.md), last changed on main at `03bd467badc9d82b7d60a0f5bf8a612ba163a1cc`. Merged #145 includes `70b13cec390081f19dadc556d4647f9b75af2d38` for review provenance and safe delivery summaries. Main's branch API reported protection false and required status enforcement off. Verify effective rules, trusted control sources, independent reviewers and required checks before any owner-authorized pilot. Keep sensitive reports private and physical actuation disabled.

## Condition for the first annual batch

Development can continue while qualification is incomplete. To clear **only the historical dependency**, require a continuous published 10B–57B evidence chain, the documented package-to-issued-source ancestry, matching tested development products from 11B onward, independent reviews, device and package links where applicable, and the same frozen digest at 56B and 57B. The owner must inspect the actual evidence and final decision. URLs alone cannot prove approval.

Every first-batch worker depends on 57B.001. Before any migration, the owner and independent reviewer must compare the actual combined result to each applicable annual requirement. Credit proven coverage by linking the exact revision, old ID, reviewer, adverse case and observed result. Suppress duplicate implementation and retain only missing evidence or a changed requirement in the same plan. If any contribution is unresolved, keep its original return and defer affected annual work. Do not infer retirement from a date.

The present PR, dispatch and finish paths need a reviewed trusted annual brief resolver, protected ownership and a separate owner migration decision. Rehearse denial and recovery before enabling any real issue. If the migration fails, leave annual work in preview, preserve the last verified legacy revision and resume the same unfinished PR. No owner decision, product release or production activation is recorded by this audit.
