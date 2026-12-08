# Implementation Plan: 06 EnTT Integration

> **Status: implemented.** EnTT 3.16.0 is vendored and wired through CMake, the
> scene graph runs on `entt::registry`, the simulation tick is driven by an ECS
> system pipeline, and both frontends expose the registry. See
> `docs/ECS_INTEGRATION.md` for architecture, API and test results.

## Objective
Integrate EnTT C++ library for high-performance ECS scaling.

## Proposed Changes
1. **Research & Dependencies**: Identify the required open-source libraries (C++ or Python).
2. **Integration Layer**: Build the bridge via `ExternalEngineManager` or the Python `external_engine_bridge.py`.
3. **UI/UX Updates**: Update the React and ImGui frontends to expose the new functionality.

## Verification Plan
1. Compile / Run the server.
2. Execute the new workflow in the UI.
3. Validate output correctness (e.g., generated files, correct rendering, simulation accuracy).

## Implementation Status (completed)

### Delivered
- **Vendored dependency**: `external/entt` → `../codes/entt-main`; CMake resolves
  EnTT via `ENTT_DIR`/`external`/`codes` and exports the `EnTT::EnTT` target.
- **Scene graph**: `src/Scene/Scene.{hpp,cpp}` on `entt::registry` with stable ids,
  name/id indices, cycle-safe hierarchy, recursive destruction, cached world
  transforms and runtime statistics.
- **Components**: `IdComponent`, `HierarchyComponent`, `WorldTransformComponent`,
  `VisibilityComponent`, `SelectionComponent`, `SimulationLinkComponent` added to
  `src/Scene/Components.hpp`.
- **Introspection**: `ComponentCatalog` reports pool sizes/bytes for UI and API.
- **Systems**: `TransformHierarchySystem` and `StructuralThermalSystem` run under
  a priority-ordered, profiled `SystemScheduler` (`src/Scene/SceneSystems.*`).
- **Bridge**: `SimulationEngine` mirrors every legacy component into an entity and
  drives the tick through the ECS pipeline (`SyncComponentToEcs` / `SyncEcsToComponent`).
- **REST**: `/api/ecs/stats`, `/api/ecs/entities`, `/api/ecs/systems`,
  `POST /api/ecs/systems/{name}/enabled` (`src/WebAPI/EcsApi.*`).
- **UI**: ImGui `EcsInspectorPanel`; React `EcsInspectorView` + header tab; Node
  backend mirror (`webui/backend/ecsInspector.js`).
- **Tests**: `tests/ecs/test_ecs_{core,bridge,api}.cpp` (205 checks) and
  `webui/backend/ecsInspector.verify.js` (35 checks), run via `scripts/test_ecs.sh`.

### Verification
- `./scripts/test_ecs.sh` → core 131/131, bridge 45/45, REST 29/29.
- `node webui/backend/ecsInspector.verify.js` → 35/35.
- `tests/simulation_test.cpp` unchanged results.
- 100k entities: ~1 M creations/s, ~5–7 ms per full ECS tick.
