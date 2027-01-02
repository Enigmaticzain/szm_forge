# Founder control center · 2027

[Single plan](../README.md) · [Calendar and sets](calendar.md) · [Registry](registry.jsonl) · [Progress](../../docs/reports/ops-planning-2027/progress.json) · [Evidence](../../docs/reports/ops-planning-2027/README.md)

**Annual execution is disabled.** [#216](https://github.com/Enigmaticzain/szm_forge/pull/216) merged on 30 December. The [Set 14 recovery guide](../../docs/reports/ops-verified-set-delivery/RECOVERY.md) records the 13B product and the four recoveries. Check live status on clean current main before acting. Do not restart 13B from an old snapshot. The historical evidence and incident reports remain available in [annual operations](../../docs/reports/ops-planning-2027/OPERATIONS.md).

## What should an engineer see?

[52 walkthroughs](../../docs/engineering/annual/SHOWCASES.md) · [Reuse and evidence](../../docs/engineering/annual/RESULTS.md) · [Planning audit](../../docs/reports/ops-annual-outcomes/README.md)

Start with a plate. Enter 1/2 in and 12.7 mm, reopen a hole and bolt edit as a single revision, then demonstrate recovery of a second writer's draft. The first result belongs at 68B, preview and cancellation at 71B, and independent replay at 77B. Preserve all twenty cases. The three selected checks provide a short demonstration of the work.

| Milestone | Decision to demonstrate | Independent replay |
|---|---|---|
| W01 · Editable plate | Can two people edit without losing a draft? | [77B](library/77.md) |
| W02 · Fasteners | After one pitch changes, which nut no longer matches and what does the parts list say? | [87B](library/87.md) |
| W03 · Material substitution | How much mass changes and which results must be recalculated? | [97B](library/97.md) |
| W04 · Recovery | Which changes survive interruption and rollback? Check the same candidate across all four weeks at [108B](library/108.md). | [107B](library/107.md) |
| W05 · Sketch | Which two dimensions conflict and which constraint remains valid? | [118B](library/118.md) |
| W06 · Housing | Does the exact solid agree with independent volume and bore checks? | [128B](library/128.md) |

```sh
python3 -B scripts/plan.py --annual demo W01
python3 -B scripts/plan.py --annual demo M01
python3 -B scripts/plan.py --annual reuse W01-05
python3 -B scripts/plan.py --annual scope 1360
```

Use a week or month to retrieve inputs, results, limits and failure cases. Use a case ID to find existing API comparisons. Use a projected core count to translate capacity into whole sets and completed ten-stage cases. Each command is read-only. None grants a claim or marks anything complete.

## What can fit

Keep all 10,400 core assignments. These [conditional projections](../../docs/reports/ops-planning-2027/scaling/README.md) require the qualified historical bridge, 42 staffed hours a week, eight runners, 4,000 requests per week and one active execution set. They include a serialized 4.5544-second history page assumption based on one read-only sample. Actual entitlement, network variation and elapsed engineering effort remain unknown.

| Agents available | Original service times | Faster implementation, integration and CI |
|---:|---:|---:|
| 20 | 1,260 | 1,400 |
| 24 | 1,280 | 1,400 |
| 30 | 1,320 | 1,420 |
| 50 | 1,300 | 1,380 |

The [updated operating model](../../docs/reports/ops-planning-2027/scaling/COSTS.md) keeps the original service times, reads up to three history pages concurrently and reserves the gate separately. The respective estimates are 1,300, 1,320, 1,360 and 1,320. For an authorized pilot start with 30 available, 20 writer slots and ten independent reviewers, capped at 24 simultaneous participants. The projected 26.15 core assignments per week falls short of 200. Use [the closure checklist](../../docs/reports/ops-planning-2027/closure/README.md) before crediting hardware, review, product or scale claims.

At most 20 workers are independent at once. Keep reviews and integration separate. Recheck capacity after four accepted weeks. Even the fastest projection fits about seven weeks of the planned 200-worker output. At 1,360 core assignments, the model reaches 136B. That covers six full weekly demonstrations (120 cases), one monthly review and eight stages of W07. The remaining 9,040 core assignments stay in order. W07 still needs recovery and independent replay. Do not advertise W08 exchange as delivered at that pace. Reforecast later demonstrations from actual accepted gates and carry the rest forward. No annual release date is certified.

## Founder decisions in order

1. Start with the last verified product and the live recovery board. Preserve old reports, archived tips and the evidence behind the 11B–13B decisions. Confirm the next selected set and its ownership before issuing work.
2. Require protected main, independent review, working ownership and retrospective sign-off through 57B. PRs #154 and #155 have merged. The annual adapter remains isolated. Authorize migration only after separate review of the [controls and negative tests](../../docs/reports/ops-planning-2027/OPERATIONS.md).
3. After authorization, open one set against the last accepted B revision. Use no more than 20 writers, reserve separate specialists and respect the 24-active limit. Start checks on finished work within the set. Preserve all required CI. Bind each repair to its old ID and rerun dependent checks. Never start another worker set during integration.
4. Let one integrator resolve registrations, replay every acceptance row on a combined candidate and check the receiving revision. Review the [engineering controls](../../docs/reports/ops-planning-2027/QUALITY.md) before credit. Hold on missing evidence. Keep release decisions, exceptions, hardware access, branch protection and migration with the owner.

## First five minutes

1. From the repository root run `python3 -B scripts/plan.py --annual status` and open the [first preview](library/68.md). Use `python3 -B scripts/plan.py --annual prompt 68.001` to copy a complete replacement-agent brief. The preview carries no launch authority.
2. On clean current main run `git fetch --no-tags origin main` then `python3 -B scripts/plan.py --next --live`. Check live PRs, prior returns, ownership and review comments before acting. A fallback to local data cannot establish availability. Treat offline operator output as a dated historical replay.
3. Resolve the [transition ledger](../../docs/reports/ops-planning-2027/legacy/README.md) and [Set 11 review](../../docs/engineering/reviews/SET_11.md). Preserve old IDs and existing PRs. Annual entry needs 57B.001, independent evidence, a reviewed owner migration and an annual-capable live dispatcher. Do not use the date as a launch condition.

## Architecture handoff

[Conditional migration reservations](../../docs/engineering/annual/MIGRATION.md) use the owner manifest from PR #157 and research from PR #158. PR #160 supplies a separate candidate. Require volume and mass consistency at 71B. The [owner comparison](../../docs/reports/ops-planning-2027/combined/README.md) uses #234 to reconcile #160 with main. Preserve the remaining migration holds. After fetching the current and historical pins listed there use `python3 -B scripts/plan.py --annual handoff-live` to check for drift. Only 70B–73B reserve these production paths. The prototype remains outside the production product.

## Historical snapshot from 28 December 2026

The table preserves the pre-merge evidence. The Set 14 recovery guide above supersedes the old #216 instructions.

| Signal | Observed 28 December 2026 UTC | Action |
|---|---|---|
| Control | `ff73ca64526cb29b796ae9584efe8f7393f80638`, main unprotected | Recheck independent review and the ownership ledger. No annual launch. |
| Then current | 13.001 published, #190 and #193 blocked. The dispatcher accepts the reports-only base difference | Compare original diffs and return evidence before repairing in place. |
| Integration | #216 for 13B remains blocked | Read the [13B matrix](../sets/13B/13B.001.md). Preserve later contributions without advancing eligibility. |
| Product health | [Main Linux build passed](https://github.com/Enigmaticzain/szm_forge/actions/runs/52073874108/job/161014645205). Installed build unverified. [Build runs](https://github.com/Enigmaticzain/szm_forge/actions) change independently | [Defects](../../docs/engineering/DEFECTS.md) include F23–28. Preserve the pending F29–38 regressions. Check [new findings](../../docs/engineering/annual/BASELINE.md). |
| Annual | 0 dispatched, implemented, reviewed as product, integrated or accepted here. 200 core workers/week is a target | Start with the January editable bolted plate. The first monthly acceptance is 108B.001. [Monthly controls](../../docs/engineering/annual/RELEASE.md) and [scenario assumptions](../../docs/reports/ops-planning-2027/README.md). |

## Commands from the repository root

| Question | Command |
|---|---|
| What validates the unchanged case identities and dependencies? | `python3 -B scripts/plan.py --annual audit` |
| What does the current transition require? | `python3 -B scripts/annual_transition.py --live` with authenticated read access |
| Can I reproduce the verification costs? | `python3 -B docs/reports/ops-planning-2027/scaling/compare.py --check` |
| Can a replacement recover the planning branch? | [Independent drill](../../docs/reports/ops-planning-2027/replacement/independent.md) and `python3 -B docs/reports/ops-planning-2027/replacement/cold.py --check` |
| Can I reproduce the queue model? | `python3 -B docs/reports/ops-planning-2027/scheduling/model.py --check` |
| How much fits at the pooled pace? | `python3 -B docs/reports/ops-planning-2027/pace.py` |
| What is the proposed set and environment? | `python3 -B scripts/plan.py --annual set 68` |
| Which assignments cover this requirement? | `python3 -B scripts/plan.py --annual find W02-02` |
| Which scope, environment and dependencies? | `python3 -B scripts/plan.py --annual inspect 599.004` |
| What must the integrator demonstrate? | `python3 -B scripts/plan.py --annual prompt 68B.001` |
| Do the library and historical plan agree with their inputs? | `python3 -B scripts/plan.py --check-plan && python3 -B scripts/plan.py --check && python3 -B scripts/plan.py --annual verify` |
| Can a synthetic run reach the final gate? | `python3 -B -m scripts.simulate_annual` |
| How do I check the live recovery stage? | `python3 -B scripts/plan.py --next --live` on current main, then open the corresponding worker or B guide. |
| Which prompts can the current dispatcher prepare? | On main only use `python3 -B scripts/plan.py --next --live --bundle ../next-briefs` with a fresh destination. Confirm ownership separately. |
| Does a package match the expected build? | `python3 -B scripts/verify_workshop_identity.py --help` lists the required independent inputs. Run the [identity procedure](../../docs/engineering/annual/RELEASE.md) on a trusted artifact. |

## Reading an assignment

A source group through 67 can differ from its historical execution batch. 58B–67B are retired aliases. The annual extension starts with 68 after execution batch 57B. Groups 68–599 each have a numbered worker set followed by a B set. A worker receives the preceding integrated product, then a separate owner integrates all workers. Shared registrations and contracts stay with the integrator. Materialized pages are indexed by group, with the replay matrix expressed by that group's rows. The static pages retain the original research snapshot. Use the complete prompt for current research decisions, holds and visible acceptance checks. Use the prompt command for all policy and task text in one place.

Each W requirement names a distinct fixture. Ten successive stages exchange its data, control and implementation. The final stage requires independent replay. Each M group adds three cloud reviews and one actual installation check. The final 599B.001 gate is also **PERFORM WITH AI ON YOUR LAPTOP** on December 31. Preserve physical holds for XR and measurement claims. Reorder calendar targets only after reviewing dependencies. Never use elapsed time as evidence.

The [requirements matrix](../../docs/engineering/annual/TRACE.md) and [defect replay index](../../docs/engineering/annual/DEFECTS.md) are compiler inputs. Use the exact case or assignment links and preserve the acceptance text. The [acquisition procedure](../../docs/engineering/annual/ACQUISITION.md) distinguishes candidate sources from licensed components.

Authors maintain first.txt, middle.txt and last.txt in this directory, one header followed by twenty title, fixture, expected and adverse records separated by vertical bars. routes.txt binds the weekly host and reviewed references. stages.txt defines specialist actions. [Interactions](interactions.txt) assigns complementary tests. Stages 3–10 read the peer’s prior accepted return. The [research crosswalk](../../docs/reports/ops-planning-2027/research/coverage.csv) identifies evidence and gaps per case. See [compiler](../../scripts/annual.py) for per-case routing and release gates. Never sort or insert rows inside allocated ranges. Use `python3 -B scripts/plan.py --annual generate` after authorized edits and inspect changed pages, registry and ID mappings. Preserve published definitions and reports. Use a new linked change for accepted work.

See the [research selections and exclusions](../../docs/reports/ops-planning-2027/research/README.md#research-handoff-on-24-december-2026). Engineering references include [qualification and AI](../../docs/engineering/annual/QUALIFICATION.md), [twenty machines](../../docs/engineering/annual/DEMOS.md), [source register](../../docs/reports/ops-planning-2027/research/README.md) and [release and transition](../../docs/engineering/annual/RELEASE.md). All technical capabilities are targets until independently observed.
