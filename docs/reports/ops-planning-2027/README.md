# Continue 2027 planning · partial

Use the existing planning/2027-audit checkout. Preserve edits. Read [progress](progress.json), [the owner's specification](DIRECTIVE.md) §§38–44 and [the working agreement](../../../AGENTS.md). This is a planning report. [Existing dispatch](../../../agent_plans/README.md) remains authoritative. Do not assign workers, activate claims, merge branches or change the owner ledger. Use independent agents with separate paths and one coordinator for schemas and IDs. Commit reviewed evidence regularly and update this record and the same draft PR.

From the repository root run the next command in progress.json. Refresh GitHub using gh api with pagination for pulls and git ls-remote for heads. Fetch refs/pull/120/head and refs/pull/155/head to local audit refs for the pinned replays. Compare revisions before carrying forward decisions. Run the [transition check](legacy/README.md) and [source check](research/README.md). Continue phase A with the missing evidence listed below, then follow every phase in progress.json. Record failures and preserve each unchecked §41 deliverable.

## Current review on 28 December 2026

**Hold 13B.001 on #216. Production is disabled.** Start at the [founder guide](../../../agent_plans/annual/guide.md). Use `receiving_checkpoint` in [progress.json](progress.json) and [the operating manual](OPERATIONS.md) for the latest evidence and commands. The [63 original requirements](ACCEPTANCE.md) now have 48 documented outcomes, 12 partial and three blocked.

* [Submitted receiver correction #236](https://github.com/Enigmaticzain/szm_forge/pull/236) requires independent review. Keep the occupied slot on #216 with the existing integrator. Check live before any action.
* [Evidence procedures](closure/README.md) cover all outstanding rows. [Operating costs](scaling/COSTS.md) and [historical replay](scaling/HISTORY.md) separate measurements from forecasts.
* [Independent recovery](replacement/independent.md) verifies the control decision and byte-for-byte reconstruction.
* [Incremental verification and resource study](scaling/README.md) covers all four loads, a revoked opinion, changed ownership, a superseded submission and independent replay.
* [Legacy recovery](legacy/TRANSITION.md) and [combined owner replay](combined/README.md) are distinct. A passing CAD trial cannot clear #216.
* [Source and permission evidence](reconstruction/REGISTER.md) and [current inventory](current.json) preserve unresolved comparisons, defects and restrictions.

## Earlier review on 27 December 2026

**Start with `python3 -B scripts/plan.py --annual operate`.** Integration 13B requires recovery on #216. See the [operating procedure](OPERATIONS.md), [63-row evidence matrix](acceptance.json), [case review](semantic/README.md), [reconstruction index](reconstruction/README.md) and [resource study](scheduling/README.md). Earlier reports remain dated baselines. No annual dispatch or production approval.

## Earlier review on 24 December 2026

Read the [readiness decision and semantic audit](QUALITY.md), [independent trial review](trial-review.md), [operating model](OPERATING.md), [legacy proof](legacy/TRANSITION.md) and [rehearsal results](pilot/README.md). The existing calendar still carries all 10,400 core assignments. Preserve the original inputs. Use the four commands below from the root after the fetch in [MIGRATION.md](../../engineering/annual/MIGRATION.md).

```sh
python3 -B scripts/plan.py --annual verify
python3 -B scripts/plan.py --annual handoff-live
python3 -B scripts/annual_transition.py --live
python3 -B docs/reports/ops-planning-2027/operating.py --check
```

The live comparison includes #160 alongside the refreshed #158 crosswalk. An unavailable or changed input requires review. The transition proof remains offline-reproducible without `--live`. Review [owner blockers](ACCEPTANCE.md), especially the outstanding bill-of-materials arithmetic check. No annual work has been issued.

## Earlier annual library checkpoint

Read the [control center](../../../agent_plans/annual/guide.md), [acceptance and remaining work](ACCEPTANCE.md) and [cross-team migration reservations](../../engineering/annual/MIGRATION.md) first. The original [architecture audit](architecture.md) is preserved. PR #157 owns shared engineering contracts. Recheck the actual head before proposing any migration. Annual IDs are assigned for review only. The [supplemental GitHub review](legacy/README.md#reconciliation-refresh-on-24-december-2026-utc) covers PRs #156–159 and the Set 11 handoff comments. The original snapshots below predate those PRs. Use progress.json and refresh live status before relying on them.

## Evidence at 23 December 2026 UTC

[GitHub snapshot](github.json) records 171 branch heads and 152 PRs across two pages, including 68 open. Main matched the clean starting checkout. No GitHub releases returned. Actions listed 388 artifacts. The newest ten are indexed with expiry times. These are build records only. Of 30 recent runs, 24 succeeded and four were cancelled. Runs 51322963257 and 51322914143 failed required-return at the PR head and title check. Inspect annotations before attributing cause.

All six specified PRs were open. Preserve #120 research separately. Review #151's upstream MIT notice and individual vendored files before adopting its artifact inspection tools. #152–154 target main. #155 targets #154's arena/b1393e08-szm-forge. Inspect [the continuation](https://github.com/Enigmaticzain/szm_forge/tree/3b01700acc9011ff5fc75ecf3849823bdae68638/docs/reports/ops-readiness-2027-continuation) including FINAL_REPORT, SET11_RECONCILIATION, its JSON and LAPTOP_PROMPT. All 25 recorded PRs matched open heads. [Per-card decisions](legacy/transition.csv) preserve duplicates. Check 11.008's alternate checkpoint before selecting a contributor.

Main lacks scripts/claims.py and scripts/health_dashboard.py. Keep #155's F36 branch identity, F37 post-stamp changes and F38 eligibility cases as mandatory replay gates before adopting the pending ownership stack. Owner review of consolidation, protection and activation remains separate. The reported 50-client reservation benchmark measures contention only. Neither safe engineering concurrency nor sustained acceptance rate is established.

[Architecture](architecture.md) and [source evidence](research/README.md) are preliminary. Complete §6 file-by-file and branch review, inspect pending comments, protections, rights and stale artifacts, reproduce failed returns in isolation, reconcile the package manifest with issued source and expand §8 maturity and defect records before freezing requirements. Require laptop evidence per the continuation before any installed product claim.

## Critical path and reforecast

Run `python3 -B docs/reports/ops-planning-2027/pace.py` from the root after the annual verifier. It reads the actual worker groups and integration durations in the registry. It assumes 57B.001 has already been accepted, every required device is available and the team can move between sets without queue delays. All three are conditional. No forecast changes a date, assignment, approval or gate.

At twenty simultaneous lanes a regular week consumes 52 hours on the longest worker paths and 40 hours for ten successive integrations. Each of twelve release weeks adds eight hours of parallel checks and eight for the release decision. That totals 4,976 hours of dependent work before losses, or 92–108 hours per target week. In the expected scenario at 20% loss, even a non-release week would need 115 staffed hours on this path. Additional worker lanes alone cannot reduce it. Shorten or safely overlap independent verified work only after measuring it and rechecking the resulting graph. Preserve review independence.

| Scenario | Staffed hours per week | Lanes available | Loss | Last modeled gate in 52 weeks | Core workers | Last full monthly target |
|---|---:|---:|---:|---|---:|---|
| Optimistic | 48 | 24 | 10% | 307B.001 | 4,700 | May |
| Expected | 42 | 20 | 20% | 254B.001 | 3,660 | April |
| Constrained | 36 | 12 | 35% | 151B.001 | 1,640 | February |

The largest group in this registry is 20. With fewer lanes, each batch takes consecutive waves. The forecast charges each integration as well as workers against pooled review, CI, API and storage limits from [the scenarios](capacity.py). It assumes these pools work concurrently with the critical path, so bursts, repair queues, historical work and actual equipment contention can reduce delivery further. December qualification of twenty machines is at risk even in the optimistic scenario. In the middle case prioritize editable and recoverable assemblies, verified exchange, gearbox and bounded structural calculations. Require separate evidence for each operation. The [release strategy](../../engineering/annual/RELEASE.md) covers the full resource and cost target.

For a hypothetical four completed weeks ending with accepted 77B.001 use `python3 -B pace.py --after 77B.001 --elapsed-weeks 4 --recent 40 40 60 60` from this directory. Supply only unique accepted core workers in the last four completed weeks, or all elapsed weeks if fewer. Match the prefix and counts against verified integrated returns first. A 50/week measured limit caps the expected case at 2,600 through 200B.001. With `--no-laptop` from the start, 107B.001 is the last modeled gate before the first hardware hold. Reassess at every milestone.

## Earlier pooled capacity experiment

The following independent sensitivity calculation predates the detailed registry. Use the gate calculation above for the proposed schedule.

Run `python3 -B docs/reports/ops-planning-2027/verify.py` after fetching the pinned inputs. This checks the frozen baseline. If a PR advances, fetch the recorded SHA separately for replay and record changes before regenerating.

[Weeks](weeks.csv) covers Jan 1–Dec 30. Reserve Dec 31 for owner acceptance and transition. These are target slots only. The calendar now maps preview IDs. No jobs have been dispatched. [Inputs](capacity.py) are sensitivity assumptions, without measured production durations. At 20 workers a gate, 200 requires ten perfect batches. With 42 available hours and six hours per cycle only seven fit. Four reviewers at 1.5 hours each per card can review 112. Allowing 20% losses leaves 89 accepted per week (4,628 annually). Adding workers alone cannot recover the 5,772 gap. At that loss rate, budget 250 reviews, nine reviewers at 42 hours, 13 cycles, 188 runner hours, 6,250 API calls and 188 GB per week before any additional independent release checks. Measure end-to-end cycle times before increasing concurrency.

Optimistic capacity is 259/week before capping at target. Constrained capacity is 31/week. These bounds assume eligible work, dedicated gate time, weekly storage cleanup and no hard hardware outage. For unavailable physical evidence hold affected acceptance at zero. Protect dependency order and defer dependent demonstrations, especially December qualification, until measured gates clear. Replace pooled losses with actual repair and resource queues in phase I.

From this directory run `python3 -B capacity.py 150 10 20 30 40` for a hypothetical five-week history. The forecast uses the last four completed weeks capped by modeled capacity (25/week here). Supply only unique accepted new worker counts, excluding integrations, repair repeats and inherited work. Keep forecasts separate from weeks.csv. This tool leaves IDs and evidence untouched. Compare the result to the serial constraints before proposing changes.

## Cloud replay

From repository root use Python 3.12 for the developer-tooling workflow. Both plan checks and 63 tests passed. In an isolated venv at /workspace/forge-mesh install `-r cad_service/requirements-mesh-test.txt pytest` using pip. The initial missing trimesh and pytest imports were resolved. Run that interpreter with `-B -m unittest tests.test_result_validity tests.test_cad_thread_contract` (25 passed) and `-B -m pytest -q -p no:cacheprovider tests/test_thread_section.py` (20 passed). Live mesh-only POST /cad/standard-part produced a watertight M8 6H hex nut. The separate [prototype replay](../../engineering/annual/MIGRATION.md) exercised an exact STEP box. Packaged desktop and physical performance remain unverified.
