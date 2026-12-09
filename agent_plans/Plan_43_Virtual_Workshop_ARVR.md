# Plan 43 — Virtual Workshop (AR / VR) Foundation

**Status:** foundation implemented
**Branch:** `arena/564529ae-szm-forge`
**Depends on:** Plan 01 (3D visualization), Workshop3D (Plan 28 WebGL parity)

## Problem

An engineer cannot try out a workshop layout, machine selection or commissioning
procedure without buying and installing physical equipment. There is no way to
"walk the bay", move a machining centre, or run an acceptance test before the
real machine arrives.

## Goal

A virtual workshop an engineer can use with AR/VR (or a desktop browser) to:

- obtain every required machine, tool, material and safety item **virtually**;
- lay the workshop out and rearrange it;
- **work and test** the equipment like a real workshop, with honest telemetry and
  pass/fail acceptance evidence.

## Delivered (this pass)

| Layer | File | What it does |
| --- | --- | --- |
| Domain | `desktop-ui/src/workshop/virtualWorkshop/types.ts` | session / placed item / telemetry / test run contracts |
| Data | `catalog.ts`, `profiles.ts` | 22-SKU store room + 4 acceptance procedures |
| Physics | `telemetry.ts` | deterministic machine simulator + acceptance evaluator |
| State | `session.ts` | reducer, free-slot placement, localStorage, import/export |
| XR | `xr.ts` | WebXR probe + session lifecycle + fallback advice |
| 3D | `sceneBuilder.ts` | procedural workshop, machine meshes, status beacons |
| 3D | `components/VirtualWorkshopViewport.tsx` | orbit / drag / WebXR controllers / Simulated HMD |
| UI | `components/VirtualWorkshop.tsx` | store room, layout, test bench, history |
| API | `services/virtualWorkshopApi.ts` | offline-first, optional backend sync |
| Backend | `ai_service/virtual_workshop_engine.py` | dependency-free engine (identical physics) |
| Backend | `ai_service/virtual_workshop.py` | FastAPI router: catalog / evaluate / sessions |
| Tests | `*.test.ts(x)`, `test_virtual_workshop_engine.py` | 30 browser + 11 backend tests |

## Verification

- `npx tsc --noEmit` clean; `npm run build` succeeds.
- 119 vitest tests pass (was 87 before this plan).
- TypeScript and Python engines produce **byte-identical samples** for the same
  seed across four configurations (max diff 0).

## Design decisions

1. **Offline-first.** The browser engine is authoritative; the backend is an
   optional mirror. A server outage must never block a test run.
2. **One source of truth.** The catalogue lives in TypeScript; the Python data
   files are generated snapshots (`scripts/export_workshop_data.mts`).
3. **Deterministic seeded simulation.** Reports are reproducible and diffable.
4. **Honest limits.** A machine never exceeds its rated top speed; a profile that
   asks for more saturates and fails the speed check instead of pretending.
5. **No fake immersion.** When WebXR is absent the UI says so and offers a
   Simulated HMD rehearsal instead of faking a headset.

## Next steps

1. Hand tracking + two-handed manipulation.
2. STEP/STL import of a part into the workshop.
3. Multi-user shared workshop (WebSockets).
4. Digital-twin telemetry ingest (IoT bridge) — test the real machine.
5. Layout collision + reachability analysis.
6. AI copilot guided commissioning ("commission this bay").
7. USD / Omniverse export of the workshop scene.

## Risks

| Risk | Mitigation |
| --- | --- |
| WebXR hardware unavailable in CI | jsdom tests cover workspace logic; scene builder unit-tested; Simulated HMD covers rehearsal |
| Catalogue drift between TS and Python | generated snapshots + parity test |
| Drag rebuilding the scene graph | drag mutates the mesh; state commits on pointer-up |
