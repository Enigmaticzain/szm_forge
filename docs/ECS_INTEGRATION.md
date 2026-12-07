# ECS Integration (Plan 06 — EnTT)

The scene graph, the simulation tick and the editor tooling now run on
[EnTT](https://github.com/skypjack/entt), a header-only C++20 entity component
system. This document describes the architecture, the API surface, how to
build/test it and the measurements taken on the reference machine.

---

## 1. Dependency

| Item | Location |
| ---- | -------- |
| EnTT sources (vendored, v3.16.0) | `codes/entt-main/` |
| Convenience symlink used by CMake | `external/entt` → `../codes/entt-main` |
| Header | `codes/entt-main/single_include/entt/entt.hpp` |

`CMakeLists.txt` resolves EnTT in this order and exposes it as the `entt`
(`EnTT::EnTT`) INTERFACE target with `SZM_USE_ENTT=1`:

1. `-DENTT_DIR=<path>` (cache variable),
2. `external/entt/single_include`,
3. `codes/entt-main/single_include`.

If none exist, configuring with `SZM_ENABLE_ENTT_ECS=ON` fails with an
actionable `FATAL_ERROR` instead of silently dropping the ECS. Turning the
option **off** is rejected explicitly (`SZM_ENABLE_ENTT_ECS=OFF is not
supported`) because the scene layer includes EnTT unconditionally.

```bash
cmake -S . -B build -DSZM_ENABLE_ENTT_ECS=ON -DBUILD_TESTING=ON
cmake --build build --target ecs_core_test
ctest --test-dir build -R ecs
```

---

## 2. Layers

```
src/Scene/
├── Entity.hpp             using Entity = entt::entity; NullEntity = entt::null
├── Components.hpp         POD components (transform, tag, mesh, material,
│                          physics state + Id/Hierarchy/WorldTransform/
│                          Visibility/Selection/SimulationLink)
├── ComponentCatalog.hpp   runtime registry of component types (name + pool size)
├── ComponentCatalog.cpp   built-in registrations
├── Scene.hpp / Scene.cpp  registry owner: indices, hierarchy, world transforms,
│                          statistics, EntityInfo snapshots
└── SceneSystems.hpp/.cpp  ISystem, SystemScheduler, TransformHierarchySystem,
                           StructuralThermalSystem
```

`Scene` is deliberately thin: it owns `entt::registry` and adds only what an
editor needs, so systems can iterate raw pools.

### Entities

* `CreateEntity(name, parent)` attaches `Id`, `Tag`, `Transform`,
  `Hierarchy`, `WorldTransform`, `Visibility` and `Selection` up front.
* `IdComponent::id` is a monotonically increasing `uint64_t`, stable across
  saves and network hops (EnTT handles are recycled with generation counters).
* `TagComponent::usdPath` is refreshed whenever the entity is renamed or
  reparented, keeping the USD/Omniverse mapping valid.
* `AddComponent<T>` uses `emplace_or_replace`, so re-adding `TransformComponent`
  (something legacy call sites do) is safe instead of an EnTT assertion.
* Name and id indices are `unordered_*` maps maintained on create/rename/destroy;
  lookups are O(1) instead of scanning the tag pool.

### Hierarchy

* Parent link: `TransformComponent::parentEntity` (kept for backwards
  compatibility with existing panels).
* Child links: `HierarchyComponent::children`.
* `SetParent` rejects self-parenting and cycles (`IsAncestorOf`), moves the
  child between link lists, refreshes USD paths and marks the subtree dirty.
* `DestroyEntity` walks the subtree iteratively, detaches it from a surviving
  parent, unindexes every victim and destroys it — no recursive destructor, no
  iterator invalidation.

### World transforms

`TransformHierarchySystem` calls `Scene::UpdateWorldTransforms()`, which marks
the cached `WorldTransformComponent`s dirty and recomputes them with ancestor
memoisation. Composition is `T * R * S` per node:
parent scale scales the child offset, parent rotation rotates it, parent
translation offsets it, rotations accumulate.

### Systems

`SystemScheduler` runs `ISystem`s in priority order, timing each with
`steady_clock` and keeping an EMA of the duration for the inspector.

| System | Priority | Responsibility |
| ------ | -------- | -------------- |
| `TransformHierarchySystem` | 0 | refresh cached world transforms |
| `StructuralThermalSystem` | 100 | stress = force/area, thermal mass integration, Newtonian cooling, stress/temperature ratios, danger flag |

`StructuralThermalSystem::Config` exposes the safety envelope
(ambient 293.15 K, ceiling 373.15 K, cooling 0.1, specific heat 900 J/kg·K,
danger threshold 0.8). These match the legacy `SimulationEngine` constants, so
results are numerically unchanged.

### Component catalog

`ComponentCatalog` keeps one type-erased `countIn(registry)` per registered
component. `Scene::GetStats()` uses it to report live pool sizes and an estimated
footprint, which feeds the ImGui panel and `GET /api/ecs/stats`. Custom
components can opt in with
`ComponentCatalog::Instance().Register<MyComponent>("MyComponent");`.

---

## 3. SimulationEngine bridge

`SZM::SimulationEngine` still owns its legacy flat
`std::vector<std::unique_ptr<SimulationComponent>>` because panels and the REST
API read it. Plan 06 makes that array a **view** over the ECS:

| Legacy call | ECS effect |
| ----------- | ---------- |
| `AddComponent(name, material, area, thickness)` | creates the entity and attaches `Tag`, `Mesh`, `Material`, `PhysicsState`, `SimulationLink`; records `componentId → entity` |
| `SetForce` / `SetHeatInput` / `SetComponentGeometry` / `SetComponentMaterial` | push into the ECS components immediately |
| `Tick(dt)` | `SyncComponentToEcs` → `SystemScheduler::Update` → `SyncEcsToComponent` |
| `RemoveComponent(id)` | destroys the linked entity |
| `ClearAllComponents()` | `Scene::Clear()` and resets the id map |

CalculiX results still overlay the baseline step after the ECS tick, exactly as
before, so asynchronous FEA keeps working.

---

## 4. REST API

Implemented in `src/WebAPI/EcsApi.{hpp,cpp}` (built as the small `SZM_EcsApi`
library, also linked into `SZM_WebAPI_Module`) and registered by
`APIManager::Initialize` (embedded `httplib` server on port 8000).

| Method | Route | Description |
| ------ | ----- | ----------- |
| GET | `/api/ecs/stats` | entity/component counts, pool bytes, system timings, frame |
| GET | `/api/ecs/entities?limit=N` | flat entity list (default 200, max 5000) |
| GET | `/api/ecs/systems` | system timings only |
| POST | `/api/ecs/systems/{name}/enabled` | body `{"enabled": true\|false}`; 404 for unknown systems |

Example:

```json
{
  "ok": true,
  "backend": "entt",
  "entityCount": 3,
  "rootEntityCount": 1,
  "componentTypes": 11,
  "componentInstances": 26,
  "componentBytes": 2344,
  "frame": 42,
  "components": [{"name": "PhysicsState", "count": 2, "bytesPerInstance": 56, "totalBytes": 112}],
  "systems": [{"name": "TransformHierarchy", "enabled": true, "priority": 0, "lastMs": 0.012, "avgMs": 0.014, "runs": 42}]
}
```

The standalone Node backend (`webui/backend/ecsInspector.js`) serves the **same
shape** derived from the component catalog so the dashboard works without the
C++ engine. It tags responses `backend: "web-estimate"`; the real engine returns
`backend: "entt"`.

---

## 5. UI

* **ImGui** — `src/UI/panels/EcsInspectorPanel.{hpp,cpp}`, registered in
  `Application.cpp` as **ECS Inspector**. Tabs for entities (filter, danger-only,
  stress/temperature, selection → world transform), component pools and the
  system pipeline (enable/disable toggles, last/average ms, run counts).
* **React** — `webui/src/components/EcsInspectorView.tsx`, reachable from the
  **ECS INSPECTOR** header tab. Polls stats/entities every 2.5 s, toggles systems
  via POST, labels the answering backend, and falls back to a clearly-marked
  offline snapshot if no backend is reachable.

---

## 6. Tests & results

```bash
./scripts/test_ecs.sh            # core + bridge + REST suites (g++, no CMake)
./scripts/test_ecs.sh --core-only
node webui/backend/ecsInspector.verify.js
```

| Suite | File | Checks | What it covers |
| ----- | ---- | ------ | -------------- |
| Core | `tests/ecs/test_ecs_core.cpp` | 131 | lifecycle, indices, views, hierarchy + cycle guard, subtree destruction, world transforms, stats, system pipeline, structural/thermal maths, 100k-entity scale |
| Bridge | `tests/ecs/test_ecs_bridge.cpp` | 45 | legacy ↔ ECS sync on create/material/force/heat/tick/remove/clear |
| REST | `tests/ecs/test_ecs_api.cpp` | 29 | real HTTP round-trips for stats/entities/systems/toggle |
| Node | `webui/backend/ecsInspector.verify.js` | 35 | snapshot derivation, limit handling, toggle semantics, route wiring |

The CMake targets (`ecs_core_test`, `ecs_bridge_test`, `ecs_api_test`) are wired
into CTest; `ctest -R ecs` runs all three. See
`docs/reports/PLAN_06_IMPLEMENTATION_REPORT.md` for the full verification log,
including the CMake configure/build run and the environment workarounds used in
the sandbox.

Legacy `tests/simulation_test.cpp` still passes unchanged (stress/temperature
trajectories are identical).

### Reference measurements

`ecs_core_test` scale suite, g++ 12 `-O2`, single core of the sandbox:

| Workload | Time |
| -------- | ---- |
| Create 100 000 entities + 4 components each | ~95–125 ms (~0.8–1.0 M entities/s) |
| Full tick (world transforms + structural/thermal) over 100 000 entities | ~5.4–7.2 ms |
| Re-parent 255 entities | ~0.16 ms |

---

## 7. Migration notes / next steps

* Plans 07 (undo/redo) and 09 (serialization) should key snapshots on
  `IdComponent::id` and use `Scene::GetEntityInfos()` rather than raw handles.
* Plan 08 (multithreading) can shard `StructuralThermalSystem` by pool chunks;
  `Scene::GetMutex()` is already available for shared/exclusive access.
* Plan 30/31 (React polish, docking) can consume `/api/ecs/systems` for a
  production-quality profiler overlay.
* The vendored EnTT copy is pinned; updating it means replacing
  `codes/entt-main` (and refreshing `single_include/entt/entt.hpp`).
