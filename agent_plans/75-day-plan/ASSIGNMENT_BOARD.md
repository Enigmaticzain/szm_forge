# Assigning the 150 assignments to many agents

**Updated 14 December 2026.** Read this before sending anyone a link. The
per-assignment brief is not the only thing an agent needs; it also needs the approved
base, which assignments are free, and who writes which file.

> **Looking for the set-by-set order?** See [WORK_SETS.md](WORK_SETS.md) — all
> 150 assignments grouped into 17 sets and 57 verified parallel rounds.

## The one rule that decides everything

`dispatch.py` will refuse an assignment whose prerequisites are not `Accepted`:

```bash
python3 agent_plans/75-day-plan/dispatch.py --card 015     # shows state
python3 agent_plans/75-day-plan/dispatch.py --prompt 015   # refuses until ready
```

So **do not hand out an assignment by number and expect it to start**. Check it first,
or the agent will spend its session reproducing the same refusal. Assignments unlock
in dependency order, not by date.

## What every agent gets

Send exactly this, with the number filled in:

1. **Approved base** — `86967f4b900bfefca1635a841a4810d6dd13e23f`, tree
   `a47ff477d175814a097c3e418a10571e999038ce`. Every assignment must branch from
   this, not from `main` and not from an older kit ZIP.
2. **Its brief** — `agent_plans/75-day-plan/assignments/NNN-*.md` at that commit.
3. **Its prerequisite evidence** — the accepted rows and `Head SHA` for its
   listed inputs, plus the reviews in `agent_plans/75-day-plan/evidence/`.
4. **Its defects** — anything named in the assignment's `Defect IDs`, read from
   `MISTAKES.md` at F-number.
5. **The return format** — base and head SHA, changed paths, exact commands with
   exit codes, expected versus observed with units, one passing and one failing
   case, and remaining limits.

Do not send a copy of a brief from an older ZIP. A saved copy never authorizes
a start.

## Status right now

```text
Approved base: 86967f4b900bfefca1635a841a4810d6dd13e23f
14 Accepted · 3 In review · 3 Blocked · 130 Waiting
```

Accepted: **001, 002, 003, 004, 005, 006, 008, 009, 010, 011, 012, 013, 014, 017**.

## Assignable today — three assignments

All their prerequisites are accepted. Each is gated only by its own work.

| Assignment | Title | Why it is free | Note |
| --- | --- | --- | --- |
| **015** | Drill a datum-referenced clearance hole | 013 and 014 accepted | Strongest next pick — realistic scope, both plate inputs landed |
| **016** | Verify mass properties and units against analytic shapes | 012 and 014 accepted | **Carries open defect F15** — the agent must close it |
| **007** | Normalize mixed-unit viewport operations | 003 and 005 accepted | Currently `Blocked`; PR #25 is blocker documentation only, so a real implementation is still owed. Owner should move it to `Returned` before dispatch |

Recommended first wave: send **015** to your most careful CAD agent, **016** to
the one who will find the F15 bug, and **007** only after you move it to
`Returned`.

## What those three unlock

| After | Assignments that open |
| --- | --- |
| 015 accepted | 020 still needs 017 and 018; 021 needs 015, 017, 020 |
| 016 accepted with F15 closed | **019** (needs 012, 016) |
| 007 accepted | **018** (needs 007, 010) |

Then 018 → 020 becomes reachable, which is the first two-plate bolted joint and
the real acceptance test for the plate chain.

## What stays closed, and why

| Assignment | Needs | Reason |
| --- | --- | --- |
| 018 | 007, 010 | 007 has no implementation yet |
| 019 | 012, 016 | waiting on 016 |
| 020 | 015, 017, 018 | 015 and 018 not accepted |
| 021+ | chain above | downstream of 020 |

## Writing rules that avoid collisions

- One writer per shared file. `schedule.csv`, `release.json` and `MISTAKES.md`
  are **release-owner only** — agents return evidence, they never edit these.
- Agents work in isolated branches off the approved base. Share evidence, never
  a live worktree.
- An assignment's `status` stays `In review` until an independent reviewer adds
  evidence. An agent may not mark itself `Accepted`.
- If a review fails, the assignment returns with the failing input, the command, the
  expected unit and value, the actual value, and the smallest next fix. Same ID,
  never a new one.

## Rebuild the kit after decisions

```bash
python3 agent_plans/75-day-plan/build_kit.py     # refresh the offline ZIP
```

Old kits stay as historical snapshots. Do not redistribute a stale one.

## Honest limits on the current acceptance

These are recorded so no agent assumes more than was proven:

- **004** was verified with a no-op `libGL.so.1` linkage stub because the review
  host lacks `libgl1`. Headless B-Rep and STEP never call GL and two unrelated
  readers reproduced the geometry, but it should be re-run on a host with the
  real library before any release claim.
- **001** step 4 hardware, device, dataset and engineering-review reservations
  are still unrecorded. No physical or measured-data capability is claimed.
- **015, 020** and everything downstream have never been exercised as assemblies.
  The plate numbers prove parts and fixtures, not a bolted joint.
