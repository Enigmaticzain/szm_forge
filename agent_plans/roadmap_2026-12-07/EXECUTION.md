# Parallel execution and agent assignments

Arena is default implementation agent based on user-reported free access and successful prior outputs. Do not assume unlimited simultaneous sessions or provider guarantees. Reserve limited Codex/Copilot for architecture, local tooling, conflict resolution, promotion and independent review.

Historical anchor: main after PR #16 (`97e8582ef59e7df5b28eca50b4ed73f0a7828182`) was the approved baseline on 2026-12-08; it is not a current task authorization. Fetch and inspect the current refs, then record the exact maintainer-approved task base SHA. For stacked work, use the explicitly approved dependency head. Do not branch from old integration or docs-only refs unless the release owner explicitly assigns recovery work. Local: inspect/preserve status and worktrees, then git worktree add -b feat/roadmap-<id>-<batch> ../forge-<id>-<batch> <approved-SHA>. In hosted Arena use separate sessions/branches with approved SHA; if it clones old main, fetch approved ref or restrict to isolated test fixtures. Never change another agent's worktree.

## Wave A — independent batches can start in parallel

| Lane | Agent | First batch | Avoid |
|---|---|---|---|
| A0 | Local Copilot or Codex | 00A promotion + 06A safety conflict reconciliation, one release owner; delegate 00B inventory | Broad unreviewed merges/cleanup |
| A1 | Short Codex session then Arena | 01A ADR and contract fixtures | Shell rewrite without ADR |
| A2 | Arena CAD | 02A exact OCCT and isolated geometry fixtures | ProjectContext/shared routes |
| A3 | Arena mechanical | 03A catalogue/constraint fixtures | CAD kernel/project schema |
| A4 | Arena physics | 04A real solver benchmarks | Shared workflow edits without 00/11 |
| A5 | Arena domain sessions | 05A electrical/material/thermal/fluid independent slices | 04 solver internals |
| A6 | Arena AI | 06 independent eval/data prep/provider/permission tests; 06A integration owned by A0 | Shared bridge, unapproved mutations |
| A7 | Arena manufacturing | 07A profiles/DFM fixtures | CAD/solver authority |
| A8 | Arena asset/twin | 08A replay and selective asset inspection | Global schema/workshop UI |
| A9 | Arena workshop | 09A desktop acceptance and limits | Asset/time schema |
| A10 | Arena acceptance | 10A fixture/UI matrix and tests | Domain engine implementation |
| A11 | Arena infrastructure | 11A/C resource registry/runner; local authorization only with user | Production workflows without 00 |

Practical first wave: A0 + A1 and 3–5 Arena sessions (A2, A3, A4, A6, A11). Others may start if review capacity permits. Bound builds on 12 GB older laptop; use hosted compute where feasible, not six simultaneous local builds. Each agent reports exact base/head.

## Wave B — gated integration

After G0/G1, 01B adapters, 02B feature tree, 03B constraints and 04B meshing/result UI proceed against frozen contracts. G2 before real assembly, G3 before coupling/manufacturing/twin flows; 10B proves integration. 05B domain workflows; 06B mutations only after G5 and applicable domain gates; 07B geometry/BOM; 08B/09B after project/port contracts. Rebase/review on approved code, rerun relevant suites; no whole-file overlays.

## Wave C — advanced

05C power/heat coupling, 10C physical validation, 07C optimization, 06C model evaluation and optional training, 08C virtual commissioning then separately approved physical control, 09C SDK/auth/collaboration then marketplace. 10D manufacturing and optional AI acceptance. No automatic physical actuation or machine-code dispatch.

## Ownership and review

00 owns root CMake/workflows/.gitignore/.gitmodules and shared route registration in ai_service/main.py, external_engine_bridge.py and FastAPIBridge.cpp; domain agents submit scoped patches/tests. 01 owns ProjectContext/persistence/shared command/query/units/frame/shell decisions. 02 CAD; 03 assembly; 04 solvers; 05 domains; 06 AI; 07 manufacturing; 08 telemetry/assets/robotics; 09 workshop/platform; 10 acceptance; 11 compute/registry. Shared UI entrypoint via 01/00. Claim batch with base SHA, write paths/dependencies, tests and report. Push draft PR against approved integration base. Release owner resolves overlaps and verifies. Keep originals until equivalence/backup reviewed.

## Task registry and coordination

The stable plan/batch IDs are defined in `plan.md` and the individual plan files. `scripts/forge_dev.py tasks` reads these IDs without inventing owners or readiness. This is the canonical scope registry, not a second live assignment board. Record active assignment and ownership in the approved GitHub issue/PR: named owner, exact base SHA, approved target, dependencies (`Depends on #NN` for stacks), write paths, acceptance checks, resource limits, and next handoff. An open issue, date, green check, or clean `mergeable_state` alone is not authorization or proof of readiness.

Before editing, inspect all active PRs and their base/head SHAs, confirm write ownership, and coordinate overlapping paths with the listed owner. Use one isolated branch/worktree per task; preserve an existing branch and worktree. Update the issue/PR when blocked or handing off. Never auto-merge, close, reassign, or delete another owner's work. `scripts/forge_dev.py inventory --github --compare` is a read-only snapshot and must not be treated as a cleanup or promotion command.

## Copy-ready assignment prompt

Work on SZM Forge using the 2026-12-07 roadmap. Read this file, BASELINE_AND_GATES.md and your exact plan under files/. Assigned plan: [full dated path]. Assigned batch: [e.g. 03A]. Base: [approved exact SHA]. Inspect repo and prerequisites; isolate branch/worktree and preserve existing work. Reuse tested source and license-reviewed libraries. Implement real functionality or independent tests, not another plan. Respect write owners and submit scoped integration patches. Run tests and actual app if available; report exact commands, results, CI links, limitations, resource usage, remaining acceptance criteria and exact pushed SHA. Never fabricate physics, hide failures, force push or merge main. No paid compute, secret upload or private data without authorization. If blocked, finish safe work and push precise blocker/reproduction. Do not proceed to dependent batches until gates pass.
