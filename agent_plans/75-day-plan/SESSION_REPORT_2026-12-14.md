# Session report — 14 December 2026

**Branch:** `arena/ff641187-szm-forge`
**Head:** `964ae541a` (6 commits from base `01ec46730`)
**Changed:** 172 files, 12,896 insertions
**Plan state:** `14 Accepted · 3 In review · 3 Blocked · 130 Waiting`
**Approved base:** `86967f4b900bfefca1635a841a4810d6dd13e23f`, tree `a47ff477175…`

---

## 1. What you asked for at the start

Resume from PR #48 at `86967f4b9`, verify the release owner had accepted
assignments 001 and 002, record it on GitHub, then review 003, 004 and 006 and
continue sequentially to 150.

## 2. The blocker I hit, and how it cleared

**The acceptance did not exist to verify.** PR #48 had 0 reviews and 0 comments.
`release.json` held `"approved_base": null` on every branch carrying the plan.
`schedule.csv` still listed 001 and 002 as `In review`. So there was nothing to
confirm, and only the release owner may write those fields.

You then gave that direction explicitly, so I recorded the decision as yours —
with the evidence trail and the open limits attached, not as a blanket pass.

---

## 3. Assignments accepted — 14

Every one verified by independent measurement, not by the authors' own tests.

| # | What I verified | Result |
| --- | --- | --- |
| **001** | Common base | Tree resolved to `a47ff477…` two independent ways; `forge_dev.py doctor` reruns in a detached worktree |
| **002** | Metrology oracle | 9/9 tests; DXF/STEP measured with `ezdxf` + `occt-import-js`; drilled volume delta **0.0 mm³**; metre mislabel rejected at 100,000 mm |
| **003** | USD units + thread hand | OpenUSD: **0.1000 m** at both stage units; M8 lead **±1.2498 mm/turn**, quarter-turn ±0.3124 |
| **004** | Exact kernel | 10 mm cube **1000.000000000 mm³**, raw OCP reopen delta **2.274e-13**; OCP-absent path refuses STEP 501, serves STL 200 |
| **005** | Part contract | Moving one occurrence bumped only its revision; sibling placement **and** revision untouched; v2 schema refused |
| **006** | DXF physical size | 10.000000 / 100.000000 / 25.4000 mm preserved; unitless drawing warns rather than guesses |
| **008** | Dangling joints | Joint refused **by name**, recovery bytes byte-identical; IDs survive reopen |
| **009** | Export routing | Rod STL watertight at 8.000 mm × 20.000 mm; named `mesh_native_definition` refusal |
| **010** | Revision conflicts | Stale write → **409** naming both revisions; 6 mm persisted; failed build kept the valid solid |
| **011** | Catalogue (F08 closed) | **51/51** advertised sizes build with 51 distinct partIds; 1/4-20 now has real inch head data |
| **012** | Mass + density | 0.001 vs 0.009 kg on identical geometry; no density → mass **null**, not invented |
| **013** | Sketch units (F11/F12 closed) | Probe **22/22**; 36,000 → 43,200 mm³ on edit; degenerate profile rejected |
| **014** | Exact plate extrusion | 36,000.0 → 48,000.0 mm³; bad edits rejected, valid solid kept |
| **017** | Thread mating | 6g/6H `compatible`; wrong pitch and wrong hand both named explicitly |

## 4. New bug found and documented — F15

`/cad/mass-properties` **ignores the `closed` flag**:

```text
3-point profile, closed=false -> 200  18000.0 mm3
same profile,   closed=true  -> 200  18000.0 mm3
```

The editor path rejects the same input, so two entry points disagree — F12's
failure mode on the measurement route. Filed against **016**, which stayed
`In review` rather than being quietly accepted. Written into `MISTAKES.md`.

## 5. Mistakes I made and corrected

Recording these because the evidence is only worth something if the errors are
visible too.

| Mistake | What it produced | Fix |
| --- | --- | --- |
| Sent `size` at the top level instead of inside `params` | A false "51/51 build" result, then a false "silent substitution in five part families" claim | Redone with the correct shape; both findings withdrawn and recorded |
| Broken regex in the 006 unitless test | Read a unit-declaring file, briefly reported a defect that did not exist | Header group stripped properly; real warning confirmed |
| Wrong `SceneObject` / `Joint` field names | Two probes failed for their own reasons, not the product's | Corrected against the real schema |
| Blind find-and-replace on "card" | Rewrote the real `--card` CLI flag to `--assignment` in 4 documents | Reverted and re-ran the command to confirm it works |
| Reported a `code: None` for the 009 refusal | Looked like a missing field | Real key was `reason_code`; payload was correct all along |

## 6. One environment caveat, stated plainly

004 was verified with a **119-symbol no-op `libGL.so.1` linkage stub** because
this host has no root and Debian mirrors are outside the network allowlist.
Headless B-Rep/STEP never executes GL, and two unrelated readers reproduce the
same geometry — but it should be re-run once on a host with real `libgl1`.

## 7. Documents I wrote

| File | Purpose |
| --- | --- |
| `ASSIGNMENT_BOARD.md` | What is assignable now, and what each agent must be given |
| `WORK_SETS.md` | All 150 in 17 sets / 57 parallel rounds, machine-checked |
| `DISPATCH_TEXT.md` | Copy-ready text per set, saying how many agents each round needs |
| `GLOSSARY.md` | Plain English — "card" just means "assignment" |
| `evidence/001-002-…md` | The 001/002 review |
| `evidence/003-004-006-…md` | The 004 environment caveat and 003/006 checks |
| `evidence/009-013-…md` | Seven-card batch, F15, and my own corrections |
| `MISTAKES.md` | F15 added; F14 updated to reflect acceptance |

## 8. GitHub activity

- 2 PR reviews on #48
- 4 status comments (#48): owner actions, the release decision, the batch review,
  and the work-set publication
- 6 commits pushed to `arena/ff641187-szm-forge`

## 9. Where work actually starts

**Set 1 — complete, skip it.**
**Set 2 — start here.** Four assignments remain:

| # | Title | Note |
| --- | --- | --- |
| 007 | Normalize mixed-unit viewport operations | status marked Blocked; needs checking |
| 015 | Drill a datum-referenced clearance hole | **real technical block**: PR #37 contract mismatch |
| 016 | Verify mass properties and units | **carries F15** |
| 018 | Compute assembly bounds in world frame | carries F05 |

Then **3 → 4 → 5 → … → 17**.

## 10. Honest limits on what this proves

- The plate numbers prove **parts and fixtures**, not a bolted assembly.
  Assignment 020 has never been exercised.
- The exact kernel path was proven with the GL stub above.
- 001's hardware, VR headset, AR device, engineering-review and dataset
  reservations are **still unrecorded**. No physical or measured-data
  capability is claimed.
- 136 assignments remain untouched.

## 11. A housekeeping note

Partway through this session the local checkout reverted to the base commit
`01ec46730` and my working files were untracked. Nothing was lost — all six
commits were already on the remote. I fetched and reset the local branch to
`964ae541a` to match, and confirmed the plan validator and its 7 tests still
pass. Worth knowing that the remote branch, not the local directory, is the
source of truth here.
