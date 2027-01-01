# SZM Forge Resource Budget

**Status:** Measurement and budget policy; the offline desktop profile budgets are confirmed by CI reference runs (plan 7.002, see *Measured baseline*). · **Note:** the i5-4210U hardware claims below come from the supplied assessment and must be reconfirmed before numeric release limits for that machine are frozen.

## Goals

- Keep core local project editing responsive on modest systems.
- Make expensive solvers, AI inference, large assets and cloud compute optional and on demand.
- Preserve numerical quality: reduce workload or report unsupported/resource limits; never quietly lower fidelity and present the result as equivalent.
- Measure actual process and whole-system resource use before publishing hard absolute budgets.

## Supported profiles

| Profile | Purpose | Default policy |
|---|---|---|
| Lightweight local | Project editing, basic CAD, small deterministic calculations | No heavyweight solver/model downloads at startup; bounded worker pool; graceful optional capability detection |
| Standard engineering | Typical CAD/assembly and selected verified solvers | Explicit per-job memory/CPU estimate; progress and cancellation |
| Heavy/remote optional | Large FEA/CFD, large local inference, distributed jobs | User opt-in; quota/cost/disk/network preview; reproducible environment |

The reported baseline (Intel Core i5-4210U, 12 GB RAM, Intel HD Graphics 4400, Ubuntu Linux) is a test-profile candidate, not independently confirmed current hardware.

## Measurement protocol

For each profile, measure cold/warm startup, idle resident memory, project-open memory, viewport frame time, peak memory during representative CAD and solver jobs, CPU worker count, disk/network footprint, cancellation latency and thermal behavior. Record OS, compiler/runtime, dependency/model versions and project fixture. Repeat across clean runs and report median plus worst observed value.

Establish a baseline before freezing numeric absolute limits. Keep measurements in CI artifacts or a benchmark report; do not infer resource cost from dependency size alone.

## Measured baseline (plan 7.002, offline desktop profile)

