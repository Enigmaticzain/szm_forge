# Continue 2027 planning · partial

Use the existing planning/2027-audit checkout. Preserve edits. Read [progress](progress.json), [the owner's specification](DIRECTIVE.md) §§38–44 and [the working agreement](../../../AGENTS.md). This is a planning report. [Existing dispatch](../../../agent_plans/README.md) remains authoritative. Do not assign workers, activate claims, merge branches or change the owner ledger. Use independent agents with separate paths and one coordinator for schemas and IDs. Commit reviewed evidence regularly and update this record and the same draft PR.

From the repository root run the next command in progress.json. Refresh GitHub using gh api with pagination for pulls and git ls-remote for heads. Fetch refs/pull/120/head and refs/pull/155/head to local audit refs for the pinned replays. Compare revisions before carrying forward decisions. Run the [transition check](legacy/README.md) and [source check](research/README.md). Continue phase A with the missing evidence listed below, then follow every phase in progress.json. Record failures and preserve each unchecked §41 deliverable.

## Annual library checkpoint

Read the [control center](../../../agent_plans/annual/guide.md), [acceptance and remaining work](ACCEPTANCE.md) and [cross-team migration reservations](../../engineering/annual/MIGRATION.md) first. The original [architecture audit](architecture.md) is preserved. PR #157 owns shared engineering contracts. Recheck the actual head before proposing any migration. Annual IDs are assigned for review only. The snapshots below predate PRs #156–159. Use progress.json and refresh live status before relying on them.

## Evidence at 23 December 2026 UTC

[GitHub snapshot](github.json) records 171 branch heads and 152 PRs across two pages, including 68 open. Main matched the clean starting checkout. No GitHub releases returned. Actions listed 388 artifacts. The newest ten are indexed with expiry times. These are build records only. Of 30 recent runs, 24 succeeded and four were cancelled. Runs 51322963257 and 51322914143 failed required-return at the PR head and title check. Inspect annotations before attributing cause.

All six specified PRs were open. Preserve #120 research separately. Review #151's upstream MIT notice and individual vendored files before adopting its artifact inspection tools. #152–154 target main. #155 targets #154's arena/b1393e08-szm-forge. Inspect [the continuation](https://github.com/Enigmaticzain/szm_forge/tree/3b01700acc9011ff5fc75ecf3849823bdae68638/docs/reports/ops-readiness-2027-continuation) including FINAL_REPORT, SET11_RECONCILIATION, its JSON and LAPTOP_PROMPT. All 25 recorded PRs matched open heads. [Per-card decisions](legacy/transition.csv) preserve duplicates. Check 11.008's alternate checkpoint before selecting a contributor.

Main lacks scripts/claims.py and scripts/health_dashboard.py. Keep #155's F36 branch identity, F37 post-stamp changes and F38 eligibility cases as mandatory replay gates before adopting the pending ownership stack. Owner review of consolidation, protection and activation remains separate. The reported 50-client reservation benchmark measures contention only. Neither safe engineering concurrency nor sustained acceptance rate is established.

[Architecture](architecture.md) and [source evidence](research/README.md) are preliminary. Complete §6 file-by-file and branch review, inspect pending comments, protections, rights and stale artifacts, reproduce failed returns in isolation, reconcile the package manifest with issued source and expand §8 maturity and defect records before freezing requirements. Require laptop evidence per the continuation before any installed product claim.

## Capacity experiment and recovery

Run `python3 -B docs/reports/ops-planning-2027/verify.py` after fetching the pinned inputs. This checks the frozen baseline. If a PR advances, fetch the recorded SHA separately for replay and record changes before regenerating.

[Weeks](weeks.csv) covers Jan 1–Dec 30. Reserve Dec 31 for owner acceptance and transition. These are target slots only. The calendar now maps preview IDs. No jobs have been dispatched. [Inputs](capacity.py) are sensitivity assumptions, without measured production durations. At 20 workers a gate, 200 requires ten perfect batches. With 42 available hours and six hours per cycle only seven fit. Four reviewers at 1.5 hours each per card can review 112. Allowing 20% losses leaves 89 accepted per week (4,628 annually). Adding workers alone cannot recover the 5,772 gap. At that loss rate, budget 250 reviews, nine reviewers at 42 hours, 13 cycles, 188 runner hours, 6,250 API calls and 188 GB per week before any additional independent release checks. Measure end-to-end cycle times before increasing concurrency.

Optimistic capacity is 259/week before capping at target. Constrained capacity is 31/week. These bounds assume eligible work, dedicated gate time, weekly storage cleanup and no hard hardware outage. For unavailable physical evidence hold affected acceptance at zero. Protect dependency order and defer dependent demonstrations, especially December qualification, until measured gates clear. Replace pooled losses with actual repair and resource queues in phase I.

From this directory run `python3 -B capacity.py 150 10 20 30 40` for a hypothetical five-week history. The forecast uses the last four completed weeks capped by modeled capacity (25/week here). Supply only unique accepted new worker counts, excluding integrations, repair repeats and inherited work. Keep forecasts separate from weeks.csv. This tool leaves IDs and evidence untouched. Stage-specific accounting, critical path, monthly releases and scheduling by actual scope await phases D–I.

## Cloud replay

From repository root use Python 3.12 for the developer-tooling workflow. Both plan checks and 63 tests passed. In an isolated venv at /workspace/forge-mesh install `-r cad_service/requirements-mesh-test.txt pytest` using pip. The initial missing trimesh and pytest imports were resolved. Run that interpreter with `-B -m unittest tests.test_result_validity tests.test_cad_thread_contract` (25 passed) and `-B -m pytest -q -p no:cacheprovider tests/test_thread_section.py` (20 passed). Live mesh-only POST /cad/standard-part produced a watertight M8 6H hex nut. Exact STEP, packaged desktop and physical performance remain unverified.
