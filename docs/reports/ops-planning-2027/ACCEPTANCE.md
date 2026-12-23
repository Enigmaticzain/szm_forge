# 2027 planning acceptance · partial

[Operator guide](../../../agent_plans/annual/guide.md) · [Calendar](../../../agent_plans/annual/calendar.md) · [Architecture intake](../../engineering/annual/MIGRATION.md) · [Specification](DIRECTIVE.md)

## What the counts mean

1,040 case specifications supply a bounded method, measurable expectation and adverse control. Each has ten staged assignments using nine specialist workflows. That gives 10,400 core work orders including 1,040 independent replay stages. The 48 monthly checks are additional. The 532 integration jobs include the final installed gate. There are 1,064 sets and 10,980 records, 10,967 cloud and 13 laptop. The mean proposed worker width is 19.64, the maximum 20. Neither is a measured safe production throughput. Production launches and annual product acceptances are zero.

Structural checks cover all records. The graph contains 30,256 direct input edges including the historical bridge. Each worker is gated by an earlier integrated product, and later stages also depend directly on their applicable earlier assignment. The serial B chain is the planned critical path. At the estimates in the registry a regular week needs 5.2 worker hours per assignment on average across 20 parallel lanes and ten successive four-hour integrations, before independent review, queues or repair. Measure these estimates before committing dates. Use the last-four-week model in capacity.py to update projections. Do not infer that every staged application warrants a separate job merely because it compiles.

[Early](qa-first.md), [middle](qa-middle.md) and [late](qa-last.md) reviews sampled 156 phase-one fixtures across 52 weeks plus targeted follow-ups. These agents were different from the corresponding authors. They corrected 25 fixture issues. The coordinator subsequently routed mixed cases to appropriate tracks, separated monthly IDs, replaced duplicate RK4 work with an event restart, and corrected controller, spares, face, position, suspension, orchestration and model checks. Re-review these fixes. 884 fixtures fall outside the systematic sample. Expanded prompts have no complete independent sign-off. Compare recurring stages against actual incoming functionality and consolidate redundant work before issue. Controls and negative tests do not confer specialist approval.

## Evidence by directive §42

| Gate | Verified | Outstanding owner and proof |
|---|---|---|
| A–D | Control page, assignment lookup, reserved scopes, environment flags, frozen inputs and historical PR ledger. Current main still issues Set 11. | Maintainer must reconcile all Set 11 PRs, stale receipts, older owner reviews and the 57B bridge. Release owner must approve an annual-compatible live dispatcher after the ownership stack. |
| E–G | Resolver checks source paths and symbols, pinned evidence, skill locations, dependency order, headings and scoped paths. Nine new portable guides. | Domain reviewers must check method fit and dependency completeness for each stage. Architect must approve changes to owner paths. |
| H–J | Acceptance criteria use the existing returns parser. Rehearsal models review, repair, transfer and merge. The architecture and research replays ran on their own exports. | Integration lead must run a controlled pilot after permissions and release gates. No production issuance, merge or laptop replay occurred. |
| K–M | Synthetic tests cover refusal, stale bases, replaced owners and failed main verification. PR #155 tests separately exercise temporary Git repositories. | Prove the combination against actual approved dispatch code before activating. Keep inaccessible claims closed. |
| N | Archive identity checks and negative controls ran. The [release book](../../engineering/annual/RELEASE.md) covers installation and rollback. | Laptop owner must independently test real installed bytes, paths, build display and restore. |
| O–P | Registry and calendar map every ID. Reverse traversal from 599B.001 reaches 57B.001 and all annual records. Simulation ends at 599B.001. | Founder must reconcile live acceptance from reviewed main, independent of dates and simulated values. |
| Q | Case keys, pin IDs, defect links, machine acceptance cases, ownership handoff and scope maps are available. | Planning reviewers must close the full §17 coverage matrix, research adoption and independent per-card semantic review. No blanket engineering or license clearance. |
| R | [Local costs](benchmark.json), [Git contention](ownership.jsonl) and synthetic full-graph replay. | Operations must measure sustained end-to-end acceptance, account limits, CI, machine availability and repair capacity before scaling. |
| S–T | Existing ledger and 300 assignments preserved. Reproducible checks, source files, recovery instructions and progress are in Git. | Independent replacement must perform a fresh authorized pilot and receiving revision replay. |

## Reproduce

Run from the repository root with Python 3.12. All commands below are local. Use the pinned revisions in progress.json for historical checks.

```sh
python3 -B scripts/plan.py --check-plan
python3 -B scripts/plan.py --check
python3 -B scripts/plan.py --annual verify
python3 -B -m unittest scripts.test_dispatch scripts.test_finish scripts.test_returns scripts.test_plan scripts.test_set_cycle scripts.test_forge_dev scripts.test_agent_handoff scripts.test_repo_guard scripts.test_annual scripts.test_simulate_annual scripts.test_annual_handoff
python3 -B -m scripts.simulate_annual
python3 -B scripts/bench_annual.py
```

The 90-test suite passed. The rehearsal uses synthetic observations. The benchmark measures local full compilation and validation plus index construction at 300, 1,000, 5,000, 10,400, 10,980 and 20,000 rows. The excess stress rows repeat the graph under disjoint test keys. Generation and preview need no GitHub calls. Live verification does. The generated library requires about 13.7 MB uncompressed. A no-change build rewrote zero files, and a one-page corruption rewrote one. See benchmark.json for measured times and Linux RSS.

The 146-test PR #155 replay used an isolated export at `3b01700acc9011ff5fc75ecf3849823bdae68638`. Export scripts, agent_plans, docs/reports, docs/engineering, .github, AGENTS.md, .agents/skills and .claude/skills into an empty directory and initialize a disposable Git repository with one local baseline commit and no production remote. The initial export lacking skills and repository identity failed. From that corrected export run the following, substituting the absolute path to this report for REPORT.

```sh
python3 -B -m unittest scripts.test_claims scripts.test_ownership scripts.test_ownership_dispatch scripts.test_eligibility scripts.test_submissions scripts.test_finish scripts.test_dispatch scripts.test_returns
python3 -B "$REPORT/ownership_bench.py"
```

Each of 20, 24 and 50 simulated clients contended on one ID, overlapping files, separate files, transfer and expiry. Exactly one won the single-ID race at every size. No simultaneous active overlapping scope was found. No former holder regained ownership on retry. This measures the pending claims implementation only. Do not raise the production cap on this basis.

## One-time decisions

1. Have an independent maintainer review the actual #154/#155 stack and reconcile #152/#153 without losing contributions. Protect main, require the relevant checks and review the pending source and asset rights. Do not accept the cleanup proposal by implication.
2. Only after verified integration of the reviewed ownership code and specific authorization may the repository owner run `python3 -B scripts/claims.py activate --authorized-by NAME` once on clean main. Replace NAME with the actual authorizing owner. Check the shared ledger before launch. Do not run on this branch.
3. Verify the architecture and research pins and repeat their suites before the controlled migration. Owner approval of a migration is separate from dispatch and acceptance. Review PR #159 for optional discovery of the new specialist skills after merge.
4. Close outstanding legacy work, confirm the bridge and adopt annual-capable dispatch, including protected historical reports. Test a denied pilot before a permitted pilot. If equipment or evidence is unavailable keep the corresponding qualification open.
