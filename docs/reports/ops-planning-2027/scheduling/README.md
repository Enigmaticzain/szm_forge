# One active set with streaming review and repair

**Recover blocked 13B and preserve the Set 11 evidence. Annual production throughput remains unmeasured and activation is disabled.** Use the [annual operator guide](../../../../agent_plans/annual/guide.md). The [queue function](../../../../scripts/annual_schedule.py) only orders work the resolver has already classified. It cannot establish the bridge, a claim, an independent decision or completion.

## Grouping decision

[The complete mapping](map.csv) ties every stable ID to its former and current execution set, topological level, direct inputs, integrator and shared reservations. Join on `id` to the [registry](../../../../agent_plans/annual/registry.jsonl) for write paths, research, devices and hours. The compiler checks the source graph against the canonical annual plan. The scheduler independently computes each level as one plus the maximum predecessor level from 57B.001. It rejects a forward, unknown or missing predecessor, an incomplete B matrix, overlapping worker paths including case and ancestry conflicts, and unrepresented product paths.

* The 38,586 edges give 520 groups of 20 core assignments and 12 groups of four monthly checks. Every group feeds its own B and every following worker reads that B. This keeps 10,400 core assignments, 48 release checks and 532 integrations across 1,064 sets. No staffing increase can make a 21st worker ready at those boundaries.
* Joining consecutive groups would require issuing against an unavailable revision. For example, 69.001 requires both 68B.001 and 68.001 and writes the same W01-01 feature roots. Even the report-only independent replay has a product dependency. The map therefore preserves each existing set. The change is how work moves inside it.
* Combine repeated registration, fixture setup and compilation where inputs match. The B owner reconciles the shared proposals once per candidate. The map lists 463 owner reservations across 459 groups, covering 37 distinct paths. Keep paired cases' distinct assertions, independent review, combined checks and a fresh receiving check. Hold an apparently redundant product delta for a reviewed replacement under the same ID. Path checks cannot establish semantic independence, rights or equipment availability.

## Queue and recovery

The resource-sharing review identified separate author, specialist and CI limits. Reserve about one third of the available team for independent reviews, cap both pools at 20 and admit at most 24 active people. Never use the same author for independent review. Check prior authorship on phase-ten and release work. The standing pool sizes assume qualified substitutes. Reserve physical devices separately.

1. Read the protected board after each event. Existing writers keep their slots. `write` admits repairs first, then the longest eligible work, breaking ties by ID. `repair` also lists deferred repairs, so use only `write` for starts. Unknown or missing evidence stays on hold.
2. `verify` prioritizes up to eight waiting CI submissions. `review` routes tested candidates to free independent specialists. `queued` shows deferred work. These are recommendations from a snapshot. They neither provision runners nor reserve reviewer identities. Confirm current capacity and protected claims before acting.
3. Recheck after a failed test or review. Preserve the head and reproducer, repair on the original ID, invalidate stale results and repeat dependent checks. After interruption, reconstruct queues from the current ownership, PR, CI and return evidence. Only immutable reservation comparisons are memoized in-process. Recheck live state even after a cache hit.
4. Wait for all worker acceptances before B. Require reviewed exact heads on one combined candidate and replay every row. Validate receiving history and checks before the next group. If any reviewed bytes or required results change, resume that same gate. See the [integration procedure](../../../../agent_plans/annual/integration.txt).

## Conditional capacity

[Event simulation](model.py) · [Results](model.json) · [Earlier model and actual CI records](../OPERATING.md)

Modeled unique core completions through the last verified B, assuming an accepted bridge. The comparison retains the prior combined scenario's 42 staffed hours per week, 10% contingency, eight runners, 30-minute worker CI and 45-minute combined and main checks, 90-minute independent reviews, five-minute administration, owner decisions and 25% reductions to phase 1–9 work and integration. Those reductions remain hypotheses. The original 2,176 integration hours alone nearly consume 52 × 42 hours before any implementation, review or rework.

