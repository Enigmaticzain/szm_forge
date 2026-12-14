# Plain-English glossary

Every term in this plan, in ordinary words. Read this once and the rest of
the documents stop looking like code.

## The words that confused you

### "Card"

Just means **one assignment**. Nothing more. There are 150 assignments, so
there are 150 "cards". The word came from the plan's author; it is the same
thing as "assignment 007" or "task 007".

I have started calling them assignments everywhere. If you see "card"
anywhere, read it as "assignment".


### "Round"

**One batch of assignments that can run at the same time.**

Assignment 015 needs 013 and 014 finished first. So 015 cannot start until
they are done. Everything that could start together is put in the same
round. If a round has 4 assignments, you can put 4 people on it at once.


### "Set"

**A group of rounds that belong to one stage of the project.**

Set 1 is the foundation work. Set 2 is the plate sketch. Set 7 is building
the gearbox. You finish a set, then move to the next set.


### "Prerequisite"

**Something that must be finished before this assignment can start.**

Assignment 015 lists prerequisites `013, 014`. That means 015 is on hold
until both 013 and 014 are accepted. This is the single rule that decides
your whole schedule.


### "Accepted"

**Someone independent checked the work and it passed.**

There are four states an assignment moves through:


| Status | What it means | Who can set it |
| --- | --- | --- |
| `Planned` | Not started | anyone |
| `In review` | Work submitted, waiting for a checker | the builder |
| `Accepted` | Checked by a second person and passed | **only you** |
| `Returned` | Checked and failed, go back and fix it | **only you** |

The builder is **never** allowed to mark its own work `Accepted`. That is why
the plan has a separate reviewer on every assignment.


### "Blocked"

**Cannot start yet, because something it needs is not accepted.**

An assignment is blocked when it has unaccepted prerequisites. Nothing else
blocks it. So "blocked" is not a judgement on the work — it is a queue
position.


### "Approved base"

**The exact version of the code everyone must start from.**


```text
86967f4b900bfefca1635a841a4810d6dd13e23f
```

If one person builds from this version and another builds from an older copy,
their work will not fit together. So every agent gets this same line.


### "F" numbers (F01, F15…)

**A known bug, from a numbered list of bugs.**

F01 was "DXF import changes a drawing's physical dimensions". F15 is the bug
I found last session: "open sketch still produces a solid". Every bug has a
number so it can be tracked until it is proven fixed. The full list is in
`MISTAKES.md`.


When an assignment says **defects: F15**, that agent must fix and prove F15
as part of its work.


### "dispatch.py"

**A small script that checks whether an assignment is allowed to start.**


```bash
python3 agent_plans/75-day-plan/dispatch.py --card 015   # is 015 ready?
python3 agent_plans/75-day-plan/dispatch.py --prompt 015 # print the brief
```

It only reads. It never changes anything. If it says the assignment is not
ready, do not send an agent — the agent would just report failure.


---

## Worked example, using assignment 007 exactly as it appears in the schedule


```text
Assignment number : 007
Title             : Normalize mixed-unit viewport operations
Who builds it     : Desktop geometry engineer
Needs finished    : 003, 005
Bug to fix        : (none)
Status now        : Blocked
```

Read as plain English:

> Assignment 007 is "Normalize mixed-unit viewport operations". The Desktop
> geometry engineer builds it. It needs assignments 003 and 005 accepted
> first. There is no bug number attached. Right now it is marked Blocked,
> even though 003 and 005 are accepted.


That last part is the problem you and I keep hitting: 007 is marked Blocked by
mistake. Its real prerequisites are done, so it should be `Returned` (free to
start). That is a one-word fix in the schedule.

