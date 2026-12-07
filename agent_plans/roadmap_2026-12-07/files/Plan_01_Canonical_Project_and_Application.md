# Plan 01 — Canonical Project and Application

**Priority and agent:** P0 | Codex ADR/review, Arena adapters

**Status at 2026-12-07:** React project-file slice integrated; cross-shell ownership unresolved.

**Dependencies:** 01A now; 01B/C after G0/G1.

## Evidence and retained work
Recovery 42f9d0a62 and PLAN_01_IMPLEMENTATION_REPORT.md: browser v1 codec, stable IDs, mesh undo, stale result guards. Native SceneGraphManager/TableProjectService and webui retain independent state.

Retain full product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_01_Unified_Project_and_Application.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **01A:** Compare actual desktop/WebKit/React/dashboard launches and ownership, persistence, CPU/RAM and workflows. ADR for one authority and retained shells, migration/rollback; no fourth store. Freeze versioned IDs, revisions, units/frames, command/query, geometry, port, result, error contracts; publish fixtures for 02–10.
- **01B:** Thin native/dashboard adapters to selected authority. Non-destructive migration of old files, ambiguous units, CAD docs, mesh records, assembly and solver provenance. Atomic persistence, schema validation, recovery and explicit loss/unsupported warnings.
- **01C:** Transactions for edits, invalidate downstream mesh/mass/BOM/solver/AI; cross-view selection, undo/redo, cancellation/errors/loading, keyboard/accessibility. Retire redundant stores only after parity and rollback tests.

## Acceptance gates
Same ID/parameters/material/revision across supported views; cross-shell save/reopen compares authored records. Invalid commands/migrations never partially mutate. Atomic save/crash, undo, stale, units/frame, gearbox/furniture/workshop compatibility fixtures.

## Write ownership
Canonical schema, ProjectContext, persistence codec, command/query and shell decision.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and the linked prior contracts. Claim only the assigned batch; use the approved code SHA in an isolated branch/worktree, never old main or this docs-only branch. Inspect real source/tests, reuse licensed pinned components and existing verified code; do not duplicate authority. Use code-review-graph, szm-feature-reconstruction and specialist skills when available; report exact failure and fall back to scoped inspection. Respect write ownership; submit scoped integration patches. Implement working increments, test actual app where possible, commit and push safe work. Report exact base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, UI evidence, resource costs, limitations and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_01_<batch>.md; no fabricated success, hidden failures, direct main merge or unapproved destructive action.