| Available | Authors / reviewers | Previous combined | Pool change alone | Immediate repair | Last gate | Finished cases | Original service durations |
|---:|---:|---:|---:|---:|---|---:|---:|
| 20 | 13 / 7 | 1,560 | 1,680 | 1,700 | 154B | 160 | 1,380 |
| 24 | 16 / 8 | 1,560 | 1,680 | 1,800 | 159B | 180 | 1,480 |
| 30 | 20 / 10 | 1,840 | 1,840 | 1,880 | 163B | 180 | 1,560 |
| 50 | 20 / 20 | 1,940 | 1,940 | 1,960 | 167B | 180 | 1,600 |

Each row reaches two release gates. The last column restores full registry hours, 45-minute worker CI and 15-minute administration with the new routing. Use this conservative comparison for staffing until measured pilot service times are available. No 42-hour scenario supports a commitment to 10,400.

The event queue immediately returns every tenth worker from its first failed review for full rework, CI and review. Timing uses earliest waiting tests and reviews first. The live board lacks queue timestamps and uses duration and ID for ties within each snapshot. Every twentieth B repeats integration, checks and independent review. Each successful B pays for a new main check. Adjusting which worker fails across all ten offsets gives 1,680–1,800 / 1,760–1,860 / 1,860–1,900 / 1,960–1,980 completions respectively. This range tests ordering sensitivity.

| Available | Worker / B retries | CI / review wait in task-hours | Runner hours | Review hours | Integration work including retries, h | Owner hours | GitHub requests |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 170 / 4 | 212.5 / 552.5 | 1,072.5 | 2,953.5 | 293 | 23.25 | 51,400 |
| 24 | 180 / 4 | 360 / 720 | 1,135 | 3,126 | 309 | 24.5 | 54,400 |
| 30 | 188 / 4 | 752 / 846 | 1,185 | 3,264 | 321 | 25.5 | 56,800 |
| 50 | 196 / 5 | 784 / 0 | 1,235.75 | 3,403.5 | 336 | 26.5 | 59,225 |

Wait hours sum concurrent queues. Do not add those hours to elapsed time. At 20 agents the completed prefix also consumes 570.5 hours for successful gates plus 23.33 for failed combined attempts, already including the 293 active integration hours. The [10B history](../../10B.001/progress.md) records 3,904 actual runner seconds including 1,936 on two failed builds. The prior observed PR-head proxy of about 40 runner minutes yields 1,680 / 1,780 / 1,860 / 1,940 here. Real integration labor and provider waits remain unknown.

The simulation reserves 120 runner hours, 4,000 GitHub requests and 120 GB scratch per week. Each CI service consumes 25 requests and 0.75 GB. Whole-group admission can waste the rest of a week. Continuous staffing at unchanged quotas stops all four teams at 6,240. An extra 15-minute hosted wait per combined attempt and receiving check reduces the 42-hour results to 1,660 / 1,740 / 1,820 / 1,920. A separate hypothetical limit of 60 agent sessions per week, counting one author and one reviewer per attempt, limits each to 1,040. Actual provider sessions, shared account limits, token demand, hourly API rates and billing require owner verification. A subscription gives no assured concurrency.

## What the live resolver would cost

The estimates above assume the 25 calls per service cover routine administration. They exclude repeated historical checks. The current protected dispatcher rereads every prior PR with `finish.inspect` and validates its CI, independent review, ownership and receiving product. This detects changed evidence across interruptions. It scales poorly. The `with_history_floor` scenario charges **only one extra request per past ID** for each launch and the authorization of the combined PR. For a group of 20 workers after eight such groups this adds 168 × 22 = 3,696 calls. Standard service under the modeled retries adds another 600. This exceeds the assumed 4,000 weekly limit even with an empty queue.

All four teams stop at 75B, **160 core workers**, under whole-group reservation. This is a scenario ceiling. Actual calls include collaborator checks, PR pagination, merged review and comparison requests, board refreshes, replacements and extra attempts. At full scale the lower bound alone sums to **63,095,400** inspections including one final verification. The modeled 4,000 is an assumed project allowance, not a statement of provider policy. Splitting calls over multiple weeks would change admission, with a corresponding delay. No production rate has been measured.

Before scaling, benchmark read-only batched queries and a protected, independently reviewed acceptance record keyed to exact trees and receipts. Require equivalent refusal of revoked, changed and incomplete evidence, rerun the two-set exercise with those mutations and measure actual provider points and latency. A local cache cannot declare approval. Maintain all reviews and the annual backlog if the measured rate remains below target.

