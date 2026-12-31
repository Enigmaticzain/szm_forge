# One active set under a weekly budget

**Plan a pilot around 20 writers and 10 independent reviewers if 30 qualified agents are available.** In the tested roster sweep at the original service times and budgets, this is the smallest available team reaching the best projected result, 1,360 core assignments through 136B, or 26.15 per week. The annual target is 200 per week. All 10,400 remain scheduled. The model assumes an accepted bridge and available specialists and equipment. No annual work has been dispatched or credited.

[Forecast and weekly counts](operating.json) · [Calculator](optimize.py) · [Queue rules](../scheduling/README.md) · [Index measurements](README.md) · [Real history](HISTORY.md)

## Operating procedure

1. Keep one coordinator and one active set. Wake the coordinator on a claim, return, CI, review, merge or interruption. Coalesce repeated **display** requests. An event is a hint. Reconstruct the board from Git, current GitHub state and the protected ledger on restart, missed events or drift. Repeat fresh authorization for each action. No event delivery service is assumed.
2. Keep one writer per ID and at most 24 simultaneous writers and reviewers together. Reserve qualified independent review slots, stream tested heads to them and return failures to the same writer first. Use up to eight CI lanes. Keep shared edits with the integrator. On transfer, preserve the branch, exact base, last tested commit and failure evidence. Recheck the replacement's authority and replay any affected checks.
3. Reserve resources for workers and retries first. Reserve the B gate and its receiving checks separately after all workers qualify. If the next reservation will not fit, wait for budget renewal with the same set open. Never launch a successor before B passes on the receiving revision. Reservation here is a planning calculation, with no provider quota allocation.
4. Read 20 historical PRs per page with up to three independent pages in flight. Recheck permissions for every distinct historical reviewer on each observation. Retain all approvals, roles, CI and ancestry checks. Stop on drift, partial results or throttling. Reconcile and repeat before use. The GitHub pages cannot provide an atomic snapshot.

## Projected completions over 52 weeks

| Available | Writers / reviewers | Serial reads | Parallel reads | Parallel + separate B budget | Per week | Last B | API calls | Runner h | Review h | Owner h |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 13 / 7 | 1,260 | 1,280 | 1,300 | 25.00 | 133 | 103,887 | 1,176.75 | 2,254.5 | 17.25 |
| 24 | 16 / 8 | 1,280 | 1,300 | 1,320 | 25.38 | 134 | 107,883 | 1,194.75 | 2,289 | 17.50 |
| 30 | 20 / 10 | 1,320 | 1,340 | 1,360 | 26.15 | 136 | 116,091 | 1,230.75 | 2,358 | 18 |
| 50 | 20 / 20 | 1,300 | 1,300 | 1,320 | 25.38 | 134 | 126,747 | 1,194.75 | 2,289 | 17.50 |

Costs cover the completed prefix under separate B budgeting. They exclude any unfinished tail. Each prefix finishes 120 ten-stage cases and one monthly gate. Adding writers cannot release a 21st parallel job. With a new roster, 50 available and 7–14 active reviewer slots can also reach 1,360. With 20 distinct past approvers still requiring checks, the best forecast for 50 is 1,320. Never discard a historical identity to save calls.

**Assumptions.** Use registry hours, 42 staffed hours per week with 10% contingency, 120 runner hours, 120 GB of scratch and 4,000 HTTP requests per week. Allow 45 minutes per CI service, 25 requests and 0.75 GB per service, 90 minutes per independent review, 15 minutes of administration per B attempt and 15 minutes of owner time per successful gate (60 for monthly gates). Repeat every tenth worker and every twentieth B with fresh checks. Each worker attempt pays for one historical observation, each B attempt two, with one more at annual close. A page costs the [single sampled](probe.json) 4.5544 seconds, assuming ideal overlap. Permissions cost an assumed 0.25 seconds each, serialized. Parallelism saves elapsed time only.

**Risks at 30 agents.** The 1,360 prefix includes 136 worker retries, three B retries, 58,866 page reads, 16,200 permission calls and 41,025 other service calls. The model spends 26.63 hours on history and leaves 240.97 staffed hours idle at quota boundaries. CI and review queue waits sum to 816 and 408 task-hours across overlapping jobs. Avoid adding these to elapsed time.

