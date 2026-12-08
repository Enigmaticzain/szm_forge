# Virtual Workshop (AR / VR) — Integration Guide

**Status:** foundation implemented · **Layer:** `desktop-ui/src/workshop/virtualWorkshop` + `ai_service/virtual_workshop*`
**Audience:** engineers building machines, and developers extending the workshop

---

## 1. What it is

The **Virtual Workshop** is a digital twin of a physical engineering workshop.
An engineer can:

1. **Walk the workshop** — desktop orbit camera, a WebXR VR headset, an AR
   headset, or a *Simulated HMD* rehearsal mode when no hardware exists.
2. **Issue equipment from a virtual store room** — machines, hand tools,
   material stock, components and safety equipment, each with real mass,
   footprint, power and capability data.
3. **Lay the workshop out** — place, drag, rotate and remove items; free-slot
   search keeps footprints from overlapping.
4. **Test machines like a real commissioning bay** — run named acceptance
   profiles (run-in, ISO 10791 acceptance, thermal soak, overload ride-through),
   watch live telemetry, inject faults, and get a pass/fail report with
   per-check evidence.
5. **Keep the work** — sessions autosave to `localStorage`, export/import as
   JSON, and optionally sync to the FastAPI backend.

The whole thing is **offline-first**: the browser engine runs with no server.
The optional Python backend mirrors the catalogue, evaluates tests server-side
(bit-identical to the browser engine) and persists sessions.

---

## 2. Quick start

### UI (no backend required)

```bash
cd "desktop-ui"
npm install
npm run dev          # http://localhost:3000
```

Open **EXECUTION → VR WORKSHOP** in the top command bar. If the workshop is
empty, press **STARTER LAYOUT** to load a representative bay (CNC mill, lathe,
robot cell, additive cell, stock racks, safety points).

### Backend (optional)

```bash
cd ai_service
pip install -r requirements.txt
python main.py                       # FastAPI on :8000
curl localhost:8000/api/workshop/health
```

Set `VITE_ENABLE_BACKEND=true` in `desktop-ui/.env` to let the UI sync sessions and
delegate test evaluation to the backend (it falls back to the browser engine on
any failure).

---

## 3. Architecture

