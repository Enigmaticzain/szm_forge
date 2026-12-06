# Plan 00 — Stabilize and Reconcile

**Priority:** P0 · **Status:** Proposed · **Scope:** make current project state and release health trustworthy before feature work.

## Outcome

One reproducible baseline for the actual supported application entry point(s), with user work preserved, dependency provenance known, and CI failures neither hidden nor misclassified.

## Work packages

1. **Protect and inventory**
   - Record `git status`, current branch/commit, remotes, ignored/untracked state and any concurrent edits. If status scanning is slow, use scoped commands and do not assume clean state.
   - Inventory all application entry points, build presets/scripts, Python/Node services, test suites, generated outputs and dependency manifests.
   - Save the original failing build/test logs before changing code. Do not clean build products or touch old branches until their provenance and dependencies are understood.
2. **Reconcile branch work safely**
   - Compare each candidate branch to the current integration base by file and commit, then review overlapping changes, tests, licenses and generated artifacts.
   - Identify independently useful commits; integrate via reviewed, small, reversible changes after a protected branch/worktree strategy is agreed.
   - Treat the submitted branch-count and “ahead/behind” figures as unverified. Do not cherry-pick based on counts or merge a divergent branch wholesale.
3. **Make builds reproducible**
   - Select the supported host/build configurations (lightweight, full desktop, web, optional AI/service) and make each explicit.
   - Pin or constrain first-party dependencies; provide lockfiles where ecosystems support them; use deterministic CMake options and bounded parallelism for low-memory systems.
   - Make startup scripts report missing optional tools distinctly from required-service failures.
4. **Make CI truthful**
   - Remove test-failure masking only after confirming intended optional-test behavior.
   - Separate required checks from explicitly skipped/unsupported checks; capture artifacts/logs on failure.
   - Add a small smoke path that builds, starts the supported app, probes health, and shuts down predictably.
5. **Close release blockers**
   - Reproduce each real compile/startup failure from a clean, documented environment.
   - Fix root cause with minimal changes; add regression tests for each fixed failure.
   - Test install/package launch on a clean profile; document dependencies, supported modes and known limits.

## Acceptance criteria

- Worktree changes are preserved and baseline branch/commit recorded.
- A documented command builds and starts each declared required configuration without silent fallback.
- Required tests fail the pipeline when broken; optional tests are reported as skipped with a reason.
- Runtime health reflects the actual services and the UI opens against the intended backend.
- A clean-profile smoke test succeeds and creates/reopens a sample project.

## Risks and controls

Branch drift and undocumented local modifications: inspect and preserve before any merge. Large legacy/build directories: inventory; defer cleanup. Weak laptop constraints: test low-parallelism settings. Third-party license/asset drift: retain notices and version records. This phase does not make the application production-ready by itself.

## Verification plan

Capture baseline and after-change build logs; run targeted C++/Python/Node suites by changed subsystem, CTest where configured, clean startup/health smoke and manual UI launch. Track skipped coverage explicitly. Do not use CI green status as a substitute for local runtime verification.

## References / evidence

- Repository observed: `README.md`, `CMakeLists.txt`, `config/szm_forge.json`, `new ui/package.json`, `webui/package.json`.
- User-provided assessment: reported build/CI failures and branch divergence; re-verify from current Actions logs and local builds before treating as fact.
- Shared candidate and licensing sources are in the master [plan.md](../plan.md#open-source-reference-and-license-notes).
