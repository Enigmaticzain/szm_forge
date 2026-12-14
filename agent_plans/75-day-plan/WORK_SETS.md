# Work sets — how to run 150 assignments with a team

**17 sets · 57 rounds · verified dependency order.** Complete one set, then the
next. Inside a set, cards are split into **rounds**; every card in a round is
genuinely independent and can run at the same time on separate agents.

Computed from `schedule.csv` on 14 December 2026 and machine-checked:

```text
same-level dependency violations : 0
prerequisites not at a lower level: 0
```

If those two numbers were anything but zero, "parallel" would be a lie and agents
would build on work that does not exist yet. They are zero, so the rounds below
are safe.

**Approved base for every card:** `86967f4b900bfefca1635a841a4810d6dd13e23f`
(tree `a47ff477175…`). Branch from this, never from `main`.

---

## Progress today

```text
Accepted  : 001 002 003 004 005 006 008 009 010 011 012 013 014 017
           (14 of 150)
In review : 016 (carries F15), 018, 019
Blocked   : 007 015 020   <- stale status, see note below
```

---

## SET 1 — Foundations and the CAD kernel · DONE

| Round | Cards | What it proves |
| --- | --- | --- |
| 01 | 001, 002 | Base frozen; metrology oracle |
| 02 | 003, 004, 006 | USD/thread repairs; exact kernel; DXF units |
| 03 | 005, 009, 011, 013 | Part contract; export routing; catalogue; sketch constraints |

All accepted. **You can start Set 2 now.**

---

## SET 2 — Persistence, plate sketch, first measurements

| Round | Cards | Run these together |
| --- | --- | --- |
| 04 | **007**, 008 ✔, 012 ✔ | 007 is the only live one |
| 05 | 010 ✔, 017 ✔ | both done |
| 06 | 014 ✔, 018 | 018 waits on 007 |
| 07 | **015**, 016 | both live |

**Give your agents 007, 015, 016 right now.** Nothing else in this set is open.

> **Fix first:** 007, 015 and 020 still carry status `Blocked` from before the
> base was approved. Change 007 to `Returned` in `schedule.csv` before dispatch,
> otherwise `dispatch.py --prompt 007` refuses. 015 and 016 have all
> prerequisites accepted and need no status change.

---

## SET 3 — Assembly and the first joint

| Round | Cards |
| --- | --- |
| 08 | 019, **020**, 023 |
| 09 | 021, 022, 024, 026 |
| 10 | 025, 027 |

Round 08 is the **first real bolted-joint milestone** — 020 assembles two plates
with the M8 set. Everything downstream of it assumes that joint works.

---

## SET 4 — Release candidate and catalogue foundations

| Round | Cards |
| --- | --- |
| 11 | 028 |
| 12 | 029 |
| 13 | 030 |
| 14 | 031, 032, 062 |
| 15 | 033, 034 |

Rounds 11–13 are single cards and strictly serial: 028 → 029 → 030 is the
offline profile measure, the Linux release candidate, and the fresh-install
acceptance. **Only one agent can work here at a time.** Give the spare agents
catalogue setup (032, 033, 034) to keep them busy without breaking order.

---

## SET 5 — Catalogue families

| Round | Cards |
| --- | --- |
| 16 | 035, 036, 038 |
| 17 | 037, 039, 040, 041, 042 |

Five cards in round 17 — the widest point so far. Good place to use 5 agents.

---

## SET 6 — Fits, ports and joints

| Round | Cards |
| --- | --- |
| 18 | 043, 044, 045, 046, 047 |
| 19 | 048, 049, 050 |

---

## SET 7 — Building the gearbox

| Round | Cards |
| --- | --- |
| 20 | 051, 052 |
| 21 | 053, 054, 055, 056, 058 |
| 22 | 057, 059, 134 |

---

## SET 8 — Gearbox acceptance and solver inputs

| Round | Cards |
| --- | --- |
| 23 | **060** |
| 24 | **061** |
| 25 | 063, 064, 065, 066 |
| 26 | 067, 068, 072, 074 |

