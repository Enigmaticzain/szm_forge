# Plan 01 — Unified Project and Application

**Priority:** P0 · **Status:** Proposed · **Depends on:** Plan 00.

## Outcome

Every supported workspace edits and displays one saved engineering project, rather than maintaining independent copies of geometry, properties, selection, simulation and history.

## Work packages

1. Map existing app entry points and choose a supported user-facing shell using a feature/workflow comparison, accessibility and performance testing; retain valuable alternatives only as explicitly supported modes.
2. Specify a versioned project schema: stable IDs, units, coordinate frames, parameters, B-rep references, meshes, materials/provenance, assemblies, connections, simulation setup/results, metadata and migration version.
3. Define typed project commands for create/update/delete/select, geometry operations, assembly constraints, material assignment, run/cancel solver, import/export, save/restore, undo/redo.
4. Implement one authoritative state owner and transaction/error semantics. Use deterministic commands/events where justified; avoid persisting derived render caches as authoritative input.
5. Add persistence with atomic writes, schema validation, explicit migration, crash recovery and import/export round trips. Decide local-only first; collaboration is later.
6. Connect all retained workspaces through the same command/query contract; synchronize object identity, selection, units and errors.
7. Add undo/redo and autosave only after command operations can be replayed and safely rolled back.

## Acceptance criteria

- Create/edit a test part in one workspace; see the identical ID, parameters and material in another.
- Save, close, reopen and compare canonical project data and derived view.
- Invalid commands and migrations produce actionable errors without partially mutating the project.
- Undo/redo correctly reverses and reapplies a sequence; interrupted save leaves a valid prior or new file.
- UI contract tests cover state synchronization; schema migration tests cover supported prior versions.

## Decisions held open

Do not assume React or native UI is the sole shell based on README. First verify which executable users actually launch and compare `new ui`/`webui`/native interfaces. Do not impose event sourcing or a database if a simpler transactional model meets requirements.

## Risks

Loss of existing project files, breaking schema evolution, duplicate geometry ownership and large project load times. Mitigate with fixtures from every known format, explicit migrations, round-trip tests and non-destructive backups.

## References / evidence

- Local evidence: README describes React desktop mode and legacy ImGui fallback; CMake has `SZM_USE_REACT_WEBVIEW`, `SZM_BUILD_WEBUI` and full desktop options; both web UIs declare separate frontend dependency sets.
- Acceptance tests are proposals, not existing tests.
- Reference implementations: React/Three.js are already present in manifests; assess exact installed versions and licenses before consolidation.
- See shared [open-source and license notes](../plan.md#open-source-reference-and-license-notes).
