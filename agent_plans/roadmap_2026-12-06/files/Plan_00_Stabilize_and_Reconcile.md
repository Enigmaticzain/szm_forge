# Plan 00 — Stabilize and Reconcile

**Priority:** P0 · **Status:** Complete for the verified Linux x86_64 configuration · **Scope:** protect current work, stop misleading engineering outputs, establish truthful CI and prove the real app can launch.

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
   - The bounded Linux desktop smoke command is `bash scripts/smoke_desktop_linux.sh build-final/SZM_Forge`; it uses a fresh temporary user profile and Xvfb when available.

## Read-only branch reconciliation

The GitHub compare API was used to compare remote tips with `main` at `6596831`. This is a read-only triage record; no branch was merged, cherry-picked, deleted, or cleaned up. The active plan branch is `docs/forge-roadmap-plans-2026-12-06`; it is not treated as an integration candidate.

| Candidate tip | Delta and changed files / overlap with `main` | Check evidence and provenance / license | Decision and follow-up |
|---|---|---|---|
| `arena/4837937c-szm-forge` `6e2a107` | 0 ahead / 14 behind; no branch-only files or commits. [Compare](https://github.com/Enigmaticzain/szm_forge/compare/main...arena%2F4837937c-szm-forge) | No unique change to validate. | Already represented by `main`; preserve the branch, no transplant. |
| `feature/ai-vision-observation-machine-learning-system` `da2a716` | 0 ahead / 52 behind; no branch-only files or commits. | PR #2 is merged. | Already integrated; no transplant. |
| `feature/circuit-designer-chemistry-lab-views` `54c8522` | 0 ahead / 51 behind; no branch-only files or commits. | PR #1 is merged. | Already integrated; no transplant. |
| `refactor/arch-cleanup` `ac25268` | 0 ahead / 37 behind; no branch-only files or commits. | No unique change to validate. | Already represented by `main`; preserve the branch, no transplant. |
| `cursor/engineering-stack-integration` `75273e1` | 1 ahead / 38 behind; its unique diff is limited to three workflow files, which overlap newer workflow changes on `main`. [Compare](https://github.com/Enigmaticzain/szm_forge/compare/main...cursor%2Fengineering-stack-integration) | `verify-stack` and `verify-group2` pass at the tip; PR #3 is merged. | Do not transplant a stale workflow snapshot; reopen only for a specific missing behavior. |
| `arena/56452ae9-szm-forge` `4305e86` | 1 ahead / 0 behind; virtual-workshop/AR-VR work touches AI service, `desktop-ui/`, and workshop data. It overlaps `ai_service/main.py` and current UI entry points. [Compare](https://github.com/Enigmaticzain/szm_forge/compare/main...arena%2F56452ae9-szm-forge) | `verify-stack` and `verify-group2` pass, but its full-app build check fails. No changed license file; workshop-data provenance and third-party terms were not independently reviewed. | Defer integration. Review the failing build, data/asset provenance, and behavior in a dedicated feature PR. |
| `arena/bf7e9fb9-szm-forge` `f2c8403` | 12 ahead / 10 behind; broad AI, chemistry, CAD, electrical, materials, and web UI changes overlap current service/front-end files. [Compare](https://github.com/Enigmaticzain/szm_forge/compare/main...arena%2Fbf7e9fb9-szm-forge) | `verify-stack` and `verify-group2` pass at the tip. The branch includes an explicit CC BY-SA 3.0 periodic-table notice; data attribution and downstream compatibility still need review. | Do not merge wholesale. Defer selected capabilities to scoped PRs with dependency, license, and regression review. |
| `feature/mechanical-attachments-precision-placement` `bc5d8b2` | 1 ahead / 49 behind; ten Assembly/Workshop3D files, with substantial integration drift. [Compare](https://github.com/Enigmaticzain/szm_forge/compare/main...feature%2Fmechanical-attachments-precision-placement) | `verify-stack` fails at the tip; commit author is OpenHands; no PR or changed license evidence was found. | Defer pending failure triage, targeted C++ tests, and source/provenance review. |
| `infra/agent-resource-sharing` `2cb2e82` | 1 ahead / 0 behind; eight agent-resource scripts/docs/notebook files, not overlapping the desktop runtime. [Compare](https://github.com/Enigmaticzain/szm_forge/compare/main...infra%2Fagent-resource-sharing) | PR #4 is open. Python and stack checks pass; C++ build fails and React build remains in progress at the tip. | Leave to its open PR; review its failed/in-progress checks before any integration. |

## Acceptance criteria

- Worktree changes are preserved and baseline branch/commit recorded.
- A documented command builds and starts each declared required configuration without silent fallback.
- Required tests fail the pipeline when broken; optional tests are reported as skipped with a reason.
- Runtime health reflects the actual services and the UI opens against the intended backend.
- A clean-profile smoke test succeeds and creates/reopens a sample project.
- The cited legacy AI endpoints no longer emit fabricated numbers or `status=completed`; focused tests assert explicit unavailable behavior until validated implementations exist.
- All required CI tests fail the workflow on failure; optional gates are explicit and visibly skipped rather than swallowed.
- No cleanup or branch reconciliation is performed without a verified backup and a scoped review record.

## Verified completion record

**Verification scope:** GitHub Actions `ubuntu-24.04`, Linux x86_64. This completes Plan 00's declared baseline; it does not certify every Forge feature or validate engineering solvers.

| Acceptance gate | Verified evidence |
|---|---|
| Preserve and identify the starting work | Started from the user-supplied branch `docs/forge-roadmap-plans-2026-12-06` at `57c3326d4`. The Plan 00 fixes were committed and pushed as `7fb152062`, `3298eaba8`, `c7866d434`, and `79d9ed0cf`. Changes were staged by explicit paths; no cleanup, reset, or branch integration was performed. Broad worktree status scans are slow on this mounted workspace, so a completely clean untracked-worktree claim is intentionally not made. |
| Reproducible Linux desktop build | Final [Full App Build & Release run 47693284309](https://github.com/Enigmaticzain/szm_forge/actions/runs/47693284309) passed with `run_tests=true` and `build_appimage=true`. The C++ build and CTest (3/3) passed. ImGui is pinned to `v1.92.8-docking` commit `b61e56346a92cfcaf1f43a545ca37b0b32239654`; the workflow asserts the resolved SHA and installs `libglm-dev`. |
| Required tests propagate and pass | The same full-build run reports UI unit tests 82/82 across 15 files, Playwright E2E 3/3, backend tests 7/7, Python 70 passed/5 explicitly skipped, and CTest 3/3. No test gate was disabled. [Integration Checks run 47693257498](https://github.com/Enigmaticzain/szm_forge/actions/runs/47693257498) also passed. |
| Real app launch, health, and persistence | The full-build run passed `scripts/smoke_desktop_linux.sh` against the desktop binary and again against the packaged AppImage. Each smoke exercised service health, project creation/update/readback, explicit solver availability, and the UI persistence reload flow (Playwright 3/3). |
| Playwright report retention | The existing generated report was reviewed and preserved. Only generated `desktop-ui/playwright-report/` and `desktop-ui/test-results/` output is ignored; test/smoke diagnostics, including temporary smoke Playwright results, are uploaded on failure. Reports are not committed as source artifacts. |
| Truthful engineering/service results | The Python suite and smoke passed with the unvalidated legacy ML outputs reported unavailable and a missing CalculiX solver returned as an explicit unavailable response. FEA remains experimental and is not qualified engineering output. |
| Release packaging | The `.tar.gz` bundle and AppImage packaging completed, both artifacts uploaded, and the AppImage itself passed the clean-profile desktop smoke in run 47693284309. |

### Failed attempts and their resolution

- Run [47687151165](https://github.com/Enigmaticzain/szm_forge/actions/runs/47687151165) stopped at missing GLM; `libglm-dev` was added to the full-build workflow.
- Run [47688234485](https://github.com/Enigmaticzain/szm_forge/actions/runs/47688234485) then exposed obsolete ImGui tab-color enum names; the style code now uses the current API.
- Run [47690549922](https://github.com/Enigmaticzain/szm_forge/actions/runs/47690549922) passed build, tests, desktop smoke, and `.tar.gz` packaging, but AppImage packaging rejected the 1536×1024 splash logo as a 256×256 icon. The workflow now generates and validates a square icon before packaging, and launches the packaged AppImage in a second smoke.
- Run 47691985744 used an abbreviated workflow-dispatch `ref` and failed during checkout before any build or test ran; rerunning with the full commit SHA produced the successful run 47692130810.
- Run 47692130810 passed the build, tests, both desktop smokes, and packaging, but checkout cleanup warned that the existing ImGui gitlink had no `.gitmodules` URL. The URL was added, and the final run 47693284309 completed checkout cleanup successfully.
- The local desktop smoke on this mounted host failed because WebKit loaded `/snap/core20/.../libpthread.so.0` and reported the unresolved `__libc_pthread_init` `GLIBC_PRIVATE` symbol. The hosted Ubuntu 24.04 desktop and packaged-AppImage smokes both passed; the local host-specific failure is not hidden or counted as a pass.

## Risks and controls

Branch drift and undocumented local modifications: inspect and preserve before any merge. Large legacy/build directories: inventory; defer cleanup. Weak laptop constraints: test low-parallelism settings. Third-party license/asset drift: retain notices and version records. This phase does not make the application production-ready by itself.

## Verification plan and outcome

The planned hosted checks were executed on Ubuntu 24.04 with all test and AppImage inputs enabled. The passing full-build run includes the desktop compile, Python/UI/backend suites, CTest, clean-profile binary and AppImage launch smokes, and both release bundles. Local CMake build and CTest also passed; the local WebKit `GLIBC_PRIVATE` failure is recorded above rather than counted as a pass. Skips are reported explicitly, and CI success is not a claim of solver validation.

## References / evidence

- Repository observed: `README.md`, `CMakeLists.txt`, `config/szm_forge.json`, `desktop-ui/package.json`, `webui/package.json`.
- Source-verified baseline: three legacy ML methods returned fabricated results and model loading was unfinished. The API now responds with explicit 503 unavailable errors; regression tests are included in the passing 70-test Python run in [Full App Build & Release run 47693284309](https://github.com/Enigmaticzain/szm_forge/actions/runs/47693284309).
- The full desktop configuration, frontend/backend tests, Python suite, CTest, desktop smoke, `.tar.gz`, AppImage packaging, and packaged-AppImage smoke are verified by run 47693284309. Integration checks are verified by run 47693257498. Earlier failed runs and the local WebKit limitation are recorded above.
- User-provided assessment: reported build failures and branch divergence; re-verify from current Actions logs and local builds before treating as fact.
- Shared candidate and licensing sources are in the master [plan.md](../plan.md#open-source-reference-and-license-notes).
