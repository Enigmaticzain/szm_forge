# SZM Forge · 75 days to a verified engineering workbench

**11 December 2026 to 23 February 2027.** Two numbered assignments per calendar day, 150 in total. Day 1 is an illustrative kickoff date. A later start shifts the dates together. The numbered dependencies and acceptance tests stay the same.

## Start here

**The hold is lifted within a stated scope.** On 14 December 2026 the release
owner approved `86967f4b900bfefca1635a841a4810d6dd13e23f` (tree
`a47ff477d175814a097c3e418a10571e999038ce`) as the common receiving revision
and accepted assignments 001 through 005, 006, 008 through 014 and 017 on
independent evidence. See [the assignment board](ASSIGNMENT_BOARD.md) for what
is free to hand out now.

1. Branch every assignment from the approved base. Do not start from `main`, an older
   kit ZIP or a branch label, and do not replay the original assignment branches
   or the divergent PR #46 head.
2. Check an assignment with `python3 agent_plans/75-day-plan/dispatch.py --card NNN`
   before assigning it. An assignment whose prerequisites are not `Accepted` will be
   refused by `--prompt`, so an agent that skips this step wastes its session.
3. Return a failed review to the same ID with the failing input, command,
   expected units, actual value and smallest next fix. Never open a replacement
   assignment number.
4. Keep `schedule.csv`, `release.json` and `MISTAKES.md` under the release
   owner only. Agents return evidence; they do not edit the schedule or mark
   themselves Accepted.

Two limits carried forward, both recorded in the board: 004 was verified with a
no-op `libGL.so.1` linkage stub on a host without `libgl1`, and the 001
hardware, device, dataset and engineering-review reservations are still
unrecorded. No physical or measured-data capability is claimed.

[Browse the 150 briefs](assignments/) · [Track all 75 days](schedule.csv) · **[Assign assignments to agents](ASSIGNMENT_BOARD.md)** · **[Work set by set](WORK_SETS.md)** · **[Copy-ready dispatch text](DISPATCH_TEXT.md) · **[Plain-English glossary](GLOSSARY.md)**** · [Review F01–F14](MISTAKES.md) · [Choose sources](SOURCES.md)

The assignment numbers belong to this schedule. Follow the [project roadmap](../roadmap_2026-12-07/plan.md) for the technical specifications and [ownership rules](../roadmap_2026-12-07/EXECUTION.md) for shared files.

To build the offline version from a checkout, run `python3 agent_plans/75-day-plan/build_kit.py` from the repository root. Extract `SZM-Forge-75-day-agent-kit.zip` from the working directory and open `index.html` to search, filter, copy or print assignments. The ZIP also contains one combined Markdown file.

## The Day 75 product

A designer can describe a machine, choose sourced components, inspect geometry down to thread form, assemble and constrain it, ask the AI to propose a design change, run a real engineering experiment, compare alternatives and reopen the same project. Desktop is the primary workspace. AR and VR use the same parts, dimensions, revisions and results. The default design and reference experiments must have a free, locally runnable path.

Use a bolted plate, a two-stage gearbox, a motor-driven fan and duct, and advanced benchmarks for a motorsport suspension corner, a cooling duct and a civil aerospace instrument mount to judge the product. The final reviewer also changes a requirement that the builders did not see. The AI must adapt the actual project or correctly explain the missing information. A narrated demo, catalogue count or language-model score alone cannot close the release.

The 75 days target a usable release with a stated engineering envelope. Expert-equivalent design of an entire Formula 1 car or flight vehicle would require many additional disciplines, experimental data and qualification. Record precisely which loads, models, materials, boundary conditions, accuracy limits and devices passed. Expand from that evidence one engineering decision at a time.

## What already exists

