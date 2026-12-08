# Plan 01 — Unified Project and Application

**Priority:** P0 · **Status:** Proposed · **Depends on:** Plan 00's protected baseline; parallel with early CAD/gearbox fixture work.

## Outcome

Every supported workspace edits and displays one saved engineering project, rather than maintaining independent copies of geometry, properties, selection, simulation and history.

## Work packages

1. Map every executable/UI/service entry point and confirm which one users actually launch. Compare existing shells on the same workflows, accessibility, performance and maintenance cost; document an architecture decision before consolidating.
2. Specify service ownership and boundaries: UI presents; project core owns persistent engineering state; geometry owns authoritative solids/history; solver adapters own job execution/results; AI calls typed tools but cannot bypass project validation; persistence owns versioned serialization.
3. Define a versioned project schema: stable IDs, units/frames, parameters/features, B-rep and derived mesh references, materials/provenance, assembly parts/ports/joints, solver cases/results, revision/history, assets and migration version.
4. Define typed project commands/queries for create/update/delete/select, geometry, constraints, material assignment, solver submit/cancel, import/export, persistence, undo/redo and plugin capability discovery.
5. Specify dependency invalidation: which geometry/parameter/material/load changes stale downstream meshes, mass, BOM, solver results and AI context; stale derived data must not render as current.
6. Define shared workspace UX contracts for navigation, selection/picking, property editing, units, errors/loading/cancellation, keyboard focus, accessibility and screen size.
7. Implement one authoritative state owner and transaction/error semantics. Use deterministic commands/events where justified; do not make a database or event-sourcing framework a prerequisite without evidence.
8. Add persistence with atomic writes, schema validation, explicit migration, crash recovery and import/export round trips. Collaboration is later.
9. Connect retained workspaces through the same command/query contract; add undo/redo only when edits can be replayed and safely rolled back.

## Architecture decision record

Before removing, merging or deprecating an existing frontend/service path, record the evaluated options, user workflow evidence, ownership boundaries, migration path, compatibility impact and rollback strategy. Start Plan 10 with a minimal schema fixture and evolve it through explicit migrations rather than waiting for a complete schema.

## Acceptance criteria

- Create/edit a test part in one workspace; see the identical ID, parameters and material in another.
- Save, close, reopen and compare canonical project data and derived view.
- Invalid commands and migrations produce actionable errors without partially mutating the project.
- Undo/redo correctly reverses and reapplies a sequence; interrupted save leaves a valid prior or new file.
- UI contract tests cover state synchronization; schema migration tests cover supported prior versions.
- The architecture decision and ownership map are reviewed before consolidation; UI tests cover pointer/keyboard selection, units, pending/error/cancel states and stale-result invalidation.

## Decisions held open

Do not assume React or native UI is the sole shell based on README. First verify which executable users actually launch and compare `desktop-ui`/`webui`/native interfaces. Do not impose event sourcing or a database if a simpler transactional model meets requirements.

## Risks

Loss of existing project files, breaking schema evolution, duplicate geometry ownership and large project load times. Mitigate with fixtures from every known format, explicit migrations, round-trip tests and non-destructive backups.

## References / evidence

- Local evidence: README describes React desktop mode and legacy ImGui fallback; CMake has `SZM_USE_REACT_WEBVIEW`, `SZM_BUILD_WEBUI` and full desktop options; both web UIs declare separate frontend dependency sets.
- Acceptance tests are proposals, not existing tests.
- Reference implementations: React/Three.js are already present in manifests; assess exact installed versions and licenses before consolidation.
- See shared [open-source and license notes](../plan.md#open-source-reference-and-license-notes).
- Contract detail: [ARCHITECTURE_CONTRACT.md](../ARCHITECTURE_CONTRACT.md).
