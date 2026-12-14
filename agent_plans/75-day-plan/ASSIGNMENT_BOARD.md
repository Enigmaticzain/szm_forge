# SZM Forge · December 14 handoff

**14 accepted · 3 in review · 3 blocked · 130 waiting · 0 ready for new implementation**

Use the [24 parallel jobs](PARALLEL.md) for current work and the [integration findings](INTEGRATION_REVIEW.md) when reviewing returns. The [17 sets](WORK_SETS.md) describe dependencies across all 150 assignments. A date, a round and a clean Git merge each tell you something different. Only a successful `dispatch.py --prompt NNN` on the current plan permits a new numbered implementation.

## Which checkout to use

| Purpose | Revision | Why |
| --- | --- | --- |
| Read decisions and run dispatch | The current coordination checkout containing this page. [Source record](https://github.com/Enigmaticzain/szm_forge/tree/62c65fc68bfc74d971c2d8df0ee62d724863c758/agent_plans/75-day-plan) | The source record lives on an older product line. This checkout carries its release decision, schedule, mistakes and evidence unchanged on top of #48. |
| Reproduce the product and branch for approved changes | [86967f4b900bfefca1635a841a4810d6dd13e23f](https://github.com/Enigmaticzain/szm_forge/pull/48) | The approved Linux product tree is `a47ff477d175814a097c3e418a10571e999038ce`. Its embedded plan predates the decision and still prints HOLD. |
| Review #37, #49, #50 or #51 | Exact review heads in [the findings](INTEGRATION_REVIEW.md) | Each is evidence for specific work. Only the release owner can promote a combined build. |

If the product checkout shows HOLD, keep it intact. Check the decision in the coordination checkout. Do not change any status to make a command pass. A stale ZIP, the tip of main or a draft PR is insufficient to start a new implementation.

```sh
# From the coordination checkout with Git history available
python3 -B agent_plans/75-day-plan/dispatch.py
python3 -B agent_plans/75-day-plan/dispatch.py --card 016
python3 -B agent_plans/75-day-plan/parallel.py
python3 -B agent_plans/75-day-plan/parallel.py --brief P01
```

## Decisions for the next integration

| Existing assignment | Current evidence | Action and downstream effect |
| --- | --- | --- |
| 007 · Blocked | [#49](https://github.com/Enigmaticzain/szm_forge/pull/49) supersedes the old #25 blocker note. Seven paths conflict and two checks fail. | Keep one owner for #49. Repair the browser test and adapt to the 005 contract and 003 export code. Independently check projection, picking, movement and saved coordinates. Acceptance permits review of 018. |
| 015 · Blocked | 013 and 014 passed. [#37](https://github.com/Enigmaticzain/szm_forge/pull/37) uses a different feature contract. | Prepare and check independent fixtures. Obtain a single adapter owner before editing shared files. Preserve feature IDs and document revisions across resize, suppression, missing datums and reopen. |
| 016 · In review | [#51](https://github.com/Enigmaticzain/szm_forge/pull/51) proposes a repair for F15. The receiver suite is `tests/test_cad_mass_properties.py`. The recorded `tests/test_mass_properties_016.py` path is stale. | Assign an independent reviewer. Repeat both backends including malformed profiles, stored data, transformed inertia and density. Acceptance permits review of 019. |
| 018 and 019 · In review | 018 needs 007. 019 needs 016. | Prepare independent controls now. Rerun the existing submissions on the accepted combined code before either decision. |
| 020 · Blocked | 008 and 017 accepted. 015 and 018 missing. | Keep #39 separate. Prove configure, link, alignment, mating, undo and reopen before accepting the joint. |
| 023 · Waiting | 004 and 014 accepted. 015 and 016 missing. | Check eligibility as soon as both clear. 020 is not a prerequisite. |

## Owner and reviewer responsibilities

- The original owner controls `schedule.csv`, `release.json` and `MISTAKES.md`. Only that owner records status changes, evidence or a new product SHA. A review package never increments the 150-assignment count.
- The integrator checks current branches for competing work, grants one writer per path and replays evidence on the combined revision. Resolve the shared `cad_service/main.py` boundary between 015 and 016 before scheduling writes. Keep PR #50 tooling and the #49 viewport changes with their existing authors.
- After each recorded decision, rerun the dispatcher. A returned assignment keeps its ID. Pass on failing input, exact command and exit, expected and actual values with tolerance, and smallest next fix. Resume from a checkpoint if an agent stops.
- Approved scope covers tested Linux software. Hardware, measured-data permissions, device access and engineering review still need independent evidence. No physical qualification, full assembly signoff or release follows from this queue.
