# SZM Forge · Assignment 122 · Lock reference measurements before tuning

Day 61 · 09 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Validation data steward

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 122`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 090 · Accept the gearbox and fan reference experiments
- 120 · Accept the requirement-to-verified-design workflow

## User outcome

Give the solver and AI teams a matched validation case and a blind comparison they cannot accidentally train on.

## Start in these repository paths

- ai_service/solvers/benchmarks/fixtures.py
- training/DATASET_SOURCE_STATUS.md

## Implementation

1. Fetch the published backward-facing-step pressure/velocity files and the temperature-step record at pinned revisions. Verify authorship, licensing, applicable units and boundary conditions separately for each source.
2. Build a manifest that distinguishes measured and simulated records. Preserve original checksums, data dictionaries and a coordinate/time conversion table. Block redistribution when terms are unclear and provide a fetch recipe instead.
3. Before any tuning, assign calibration and held-out cases or time intervals by run or physical regime. Freeze the decision-relevant error metrics, sensor uncertainty, tolerance rationale and evaluation hash with the independent reviewer.
4. Reconfirm access to the civil mount fixture and optional calibrated vibration measurements from the Day 1 booking. Reserve two first-use participants and a device operator for the final week now.

## Sources to reuse

- Turbulence Modeling Resource backward-facing step measurements — Select experimental files such as cf.exp.dat and compare their field definitions with the benchmark description. https://github.com/tmbwg/turbmodels/tree/20a39f549dbff988a6accc421ac84dafc4487695/Backstep_validation
- TCLab step-response series — Inspect Time, T1, T2 and Q1 against the linked experiment notes and retain the original series. https://github.com/jckantor/CBE30338/blob/93418114a42775804cd419126e6e1d09f609ee3d/notebooks/data/0B.99-Step_Test_Data.csv

## Return to the release owner

- Versioned data manifest and fetch/checksum command.
- Read-only blind fixtures plus written acceptance tolerances and evidence provenance.

## Independent acceptance checks

1. A repeated fetch verifies all approved hashes. A changed file or unknown quantity fails ingestion visibly.
2. Prove partition IDs do not overlap and the evaluation data are absent from the model-facing sources.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 122` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 122. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