```
┌───────────────────────────── React UI (desktop-ui/src) ─────────────────────────────┐
│  components/VirtualWorkshop.tsx            ← workspace chrome                    │
│    ├── catalogue panel   (store room)                                           │
│    ├── ViewportGuard → VirtualWorkshopViewport.tsx                              │
│    │      ├── desktop: OrbitControls, click-select, drag-to-move                 │
│    │      ├── WebXR: XRSessionManager, controller rays, thumbstick locomotion   │
│    │      └── Simulated HMD: 1.6 m eye-height rehearsal                         │
│    └── right panel: Layout · Test Bench · History                               │
│                                                                                 │
│  workshop/virtualWorkshop/                 ← framework-free domain core          │
│    ├── types.ts        session/run/telemetry/XR contracts                        │
│    ├── catalog.ts      22-SKU store room (machines, tools, materials, safety)   │
│    ├── profiles.ts     named acceptance procedures + acceptance checks          │
│    ├── telemetry.ts    deterministic physics simulator + evaluator              │
│    ├── session.ts      reducer, free-slot placement, persistence, import/export │
│    ├── xr.ts           WebXR capability probe + session lifecycle               │
│    └── sceneBuilder.ts procedural Three.js workshop + machine meshes            │
│                                                                                 │
│  services/virtualWorkshopApi.ts            ← offline-first API + backend sync   │
└─────────────────────────────────────────────────────────────────────────────────┘
                              │  optional HTTPS/JSON
┌───────────────────────────── ai_service ────────────────────────────────────────┐
│  virtual_workshop_engine.py   dependency-free engine (same physics as TS)       │
│  virtual_workshop.py          FastAPI router: catalog / evaluate / sessions      │
│  data/virtual_workshop_{catalog,profiles}.json   generated from the TS source   │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### One source of truth

`desktop-ui/src/workshop/virtualWorkshop/` is authoritative. The JSON snapshots in
`ai_service/data/` are generated from it, and the Python engine is a line-by-line
port of `telemetry.ts`. A parity check confirms both engines produce **identical
samples** for the same seed.

---

## 4. The virtual store room

Catalogue items are plain data (`catalog.ts`). Each has:

| Field         | Meaning                                                        |
|---------------|----------------------------------------------------------------|
| `id`, `sku`   | Stable identifiers used by sessions and the backend            |
| `category`    | `machine` · `tool` · `material` · `component` · `safety`        |
| `shape`       | Procedural mesh: `box` `cylinder` `bench` `rack` `robot` `cabinet` |
| `footprint`   | Real metres (x = width, y = height, z = depth)                 |
| `massKg`      | Real mass — drives the workshop load summary                   |
| `powerKw`     | Connected load — drives the power summary                      |
| `machine`     | Capability block (axes, control, spindle range, accuracy, …)   |
| `specs`       | Free-form spec sheet shown in the inspector                    |

Machines are the only items that can be test-run (`canTest`). Current machines:
3-axis CNC machining centre, CNC turning centre, industrial FDM cell, 6-axis
robot cell, horizontal bandsaw, pedestal drill press, TIG/MMA station, surface
grinder.

**Build a machine in-app:** the store room's **BUILD MACHINE** form lets an
engineer specify axes, spindle range, power, accuracy, work envelope and payload.
The result is a first-class catalogue item (`customMachines.ts`) that is placed,
powered, tested and reported on exactly like a built-in machine, and is persisted
in `localStorage` under `szm-virtual-workshop/custom-catalog/v1`.

**Add a machine in code:** append an entry to `CATALOG` with a `machine` block,
then regenerate the backend snapshot (§9). The UI, viewport and test bench pick
it up with no further changes.

---

## 5. Layout, placement and interaction

- **Add:** `ADD` on any catalogue card → `findFreeSlot` scans a 3.2 m grid for a
  footprint that does not intersect an existing item (0.35 m clearance).
- **Select:** click a machine (desktop) or point a controller ray and pull the
  trigger (VR/AR). Selection highlights the item in cyan.
- **Move:** drag across the floor; the item commits on pointer-up, so dragging
  never rebuilds the scene graph.
- **Rotate:** ±15° from the Layout panel.
- **Remove:** trash action; also clears that item's test history.
- **Status beacon:** every placed item carries a tower light — grey idle,
  pulsing green running, flashing red fault, amber maintenance.

---

## 6. Test bench

1. Pick a placed machine.
2. Pick a **test profile**:

   | Profile              | Duration | Target RPM | Load | Purpose                              |
   |----------------------|----------|-----------|------|---------------------------------------|
   | Run-in / Break-in    | 90 s     | 3500      | 25 % | seat bearings, verify control/coolant |
   | ISO 10791 Acceptance | 180 s    | 8000      | 60 % | production acceptance at working load |
   | Thermal Soak         | 240 s    | 10000     | 80 % | thermal growth / drift                |
   | Overload Ride-through| 60 s     | 6000      | 110 %| verify protection trips               |

3. Optionally inject a fault: `bearing-wear`, `coolant-loss`,
   `spindle-unbalance`.
4. Choose a time scale (1×–60×) and press **RUN TEST**.

Live telemetry (RPM, temperature, power, vibration) streams into the chart; on
completion the verdict lists every check with observed vs. limit values.

### Telemetry model (`telemetry.ts`)

The simulation is physical, not cosmetic:

- spindle speed ramps with a first-order response (8 s time constant);
- power = parasitic loss + rated power × (0.25 + 0.9 · load × speed ratio);
- bearing temperature chases a steady state with a 45 s thermal constant
  (`ambient + 78 °C · load · speed · wear · cooling`);
- vibration grows with speed² and load, and degrades under injected faults;
- a machine **never exceeds its rated top speed** — an over-ambitious profile
  saturates and fails the speed-accuracy check, which is the honest result;
- a >100 % load trips protection after a machine-dependent delay
  (`18 s / capacity factor`).

Every run is seeded and reproducible, so a report can be regenerated and diffed
like a real acceptance report.

---

## 7. AR / VR (WebXR)

`xr.ts` probes the device:

```ts
const support = await detectXRSupport();
// { webxr: true, vr: true, ar: false, reason?: string }
```

`XRSessionManager` wraps `renderer.xr` and requests `immersive-vr` or
`immersive-ar` with `local-floor` / `bounded-floor` / `hand-tracking`. In-session:

- controller rays select machines (trigger);
- the left/right thumbsticks smooth-locomote the camera rig, clamped to the hall;
- OrbitControls are disabled while presenting.

**No headset?** `SIM HMD` drops the camera to a 1.6 m eye height so the flow can
be rehearsed, recorded and reviewed. The UI states honestly when WebXR is absent
rather than pretending to be immersive.

---

## 8. Sessions: persistence, import/export, backend sync

- Autosave to `localStorage` key `szm-virtual-workshop/v1` on every change.
- **Export** produces `<name>.workshop.json`; **Import** validates and drops any
  unknown catalogue ids.
- **Sync** POSTs the session to `/api/workshop/sessions` and reports the remote
  id, or says the workshop stays local when the backend is unreachable.

### Backend API

| Method | Path                          | Purpose                              |
|--------|-------------------------------|--------------------------------------|
| GET    | `/api/workshop/health`        | service + catalogue/profile counts   |
| GET    | `/api/workshop/catalog`       | store-room snapshot                  |
| GET    | `/api/workshop/profiles`      | acceptance profiles                  |
| POST   | `/api/workshop/evaluate`      | run a test server-side               |
| POST   | `/api/workshop/inventory`     | mass / power / category summary      |
| GET    | `/api/workshop/sessions`      | list saved sessions                  |
| POST   | `/api/workshop/sessions`      | save a session → `{id}`              |
| GET    | `/api/workshop/sessions/{id}` | fetch one                            |
| DELETE | `/api/workshop/sessions/{id}` | delete one                           |

`evaluate` body (camelCase, matching the UI):

```json
{
  "catalogId": "mac-cnc-mill",
  "profileId": "prof-acceptance",
  "seed": 1337,
  "fault": "bearing-wear",
  "sampleHz": 1,
  "ambientC": 22
}
```

---

## 9. Regenerating the backend snapshots

After editing `catalog.ts` or `profiles.ts`:

```bash
cd "desktop-ui" && node --experimental-strip-types scripts/export_workshop_data.mts
```

This rewrites `ai_service/data/virtual_workshop_catalog.json` and
`…_profiles.json`. The Python engine and the browser engine must stay in
lock-step; the test suite guards both.

---

## 10. Tests

```bash
# browser domain + scene + workspace (vitest)
cd "desktop-ui" && npx vitest run src/workshop/virtualWorkshop src/components/VirtualWorkshop.test.tsx