The repeatable benchmark is `scripts/smoke_desktop_linux.sh` (CPU-first,
Playwright probe, `/proc` sampler). It re-execs itself into a network
namespace with only loopback before anything runs, so the application, the
browser probe and every check execute with network access disabled. On CI
(`.github/workflows/full-build-release.yml`, steps "Smoke launch the full
desktop application" and "Smoke launch packaged AppImage") it runs against
the built binary and the packaged AppImage with a clean profile; the
resulting `bench.json` is uploaded as the `szm-forge-resource-bench`
artifact and summarised as the "SZM resource bench" Checks annotation.

**Reference machine (CI GitHub-hosted runner pool):**4 logical cores,
~15.5 GB RAM, Ubuntu 24.04.5 LTS, Mesa llvmpipe (software OpenGL4.5 — no
GPU), Node v22. The pool serves at least two CPU classes — run8 ran on an
Intel Xeon 6975P-C, run9 on an AMD EPYC 9V74 — and frame timings below
span both. **Artifact:** `SZM_Forge-x86_64.AppImage`,76.2 MB, sha256
`580ff2026859…` (run8) / `498bc709669c…` (run9); per-run digest recorded in
`bench.json → artifact`. **Revisions:** runs at `7bb449d00` (7),
`3f5a843fa` (8, first run under the tightened budgets), `c7b17a0d4` (9,
first run gating on VmHWM).

### Observed values (packaged AppImage, offline, clean profile)

| Metric | Run7 | Run8 | Run9 | Enforced budget |
|---|---:|---:|---:|---:|
| Cold API ready |780 ms |774 ms |783 ms | ≤12000 ms |
| Warm API ready |267 ms |261 ms |529 ms | ≤5000 ms |
| Shutdown cold / warm |2 /8 ms |5 /8 ms |4 /3 ms | recorded |
| Warm project read-back |12 ms |6 ms |11 ms | recorded |
| UI cold navigation to interactive |3501 ms |3479 ms |3598 ms | recorded |
| UI project reopen |3103 ms |3114 ms |3225 ms | recorded |
| App main-process peak (sampled) |20.5 MB |18.5 MB |18.3 MB | see VmHWM |
| App main-process VmHWM (gated) | — | — |18.3 MB | ≤512 MB |
| Whole process-tree peak |2191.2 MB |2143.6 MB |2149.0 MB | recorded |
| Browser peak (Playwright tooling) |664.7 MB |695.1 MB |668.6 MB | recorded |
| App CPU time |0.23 s |0.36 s |0.45 s | recorded |
| Idle frames p50 / p95 |16.7 /16.8 ms |16.7 /16.8 ms |16.7 /16.8 ms | p95 ≤180 ms |
| Scene frames p50 / p95 |66.6 /66.8 ms |66.7 /83.4 ms |83.4 /116.6 ms | p95 ≤180 ms |
| Plate (200×100×5 mm) solve+extrude |2.65 ms |2.81 ms |2.82 ms | recorded, volume ±1% |
| Repeated mounting pattern (8 mounts) |7.76 ms |5.04 ms |5.93 ms | ≤1000 ms, volume ±1.5% |
| Cancellation latency (submit→cancelled) |57.04 ms |54.42 ms |54.18 ms | ≤500 ms |
| Optional FEA engine unavailable |HTTP503 |HTTP503 |HTTP503 | must be503 |
| Native fixture payloads (`project_new`/`project_load`) | — | — |32 /14 B | recorded (sizes+sha256) |
| UI fixture auto-persist snapshot | — |1014 B |1014 B | recorded |
| Fixture restored after reopen |yes |yes |yes | must be yes |
| Network |netns, no external ifaces |netns, no external ifaces |netns, no external ifaces | required |

Across the three packaged runs the median cold start is780 ms (worst783 ms)
and the median warm start267 ms (worst529 ms). The binary (non-AppImage)
smoke on a loaded runner observed cold4393 ms and sampled peak206 MB; that
runner class also produced the worst scene p95 in the binary path. Budgets
keep roughly3× headroom over the worst observed cold start. Idle frames sit
at the60 Hz vsync interval on every run; scene frames are llvmpipe software
rendering (no GPU), p95 spread66.8–116.6 ms across the two CPU classes —
which is why no GPU acceleration is claimed and the frame budget is a
tripwire, not a latency promise.

### Budget-derived defaults (display detail / thread mode)

- **Default display detail stays at the shipped default.** Idle rendering is
  vsync-locked (16.8 ms p95) and the scene view runs p9567–117 ms on the
  software-GL reference profile — the default detail is already the
  interactive ceiling for that machine; raising the default detail would
  push scene frames past the180 ms budget where users can least afford it.
  On GPU-equipped machines the same default is strictly cheaper.
- **A detailed thread mode is opt-in only.** The scheduler already runs
  `hardware_concurrency − 1` workers by default (3 workers observed on the
 4-core reference), the app's own VmHWM is18.3 MB, and the whole session
  tree peaks ≈2.1 GB (webview + tooling). Extra parallel detail or render
  workers would compete for the same cores that deliver ~9–15 fps scene
  frames — measurable cost, no measurable benefit on the reference profile.
  Any detailed mode must declare its added workers and memory per the
  guardrails below and remain behind explicit opt-in.

### Fixtures and workload

- **Plate:** rectangle sketch0.2×0.1 m with4 line entities and4
  coincident constraints, extruded0.005 m; volume must stay within1% of
  `1e-4 m³` or the run fails.
- **Repeated mounting pattern:**8 circle mounts (r=4 mm, h=5 mm) at a
 4×2 grid pitch, each solved and extruded through `/api/sketch/solve` and
  `/api/sketch/extrude`; every volume must stay within1.5% of
  `π r² h`. Median/max per-extrude cost is recorded (`pattern.json` in the
  bench artifact).
- **Cancellation.** The original baseline used a 900 ms simulated job.
  The isolated smoke now opts into one finite structural load sweep per process
  through `POST /api/simulation/submit`. It checks that unconfigured stress
  submission returns HTTP 503 and that the sweep has made progress after 250 ms.
  The 500 ms limit runs from cancel until the worker acknowledges `cancelled`
  with zero progress. Check again after one second. Record the workload alongside
  the measurement so results from different workloads remain distinguishable.
- **Unavailable optional engine:** `POST /api/simulation/fea/run` must
  answer HTTP503 (no CalculiX bridge/solver present) while all core editing
  checks keep passing.
- **UI fixture:** spawn a Block through the creation-module flow, wait out
  the400 ms persist debounce, capture `localStorage` key
  `szm_forge_project_v1` (size/sha256 in `bench.json → fixture.ui_snapshot`),
  reload, and require the restored part. Native API fixtures
  (`project_new`, `project_furniture`, `project_load` payloads with sizes and
  sha256) are recorded under `bench.json → fixture.project`.

### Reproduce and control

```sh
# CI: push the branch; "Full App Build & Release" runs both smoke steps.
# Local (needs sudo -n -E unshare or unshare -Urn, xvfb-run, node, npx, network only for the pre-install):
SZM_SMOKE_BENCH_OUT=/tmp/szm-bench \
  bash scripts/smoke_desktop_linux.sh dist/SZM_Forge-x86_64.AppImage
bash scripts/smoke_desktop_linux.sh --bench-gate /tmp/szm-bench/bench.json   # exit0 when within budget
# Deliberate failing control (must exit1 — proves the gate enforces):
SZM_SMOKE_BENCH_MAX_COLD_MS=1 \
  bash scripts/smoke_desktop_linux.sh --bench-gate /tmp/szm-bench/bench.json
```

CI runs the same failing control as the step "Benchmark regression gate
control (deliberate failure required)". Threshold overrides:
`SZM_SMOKE_BENCH_MAX_COLD_MS`, `_WARM_MS`, `_APP_PEAK_MB`, `_FRAME_P95_MS`,
`_CANCEL_MS`, `_PATTERN_TOTAL_MS`.

**CI cost:** the binary smoke step took71 s and the AppImage smoke59 s of
wall time on the reference runs (gate control, summary and upload ≈1 s
together); the browser pre-install is a no-op once cached.

### Limits of these numbers

- Shared-runner variance is real: cold start ranged774–4393 ms between runs;
  treat budgets as regression tripwires, not latency promises.
- Process-tree peak includes the Playwright browser (tooling, ~0.7 GB), Xvfb
  and the app's WebKit webview child processes; only the app main process is
  gated (kernel VmHWM — sampling alone can miss the startup transient).
- The pattern workload is dominated by loopback HTTP round-trips; circle
  extrudes are sub-millisecond, so the1000 ms budget guards against
  regressions of orders of magnitude, not against gradual drift.
- AppImage packaging in CI uses **linuxdeploy**, while
  `docs/engineering/REUSE.md` pins `appimagetool.c::main` (`11d54c9a`, MIT)
  — a proposed REUSE update is filed as a diff under
  `docs/reports/7.002/`. The Playwright cold-start trace uses
  `tracing.ts::start` (`bc164873`, Apache-2.0), cited only.
- The AppImage smoke overwrites the binary smoke's bench outputs (shared
  directory); the packaged numbers above are the authoritative profile.

