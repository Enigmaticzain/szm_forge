# Founder control center · 2027

[Single plan](../README.md) · [Calendar and sets](calendar.md) · [Registry](registry.jsonl) · [Progress](../../docs/reports/ops-planning-2027/progress.json) · [Evidence](../../docs/reports/ops-planning-2027/README.md)

**Planning preview.** [Gate-by-gate pacing](../../docs/reports/ops-planning-2027/README.md#critical-path-and-reforecast) estimates 3,660 of 10,400 core workers under the middle assumptions. Dates remain targets. No new jobs issued. Existing development remains at Set 11. The earliest historical owner review is 3.002. These are different decisions. The development input is `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. The last reported Set 11 package came from `b820db30d80e690c9a2c93386ebfff835a00dc05`. Neither identifies current main.

## First five minutes

1. From the repository root run `python3 -B scripts/plan.py --annual status` and open the [first preview](library/68.md). Use `python3 -B scripts/plan.py --annual prompt 68.001` to copy a complete replacement-agent brief. The preview carries no launch authority.
2. On clean current main run `git fetch --no-tags origin main` then `python3 -B scripts/plan.py --next --live`. Check live PRs, prior returns, ownership and review comments before acting. A fallback to local data cannot establish availability. Do not launch from this planning branch.
3. Resolve the [transition ledger](../../docs/reports/ops-planning-2027/legacy/README.md) and [Set 11 review](../../docs/engineering/reviews/SET_11.md). Preserve old IDs and existing PRs. Annual entry needs 57B.001, independent evidence, a reviewed owner migration and an annual-capable live dispatcher. Do not use the date as a launch condition.

## Architecture handoff

[Conditional migration reservations](../../docs/engineering/annual/MIGRATION.md) use the owner manifest from PR #157 and research from PR #158. After fetching the current and historical pins listed there use `python3 -B scripts/plan.py --annual handoff-live` to check for drift. Only 70B–73B reserve these production paths. The prototype remains outside the production product.

## Current signals

| Signal | Observed 23 December 2026 UTC | Action |
|---|---|---|
| Control and ownership | d460619d3b59452c34334a6e7846a3cb313b80fb. No claims.py on main. Active holders unknown | Recheck [#155](https://github.com/Enigmaticzain/szm_forge/pull/155) against [#154](https://github.com/Enigmaticzain/szm_forge/pull/154). Require independent review, protected main and owner activation. |
| Submissions | 25 open PR heads across 21 workers. Duplicates 11.004–006 and 11.010. No PR on 11.001, 11.016, 11.018 | Inspect [all 24](../../docs/reports/ops-planning-2027/legacy/transition.csv). Check the extra 11.008 branch arena/432b2126-szm-forge. No automatic reassignment. |
| Integration | 11B held pending returns and inherited 10B checks | [Read the matrix](../sets/11B/11B.001.md). Confirm all accepted dependencies and the combined product. |
| Product health | Installed build unverified. [Build runs](https://github.com/Enigmaticzain/szm_forge/actions) change independently | [Defects](../../docs/engineering/DEFECTS.md) include F23–28. Preserve the pending F29–38 regressions. Check [new findings](../../docs/engineering/annual/BASELINE.md). |
| Annual | 0 dispatched, implemented, reviewed as product, integrated or accepted here. 200 core workers/week is a target | First milestone is the January editable bolted plate. [Monthly controls](../../docs/engineering/annual/RELEASE.md) and [scenario assumptions](../../docs/reports/ops-planning-2027/README.md). |

## Commands from the repository root

| Question | Command |
|---|---|
| How much fits at the modeled pace? | `python3 -B docs/reports/ops-planning-2027/pace.py` |
| What is the proposed set and environment? | `python3 -B scripts/plan.py --annual set 68` |
| Which assignments cover this requirement? | `python3 -B scripts/plan.py --annual find W02-02` |
| Which scope, environment and dependencies? | `python3 -B scripts/plan.py --annual inspect 599.004` |
| What must the integrator demonstrate? | `python3 -B scripts/plan.py --annual prompt 68B.001` |
| Do the library and historical plan agree with their inputs? | `python3 -B scripts/plan.py --check-plan && python3 -B scripts/plan.py --check && python3 -B scripts/plan.py --annual verify` |
| Can a synthetic run reach the final gate? | `python3 -B -m scripts.simulate_annual` |
| Which PRs and returns need attention? | `python3 -B scripts/returns.py board 11 --github` |
| How do I recover a blocked worker? | `python3 -B scripts/returns.py show 11.008 --github` then on trusted current main `python3 -B scripts/plan.py --resume 11.008 --live` |
| Which prompts can the current dispatcher prepare? | On main only use `python3 -B scripts/plan.py --next --live --bundle ../next-briefs` with a fresh destination. Confirm ownership separately. |
| Does a package match the expected build? | `python3 -B scripts/verify_workshop_identity.py --help` lists the required independent inputs. Run the [identity procedure](../../docs/engineering/annual/RELEASE.md) on a trusted artifact. |

## Reading an assignment

A source group through 67 can differ from its historical execution batch. 58B–67B are retired aliases. The annual extension starts with 68 after execution batch 57B. Groups 68–599 each have a numbered worker set followed by a B set. A worker receives the preceding integrated product, then a separate owner integrates all workers. Shared registrations and contracts stay with the integrator. Materialized pages are indexed by group, with the replay matrix expressed by that group's rows. Use the prompt command for all policy and task text in one place.

Each W requirement names a distinct fixture. Ten successive stages exchange its data, control and implementation. The final stage requires independent replay. Each M group adds three cloud reviews and one actual installation check. The final 599B.001 gate is also **PERFORM WITH AI ON YOUR LAPTOP** on December 31. Preserve physical holds for XR and measurement claims. Reorder calendar targets only after reviewing dependencies. Never use elapsed time as evidence.

The [requirements matrix](../../docs/engineering/annual/TRACE.md) and [defect replay index](../../docs/engineering/annual/DEFECTS.md) are compiler inputs. Use the exact case or assignment links and preserve the acceptance text. The [acquisition procedure](../../docs/engineering/annual/ACQUISITION.md) distinguishes candidate sources from licensed components.

Authors maintain first.txt, middle.txt and last.txt in this directory, one header followed by twenty title, fixture, expected and adverse records separated by vertical bars. routes.txt binds the weekly host and reviewed references. stages.txt defines specialist actions. See [compiler](../../scripts/annual.py) for per-case routing and release gates. Never sort or insert rows inside allocated ranges. Use `python3 -B scripts/plan.py --annual generate` after authorized edits and inspect changed pages, registry and ID mappings. Preserve published definitions and reports. Use a new linked change for accepted work.

See the [research selections and exclusions](../../docs/reports/ops-planning-2027/research/README.md#research-handoff-on-24-december-2026). Engineering references include [qualification and AI](../../docs/engineering/annual/QUALIFICATION.md), [twenty machines](../../docs/engineering/annual/DEMOS.md), [source register](../../docs/reports/ops-planning-2027/research/README.md) and [release and transition](../../docs/engineering/annual/RELEASE.md). All technical capabilities are targets until independently observed.
