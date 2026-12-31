# Operating the 2027 backlog

Use the [revised queue comparison](scheduling/README.md) for current estimates. This earlier model preserves the service-time and resource assumptions.

**Keep the 10,400 core assignments as a backlog. Keep one set active.** At the [registry](../../../agent_plans/annual/registry.jsonl) estimates, each ordinary week already takes 92 sequential hours before independent review, queues or repairs. Even perpetual access to 50 agents cannot turn that into a 42-hour week. The first experiment worth running after authorization is to reserve independent reviewers and stream tested returns to them within the current set.

All counts below are hypothetical. The original [pooled forecast](README.md#critical-path-and-reforecast) and these queue experiments answer different questions. Neither establishes a production rate. Until the historical bridge, owner migration, trusted dispatcher, protected ownership and independent evidence are in place, the executable annual count is zero. This report changes no dates, IDs, scopes, dispatch, claims, approvals or workflow.

## What limits throughput

The [inputs](operating.py) read the same chain as [pace.py](pace.py). Its middle case still reaches 254B.001 and **3,660 core workers** at 42 staffed hours per week with 20% pooled loss. It allows reviews and tests to run concurrently with the critical path. In that estimate 20, 24, 30 and 50 available workers all fit the widest group. The limiting path is the same at each width.

| Planned work | Work hours | Sequential hours with 20 writers |
|---|---:|---:|
| 520 sets of 20 core workers | 54,080 | 2,704 |
| 520 ordinary integrations | 2,080 | 2,080 |
| 12 sets of four release checks | 324 | 96 |
| 12 release integrations | 96 | 96 |
| Total | 56,580 | 4,976 |

There are 2,176 hours of integration alone. Even if all worker work took zero time, ten four-hour integrations leave two hours of a 42-hour week for everything else. A release week normally adds eight hours for concurrent checks plus eight for its decision. The new model reserves the last eight-hour integration for December 31, leaving 4,968 hours through December 30. At the old 20% loss that path needs **119.42 staffed hours per week on average** and **135 at the peak**. The old pool would also need at least ten 42-hour reviewers, 202 runner hours, 6,719 requests and 202 GB of weekly scratch at peak, rounding up 215 records divided by 0.8 at the [old unit rates](capacity.py). These are necessary bounds under those assumptions. They allow no time to drain a review queue after the last return.

## Observations and uncertainty

Measured on the project or read from its records on 24 December 2026 UTC. No production run or paid job was started.

| Evidence | Observation | What it can establish |
|---|---|---|
| [Set 10](../../engineering/reviews/SET_10.md), [PR 111](https://github.com/Enigmaticzain/szm_forge/pull/111) | PR opened Dec 18 at 19:14:44 UTC and merged Dec 19 at 07:04:25 UTC. Elapsed 11 h 49 min 41 s. | Includes idle time and repairs. One merged PR cannot measure active engineering time or prove owner acceptance. |
| [10B build history](../10B.001/progress.md) | Linux build jobs 155401220902 and 155413218463 failed after 867 s and 1,069 s. Job 155425659525 passed in 1,968 s. Total 3,904 runner seconds including 1,936 on failed attempts. | Meter failed checks. Browser, unit and benchmark controls exposed real issues. Preserve them. Three successive runs on changed inputs cannot estimate a general retry probability. |
| [Frozen run IDs](github.json), first 12 workflows for PR 155 head 3b01700ac | 2,389 runner seconds in reported jobs, including 1,231 s for the full build. Two cancelled workflows included one with zero jobs. | The total is about 40 runner minutes per observed head. Parallel jobs overlap. Queue wait, local work, other pushes, billable rounding and reviewer time differ. |
| [Set 11 snapshot](legacy/transition.csv) | 25 PRs across 21 IDs, 19 blocked returns, three working and three ready. Four IDs required duplicate resolution and three had no submitted PR. | Capture handoff, stale input and duplicate delays by ID. Blocked submissions at one instant give no completed-throughput denominator. |
| [Ownership trials](ownership.jsonl) | Separate-file local claims took 12.53, 14.24 and 46.97 s for 20, 24 and 50 clients. The paired overlapping-file tests refused 10, 12 and 25 clients. | A short isolated reservation trial cannot establish safe parallel production, reviewer availability or CI capacity. No 30-client timing inferred. |

Reproduce the timing sample with read-only GitHub access while the records remain available. The 12 workflow sums in snapshot order were 12, 14, 0, 8, 12, 323, 126, 194, 1, 290, 1,231 and 178 seconds. Use completion minus start for each non-skipped job, including cancelled work. Verify the job count fits a page. On missing evidence keep the result unknown.

```sh
gh api repos/Enigmaticzain/szm_forge/pulls/111 --jq '[.created_at,.merged_at]'
for id in 50371989056 50375494042 50378905011 51324227801 51324227752 51324225646 51324225577 51324224980 51324224979 51324224969 51324224949 51324224877 51324215662 51324215501 51324215427
do
  gh api "repos/Enigmaticzain/szm_forge/actions/runs/$id/attempts/1/jobs?per_page=100" \
    --jq '[.total_count, [.jobs[] | select(.conclusion != "skipped") | [.id,.started_at,.completed_at,.conclusion]]]'
done
```

## One-set queue experiment

Every assumption below is adjustable in the `Service` class. Use the [machine-readable results](operating.json) to compare like cases. This experiment treats registry hours as active work and charges CI, independent review, decision and administrative time separately. If an estimate already contains one of those services, the experiment overstates its cost. Replace it with a measured breakdown. The old 20% deduction is **removed** here.

1. Reserve 42 staffed hours each week with 10% held back for waits on access, outages and other external dependencies. Budget four independent reviewers initially, 90 minutes per candidate, four runner slots, 45 runner minutes per test service, 120 runner hours, 4,000 GitHub requests and 120 GB scratch per week. Each worker attempt, combined candidate and main verification uses 25 requests and 0.75 GB. Reserve those resources for a whole set at admission. If a budget would overflow, wait until next week. Time carries across weeks, quotas reset. This reservation convention approximates bursts and assumes weekly cleanup. Check actual hourly limits and retention separately.
2. Assign longer ready work first within a set. Writers use distinct paths on the issued base. Each candidate goes to the next free runner, then to a different specialist after its tests. Keep author and reviewer pools disjoint. At most 20 writers start. If the two pools together exceed 24, wait for all writers to finish before starting reviews. Active agents never exceed the existing ceiling. The team sizes count available slots per set. They assume access to fresh qualified identities between sets. Phase ten and release replays require reviewers outside the prior author group. A fixed roster of 20 with 16 prior authors would have at most four such people left. In that case queue the replays on those four, obtain additional independent reviewers or hold the gate. Identity and expertise shortages reduce these projections. Standby agents add no credit.
3. Stress late failures by repeating every tenth worker once after the first reviews, including release checks in the sequence. Repeat its full work, tests and review. This deliberately places two stragglers in a typical set of twenty. Every twentieth gate needs a second full integration, CI, administrative check and independent review. Only the successful candidate proceeds to a decision and fresh main verification. Further failures or changed dependent bytes would require more replay. These periodic failures illustrate costs without estimating failure probabilities.
4. One integration owner waits for all valid returns, resolves shared changes and runs the combined checks. Allow 15 minutes per attempt for administration and 15 minutes per successful gate for authorized decisions, rising to 60 minutes at releases. The decision time assumes immediate access to the right person. It confers no authority. Require independent review on the combined candidate, verify receiving main and then open the next set. Stop for unavailable evidence. A failed 70B prerequisite caps the prior prefix at 40 core workers. An unavailable laptop caps it at 800 through 107B.
5. Credit only the unique core workers behind a completed B gate. Phase ten closes the corresponding cases. Keep all 48 additional checks and 532 integrations outside the 10,400. December 31 has its own 24-hour limit. The four workers in Set 599 must finish by December 30. The last B gate's runner, API and storage reservations are conservatively included in week 52.

### Cumulative changes at 42 hours per week

Values count core workers through the last modeled complete gate. Each row keeps the changes above it.

| Change | 20 available | 24 | 30 | 50 |
|---|---:|---:|---:|---:|
| Wait for all writes, then all CI, then review | 1,040 | 1,220 | 1,220 | 1,220 |
| Stream completed candidates inside the set | 1,340 | 1,340 | 1,340 | 1,340 |
| Reserve 4, 4, 10 or 20 independent reviewers respectively | 1,340 | 1,340 | 1,500 | 1,500 |
| Raise runner slots from four to eight, same weekly budget | 1,340 | 1,340 | 1,560 | 1,600 |
| Cut worker CI to 30 minutes with validated caching | 1,360 | 1,360 | 1,600 | 1,640 |
| Reuse reviewed contracts to cut active work and integration by 25% in phases 1–9 | 1,560 | 1,560 | 1,840 | 1,920 |
| Automate administrative comparison from 15 to 5 minutes | **1,560** | **1,560** | **1,840** | **1,940** |
| Last gate | 146B | 146B | 161B | 166B |
| Complete ten-stage cases | 140 | 140 | 180 | 180 |
| Release gates | 1 | 1 | 2 | 2 |

At 20 agents the final split is 16 writers and four reviewers. At 24 there are 20 writers and four reviewers. The additional writers can finish earlier but wait on the same review queue. Sweeping every fixed split with at least one author and at most 20 reviewers raises both to **1,680** with seven or eight reviewers at 20, or seven through twelve at 24. Try 13 writers plus seven reviewers at 20 if those independent specialists are available. At 30 and 50 the best splits in this sweep use 20 writers plus ten and twenty reviewers respectively. The last ten of 50 have no extra writing slots. These results rely on interchangeable expertise and uniform durations. They do not justify raising the active cap.

For the 50-agent case the full backlog would consume 3,760 sequential hours on the first worker passes including tests and reviews, 3,160 on late worker repairs, 3,490.33 on successful gates and 147.67 on failed combined attempts. Removing only worker repairs raises the 42-hour result to 2,760. Removing both repair types yields 2,820 and releasing the external reserve as well yields 3,140. Replacing both CI unit times with the 40-minute observed-head proxy instead yields 1,900 with repairs and reserve retained. A head's aggregate runner time is an illustrative service time here. Elapsed time depends on overlapping jobs and queue delays.

### Break-even conditions

| Alternative | 20 | 24 | 30 | 50 |
|---|---:|---:|---:|---:|
| Staffed hours needed per average week for the final cumulative row | 280.90 | 280.90 | 236.45 | 225.34 |
| Hours needed in the busiest week | 318.61 | 318.61 | 274.17 | 263.06 |
| Core at 168 hours with unchanged weekly quotas | 6,160 | 6,160 | 6,240 | 6,240 |
| Core at 168 hours with expanded weekly quotas | 6,220 | 6,220 | 7,380 | 7,760 |
| Core under the stretch assumptions below | 8,740 | 8,740 | 10,400 | 10,400 |
| Stretch peak staffed hours needed to fit each week separately | 221.94 | 221.94 | 177.50 | 166.39 |

Hours above 168 are physically impossible on a single serial path. Expanded quotas reserve 130 runner hours, 6,200 requests and 186 GB weekly. Peak review demand reaches 355.5 specialist-hours and decision time reaches 3.5 hours. Extra quotas alone leave the final qualification of [twenty machines](../../engineering/annual/DEMOS.md) outside the year. At 42 hours even March's gearbox release remains beyond the cumulative results.

**The stretch scenario defines conditions to test before making a delivery commitment.** Assume continuous authorized coverage, the same 10% contingency, eight runners, 30-minute worker CI, 45-minute combined and main checks and unchanged 90-minute reviews. Halve active durations including integration for phases 1–9 only. Limit late repeats to every hundredth worker and every fiftieth gate. Peak demand is 120.25 runner hours, 5,725 requests, 171.75 GB scratch, 327 specialist-hours and 3.5 decision hours. Reserve the laptop and independent operator at every monthly test and another 12 h 05 min for the final gate. The [release budget](../../engineering/annual/RELEASE.md) separately estimates CPU work, retained evidence and backups. API requests, model entitlements, simultaneous runner access, specialist time, device availability and owner coverage all need independent confirmation.

At 30 agents the stretch sequence can finish within the year only by moving work between target weeks. With 50 available, a 30-minute active duration per original hour fits the modeled busiest week. Raising that to 31 minutes needs 168.24 hours. The margin is too small to promise the calendar. This calculation leaves out upstream history, unplanned hardware delays, provider throttling, security holds, on-call gaps and cascading rework. Any unresolved mandatory check stops its dependents.

## How to test improvements without lowering the bar

- **Dependency order and granularity.** Recheck every read input against the accepted predecessor. The worker group has no unresolved in-set dependencies. Treat a peer's earlier result as read-only. A later phase still waits for its B handoff. Ten stages cover 1,040 cases. [Baseline action repetition](quality-baseline.json) flagged 10,244 workers in repeated wording. Check for a distinct observable product effect, counterexample and reviewer at each stage. Reuse fixtures where possible. If a stage has no substantive delta, reconcile it under its existing ID, reduce the substantive forecast and seek a reviewed schedule change. Avoid counting duplicate work or quietly removing gates.
- **Shared files.** [Set 9](https://github.com/Enigmaticzain/szm_forge/commit/3cf23cb9059df6066145b50d64f2f23224df7cdf) required a three-file union. The current registry has 463 gate-only file reservations in 459 sets across 37 paths. `cad_service/main.py` occurs 36 times. Repeated reservations across sets signal owner load. Worker path overlap in a set is rejected. Propose a minimal registration patch, let the integrator apply it once, compare generated output deterministically and replay the combined tree. The four [architecture reservations](../../engineering/annual/MIGRATION.md) require explicit owner approval.
- **Review and CI.** Route frozen, tested candidates to independent specialists. Compare warm and clean trials on identical revisions. Cache dependencies by toolchain, lockfile, platform and input digest. Run cheap affected tests first and include a deliberately stale dependency. Invalidate on drift, preserve required checks and replay full combined and receiving revisions. Track false negatives, omitted cases and runner minutes including cancellations. Drop any optimization that changes evidence or weakens controls.
- **Automation and owner decisions.** Generate read-only comparisons of ancestry, identity, scope, missing returns and checks. Flag discrepancies to the original ID. Keep approvals, shared contract changes, branch policy, exceptions and release promotion with their authorized owners. Recheck billing, free quota and independent access using the [resource-sharing guidance](../../agent-resource-sharing/README.md). Do not automatically activate, issue or approve.
- **Reforecast.** After an authorized pilot, record per-ID timestamps for dispatch, first tested return, each review, CI queue and service, repair, combined verification, receiving main and actual decision. Include stopped and missing results, CPU and device occupancy, scratch peak, calls and handoffs. Compare medians and slowest cases by phase. Replace the service assumptions and retry spacing with measured bounds. Use [pace.py](README.md#critical-path-and-reforecast) with the verified prefix and the last four completed weeks of unique accepted core counts. Preserve unresolved IDs, missed releases and their next required evidence.

## Reproduce offline

Run with Python 3.12 from the root after the annual verifier. The first command below checks the committed output. Omit `--check` to print a fresh scenario report. The tests cover a hand-computed queue, budget rollover, a nested path collision, an in-set dependency, failed attempts, owner and device holds, and a December 31 overrun.

```sh
python3 -B docs/reports/ops-planning-2027/operating.py --check
python3 -B -m unittest discover -s docs/reports/ops-planning-2027 -p test_operating.py
```
