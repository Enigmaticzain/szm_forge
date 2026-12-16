# SZM Forge · Assignment 134 · Ship a scalable rights-cleared catalogue pack

Day 67 · 15 Feb 2027 · Wave 5 · Advanced engineering, the virtual workshop and release

**Implementation owner**  Parts library engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 134`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Identify the hardware and validation range. Keep measured results separate from estimates and untested devices.

## Required inputs

- 032 · Record redistribution rights for each part source
- 035 · Build a versioned family generator
- 036 · Specify and inspect a full thread profile
- 038 · Classify shaft fits from signed tolerance limits
- 039 · Provide a searchable offline part catalogue
- 040 · Install and roll back verified library packs
- 054 · Report a dimensional tolerance stack

## User outcome

Give the user a large usable offline library with meaningful engineering detail and searchable limits.

## Start in these repository paths

- src/Scene/ComponentCatalog.cpp
- ai_service/data/virtual_workshop_catalog.json
- cad_service/documents.py

## Implementation

1. Prepare at least eight usable families, such as bolts, nuts, washers, rods, bearings, shafts, keys and spur gears. Keep permitted catalogue entries distinct from generated variants and placeholders.
2. Target 1,000 unique buildable choices across those families. Count normalized parameter tuples after filtering for units, standards, material and fit. Batch-build each counted variant and store a geometry check and manifest hash.
3. Select minimum, middle and maximum sizes per family for an independent dimensional audit. Include both hands of a thread, tolerance limits, bearing interfaces and a gear tooth section. Publish exact coverage and omitted rows.

## Sources to reuse

- FreeCAD Fasteners — Compare eligible fastener families, geometry parameters and source notices. https://github.com/shaise/FreeCAD_FastenersWB/tree/101c030a2d86cd9481f981e7efb92a7313135356
- CadQuery — Construct or independently measure representative solids in a separate reader. https://github.com/CadQuery/cadquery/tree/037c089c891b346ef7522dafad7cbea5d933f960

## Return to the release owner

- Installable versioned pack, offline search index, notices and rollback manifest.
- A coverage report with raw, deduplicated, built and independently measured counts by family.

## Independent acceptance checks

1. Every counted choice builds and resolves its licensed source or authored generating rule. A failed build, cosmetic duplicate or invented supplier SKU is excluded.
2. Audit at least 24 stratified samples and compare against independent references. Report actual count and remaining deficit if the target is missed.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 134` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 134. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
