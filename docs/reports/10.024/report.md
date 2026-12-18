# 10.024 · Recover the resource benchmark and detect skipped workloads

- **Base:** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`
- **Branch:** `arena/60879978-szm-forge`
- **Changed:** `scripts/forge_dev.py`, `scripts/smoke_desktop_linux.sh`, `scripts/test_bench_profile.py`, `docs/engineering/RESOURCE_BUDGET.md`
- **Status:** benchmark implementation integrated and gate regression tests pass. Full desktop/package measurement is blocked by missing local build and network/display prerequisites; no fresh performance numbers are claimed.

## Reproduction and results

Before the fix, `forge_dev.py` had no `bench` profile and `smoke_desktop_linux.sh` only provided the older smoke path. This left the existing Set 7.002 measurement unavailable from the developer entry point, with no current-tree gate for missing frame metrics, skipped fixture restoration, a 1 ms cold budget or online execution.

I compared PR #82 at pinned head `151e0e0905e7e99309cb17b0a0e778fe36b1d2bf` against the working tree. The benchmark-only patch to `scripts/smoke_desktop_linux.sh` applied cleanly (`git apply --check`). Ported that implementation rather than copying a previous PR wholesale. It adds network-namespace execution, benchmark collection and JSON receipt, restoration/network gate checks, separated memory records, artifact SHA, and deliberate-gate support. `forge_dev.py` now registers the profile, reports an output path and prints read-only machine details in `doctor`.

Commands/results:

```text
python3 -B scripts/forge_dev.py check bench
  PASS (preview only; prints the actual benchmark invocation)

/tmp/bench-venv/bin/python -B -m pytest -q scripts/test_bench_profile.py
  8 passed in 0.21s

bash -n scripts/smoke_desktop_linux.sh
python3 -m py_compile scripts/forge_dev.py scripts/test_bench_profile.py
git diff --check
  PASS
```

The gate test suite exercises a complete receipt and verifies rejection of a missing frame p95, fixture restoration=false, a 1 ms cold limit, and disabled network isolation. No application launch was needed for these gate-only controls.

Full package benchmark was not runnable in this environment: `build-final/SZM_Forge` is absent; `xvfb-run` is absent; and `unshare --net true` fails `Operation not permitted`. Therefore cold/warm API, UI first-usable, frame p95, fixture restore, cancellation, memory and final-package SHA remain unmeasured here. The #82 CI values are cited as historical reference only and are not represented as a replay on this branch.

## Reuse, source decision and skill

Used `szm-feature-reconstruction`: traced developer CLI → `check` → `commands`, identified the missing execution path, compared the supplied #82 baseline to the current worktree, tested its patch applicability, then exercised the real benchmark receipt gate with independent synthetic controls. The review-changes graph tool was not installed; manual diff and risk-focused tests were used.

Reuse: PR #82 / `151e0e0905e7e99309cb17b0a0e778fe36b1d2bf`, specifically `scripts/smoke_desktop_linux.sh` benchmark helper and runner. The harness calls Playwright's public browser/tracing APIs; the named Playwright `tracing.start` source is Apache-2.0 and remains an API reference, not copied code. The cache `restoreImpl` reference is MIT but not required by this benchmark and was not reused. No added runtime dependencies.

## Handoff / remaining acceptance

Run on a clean machine with the release build, Xvfb/display, Playwright dependencies and network namespace capability. Then replay against the packaged artifact, not just `build-final/SZM_Forge`:

```sh
SZM_SMOKE_BENCH_OUT=/tmp/10.024-bench \
  python3 -B scripts/forge_dev.py check bench --run
bash scripts/smoke_desktop_linux.sh --bench-gate /tmp/10.024-bench/bench.json
```

Record artifact SHA, package identity, JSON, network interfaces, every workload assertion, exact output of negative controls, and independent repeat on the combined SHA. The numeric results in the PR #82 report remain hardware-dependent references; this work does not itself approve/release a package or accept its own work.
