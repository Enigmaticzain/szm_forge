# Verification, capacity and recovery

**Annual production remains disabled.** Even with a reusable history index, no tested configuration establishes 200 accepted core assignments per week. The full-year workload below measures local control costs, with one read-only GitHub sample for a latency sensitivity.

## December 28 follow-up

The [operating model](COSTS.md) applies the one-set rule to the new bounded read path. The [historical sample](HISTORY.md) uses six actual receiving histories. The [annual pressure test](windows.json) uses disposable responses. A separate [delayed page test](pages.json) added 5 ms per simulated page. Across 10,980 records, a rebuild took 3.352 s serially and 1.816 s with three pages in flight, a 45.8% reduction in that fixture. Both made 549 page and ten role calls. A moved main on page 549 stopped the pass, retaining 530 verified gates. The recovery still refreshed all 10,980 mutable records, repeated 26 deep checks and reused 10,954.

The following fresh runs used three-page windows with no injected delay. Timings in seconds include contention with other validation processes on a four-core quota. Each row covers a separate full registry run. Compare decisions and costs across runs. Scheduling noise and client count both affect elapsed times.

| Clients | Cold | Append | Warm full | Correction | Revoked | Recovery | Rebuild | Claims | Peak KiB | Duplicate refusals |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 0.794 | 0.783 | 0.567 | 0.808 | 0.015 | 0.946 | 0.940 | 31.595 | 55,528 | 10,592 |
| 24 | 0.833 | 0.719 | 0.812 | 0.780 | 0.010 | 1.059 | 0.908 | 51.530 | 56,868 | 14,800 |
| 30 | 0.688 | 0.662 | 0.550 | 0.686 | 0.008 | 0.839 | 0.913 | 109.305 | 57,896 | 5,512 |
| 50 | 1.628 | 0.843 | 4.199 | 1.578 | 0.010 | 1.069 | 1.689 | 83.678 | 58,936 | 16,152 |

Every workload retained all 38,586 edges, denied every early gate and admitted each ID once in its isolated claim store. The append checked five IDs. The correction at 334B checked 5,490. A revoked review on PR two aborted the first window after three page requests and invalidated all 532 gates. This is one extra request on that failure path versus the original two-page read. Full fresh passes still cost 549 pages plus 7, 8, 10 or 20 current permission checks. No provider call savings arise from concurrent reads. The `conditional_demand` fields preserve the original accelerated service scenario. See COSTS.md for the original service assumptions.

The [two adapter runs](receiving-adapters.json) used the original control and the #236 plus #235 tree as adapter inputs. Their ownership pin identifies the unchanged claim manager. Their older isolated CAD and research fixtures are separate from the [current specialist comparison](../combined/README.md). Both passed the same four numerical or state checks and refusal controls, rebuilt 42 history rows and exposed 70.001 in simulation only. No real reviews or qualifications are implied.

```sh
s=docs/reports/ops-planning-2027/scaling
python3 -B "$s/test_compare.py"
python3 -B "$s/pages.py" --check
for clients in 20 24 30 50; do python3 -B "$s/bench.py" "$clients" --pages 3; done
```

## Earlier serialized measurements

## Reuse boundary

[Operator](../../../../scripts/annual_runtime.py) · [Index](../../../../scripts/annual_index.py) · [Denial tests](../../../../scripts/test_annual_index.py) · [Disposable Git replay](git-replay.json)

1. Re-establish protected main, migration, qualification, ownership and open PRs on every resolution. Read first-parent history and each original gate bundle at its immutable receiving commit with Git batch access. Reject duplicate PR numbers and unexpected bases. Check the activated issue digest and the generated checklist before showing the next group.
2. Read current GitHub evidence for every past PR. Check the repository, task, head, branch, review bodies, decisions, threads, CI contexts, workflow identity, merge and main. Query each potential approver's current permission once per observation. A missing branch requires a historical closed or merged PR with retained proof. Missing evidence, truncation, a second open submission or a moved ref blocks issue. Recheck live PR inventory, ownership, main and protection.
3. The local SQLite index serializes observations with an immediate transaction and full synchronization. A keyed chain binds earlier verified gates to content digests for their receiving SHA, control tree, inputs, ownership and mutable GitHub proof. Only identical, authenticated inputs skip the costly ancestry, report, integration and receiving checks. All later sets consume the previous B, so a change at any gate forces replay of its entire suffix. A denial discards unproved entries. Restoring an old review requires new validation. The retained lineage separately rejects truncation and rewrites.
4. The append-only event log records UTC, receiving revision, statistics and changed digests. Reviewer bodies and claim credentials stay out of the cache. A trusted private control checkout is essential. Someone controlling both local database and key could alter it. Never treat a copied cache as evidence.

