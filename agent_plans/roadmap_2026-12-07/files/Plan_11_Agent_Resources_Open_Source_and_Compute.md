# Plan 11 — Agent Resources, Open Source and Compute

**Priority and agent:** P1 infrastructure | Arena research/runner; local Copilot/Codex authorization/review

**Status at 2026-12-07:** Agent handoff and Colab/Kaggle setup integrated; actual authorized free compute/model/data runs unverified.

**Dependencies:** 11A/C now; 11B user authorization, actual quotas.

## Evidence and retained work
PR4 integrated; grounded AI report notes HF/NVIDIA metadata 403, provider refused connection, no authorized compute/training. Portability PR10/12.

New cross-cutting plan; avoid duplicate infrastructure work.

## Remaining execution batches

- **11A:** Versioned registry for GitHub/Hugging Face/official upstream libraries, data/models/assets: exact revision/hash/license/notices, size, RAM/CPU/GPU, OS, evaluation and adapter owner. Reuse before adding dependencies. Inspect selective SimReady metadata; no huge downloads. Review dependencies and data terms separately.
- **11B:** User-authorized CLI/account/free quota checks, reproducible Colab/Kaggle notebook smoke; no credentials in source/logs or paid provisioning. If blocked retain executable prep. Arena access is user-reported, obey actual concurrency/usage limits.
- **11C:** Optional isolated Linux runtime for exact OCCT/Gmsh/ccx/ngspice and bounded OpenFOAM; 04 owns numerical assertions. Worktree-aware handoffs, skill detection/fallback, measured resource budget, bounded workers/caches and artifact retention; workflow edits via 00.

## Acceptance gates
Registry with inspected revisions/licenses or explicit unknowns. Authorized small compute smoke or exact blocker. Reproducible optional solver environment/version, no mandatory heavy dependencies or charges. Handoffs work in isolated worktrees.

## Write ownership
Infra scripts/runner/registry, no domain logic. Shared CI via 00.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and prior supporting contracts. Claim assigned batch only; verify approved code SHA and isolate branch/worktree. Inspect existing code/tests, reuse pinned license-reviewed components, avoid duplicate authority and coordinate shared files. Use code-review-graph, szm-feature-reconstruction and specialists if available; record failure and fall back to scoped source/test review. Implement actual working increments, launch app where supported and push safe tested work. Report base/head SHA, commands/exit codes, CI links, scope, tolerance, observed UI, resource usage and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_11_<batch>.md. No fabricated success, hidden failures, direct main merge or destructive changes.
