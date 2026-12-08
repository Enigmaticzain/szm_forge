# Plan 06 — Grounded Engineering AI

**Priority and agent:** P0 safety; P2 expansion | Codex review; Arena tools/evaluation/data

**Status at 2026-12-07:** ML procedural prototype integrated; partial safety port PR13; full grounded panel/provider/data work remains.

**Dependencies:** 06A now; 06B read-only G1, writes G5 plus validated tools; 06C data and verified compute.

## Evidence and retained work
Recovery 7d4b24d63 reports 98 Vitest, 41 targeted pytest, two browser scenarios and OpenUSD primitive roundtrip; six synthetic fixtures, no actual training; old linker failure. PR13 4e63a8ac ports raw observation and code-modification safety.

Retain the product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_06_Grounded_Engineering_AI.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **06A:** Verify PR13 full build and selectively port remaining recovery changes (grounded panel, GraphRAG no-hit/outage honesty, preview-only generation, explicit unit-tagged export, resource/eval scripts). Preserve integrated CAD/FEA and Plan00 unavailable endpoints. Audit all native/manual observation/vision: opt-in, revocation, minimization, retention/deletion, no unrelated desktop capture. No arbitrary generated-code execution or automatic ECS apply without validated preview and consent.
- **06B:** Project read/query with revision and citations; typed specialized router for CAD, assembly, physics, materials, manufacturing, visual/causal and verification. Preview, parameter checks, revision, permission, confirmation, undo and audit; refusals/provider failure/stale/prompt-injection cases. Distinguish templates/heuristic scores from calibrated predictions and retrieval from model synthesis.
- **06C:** Use 11 resource registry and verified workflow traces. Grouped train/validation/held-out splits, leakage tests, label synthetic vs validated. Evaluate small pretrained models on actual engineering tasks, tool success, geometry/numerical correctness, latency/RAM. Fine-tune only with enough data and authorized free compute; compare baseline. Six smoke fixtures not training evidence. Secure sandbox unavailable until validated.

## Acceptance gates
Integrated full build and E2E, no unauthorized observation/unconfirmed mutation/fake results; real read/preview/execute/undo on supported operation. Held-out model evaluation or explicit provider/compute blocker.

## Write ownership
AI modules, grounded panel and eval/data. Project commands via 01, shared routes via 00, compute via 11.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and prior supporting contracts. Claim assigned batch only, verify approved code SHA and isolate branch/worktree. Inspect existing implementation and tests, reuse pinned license-reviewed components, avoid duplicate authority; coordinate shared files. Use code-review-graph, szm-feature-reconstruction and specialists if available; report failure and fall back to source/test inspection. Implement actual functionality or independently runnable tests; launch app where supported. Push safe tested increments. Report base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, observed UI, resource usage and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_06_<batch>.md. No fabricated success, hidden failures, direct main merge or destructive changes.
