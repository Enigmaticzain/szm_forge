# Plan 00 — Stabilize and Reconcile

**Priority:** P0 · **Status:** Proposed · **Scope:** protect current work, stop misleading engineering outputs, establish truthful CI and prove the real app can launch.

## Outcome

One reproducible baseline for the actual supported application entry point(s), with user work preserved, dependency provenance known, and CI failures neither hidden nor misclassified.

## Work packages

1. **Protect and inventory**
   - Record `git status`, current branch/commit, remotes, ignored/untracked state and any concurrent edits. If status scanning is slow, use scoped commands and do not assume clean state.
   - Inventory all application entry points, build presets/scripts, Python/Node services, test suites, generated outputs and dependency manifests.
   - Save the original failing build/test logs before changing code. Do not clean build products or touch old branches until their provenance and dependencies are understood.
   - Before any destructive cleanup or branch integration, create and verify a restorable backup/snapshot; record its location and what it includes. Prefer non-destructive quarantine over deletion.
   - Seed [FEATURE_REGISTRY.md](../FEATURE_REGISTRY.md) from source/config/tests; every entry starts as `unverified` unless its user-visible path and evidence are reproduced.
2. **Reconcile branch work safely**
   - Compare each candidate branch to the current integration base by file and commit, then review overlapping changes, tests, licenses and generated artifacts.
   - Identify independently useful commits; integrate via reviewed, small, reversible changes after a protected branch/worktree strategy is agreed.
   - Treat the submitted branch-count and “ahead/behind” figures as unverified. Do not cherry-pick based on counts or merge a divergent branch wholesale.
   - Produce a branch reconciliation table: candidate commit, files, test evidence, overlapping main changes, license/provenance, decision and follow-up. Never merge by file count alone.
3. **Make builds reproducible**
   - Select the supported host/build configurations (lightweight, full desktop, web, optional AI/service) and make each explicit.
   - Pin or constrain first-party dependencies; provide lockfiles where ecosystems support them; use deterministic CMake options and bounded parallelism for low-memory systems.
   - Make startup scripts report missing optional tools distinctly from required-service failures.
   - Record the exact command, compiler/runtime/dependency versions, exit code and relevant log excerpt for each baseline. Avoid full rebuilds until the narrow failure is diagnosed.
4. **Make CI truthful**
   - Remove test-failure masking only after confirming intended optional-test behavior.
   - Separate required checks from explicitly skipped/unsupported checks; capture artifacts/logs on failure.
   - Add a small smoke path that builds, starts the supported app, probes health, and shuts down predictably.
   - Audit every `|| true`, `continue-on-error`, conditional test gate and script that swallows a failing exit. Required tests must propagate failure; optional tests must emit a visible skip reason and must not be reported as passed.
   - Baseline inspection found test-failure masking in `verify-stack.yml`, `szm_forge_pipeline.yml`, `integration.yml` and `full-build-release.yml`. The current patch removes suppressors from these required test paths and adds an explicit manual-dispatch skip notice. Verify hosted workflow results before marking this gate complete.
5. **Close release blockers**
   - Reproduce each real compile/startup failure from a clean, documented environment.
   - Fix root cause with minimal changes; add regression tests for each fixed failure.
   - Test install/package launch on a clean profile; document dependencies, supported modes and known limits.
6. **Contain false engineering results immediately**
   - Reproduce and add regression tests for the legacy `/api/estimate-materials`, `/api/predict-failure` and `/api/optimize-design` paths in `ai_service/main.py`.
   - Baseline inspection found random material values, a fixed 0.12 failure probability and fixed optimization numbers; model loading was unfinished. The current patch replaces these with HTTP 503 unavailable responses and marks the corresponding features unavailable in the web overview. Keep them unavailable until real validated models/optimizers are loaded; do not return `200` with fake/empty success data.
   - Check the alternative optimization engine and all call sites before disabling a route; reuse only if it accepts the same real inputs and independently passes validation. Mark the model catalog/status as unavailable where applicable.
   - Keep correct analytical calculations and verified, deterministic engineering tools enabled. This work is about misleading ML claims, not disabling the whole AI service.
7. **Verify application launch**
   - Launch the actual supported app entry point with its required services, not just a dev server or isolated component.
   - Exercise a minimal real project: create, change one property, save, reopen, check health and verify errors for an unavailable solver.
   - Capture commands, environment, screenshots/logs and observed limits in the feature registry.

## Acceptance criteria

- Worktree changes are preserved and baseline branch/commit recorded.
- A documented command builds and starts each declared required configuration without silent fallback.
- Required tests fail the pipeline when broken; optional tests are reported as skipped with a reason.
- Runtime health reflects the actual services and the UI opens against the intended backend.
- A clean-profile smoke test succeeds and creates/reopens a sample project.
- The cited legacy AI endpoints no longer emit fabricated numbers or `status=completed`; focused tests assert explicit unavailable behavior until validated implementations exist.
- All required CI tests fail the workflow on failure; optional gates are explicit and visibly skipped rather than swallowed.
- No cleanup or branch reconciliation is performed without a verified backup and a scoped review record.

## Risks and controls

Branch drift and undocumented local modifications: inspect and preserve before any merge. Large legacy/build directories: inventory; defer cleanup. Weak laptop constraints: test low-parallelism settings. Third-party license/asset drift: retain notices and version records. This phase does not make the application production-ready by itself.

## Verification plan

Capture baseline and after-change build logs; run targeted Python tests for each disabled API, all required CI test commands without suppressors, C++/Python/Node suites by changed subsystem, CTest where configured, clean startup/health smoke and manual UI launch. Track skipped coverage explicitly. Do not use CI green status as a substitute for local runtime verification.

## References / evidence

- Repository observed: `README.md`, `CMakeLists.txt`, `config/szm_forge.json`, `new ui/package.json`, `webui/package.json`.
- Source-verified baseline and current patch: the three legacy ML methods contained fabricated outputs and unfinished model loading; their current API paths return explicit 503 errors. `npm --prefix webui/backend test -- --runInBand` passes (7/7), including the overview status regression test. Python endpoint regression tests passed in hosted CI; they remain unrun locally because pytest, FastAPI and NumPy are unavailable in this environment.
- GitHub [Verify Engineering Stack run](https://github.com/Enigmaticzain/szm_forge/actions/runs/47643657929) passed: 68 tests passed and 5 were skipped; optional HF dataset checks explicitly skip when the `datasets` package is absent. GitHub [Integration Checks run](https://github.com/Enigmaticzain/szm_forge/actions/runs/47644184873) passed after the workflow installed Linux build dependencies and CMake fell back to the repository-tracked EnTT copy. UI unit/E2E checks and actual application launch smoke remain unverified.
- User-provided assessment: reported build failures and branch divergence; re-verify from current Actions logs and local builds before treating as fact.
- Shared candidate and licensing sources are in the master [plan.md](../plan.md#open-source-reference-and-license-notes).