# backend engine (pytest or stdlib unittest)
python -m unittest discover -s ai_service/tests -p 'test_virtual_workshop_engine.py'
```

Coverage includes: catalogue integrity, placement collision avoidance, session
reducer + persistence round-trip, determinism, every acceptance profile, fault
injection, overload trip, rated-speed saturation, abort, and Three.js scene
construction for every catalogue item.

---

## 11. Roadmap — what "foundation" enables next

| # | Next capability                                        | Why it matters                                  |
|---|--------------------------------------------------------|-------------------------------------------------|
| 1 | Hand tracking + two-handed manipulation in VR          | natural machine handling                        |
| 2 | STEP/STL import of a part into the workshop             | test real designs, not just catalogue machines  |
| 3 | Multi-user shared workshop (WebSockets)                 | team commissioning reviews                      |
| 4 | Digital-twin telemetry ingest (IoT bridge)              | test the *real* machine from its live data      |
| 5 | CNC program / robot task authoring in VR                | make the machine, not just place it             |
| 6 | Collision + reachability analysis on the layout         | catch interferences before steel is cut         |
| 7 | AI copilot: "commission this bay" guided workflow       | tie into the existing AI agent system           |
| 8 | Export layout to USD / Omniverse                        | reuse the scene in downstream pipelines         |

---

*Virtual Workshop foundation · C++20 / React / Three.js / WebXR / FastAPI*