## Local measurements

[Raw timings and digests](benchmark.json) · [Two-revision replay](preflight.json) · [Harness](benchmark.py)

Measured 24 December 2026 UTC on a shared x86-64 Linux host with Python 3.12.14 and Debian G++ 14.2.0. Each cell gives median / slowest elapsed seconds from three trials. Queue time here measures the cost of computing all 532 worker boards, excluding plan generation, GitHub calls and ownership. It does not measure agent service time. The queue tests used scheduler SHA-256 `afbdceb43453abed113072acce29e53ca1da167e59f77b26127ae2c0d8e8ef1a` and registry SHA-256 `419f6c9e2ad66bd53eaeb4c3f8b937b30d9e6fcdc91e35d7e1468a7ba8056f49`.

| Agents | Recompute reservations | Reuse exact reservation inputs |
|---:|---:|---:|
| 20 | 1.760 / 1.965 | 0.033 / 0.047 |
| 24 | 2.035 / 2.605 | 0.065 / 0.077 |
| 30 | 1.547 / 3.113 | 0.025 / 0.026 |
| 50 | 1.515 / 1.861 | 0.022 / 0.022 |

Reusing scope results produced identical boards. The cache is empty on every new process. A one-shot command pays the initial cost. Variations between team sizes include host contention.

The reconstruction check uses the existing world-frame bounds and Workshop rasterizer regressions at `534e4340d0a28c7eef06442cd15be605967133e0`. The harness exports only their six files into a read-only snapshot and runs each binary in a separate temporary directory. It preprocesses the real translation units on every invocation and keys binary reuse by compiler version and driver digest, platform, flags, environment and preprocessed bytes. The process-local cache holds 256,424 bytes at the end of each trial. Peak single-child RSS was 116,780 KiB. Test verdicts always require a fresh execution.

| Local two-target check | Elapsed seconds | Observed outcome |
|---|---:|---|
| Serial clean | 3.078 / 4.647 | Both passed |
| Parallel clean | 2.246 / 2.342 | Both passed, identical output |
| Warm with both binaries reused | 0.278 / 0.365 | Both passed, identical output |
| Changed header drops X translation | 1.527 / 2.240 | Bounds rebuilt and failed first with exit 1, incomplete matrix |
| Restored translation under a different expression | 2.448 / 2.505 | Bounds rebuilt, raster reused, both reran and passed |

The repair was slower than parallel clean. Prioritizing the affected target creates a serial wait. Keep the early failure signal, withhold any forecast credit for that timing. A first trial used only a comment to mark the restored header. Preprocessing stripped it and correctly reused the prior binary. The final control changes the compiled expression to force a distinct key.

For the actual comparison from `534e4340d` to `54048122d`, unclassified changed paths triggered the entire local matrix. Both binaries remained reusable and both tests passed in 0.235 seconds following a 2.650-second base run. No shared persistent build service, remote cache, full-release speedup or reduction in mandatory checks is inferred.

## Independent replay

Run from the repository root. The checks require Python 3.12. The optional native runs use a local Linux G++ toolchain with C++20, two build slots and trusted source revisions only. They compile and run the named tests, so inspect inputs before use. No paid provider or credential is required.

```sh
python3 -B scripts/annual_schedule.py --check
python3 -B -m unittest scripts.test_annual_schedule -v
python3 -B scripts/annual_schedule.py --map | diff -u docs/reports/ops-planning-2027/scheduling/map.csv -
python3 -B docs/reports/ops-planning-2027/scheduling/model.py --check
python3 -B docs/reports/ops-planning-2027/scheduling/benchmark.py --benchmark --revision 534e4340d0a28c7eef06442cd15be605967133e0
python3 -B docs/reports/ops-planning-2027/scheduling/benchmark.py --previous 534e4340d0a28c7eef06442cd15be605967133e0 --revision 54048122de270f55a80af9a928efa39cd05d481b
```

The last command demonstrates reusable verification across reviewed revisions. For a clean independent replay omit `--previous`. Require both targets, zero exits, matching output digests and the full required CI and product regressions on the combined and receiving builds. Review failures and unexpected cache hits before retrying. The local comparison cannot approve, merge or skip any required check.