| Single change from separate B budget | 20 | 24 | 30 | 50 |
|---|---:|---:|---:|---:|
| Every excess claimant refreshes the whole board | 1,140 | 1,080 | 1,220 | 860 |
| Interruption every tenth group | 1,300 | 1,320 | 1,340 | 1,320 |
| 20 more historical reviewers | 1,220 | 1,220 | 1,240 | 1,200 |
| Twice the page and role latency | 1,300 | 1,300 | 1,360 | 1,320 |
| Twice as frequent worker and B retries | 1,260 | 1,260 | 1,300 | 1,280 |
| Half the request budget | 1,020 | 1,020 | 1,000 | 860 |
| Twice the request budget | 1,360 | 1,460 | 1,540 | 1,580 |

The interruption case charges two fresh observations, one hour of handover and a full prior-history rebuild per incident at the [42-record rate](transfer.json). Six incidents recheck 4,252 rows and add 6.13 recovery hours plus observation time. Integer gate boundaries and idle time can absorb a delay. A disputed handoff or revoked approval stays blocked until genuinely resolved. Time to resolution is unknown.

## Cost of the complete target

At 30 agents and original service times, forcing the entire schedule through the costing function requires **9,436.5 runner hours, 18,075 independent review hours, 142 owner hours and 3,901,580 calls**, including retries. Peak weekly demand reaches 186 runner hours, 355.5 review hours, 3.5 owner hours, 186 GB scratch and 142,903 calls. Each maximum is taken independently. The [earlier 6,563.5 runner-hour estimate](README.md) assumes faster worker CI.

Even with those resources, the modeled sequential path takes 8,797 hours of worker pipelines, 4,220 hours of gates and 1,473.67 hours of fresh history reads. The busiest week needs 329.64 elapsed hours before contingency. **Even continuous staffing cannot fit this path into a year.** The calendar needs measured reductions in the duration of engineering, integration and revalidation. Keep the same evidence requirements. Buying more identical seats alone cannot close the gap.

Measure actual service times, review availability, owner delays, recovery, ledger size, CI minutes, storage, API latency and quotas over four accepted weeks before projecting a sustained rate. HTTP request counts do not establish GraphQL point or secondary rate limits. Account sessions, token budgets, prices, failed network calls, extra review pages and specialist or equipment delays remain unpriced. Subscription tier alone establishes no capacity.

## Reproduction

Use a full clone from the repository root. The first three commands replay the model, fixtures and failure controls offline. The last reruns local C++ trials with G++ and prints new timings.

```sh
r=docs/reports/ops-planning-2027/scaling
python3 -B "$r/compare.py" --check
python3 -B "$r/optimize.py" --check
python3 -B "$r/test_optimize.py"
python3 -B "$r/preflight_controls.py"
```

The [three recorded trials](preflight_controls.json) on `534e4340d` yielded medians of 2.523 s serial, 1.587 s with two local compile jobs and 0.174 s with matching cached binaries. Both tests ran again. An incorrect assembly header failed with correct, missing, wrong and unknown change hints. Prioritizing the affected target stopped early but took 1.495 s versus 1.348 s without a hint. A separate three-trial rerun reproduced every input, output and decision. Its serial, parallel and warm medians were 3.223, 2.045 and 0.264 s, and affected-first was faster this time (1.752 versus 2.301 s). Use the hint to order feedback only. Full CI stays mandatory.

For full demand irrespective of quota, sum each group's costs once, including the last day's gate. The following runs in the same shell from the repository root.

```sh
(cd "$r" && python3 -B - <<'PY'
from collections import Counter, defaultdict
from optimize import Policy, old, parts
s = old.Service(30, reviewers=10, runners=8)
groups = list(old.chain())
annual, weeks = Counter(), defaultdict(Counter)
prior = workers = 0
for i, ((rows, gate), (_, cost)) in enumerate(zip(groups, old.demand(groups, s), strict=True), 1):
    work, combined = parts(rows, gate, s, cost, Policy(gate_separate=True), prior, workers, i)
    annual.update(work + combined)
    weeks[gate['week']].update(work + combined)
    workers += len(rows)
    prior += len(rows) + 1
for key, divisor in [('runner',60), ('reviewer',60), ('owner',60), ('calls',1), ('scratch',1),
                     ('pipeline_s',3600), ('gate_s',3600), ('history_s',3600)]:
    print(key, annual[key] / divisor, max(w[key] for w in weeks.values()) / divisor)
print('Peak elapsed hours', max(sum(w[k] for k in ('pipeline_s','gate_s','history_s'))
                                for w in weeks.values()) / 3600)
PY
)
```