Unchanged Git object IDs prove immutable content. Conditional HTTP requests only establish whether one representation changed. A PR ETag or update timestamp cannot attest to reviewer permissions, reruns, unresolved threads or changed ownership. There is no time-based reuse of mutable evidence. GitHub offers no atomic snapshot across these pages. A concurrent review change after a page was read can still require a new pass. Stop on drift, repeat protected checks at action time and withhold scale-up until the measured observation window is safe. A separately reconciled event stream could eventually reduce reads. Missing or delayed events would require reinspection.

## Measured workloads

[Benchmark](bench.py) · [Forecast](comparison.json) · [Checks](compare.py) · [Earlier service model](../scheduling/README.md)

The [live sample](probe.json) queried PRs 214–233 in one GraphQL call. It took 4.5544 s and returned 126,756 bytes at one point. A prior 64-PR query returned HTTP 504. The tested width is 20. A single sample cannot determine sustained rates, billing or provider limits.

Each cohort ran in a separate process on this Linux cloud worker with Python 3.12. The local graph used all 10,980 real IDs and 38,586 dependencies. GitHub payloads, reviews and checks were fixtures. The individual-read comparison made 10,980 simulated requests and 10,980 permission lookups. The batched path made 549 requests plus 7, 8, 10 or 20 permission lookups per complete observation. In this local fixture hashing and disk writes can cost more time than a trivial in-memory individual lookup. Compare the separate Git rehearsal for deep verification costs.

The [disposable Git rehearsal](git-replay.json) measured actual repository checks with simulated GitHub responses. After 68B the exhaustive, first indexed, warm and independent rebuild times were 2.2635, 2.3152, 0.0408 and 2.2855 seconds respectively. After 69B the same operations took 3.9367, 2.0984, 0.0305 and 3.8191 seconds. The second append checked 21 new records and reused 21. Neither trial establishes WAN timing or earns engineering credit.

A [second isolated run](transfer.json) kept the former session and its credential in memory, transferred the original branch and attempted to submit the new tested commit as the former owner. Both attempts failed as stale before any receipt was created. The replacement then stamped the exact revision. At 42 records this repetition took 4.3777 seconds exhaustive, 0.0288 warm and 4.504 to rebuild. Its 47.335-second restart includes forced failures, repeated replays and recovery. No credentials were logged. Both transport trials use the earlier product and research controls. For the separate latest owner comparison see [combined](../combined/README.md).

Each cold pass started from 10,975 IDs. The append admitted only the four final monthly checks and their gate, the last five IDs. A full warm pass read all fresh witnesses and skipped 10,980 deep checks. A dependency change at 334B replayed 5,490 records. Revocation on the second PR stopped at 68B and invalidated all 532 batches. Recovery and an independent rebuild each verified 10,980. Times are seconds. Memory is the peak Linux process RSS including claim tests.

| Clients | Individual | Cold | Append | Full warm | Changed | Denied | Recovery | Rebuild | Peak KiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [20](20.json) | .265 | .594 | .575 | .625 | .667 | .008 | .583 | .624 | 55,464 |
| [24](24.json) | .240 | .307 | .290 | .286 | .336 | .006 | .342 | .334 | 56,544 |
| [30](30.json) | .266 | .425 | .294 | .297 | .339 | .005 | .360 | .523 | 57,704 |
| [50](50.json) | .237 | .343 | .284 | .295 | .339 | .005 | .320 | .365 | 59,376 |

A separate contention phase released every client thread at a barrier in each wave. Excess clients competed for the same assignment. The reviewed claim manager used the actual scopes in an isolated per-group MemoryStore. Each early gate was refused. Each B then ran alone after worker release. All 10,448 workers and 532 gates obtained exactly one successful claim apiece. These tests exclude WAN races and remote ledger writes. See also the [earlier Git-store trials](../ownership.jsonl).

