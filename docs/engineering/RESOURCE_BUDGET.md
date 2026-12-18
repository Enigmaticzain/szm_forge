# SZM Forge Resource Budget

**Status:** Proposed measurement and budget policy · **Note:** hardware claims below come from the supplied assessment and must be reconfirmed before numeric release limits are frozen.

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

## Benchmark command and receipt

The repeatable Set 7.002 desktop benchmark is exposed through the existing developer CLI:

```sh
python3 -B scripts/forge_dev.py check bench --run
```

Preview first by omitting `--run`. The command runs `scripts/smoke_desktop_linux.sh build-final/SZM_Forge`; it requires the built executable, `xvfb-run`, network namespace isolation and Playwright browser dependencies. It writes `bench.json` under `${SZM_SMOKE_BENCH_OUT:-${TMPDIR:-/tmp}/szm-forge-bench}`. Pass `SZM_SMOKE_BENCH_OUT=/path/to/output` to retain a specific receipt. The script, not the preview command, is authoritative for isolation, workload execution and thresholds; a failed prerequisite or skipped workload is not a passing benchmark. Keep application high-water RSS, process-tree peak and browser footprint separate in interpretation: the browser and WebKit child processes dominate the process-tree total.

The benchmark implementation is based on the reviewed Set 7.002 PR #82 source at `151e0e0905e7e99309cb17b0a0e778fe36b1d2bf`. It emits a machine-readable `bench.json`, verifies network isolation and fixture restoration, separates application RSS from process-tree and browser memory, and includes a standalone budget gate. On the final combined package, retain the exact package SHA, result JSON, isolation proof, restoration and failing-control output in the job report. The local execution environment must support network namespaces, a display, the built desktop binary and UI dependencies; if any prerequisite is unavailable, the run is blocked and must not be represented as a successful measurement.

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
