# Plan 08 — Digital Twins, Robotics and Engineering Assets

**Priority and agent:** P2 | Arena asset/robotics specialist

**Status at 2026-12-07:** Simulated telemetry and workshop integrated; real twin/asset/robot validation incomplete.

**Dependencies:** 08A now; 08B G1/G3; 08C G4 plus separate safety gate.

## Evidence and retained work
Virtual workshop 4305e861e and integrated report; prior SimReady inspection incomplete. Visual asset does not imply physical metadata.

Retain product scope and reference sources in the [previous specification](../../roadmap_2026-12-06/files/Plan_08_Digital_Twins_and_Robotics.md); this supersedes execution ordering/status, not history.

## Remaining execution batches

- **08A:** Separate simulated/recorded/live read-only/control channels; source IDs, time/units/sample rate, quality/staleness, clock, latency/retention. Deterministic replay and virtual sensors/actuators with ranges/noise/saturation/failure. Selective SimReady and comparable GitHub/HF assets: exact revision/license/hash, geometry, units, frame, mass/inertia, friction, joints/limits; missing remains unknown. No bulk downloads. USD/URDF fixture with explicit loss/provenance.
- **08B:** Canonical entity/port mapping, robot kinematics/controller and virtual commissioning via selected validated engine. Calibration/discrepancy/state estimation, uncertainty and optional authenticated read-only MQTT/OPC UA. Disconnect never zero/normal.
- **08C:** Predictive maintenance only with measured labels and false-positive/negative evaluation; physical control disabled by default, threat model, HIL, interlocks/emergency stop and explicit operator approval.

## Acceptance gates
Deterministic replay/stale/disconnect tests, real small asset samples with provenance and unknown fields, virtual commissioning with verified model; no hardware claim without evidence.

## Write ownership
Telemetry, asset mapping, robotics/virtual sensors; 09 workshop UX, 11 registry.

## Execution and handoff
Read ../plan.md, ../EXECUTION.md, ../BASELINE_AND_GATES.md and prior supporting contracts. Claim assigned batch only; verify approved code SHA and isolate branch/worktree. Inspect existing code/tests, reuse pinned license-reviewed components, avoid duplicate authority and coordinate shared files. Use code-review-graph, szm-feature-reconstruction and specialists if available; record failure and fall back to scoped source/test review. Implement actual working increments, launch app where supported and push safe tested work. Report base/head SHA, commands/exit codes, CI links, scope, tolerance, observed UI, resource usage and blockers in docs/reports/ROADMAP_2026-12-07_PLAN_08_<batch>.md. No fabricated success, hidden failures, direct main merge or destructive changes.
