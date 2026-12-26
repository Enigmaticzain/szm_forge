# Lightweight assembly profile

[Observed medians and maxima](../../reports/ops-core-architecture-2027/benchmark.json) are from three separate Python processes per size on Debian 13 x86-64, EPYC 9V74 cloud CPU, four CPU quota and 32 GiB memory limit. The benchmark ran one worker at a time. Other development checks could run concurrently. It uses one shared assignment 005 definition, unit-tagged translations and a metadata-only V1 result. These are neither desktop CAD nor GPU measurements. The candidate i5-4210U, 12 GB and HD 4400 profile from RESOURCE_BUDGET.md remains unverified.

| Occurrences | Create ms | Rebuild ms | Move ms | Undo ms | Invalidate ms | Recompute ms | Peak MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 0.95 | 0.60 | 1.30 | 1.05 | 0.010 | 0.059 | 33.7 |
| 100 | 4.58 | 3.49 | 5.74 | 5.64 | 0.012 | 0.066 | 34.1 |
| 1,000 | 40.49 | 40.73 | 52.10 | 52.93 | 0.015 | 0.073 | 41.9 |
| 10,000 | 530.85 | 617.18 | 700.25 | 671.95 | 0.022 | 0.075 | 118.1 |
| 100,000 | 8433.26 | 9089.63 | 8909.48 | 9537.89 | 0.025 | 0.081 | 863.6 |

From the repository root run `.venv-cad/bin/python -m experimental.core_engineering.benchmark`. Append `1000` for one trial. The command fails on round-trip loss, wrong bounds, an affected sibling, incorrect invalidation or current mass after density drift. Timer is perf_counter_ns. Peak RSS covers the process including temporary copies. Rebuild starts after parsing. The isolated graph only invalidates one occurrence's bounds and inertia, then reads its bounds. A separate loop checks one CAD document's mass, independent of the assembly size. Lookup is a warmed dictionary operation amortized over 10,000 calls.

At 100,000 rows compact JSON was 16,815,656 bytes, serialization 112 ms, parse 207 ms, redo 8964 ms, index build 13.49 ms, linear scan 4.31 ms, indexed lookup about 47 ns and single-document validity 0.018 ms. The worst move was 9297 ms. The graph work alone cannot explain this delay. Project.commit clones state and the graph and validates the full envelope. Each undo entry retains a previous state. The measurements include three mutations, not an all-day history.

Use small projects for interactive experiments. Under a proposed 100 ms edit target, keep the current reference at or below 1,000 lightweight rows on this host pending profiling between sizes. Use larger cases offline. For adoption, compare immutable per-entity edits and bounded inverse deltas against this full-copy oracle. Maintain an ID index and reverse dependencies. Defer geometry loading, instance shared display meshes, use a spatial index for contacts, and progressively refine display level of detail. Keep view caches evictable and separate from solver meshes. Bound queue depth, history and memory before dispatch. Prioritize active edits over background analysis, support cancellation and require explicit consent for remote computation. Repeat with real mesh buffers and on named hardware before setting release limits.
