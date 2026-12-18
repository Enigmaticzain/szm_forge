# Plan 7.002 — Measure the free offline desktop profile

**Scope delivered:** `scripts/smoke_desktop_linux.sh`,
`.github/workflows/full-build-release.yml`, `scripts/forge_dev.py`,
`docs/engineering/RESOURCE_BUDGET.md`. Out-of-scope proposals live in this
directory as diffs and are not applied.

## What runs

`scripts/smoke_desktop_linux.sh` is the repeatable CPU-first benchmark. It
re-execs itself into a network namespace with only loopback before anything
starts, so the application, the Playwright probe and every check run with
network access disabled (`external interfaces: []`, gate-enforced). On CI the
"Full App Build & Release" workflow runs it twice — against the built binary
and against the packaged AppImage — with a clean profile, a background
`/proc` sampler (RSS/VmHWM/CPU ticks), plate and repeated-mounting workloads,
an optional-engine-unavailable check (HTTP 503), a cancellation-latency
measurement, a Playwright cold/reopen/fixture probe with a bounded trace, and
the existing offline end-to-end suite. Results merge into `bench.json`,
enforced against thresholds (`--enforce`), uploaded as the
`szm-forge-resource-bench` artifact, and summarised in the
"SZM resource bench" Checks annotation (readable through the Checks API).

`scripts/forge_dev.py` gained a `bench` profile (`forge_dev check bench`,
`forge_dev doctor` machine block) so a developer can prepare and inspect the
same environment locally.

## Evidence

- **Measured table, machine, fixture, commands, tolerances, budgets,
  failing control and limits:** `docs/engineering/RESOURCE_BUDGET.md`
  → "Measured baseline (plan 7.002)".
- **Reference runs (all green):** `50040607533` (@ `5542be872`, first fully
  green pipeline), `50043077629` (@ `7bb449d00`, summary annotation),
  `50046299534` (@ `3f5a843fa`, tightened budgets enforced),
  `50049148363` (@ `c7b17a0d4`, VmHWM gate).
- **Deliberate failing control:** the CI step "Benchmark regression gate
  control (deliberate failure required)" runs the gate with
  `SZM_SMOKE_BENCH_MAX_COLD_MS=1` and fails if it ever passes; the same
  control is reproducible locally (see the budget doc).
- The AppImage smoke's `bench.json` overwrites the binary smoke's output in
  the shared bench directory; packaged numbers are the authoritative
  profile.

## Key observed values (packaged AppImage, offline, clean profile)

Cold774–783 ms (median780), warm261–529 ms, UI cold navigation≈3.5 s, UI
reopen≈3.1–3.2 s, app main-process VmHWM18.3 MB against the512 MB budget
(binary smoke observed206 MB sampled on a loaded runner), process-tree
peak≈2.1 GB (including ~0.7 GB Playwright browser tooling), idle frames
locked at60 Hz, scene frames p9566.8–116.6 ms across two CI CPU classes on
software GL (llvmpipe, no GPU), plate solve+extrude≈2.8 ms (volume within
±1%),8-mount pattern≈5–8 ms (volumes within ±1.5%), cancellation latency
≈54–57 ms, optional FEA engine answers HTTP503 while core editing stays
usable, fixture auto-persist (1014 B UI snapshot,32 B native payloads) and
restore verified. External network bytes:0 (netns with only loopback).

## Out-of-scope proposals (not applied)

- `reuse_packaging_proposed.diff` — proposed `docs/engineering/REUSE.md`
  change: record the `linuxdeploy` tool actually used by CI packaging
  (source line, git blob and MIT terms verified at review time) and note the
  deviation from the pinned `appimagetool` entry. Applies cleanly with
  `git apply`.

## Known limits

- Shared-runner variance: cold start observed774–4393 ms; budgets are
  regression tripwires sized ≈3× worst observed, not latency promises.
- No GPU on the reference machine; frame numbers describe software
  rendering and no GPU acceleration is claimed.
- The pattern workload is loopback-HTTP-dominated (circle extrudes are
  sub-millisecond); its budget guards order-of-magnitude regressions.
- Artifact downloads are not reachable from every environment, hence the
  summary annotation channel; full `bench.json` stays in the CI artifact.