## Initial guardrails (proposed, require benchmark confirmation)

- Reserve at least 30% of physical RAM for OS/other processes by default; refuse or warn before a job if its estimated peak would consume that reserve.
- Lightweight-mode background concurrency defaults to at most two CPU workers and can be lowered; use the same validated algorithm and tolerance, not a lower-quality shortcut.
- Heavy jobs declare estimated RAM, CPU threads, scratch disk and expected output before launch; allow cancel and clean job-scoped temporary output.
- Never download models, large asset collections, solver binaries or training datasets automatically at app startup.
- Check free disk before creating meshes, solver scratch, package caches or exports; explain required/estimated space.
- Detect GPU/render capability and fall back only to a supported display path. Do not claim GPU acceleration when unavailable.
- On the reported Intel integrated GPU profile, treat large local AI inference and high-fidelity rendering as optional until measured.

These thresholds are guardrails for controlled testing, not final product guarantees. A performance failure must be visible and registered; do not silently change solver fidelity.

## Dependency policy

For each new dependency, record capability served, alternative reuse in repository, exact version, platform support, license and notices, transitive size, cold-start/runtime memory, network needs, maintenance/security state and removal/upgrade plan. Keep optional backends off the default path when their cost is not needed.

Use lockfiles and reproducible installation where practical. Do not vendor generated build output or model weights into the repository without explicit approval, provenance and licensing review.

## Release checks

- Lightweight profile opens/saves the gearbox fixture without optional solver/model downloads.
- Capability check accurately describes missing engines and estimates resource needs.
- Out-of-memory, low-disk and cancellation scenarios fail clearly without corrupting projects.
- Profile measurements and thresholds are documented and revalidated when a major dependency or solver changes.
