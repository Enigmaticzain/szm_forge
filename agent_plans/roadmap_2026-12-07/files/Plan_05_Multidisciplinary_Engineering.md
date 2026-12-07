# Plan 05 — Multidisciplinary Engineering

**Priority and agent:** P1 | Arena domain sessions; shared port reviewer

**Status at 2026-12-07:** Workbenches integrated; domain coverage and coupling incomplete.

**Dependencies:** 05A now; 05B G1/G4; 05C G3 and validated individual domains.

## Evidence and retained work
Integrated report: 25 electrical calculators, DC MNA, RF lab, 88 materials, chemistry and thermal/fluid foundations. Actual AC/transient ngspice and CFD unverified.

Retain the product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_05_Multidisciplinary_Engineering.md); this revision supersedes its execution ordering/status, not history.

## Remaining execution batches

- **05A:** Independent tickets: 05.1 electrical schematic/net graph, DRC/ground, divider, RC/AC/transient via 04; 05.2 PCB/firmware boundaries with pinned symbols/footprints; 05.3 conduction/convection/radiation; 05.4 fluid properties, pipes/pumps/fans, regime and conservation; 05.5 cited materials, uncertainty, anisotropy/composites/fatigue separately; 05.6 reaction balance, RDKit informatics, thermodynamics/equilibrium/kinetics separately; 05.7 ray/lens optics, wave optics separate; 05.8 acoustics/modal fixtures; 05.9 controls/PID/time base and FMI evaluation. Reuse actual code.
- **05B:** Integrate domain UI with project entities, typed ports, provenance/units and validation. External engines via 04, not new registry. Virtual instruments reflect actual solver state; unsupported modes fail visibly.
- **05C:** Motor→shaft→load→heat with explicit electrical/mechanical/thermal power, losses and time units. Verify energy balance and disconnection; expand one tested edge at a time.

## Acceptance gates
Separate registry entry, workflow, source/range/units, benchmark and invalid case per domain. KCL and thermal/fluid conservation, motor energy balance, incompatible port rejection.

## Write ownership
Domain modules/UI/fixtures; 04 solver internals, 03 connection semantics, 01 project authority.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and prior supporting contracts. Claim assigned batch only, verify approved code SHA and isolate branch/worktree. Inspect existing implementation and tests, reuse pinned license-reviewed components, avoid duplicate authority; coordinate shared files. Use code-review-graph, szm-feature-reconstruction and specialists if available; report failure and fall back to source/test inspection. Implement actual functionality or independently runnable tests; launch app where supported. Push safe tested increments. Report base/head SHA, commands/exit codes, CI links, test scope, numerical tolerance, observed UI, resource usage and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_05_<batch>.md. No fabricated success, hidden failures, direct main merge or destructive changes.