> **Card 060 unblocks 12 other cards** — the single biggest leverage point in
> the plan. Put your best engineer on it. 061 unblocks 10. Neither can be
> parallelised; everything waits on them.

---

## SET 9 — Solvers

| Round | Cards |
| --- | --- |
| 27 | 069, 070, 076, 078 |
| 28 | 071, 077, 080 |
| 29 | 073, 075, 081, 082 |

---

## SET 10 — Reference experiments

| Round | Cards |
| --- | --- |
| 30 | 079, 084, 086 |
| 31 | 083, 085 |
| 32 | 087 |
| 33 | 088 |
| 34 | 089, 137 |

Rounds 32–33 are single cards again. 134 and 137 are out-of-sequence cards that
hang off this region — they stay here because that is where their inputs land.

---

## SET 11 — AI evaluation

| Round | Cards |
| --- | --- |
| 35 | **090** |
| 36 | 091, 092, 094, 100, 124, 127 |
| 37 | 093, 096, 102, 104, 108, 110, 129 |

> **Card 090 unblocks 14 cards** — the largest fan-out anywhere in the plan.
> Round 36 is six-wide and round 37 is seven-wide: **this is the one place you
> can legitimately put 7 agents to work at once.**

---

## SET 12 — Physics validation

| Round | Cards |
| --- | --- |
| 38 | 095, 106, 114 |
| 39 | 097, 098 |
| 40 | 099, 113 |
| 41 | 101 |

---

## SET 13 — Deeper physics

| Round | Cards |
| --- | --- |
| 42 | 103, 112, 138 |
| 43 | 105, 107 |
| 44 | 109, 111 |
| 45 | 115, 117, 118 |

---

## SET 14 — Adaptive design

| Round | Cards |
| --- | --- |
| 46 | 116, 135, 136, 139 |
| 47 | 119, 141, 142 |
| 48 | 120 |

---

## SET 15 — Scale and access

| Round | Cards |
| --- | --- |
| 49 | 121, 122 |
| 50 | 123, 126, 128, 143 |
| 51 | 125, 130, 131, 146 |

---

## SET 16 — Packaging and audit

| Round | Cards |
| --- | --- |
| 52 | 132, 133 |
| 53 | 140, 144 |
| 54 | 145, 148 |
| 55 | 147 |
| 56 | 149 |

---

## SET 17 — Final handover

| Round | Cards |
| --- | --- |
| 57 | 150 |

Card 150 has **all 149 cards as ancestors**. It is the only card that can never
be parallelised and must be last.

---

## How to run one set

```bash
# 1. confirm the round is actually open
python3 agent_plans/75-day-plan/dispatch.py --card 015

# 2. print the checked brief ONLY when it says the card is ready
python3 agent_plans/75-day-plan/dispatch.py --prompt 015

# 3. after the agent returns, review independently before writing evidence
#    failure -> same card ID, with input, command, expected vs actual, next fix
```

Send each agent: the approved base SHA, its brief link, its prerequisite
evidence, its F-numbers from `MISTAKES.md`, and the return format. A bare GitHub
link is not enough — cards 016 and 007 both fail that way.

**Two rules that keep this honest:**

- The builder never marks its own card accepted. A second agent reviews.
- `schedule.csv`, `release.json` and `MISTAKES.md` are release-owner only.

---

## Reality check on team size

Maximum cards available in any single round is **7** (round 37). Thirteen rounds
have exactly **one** card. That means:

- **3–5 agents** is the sensible crew. One builder per card, one reviewer, one
  integrator.
- **20 agents cannot be used.** They would idle, or break dependency order and
  produce work that gets discarded.

**Copy-ready text for each set:** [DISPATCH_TEXT.md](DISPATCH_TEXT.md)

If you have 20+ agents and want them all productive, the honest use is
**redundant independent review** — two reviewers per card who never compare notes
until both have measured. That raises quality without breaking the graph.
