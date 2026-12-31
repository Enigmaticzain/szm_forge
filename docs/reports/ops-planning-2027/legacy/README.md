# Legacy evidence

Use the [28 December control replay](TRANSITION.md) for current recovery. The following inventory and comparisons describe the earlier inputs only.

## Continuity at d460619d3

Read-only input for annual planning. Run `set -o pipefail; python3 -B audit.py | cmp - transition.csv` here on that control tree with PR #155 commit 3b01700acc9011ff5fc75ecf3849823bdae68638 fetched. The final column records its Dec 23 snapshot only. Review mentions point into docs/engineering/reviews and may include incidental references. Refresh PRs, tested heads, comments, ownership and main before acting. No reservations or dispatch authority here.

The scheduler places 252 workers in 57 batches and adds 48 integration cards starting at 10B. Peak width 24 is a scheduling ceiling. Ten more paths 58B–67B explicitly retire their aliases. Keep all 14 baseline outcomes outside this count.

- Preserve 28 accepted entries and their regression evidence. Sets 1 and 2 closed. Reconcile 15 remaining early workers against combined changes before assigning only missing proof or repairs. Start with 3.002 per SET_7.md. Review credit alone cannot advance the owner ledger.
- Transfer all 24 batch 10 checks and 10B to batch 11 and 11B per docs/reports/10B.001/progress.md. Compare SET_10.md and the independent replay table before changing code. Preserve the distinct issued and package SHAs from SET_11.md.
- Resume 17 existing submissions. Recover local or unpublished work for 11.001, .016 and .018. Resolve duplicates for .004, .005, .006 and .010 by comparing both diffs and evidence to issued source, recording retained contributions and obtaining one authorized owner per ID. Keep .004–.024 report-only. Combine once under 11B after accounting for each return or stopped worker and every inherited check.
- Retain 207 later cards in execution order with their original dependencies. Require the previous reviewed integration on main before advancing. Carry unresolved qualification separately. Before annual scheduling, match each retained outcome to the requirements register and suppress overlapping new work. Recompute if current main changes these decisions.

## Reconciliation refresh on 24 December 2026 UTC

GitHub listed 72 open PRs. All 68 open head and target pairs in the [frozen audit](../github.json) still matched. PRs 156–159 were additional. The main branch API returned the same d460619d3 revision, protected false and required status enforcement off. Have the owner verify effective rules before enabling dispatch. A GraphQL review-thread query for all 72 returned no unresolved inline threads and no additional thread pages. Fourteen PRs had conversation comments. Thread counts do not decide acceptance.

| ID | Evidence from open conversations | Disposition for the 11B owner |
|---|---|---|
| 11.004 | [#121](https://github.com/Enigmaticzain/szm_forge/pull/121#issuecomment-7919575431) points to [#149](https://github.com/Enigmaticzain/szm_forge/pull/149#issuecomment-7919574978). The old return and return.prior-pr121.json on #149 have the same Git blob 2442d00b48242598839a640b9b0b9b47c885a86b. | Review #149 as the proposed successor. Require the independent C2 replay on the issued source. Preserve #121. |
| 11.008 | [#124](https://github.com/Enigmaticzain/szm_forge/pull/124#issuecomment-7917570463) identifies [f98a8e269](https://github.com/Enigmaticzain/szm_forge/tree/f98a8e269c6f503c14d715c1042dbce4721043a2/docs/reports/11.008) on the alternate branch. That head still exists. | Compare its diagnostic with the existing owner's report. Require a package test with the service disabled and an independent replay. |
| 11.010 | [#126](https://github.com/Enigmaticzain/szm_forge/pull/126#issuecomment-7918416754) identifies [#148](https://github.com/Enigmaticzain/szm_forge/pull/148#issuecomment-7918416184) as the continuation. The proposed test patch is present under its report. | Review #148 first. Reproduce the published-return count issue against the pending tooling stack. Preserve the original check's meaning and independently rerun STEP. |

Diffing cad_service and new ui against 6515c4fb1 showed no changes on #149, #148 and f98a8e269. This is a path comparison only. Check the entire proposed changes and the packaged product separately. No duplicate PR was closed or accepted here.

## Why #154 alone cannot gate adoption

Replayed the [requested comparison](https://github.com/Enigmaticzain/szm_forge/pull/154#issuecomment-7991299818) using local remotes. Export 7405598ad and 3b01700ac separately as in [acceptance](../ACCEPTANCE.md). Copy only the latter's scripts/test_eligibility.py **and scripts/test_submissions.py** onto the disposable older export. Copying just the first fails to import the inside helper. Keep all production and workflow files at each tested version. Run the following on both copies.

```sh
python3 -B -m unittest scripts.test_eligibility.ReproductionTests
```

Both assertions failed on #154. F36 produced 11B.001 with a copied submission where the worker should stay open for branch correction. F37 failed to raise the required retest in finish after product changes. Both passed on #155. Its scripts/returns.py at lines 315 and 372, scripts/dispatch.py at 105 and scripts/finish.py at 143 route PR submission checks through inspect_pr. That code still reads agent_plans/sets/<set>/<ID>.md for live tasks. The annual preview deliberately lacks live issuance. Before a pilot the maintainer needs a reviewed resolver for trusted annual briefs at the approved revision across all three callers. Enforce identical ownership, report, product and replay checks. Retain the old lookup for prior IDs. Require a denial test with an invented annual ID before a real pilot. No production activation was attempted.