The December 13 review used `56e23a34bd31f726063f13ae99ca53b97a2b7509` on `fix/release-candidate-hardening-2026-12-13`. It contains [#44](https://github.com/Enigmaticzain/szm_forge/pull/44), the release candidate and 17 of the 20 submitted assignment heads listed in their assignments. The old main snapshot `01ec46730` and the three-commit mailbox are historical references. Do not reapply the mailbox or remerge the source PRs. Inspect changes that reached the receiving tree and retest the actual workflows.

Only the release owner changes [release.json](release.json) and [schedule.csv](schedule.csv). Set approved_base to the full common receiving SHA only after review, link approval_evidence and keep review_base as the historical checkpoint. To reinstate a hold, clear approved_base to JSON null and record why. Never substitute a PR number, a local working copy, an unreviewed merge or a branch label for the approved SHA.

Reuse the CAD kernel and STEP fixtures, mechanical port and gearbox work in PR #19, the external solver fixtures, the independent AI evaluation in PR #15, and the parametric-parts/KiCad branch before adding new systems. PR #22 proposes moving the desktop React UI from `new ui/` to `desktop-ui/`. Assignment paths are inspection points at the cited revision. Resolve moves using Git history and feature symbols. A branch report or an installed library establishes a starting point; the receiving agent must exercise the integrated application. [Mechanical PR](https://github.com/Enigmaticzain/szm_forge/pull/19) · [AI evaluation](https://github.com/Enigmaticzain/szm_forge/pull/15) · [UI path proposal](https://github.com/Enigmaticzain/szm_forge/pull/22)

## Delivery calendar

| Days and assignments | What the user must be able to do | Release owner's decision |
| --- | --- | --- |
| 1–15 · 001–030 · 11–25 Dec | Import a dimensioned drawing, edit a plate, place matching fasteners, and measure exported and reopened geometry. | Accept the bolted plate only if physical size, thread hand, joint identity, bounds and BOM agree with an independent measurement. |
| 16–30 · 031–060 · 26 Dec–9 Jan | Search an offline parts library, inspect fits and tolerances, constrain a gearbox and drive it with actual input. | Accept a gear tooth edit only if geometry, gear ratio, BOM, collisions and affected results update together. |
| 31–45 · 061–090 · 10–24 Jan | Send actual project geometry and loads through real solvers; compare a gearbox and a motor/fan experiment. | Accept each stated physics capability against its independent reference, convergence or conservation checks and declared envelope. |
| 46–60 · 091–120 · 25 Jan–8 Feb | Ask the engineering AI to change the machine, inspect its evidence, approve or undo the edit, rerun a solve and examine manufacturing implications. | Accept on a blinded design challenge with a traceable tool result, not the model's description of what it did. |
| 61–75 · 121–150 · 9–23 Feb | Exercise motorsport and civil aerospace cases, inspect at scale, replay measurements, and install and operate the app on a clean machine. | An independent reviewer accepts each capability on the packaged revision. Publish working scope, failed cases, measurements, supported hardware and reproduction instructions. |

## How to assign the work

1. From the checkout, run `python3 agent_plans/75-day-plan/dispatch.py`. To inspect one assignment, add `--card 021`. The tool reads all 150 files, checks IDs and prerequisites and shows which inputs still need review. It does not fetch or change GitHub.
2. For a ready assignment, use `python3 agent_plans/75-day-plan/dispatch.py --prompt 023` with the requested ID. This verifies prerequisite ancestry in Git before printing the brief. If the checkout is shallow, fetch the approved refs and history. Record the owner, reviewer and exclusive write paths, then move the assignment to Assigned. If already claimed or in review, resume that work. A saved copy from an older ZIP never authorizes a new start.
3. Work in isolated branches. Share evidence, never a mutable worktree. Keep one writer per shared file. Concurrency is limited by available review time and disjoint ownership. Do not start 20 sessions to fill a calendar.
4. The owner records the status as Planned, Assigned, In review, Accepted, Returned or Blocked. An Accepted row needs its actual integrated receiving commit under Head SHA and independent proof under Review evidence. If squashed, use the reviewed squash commit. Preserve the original PR link. A branch head or green unit test alone cannot close an assignment.
5. For a failed review, return the same ID with the input, command, expected units, actual value, patch or log link and smallest next fix. Change a Blocked assignment to Returned only when its specific blocker has a resolution and the owner authorizes a retry. The checker still requires all prerequisites. Rebuild the offline kit after each decision. Old kits remain historical snapshots.

## Staffing, time and zero-cost operation

The schedule assumes two implementation slots, an independent QA slot and a release/integration owner each day, including weekends. A person or provider can cover multiple roles at different times; the author cannot be the only approver of its change. For capacity planning, budget two six-hour implementation slots per day. Target roughly four to five productive agent-hours per assignment on average and leave the balance for integration and returns. Reserve reviewer availability daily and arrange domain reviewers, real-device access, representative hardware and measurement data in week one. Long numerical solves should run asynchronously, with a reproducible input deck and cancellation.

A missed day is not a reason to mark an assignment complete. Keep the last passing release candidate, move a free agent to an independent assignment, and reforecast the blocked milestone from measured throughput. Prefer a reduced supported operating range with good evidence over silently relaxing the numerical tolerance. Publish a partial capability only as such. The date is a target; a failed final gate remains open.

Run core editing, small reference solves and a small AI configuration on owned hardware. Use GitHub for code review and CI within available quotas. Use Colab or Kaggle only for optional public/synthetic evaluation or a licensed fine-tune; free compute can be unavailable, time-limited or quota-limited. Save checkpoints and hashes and maintain a local CPU smoke path. Preview measured download, CPU, RAM, disk and runtime before enabling larger packs. Report hosted fees, device purchases and human testing separately from the free software path.

## Reuse order for every agent

Start with the verified receiving tree, then an unmerged Forge branch with a relevant fixture. Run the same fixture on its original SHA and the receiving SHA. Next compare a maintained upstream package behind a narrow adapter. Vendor the smallest justified component only when packaging, offline use or measured performance requires it. Reuse CAD, meshing, numerical solvers, inference and file formats; keep project identity, units, edits, evidence and the user's workflow under Forge's control.

Apply the team's Reverse Engineer Anything workflow to a closed-source reference by starting with a behavior specification. Observe a permitted public workflow, write its inputs, outputs, edge cases and exchange-format expectations, turn them into independent tests, then implement the behavior with licensed components or original code. Put observed behavior, inference and new implementation in distinct fields. Free access, a downloadable mesh, a public dataset, model weights and source code can each have different redistribution terms.

A candidate source record includes URL, immutable release/hash, license and notices for code and for the actual data/assets/weights, local size, maintenance status, compatibility experiment, output comparison and an owner. In standards-based libraries, record the edition, units, tolerance system, permitted source for dimensions and derived geometry rules. Label computed variants and actual catalogue parts separately. Count unique supported family/size/grade/fit combinations only after the compatibility filters run. Ship only the rights-cleared subset and keep a manifest of omissions.

## Day 75 acceptance scorecard

| Capability | What the reviewer must hand back |
| --- | --- |
| Detailed catalogue | A target of at least 1,000 unique buildable choices across eight or more families, with a coverage manifest per family with supported sizes, materials, standards/editions, provenance and missing fields; a stratified dimensional audit of independently measured instances. For bolts, inspect diameter, pitch, lead, starts, hand, included angle, crest/root flats or radii, tolerance class, threaded length, drive/head, body material and derived mass where applicable. |
| Geometry, assemblies and persistence | A clean-install screen recording and saved projects. Compare true lengths, joint endpoints, world bounds and mass/BOM before and after edits, save/reopen and exchange. Files with ambiguous units require a visible decision or warning. |
| Engineering physics | Versioned mesh/deck, solver binary/version, material source/range, BCs, reference result, tolerance chosen before running, measured error and limitations. Check refinement, equilibrium or an appropriate independent invariant. An unsupported solver must fail visibly. |
| Engineering AI | A held-out prompt/fixture set, model/provider and dataset revisions, structured tool traces, valid proposed edits, evidence citations, numerical accuracy, refusal/ambiguity cases, stale-input rejection and undo. Record failure rates by task; any critical wrong action blocks that action class. |
| Scale and access | Desktop works on a documented machine and opens reference projects without a paid account. VR and AR claims require actual supported device measurements for scale, tracking loss, input and return to desktop. Record RAM, response times, storage and compute costs per profile. |
| Advanced engineering | A reproducible suspension or duct case and an aerospace instrument-bracket case with an independent reference, operating limits and a reviewer qualified to assess the comparison. Identify which predictions are analytic, simulated, empirically correlated or still exploratory. |
| Promotion | Immutable release SHA, build and packaged binary hashes, independent rerun, supported-feature matrix, license notices, known issues and rollback to the prior release. Replay all ten audit findings. At kickoff, seven require repair or triage, two repairs await integration, and one fix is on main. |

## From the Day 75 release to full-system engineering

Use the Day 75 evidence matrix to choose the next subsystem. Product scope, engineering evidence and machine-specific approval are separate decisions. Each row below has an owner, an independent comparison and a condition for advancing. Estimate the next release after measuring throughput on the first 150 assignments.

| Qualification stage | What agents implement or integrate | How the release owner accepts it |
| --- | --- | --- |
| Expand the component library · library and metrology leads | Extend the pack contract to bearings, seals, springs, belts, hydraulic components, motors, sensors and vendor-neutral controls. Record port types, temperature and load limits, performance curves and failure conditions. Use authorized supplier records where available, generated families otherwise. | For each new family reproduce a dimension, an interface and an operating-limit check from an independent source. Report distinct measured, manufacturer-specified and generated coverage. |
| Extend the motorsport model · vehicle dynamics lead | Assemble four suspension corners, chassis, tires, steering and powertrain in a generic vehicle. Use [Chrono Vehicle](https://projectchrono.org/vehicle/) as the independent multibody comparison. Add one measured maneuver at a time, from steady-state to transient. | Freeze tire and vehicle configuration and separate calibration runs from held-out runs. Reproduce wheel travel, steering response, speed and uncertainty on the held-out maneuvers before claiming whole-vehicle dynamics within that envelope. |
| Couple thermal, structural and aerodynamic systems · multiphysics lead | Reuse the qualified duct model for cooling, map thermal and pressure loads onto structural faces, and check units, coordinates and conservation through the transfer. Examine [preCICE](https://precice.org/) when the exchanged boundary or iteration needs it. | For each transfer, compare both sides of the interface and run mesh, time-step and sensitivity checks. Correlate predictions against the actual assembly on a permitted bench or wind-tunnel dataset. |
| Expand civil aerospace coverage · space systems lead | Add instrument power budgets, enclosure heat paths, structural interfaces and time-dependent environmental cases to a civilian research payload. Use thermal balance data and modal tests for the actual configuration. Model an assembly change and trace which budgets and tests it invalidates. | An independent discipline reviewer approves each tested envelope. Spacecraft-level credit requires representative subsystem interfaces, held-out experiments and explicit uncertainty for the configuration being evaluated. |
| Build the whole-machine design loop · AI and systems leads | Have the AI turn a measurable brief into competing architectures, interface and mass/power budgets, assembly alternatives, experiments, manufacturing constraints and explainable trade-offs. Reuse the existing agent tools, [OpenMDAO](https://openmdao.org/) and local inference adapters. | Blindly vary a requirement, include an infeasible brief and test a different machine family. A second team must reproduce the edits and final quantities from the saved project. Failed predictions become numbered defects with a new fixture. |
| Qualify a domain for production use · domain owner and independent reviewer | Version the requirements, data, manufacturing assumptions, tolerances, operating envelope and verification matrix for a named machine and use case. Assign an accountable domain reviewer and resources for representative physical tests. | Release only the capabilities that passed the declared programme. Archive the exact evidence and operating limits so the next domain reuses proven components and earns its own accuracy claims. |

## Return format for each assignment

Return the assignment ID, base and head SHA, changed paths, reused source revisions and notices, setup and exact commands with exit codes, a minimal project fixture, and expected versus observed results with units. Include one passing case, one meaningful failure case, affected paths in the UI, resource measurements when applicable and remaining limitations. The reviewer records Accept, Return or Block with one evidence link. Use the same source files in a private handoff if the receiving AI cannot access the project Pages.