| Clients | Peak writers | Worker attempts | Duplicate refusals | Early gates refused | Claim phase s |
|---:|---:|---:|---:|---:|---:|
| 20 | 13 | 21,040 | 10,592 | 1,052 | 22.01 |
| 24 | 16 | 25,248 | 14,800 | 1,052 | 24.01 |
| 30 | 20 | 15,960 | 5,512 | 532 | 27.83 |
| 50 | 20 | 26,600 | 16,152 | 532 | 37.73 |

A [full-size ledger round trip](storage.json) retained all 10,980 simulated receipts in 4,391,522 bytes against an 8,388,608-byte limit. The 0.6158 s measurement excludes legacy records, active claims, journal and network. Check actual encoded size before admission. Preserve all receipts and request a reviewed capacity change if needed.

## Projected throughput

For a group of W workers with P historical records, the prior floor was P × (W + 2) individual inspections. The two additional passes cover B launch and finish. Add a final observation of all IDs. The same 63,095,400 mutable rows remain visible. Fetching them in groups of 20 requires 3,160,215 HTTP requests. The table adds one permission lookup per distinct reviewer per nonempty observation. Both history comparisons exclude active-set checks, owner migration, extra dashboards, network failures and exceptional review paths. One uninterrupted index with stable evidence needs only 10,980 deep validations. Independent checkouts, changed evidence and rebuilds add cost.

The forecast keeps the illustrative 4,000-request weekly allowance, eight runners, one active set and independent review. It prices modeled service calls, worker retries and two additional history passes per failed combined attempt. The prior inspection floor stopped every team at 160 core completions. The first new forecast excludes network time. The next two add 4.5544 s per serialized page, before any permission latency. Faster service assumes 25% shorter implementation for phases 1–9 and integration in those phases, 30-minute worker CI and five-minute administration. Only workers behind complete B gates count.

| Available | History calls before retries | Reduction | Original service | Original with latency | Faster with latency | Peak total calls/week at target with retries |
|---:|---:|---:|---:|---:|---:|---:|
| 20 | 3,240,652 | 94.86% | 1,280 | 1,260 | 1,400 | 142,162 |
| 24 | 3,252,143 | 94.85% | 1,300 | 1,280 | 1,400 | 142,409 |
| 30 | 3,275,125 | 94.81% | 1,340 | 1,320 | 1,420 | 142,903 |
| 50 | 3,390,035 | 94.63% | 1,320 | 1,300 | 1,380 | 145,373 |

The faster full-year scenario requires 6,563.5 runner hours, 18,075 review hours, 142 owner hours and 314,550 service requests. Peak weekly service demand reaches 129.75 runner hours, 355.5 review hours, 3.5 owner hours and 186 GB scratch. Including modeled retries and service, total requests reach 3,863,825–4,027,430. At the sampled latency, history pages would take 3,998.02 serialized hours before retries, including 156.13 hours in week 52. With retries, page time reaches 4,378.78 hours annually. More authors alone cannot overcome this barrier.

Before committing to the calendar, measure account limits, reviewer mix, ledger growth, read latency, protection checks, recovery and elapsed engineering hours over four accepted weeks. Price actual quotas separately for GraphQL points, HTTP requests, provider sessions, CI and retained storage. Reduce serial work and secure sufficient independent reviewers, runner hours, devices and owner time while preserving every safeguard. Keep all unfinished IDs.

## Reproduction and recovery

Use Python 3.12 in a full-history checkout with the pinned objects from [operations](../OPERATIONS.md). Keep new measurements separate from the captured results. Only the last command contacts GitHub.

```sh
r=docs/reports/ops-planning-2027/scaling
python3 -B -m unittest scripts.test_annual_index scripts.test_annual_runtime
python3 -B "$r/compare.py" --check
python3 -B "$r/test_compare.py"
python3 -B "$r/compare.py" --receipt-size
for n in 20 24 30 50; do python3 -B "$r/bench.py" "$n"; done
python3 -B "$r/probe.py"
```

Only a separately authorized, protected control deployment can build a live index. Run `python3 -B scripts/plan.py --annual operate --live --rebuild-index` to ignore positive cache hits and repeat every deep verification. Use `python3 -B scripts/plan.py --annual operate --index-audit` for recent diagnostic events only. Neither command launches work. A refusal before index entry belongs in the control log. For corruption, key loss or suspected tampering, stop issue, preserve the private `annual-verification` directory under the control Git directory and reconstruct in a new trusted full clone. Reconcile the protected lineage, ledger, reviews and exact receiving SHA before resuming the same unfinished branch. Do not restore a prior cursor to clear a denial.
