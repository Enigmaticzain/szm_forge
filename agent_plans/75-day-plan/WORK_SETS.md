# Work sets — how to run 150 assignments with a team

**17 sets · 57 dependency levels · 150 assignments.** The table groups assignments by their earliest possible level. They still need individual approval, compatible write paths and acceptance of the listed prerequisites. Check each ID after an owner decision. A later level can have an eligible assignment while another earlier task is under review.

Use the [assignment board](ASSIGNMENT_BOARD.md) to distinguish the plan checkout from the approved product. For current evidence work choose [one of 24 jobs](PARALLEL.md). Run `python3 -B agent_plans/75-day-plan/parallel.py` to check the snapshot and reproduce the graph counts.

## Progress today

```text
Accepted  : 001 002 003 004 005 006 008 009 010 011 012 013 014 017
           (14 of 150)
In review : 016 (carries F15), 018, 019
Blocked   : 007 015 020
```

---

## SET 1 — Foundations and the CAD kernel · DONE

| Round | Assignments | What it proves |
| --- | --- | --- |
| 01 | 001, 002 | Base frozen; metrology oracle |
| 02 | 003, 004, 006 | USD/thread repairs; exact kernel; DXF units |
| 03 | 005, 009, 011, 013 | Part contract; export routing; catalogue; sketch constraints |

All accepted. Set 2 has active review work.

---

## SET 2 — Persistence, plate sketch, first measurements

| Round | Assignments | Run these together |
| --- | --- | --- |
| 04 | **007**, 008 ✔, 012 ✔ | 007 blocked, see #49 |
| 05 | 010 ✔, 017 ✔ | both done |
| 06 | 014 ✔, 018 | 018 waits on 007 |
| 07 | **015**, 016 | 015 blocked, 016 in review |

**Use the existing submissions.** Review #49 for 007 and #51 for 016. Prepare the contract comparison for 015 using #37. An empty missing-input list alone does not make a blocked or in-review assignment ready.

---

## SET 3 — Assembly and the first joint

| Round | Assignments |
| --- | --- |
| 08 | 019, **020**, 023 |
| 09 | 021, 022, 024, 026 |
| 10 | 025, 027 |

Round 08 is the **first real bolted-joint milestone** — 020 assembles two plates
with the M8 set. Everything downstream of it assumes that joint works.

---

## SET 4 — Release candidate and catalogue foundations

| Round | Assignments |
| --- | --- |
| 11 | 028 |
| 12 | 029 |
| 13 | 030 |
| 14 | 031, 032, 062 |
| 15 | 033, 034 |

028 checks interruption and restoration. 029 builds the Linux candidate. 030 tests a fresh install. Assignments 032–034 require 030 directly or indirectly. Preserve the recorded dependencies.

---

## SET 5 — Catalogue families

| Round | Assignments |
| --- | --- |
| 16 | 035, 036, 038 |
| 17 | 037, 039, 040, 041, 042 |

Five assignments in round 17 — the widest point so far. Good place to use 5 agents.

---

## SET 6 — Fits, ports and joints

| Round | Assignments |
| --- | --- |
| 18 | 043, 044, 045, 046, 047 |
| 19 | 048, 049, 050 |

---

## SET 7 — Building the gearbox

| Round | Assignments |
| --- | --- |
| 20 | 051, 052 |
| 21 | 053, 054, 055, 056, 058 |
| 22 | 057, 059, 134 |

---

## SET 8 — Gearbox acceptance and solver inputs

| Round | Assignments |
| --- | --- |
| 23 | **060** |
| 24 | **061** |
| 25 | 063, 064, 065, 066 |
| 26 | 067, 068, 072, 074 |

060 appears as a direct input to 12 assignments. 061 appears in 10. Prepare reviewers for gearbox acceptance and experiment provenance ahead of these decisions.

---

## SET 9 — Solvers

| Round | Assignments |
| --- | --- |
| 27 | 069, 070, 076, 078 |
| 28 | 071, 077, 080 |
| 29 | 073, 075, 081, 082 |

---

## SET 10 — Reference experiments

| Round | Assignments |
| --- | --- |
| 30 | 079, 084, 086 |
| 31 | 083, 085 |
| 32 | 087 |
| 33 | 088 |
| 34 | 089, 137 |

137 depends on 040, 061, 088 and 134. The earlier catalogue pack 134 is in round 22.

---

## SET 11 — AI evaluation

| Round | Assignments |
| --- | --- |
| 35 | **090** |
| 36 | 091, 092, 094, 100, 124, 127 |
| 37 | 093, 096, 102, 104, 108, 110, 129 |

090 has 14 direct dependents. The next two levels contain six and seven assignments. Check shared-file ownership and approvals for each.

---

## SET 12 — Physics validation

| Round | Assignments |
| --- | --- |
| 38 | 095, 106, 114 |
| 39 | 097, 098 |
| 40 | 099, 113 |
| 41 | 101 |

---

## SET 13 — Deeper physics

| Round | Assignments |
| --- | --- |
| 42 | 103, 112, 138 |
| 43 | 105, 107 |
| 44 | 109, 111 |
| 45 | 115, 117, 118 |

---

## SET 14 — Adaptive design

| Round | Assignments |
| --- | --- |
| 46 | 116, 135, 136, 139 |
| 47 | 119, 141, 142 |
| 48 | 120 |

---

## SET 15 — Scale and access

| Round | Assignments |
| --- | --- |
| 49 | 121, 122 |
| 50 | 123, 126, 128, 143 |
| 51 | 125, 130, 131, 146 |

---

## SET 16 — Packaging and audit

| Round | Assignments |
| --- | --- |
| 52 | 132, 133 |
| 53 | 140, 144 |
| 54 | 145, 148 |
| 55 | 147 |
| 56 | 149 |

---

## SET 17 — Final handover

| Round | Assignments |
| --- | --- |
| 57 | 150 |

Assignment 150 has 149 ancestors and is the final release decision.

## Using a large team

The largest level has seven assignments. Across different levels the maximum number of pairwise independent assignments is 12 before considering ownership. The script computes this from the transitive dependency graph using a minimum chain cover. Exact availability still depends on the release decision and live schedule.

For more than 20 agents, split independent acceptance fixtures, evidence collection and integration checks into separate [review jobs](PARALLEL.md). Each agent returns its evidence separately. Count each parent assignment only once and reserve final acceptance for the owner after independent review.

[Round index](DISPATCH_TEXT.md) · [Glossary](GLOSSARY.md)
