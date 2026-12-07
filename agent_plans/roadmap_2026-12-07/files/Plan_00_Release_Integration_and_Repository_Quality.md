# Plan 00 — Release Integration and Repository Quality

**Priority and agent:** P0 | Copilot/local Codex; Arena for isolated audit

**Status at 2026-12-07:** Plan00 merged. Unified and hardening verified on branches; AI safety full build pending.

**Dependencies:** 00A now; removal after reviewed promotion and backup.

## Evidence and retained work
PRs #11–13; hardening 8e99873d passed 47795490520, 47795490647, 47795490638. AI safety full run 47795983840 pending at snapshot.

Retain full product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_00_Stabilize_and_Reconcile.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **00A:** Fetch exact refs, inspect ancestry and changed code, review PRs #11–13 and promote one combined candidate preserving every unique verified change. Confirm exact candidate passes full Linux C++/Python/UI/backend/Playwright, stack, Plan04 verifier, native and AppImage clean-profile smoke and packaging. Reconcile PRs #4, #7–10 by actual contents and ancestry; close only after proof and approval.
- **00B:** Inventory tracked size, duplicate blobs, generated builds/dist, nested gitlinks, vendored trees, stale docs, unused scripts, dependency/security findings and machine-specific settings. Produce path-by-path KEEP/REGENERATE/ARCHIVE/REMOVE/REVIEW with owner, references, license, reproduction and restore path. Review AGENTS.md, hooks, tool configs, safe Git helpers, branding and README. No broad clean, force push, history rewrite, branch deletion. Verified backup and reviewed small reversible batches.
- **00C:** Verify local Snap/WebKit scrubbed launch and actual target resource usage; improve diagnostics. Consolidate duplicate CI with shared scripts without weakening checks. Fix flaky async test using synchronization rather than masking; targeted dependency updates with regressions.

## Acceptance gates
Exact reviewed candidate SHA and green required gates, no lost features or notices. Clean native/packaged launch and save/reopen. Cleanup diff and restore proof; clean checkout reproduces build. Target hardware measurements or explicit blocker.

## Write ownership
Root build/workflows, shared route registration, merge conflicts, repository policy and release. Domain agents submit scoped patches.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and the linked prior contracts. Claim only the assigned batch; use the approved code SHA in an isolated branch/worktree, never old main or this docs-only branch. Inspect real source/tests, reuse licensed pinned components and existing verified code; do not duplicate authority. Use code-review-graph, szm-feature-reconstruction and specialist skills when available; report exact failure and fall back to scoped inspection. Respect write ownership; submit scoped integration patches. Implement working increments, test actual app where possible, commit and push safe work. Report exact base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, UI evidence, resource costs, limitations and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_00_<batch>.md; no fabricated success, hidden failures, direct main merge or unapproved destructive action.
