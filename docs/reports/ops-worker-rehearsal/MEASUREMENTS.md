# What the rehearsal measured

[Replay and recovery](README.md) · [Scope and checks](return.json)

On 2 January 2027 I started from clean, non-shallow origin/main `76be42d54cd29f91577619ed0ea250ae5970c87e` (902 reachable commits). I switched the initial download to a full-ancestry sparse clone to omit unrelated vendor snapshots. Main contains [#254](https://github.com/Enigmaticzain/szm_forge/pull/254), [#256](https://github.com/Enigmaticzain/szm_forge/pull/256) and [#258](https://github.com/Enigmaticzain/szm_forge/pull/258). I checked PRs including drafts, branches, issue #248, earlier returns, reviews and the 133 tags. Ledger 570e16f9 had only an unrelated 24.001 entry under claims. No existing worker-rehearsal writer or previous branch. The draft at #260 is the single checkpoint. Recheck the ledger and current head independently.

## Timing a complete local group

Linux x86-64, CPython 3.12.14, Git 2.56.1, two CPU quota, 8 GiB memory limit. Run `python3.12 -IB scripts/worker_rehearsal benchmark --pairs 11`. Exit 0. Alternate order within pairs. One new interpreter and disposable Git directory per variant. The same generated 68 group, fixed dates, empty synthetic base, worker returns, actual evidence blobs and combined parent graph feed both versions. A valid local rehearsal is immediately followed by a permission downgrade. Both outcomes and the entire input produced the same SHA-256 digest in all 22 processes, `c582d7504f38fda2cf41ac032475314b3123833ac2e834a95b1edf066da46fe9`.

Values are median / nearest-rank p95. With eleven samples the tail is the maximum. Setup includes the first planner group and Git construction. Whole-process wall includes setup, both observations, interpreter costs and teardown. RSS is peak Python child memory from getrusage, excluding separate Git processes. Disk is the sum of logical file sizes in the temporary repository before teardown. OS cache state and host load vary.

| Metric | One record per request | Batched |
|---|---:|---:|
| Setup, s | 0.661 / 0.856 | 0.695 / 0.850 |
| Valid, s | 0.505 / 0.699 | 0.356 / 0.419 |
| Permission denied, s | 0.503 / 0.672 | 0.356 / 0.453 |
| Whole process, s | 1.900 / 2.575 | 1.720 / 2.138 |
| Peak RSS, KiB | 30,044 / 30,052 | 30,040 / 30,044 |
| Disk, bytes | 153,043 / 153,043 | 153,043 / 153,043 |
| Git starts across both observations | 460 | 304 |
| Of those, report and bundle metadata + content | 84 + 84 | 6 + 6 |
| Synthetic pages + role requests | 22 + 22 | 3 + 2 |
| Real HTTP requests from the harness | 0 | 0 |

Median valid latency fell 29.5% and whole-process time fell 9.5%. Across the two observations 156 redundant Git starts disappeared. The other 292 include ancestry, modes, evidence, post-test and scoped comparisons. Input construction now takes more time than either individual check. Keep the same repository for the two trials, rebuild after drift, and do not cache verdicts. Only exact commit/path reads share one invocation. Every observation calls annual_index.fresh again. One reviewer login for 21 records is a best-case fixture. A denied read stops at its first refusal. More reviewers cost more calls. These savings compare two modes of this harness, with zero simulated network delay. They do not measure production GitHub latency or a change deployed in the shared scripts.

## Evidence and faults

The original command path is plan → context_packet / annual.generate → worker or integrate → trusted criteria. The rehearsal uses annual_schedule.shared_paths, annual_runtime.bundle and check_scope, returns.validate, coverage and verify_git, annual_tools.verify_result, finish.replay_record and annual_index.fresh. The simulated responses never touch a remote. The Git objects are created in a separate temporary database with no remotes or branches. Existing simulator roles advance only inside simulate_annual.replay.

* All 13 paired faults gave the same hold and repair on both paths. They cover two writers, duplicate return, changed source, stale return review, failed CI, wrong host, rights denied, overlapping scope, dependency drift, self-review, stale candidate, missing role and partial fetch. The suite also submits a case-insensitive nested overlap directly to the scheduler.
* Two further holds cover a 10-record interruption and a different commit with identical bytes after review. A truncated snapshot fails. Restoring the full durable evidence reconstructs the 21 checked IDs even with no notification or a false local cursor. Four out-of-order and duplicate hints cause one reread. The snapshot remains byte-identical. This tests offline reconciliation, without an event service.
* A skewed Git history preserves a direct draft fork even after a refresh from main. A normal post-merge descendant is independent. The receiving job must identify the actual upstream merge and latest attempt. A stale archive or missing cleanup comment stops verification. Dry reads resume on the same recorded identity without closing a PR. The original finish tests additionally exercise the complete disposable delivery path.
* The full simulator held a missing 57B observation, replayed 532 synthetic gates including 108B and all twelve monthly groups, and refused a successor after 599B. No bridge, qualification, release or annual activation occurred.

## What reaches a new worker

Thirty-eight separate calls to `python3.12 -B scripts/plan.py --annual prompt ID` sampled the first canonical row for each of nine tracks × implementation/review × both sides, plus 108.004 on a laptop and 68B.001. Row identity, phase, track, role and side come from the planner. No advice runs on a monthly row or B. Payloads were 12,737 / 13,793 / 42,153 bytes minimum / median / maximum, with median / maximum latency 0.544 / 0.716 s during concurrent testing. All 38 retained preview, caller, source pin, regression and handoff guide. The B lacked the specific worker-style specialist step pattern. No prompt contained a literal returns.py or return.json. These are string checks, not a human comprehension study.

Replay 78.002. Its trace points to [check_thread_compatibility](../../../cad_service/thread_records.py), the comparison lead U022 and [solid steps 2–4](../../../.agents/skills/forge-solid/SKILL.md). Follow the [thread regression](../../../tests/test_thread_section.py) and [return procedure](../README.md#record-your-work). The rehearsal checks these paths and calls annual.physical_control on W02-02. Three turns × two starts × 1.5 mm gives 9 mm with 180° start spacing. A substituted 4.5 mm answer failed. The adjacent product pytest command was identified only. No product work was run. All 10,400 synthetic core rows were checked twice per guidance kind. Real skill-provider counts and missing companions are in the [compatibility report](README.md#independent-compatibility).

## History and capacity

The GitHub connector identified the exact PR-head runs. For timing I read `gh api repos/Enigmaticzain/szm_forge/actions/runs/RUN/jobs`, using job start/end and the interval from step 1 start through step 8 end. These successful verify-stack jobs are one component of parallel CI. Setup is included in job duration.

| PR and head prefix | Integration run | Job seconds | Setup seconds | Other job seconds |
|---|---|---:|---:|---:|
| #254 249a5ca9 | [53264979909](https://github.com/Enigmaticzain/szm_forge/actions/runs/53264979909) | 343 | 35 | 308 |
| #256 30c48a96 | [53297307248](https://github.com/Enigmaticzain/szm_forge/actions/runs/53297307248) | 310 | 35 | 275 |
| #258 68c6a92d | [53295464433](https://github.com/Enigmaticzain/szm_forge/actions/runs/53295464433) | 360 | 37 | 323 |

The [scheduling study](../ops-planning-2027/scheduling/README.md) reports 3,904 runner seconds for 10B including 1,936 on failed builds. The [six-merge study](../ops-planning-2027/scaling/HISTORY.md) found two working returns and no latest opinionated reviews. A six-record warm local read took 0.00266 s there. None of these observations establishes accepted throughput. Full worker CI service, human or agent effort, queue and blocked time, independent review availability, rights waits and laptop time remain unknown. PR age was never used. Do not replace the model's 45-minute CI service or 90-minute review with one job's elapsed time.

Reproduce the [cost model](../ops-planning-2027/scaling/COSTS.md) from the repository root. Exit 0 in this checkout.

```sh
(cd docs/reports/ops-planning-2027/scaling && python3.12 -B - <<'PY'
import optimize as o
groups = list(o.old.chain())
for n in (5,20,30):
    service = o.old.Service(n, reviewers=o.schedule.pools(n)[1], runners=8)
    for duplicate in (False,True):
        result = o.forecast(groups, service, o.Policy(gate_separate=True, duplicate_boards=duplicate))
        print(n, duplicate, result['core'], result['last'], result['weekly'], result['quota_idle_h'])
PY
)
```

| Available | Writers / reviewers | Core/year | Per week | Gap to 200/week | Last gate | With duplicate boards/year |
|---:|---:|---:|---:|---:|---|---:|
| 5 | 3 / 2 | 700 | 13.46 | 186.54 | 102B | 700 |
| 20 | 13 / 7 | 1,300 | 25.00 | 175.00 | 133B | 1,140 |
| 30 | 20 / 10 | 1,360 | 26.15 | 173.85 | 136B | 1,220 |

One active group, at most 20 workers, 24 active people in total and eight CI lanes. Thirty available does not permit thirty active. At five, worker pipeline time dominates at 1,674 hours and quota idle time is zero. At 20 and 30, weekly reservations strand 102.5 and 240.97 staffed hours. At 30 the projection is short 9,040 core assignments per year. It assumes an approved bridge, 42 staffed hours per week with 10% contingency, weekly limits of 4,000 calls, 120 runner hours and 120 GB scratch, and available skills and devices. Actual accepted annual capacity is unknown.

1. Prevent unusable starts first. Check handoffs, rights, environment, overlaps and negative evidence before fan-out. Keep technical thresholds unchanged.
2. Coalesce display reads and batch immutable metadata. The projection loses 140 completions with redundant boards at 30. Keep permission checks fresh and reserve the B budget separately.
3. Measure four accepted weeks of engineering, review, retries and receiving delays before resizing. The model's busiest week needs 329.64 sequential hours at the full target. A local read improvement cannot close that gap.

## Method and boundaries

Reconstruction produced the missing-input control and rejected thread answer. Explore traced planner callers with scoped grep because the graph service was unavailable. Debug isolated the Set 11 exception and six missing sparse paths. Review compared the scoped diff, refusal paths and patch reversibility. Resource sharing constrained the two-job runs and roster calculation. Delivery guided the wrong-package and stale-tip checks. Research replay bound the five lookup IDs and retained rights holds. Secure development kept input commands inert and added repository and indicator scans. The nine track guides informed the action and independent-control checks. REA was inapplicable because no installed build was identified. Only existing Forge interfaces, standard-library code, Git and synthetic data were used. No supplier assets, external implementation, model, training, new hosted workflow or protection change.

Two local setup failures were corrected. The initial scope guard missed .cursor and .continue in sparse checkout. The original suite then reported three local Git transport errors and ten incompatible-profile failures. Allowing file transport only for its disposable remotes and adding cad_kernel, data/knowledge and training restored all 216 tests. Missing optional pytest and graph tooling did not affect the stdlib harness. Packaged product replay, physical checks, live dispatch, independent acceptance and the full real five-way combination remain excluded or pending.

## Diff review and reproduction pins

Code checkpoint `c56ec9536c89a4854a84557a1bdd49bd6991a1b6` produced conflict-free Git trees when compared separately with #257 (`34be9f3322adae07736815976ed0c52937cd1fb7`), #259 (`5a984e7484fea2eb28d806c2baee34e56b706ce5`) and #261 (`5a5061f599411d45d5cf59a66109578802ce245a`) in disposable object storage. These checks use merge-tree and create no live merge. No gear code executed. README and this measurement file followed the code checkpoint. The final PR body records the tested and submitted revisions.

* High risk — never treat synthetic records as authority or execute unreviewed companions. Explicit commit checks, a fresh temporary Git store, the reviewed-tree requirement and refusal tests cover this boundary. Independent review remains mandatory.
* Medium risk — rerun on updated main or a new provider head. A stale ID, changed phase, absent input or different acceptance text must hold. No persistent authority cache. The proposal tests check application, negative cases and reversal. SHA-256 of batch-returns.patch is `4c2069e3aee0c5b8cb0a5a755ecc7311c69737bb87705c3dabc14254783a5056`. SHA-256 of missing-input.patch is `2b1f8f247207d8f75be9d23366164aef0fcc5dd9e7b7a50cca54f9f3fce25563`.
* Lower risk — prompt word matching and small-sample timings need a fresh measurement after interface or machine changes. The repository security scan retained 19 existing warnings with zero errors. The indicator scan returned no findings.
