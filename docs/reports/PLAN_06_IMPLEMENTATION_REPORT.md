# Plan 06 — EnTT Integration: Implementation Report

**Branch:** `arena/b542ccbc-szm-forge`
**Base:** `659683126` (main)
**Status:** ✅ Complete — implemented, tested, documented, pushed
**Date:** 2026-12-07

---

## 1. Success summary

| Area | Result |
| ---- | ------ |
| EnTT dependency | Vendored 3.16.0 (`codes/entt-main`), `external/entt` symlink repaired, CMake discovery + `EnTT::EnTT` target |
| Scene graph | Rebuilt `src/Scene` on `entt::registry`: stable ids, name/id indices, cycle-safe hierarchy, cached world transforms, stats/introspection |
| Components | 6 new components (`Id`, `Hierarchy`, `WorldTransform`, `Visibility`, `Selection`, `SimulationLink`) + runtime `ComponentCatalog` |
| Systems | Priority-ordered `SystemScheduler` with profiling; `TransformHierarchySystem`, `StructuralThermalSystem` |
| Engine bridge | `SimulationEngine::Tick` now runs through the ECS pipeline and mirrors results to legacy components; entity lifecycle follows `AddComponent`/`RemoveComponent`/`ClearAllComponents` |
| REST API | `GET /api/ecs/stats`, `GET /api/ecs/entities`, `GET /api/ecs/systems`, `POST /api/ecs/systems/{name}/enabled` |
| UI | ImGui `EcsInspectorPanel` registered in the app; React `EcsInspectorView` + header tab; Node backend mirror |
| Tests | 205 C++ checks + 35 Node checks, all passing; legacy simulation test unchanged |
| Docs | `docs/ECS_INTEGRATION.md`, updated `agent_plans/Plan_06_EnTT_Integration.md`, this report |

Measured on the sandbox (`g++ 12 -O2`, single core):

* 100 000 entities created with 4 components each in **~100 ms** (~1.0 M entities/s).
* Full ECS tick (world transforms + structural/thermal) over 100 000 entities: **~5.8 ms**.
* 255 reparent operations: **~0.16 ms**.

---

## 2. Verification matrix

| Check | Command | Result |
| ----- | ------- | ------ |
| ECS core (131 checks) | `./scripts/test_ecs.sh --core-only` | PASS |
| Engine bridge (45 checks) | `./scripts/test_ecs.sh` | PASS |
| REST endpoints (29 checks) | `./scripts/test_ecs.sh` | PASS |
| Legacy simulation behaviour | `tests/simulation_test.cpp` via g++ | PASS (identical stress/temp output) |
| Node backend (35 checks) | `node webui/backend/ecsInspector.verify.js` | PASS |
| Backend jest suite (7 tests) | `npm test` in `webui/backend` | PASS |
| React production build | `npm run build` in `webui` | PASS (69 modules) |
| CMake configure + build + ctest | see §3 | 3/3 ECS tests pass |

### CMake end-to-end verification

CMake itself is not installed in the sandbox, so it was installed into a
throw-away venv and the lightweight configuration was exercised:

```bash
cmake -S . -B /tmp/szm-build4 \
  -DSZM_BUILD_WEBUI=OFF -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Release \
  -DFETCHCONTENT_SOURCE_DIR_NLOHMANN_JSON=build2/_deps/nlohmann_json-src \
  -DFETCHCONTENT_SOURCE_DIR_CPP_HTTPLIB=build2/_deps/cpp_httplib-src \
  -DX11_X11_INCLUDE_PATH=/tmp/fakex11/include \
  -DX11_X11_LIB=/tmp/fakex11/lib/libX11.so

cmake --build /tmp/szm-build4 --target ecs_core_test ecs_bridge_test ecs_api_test
ctest --test-dir /tmp/szm-build4 -R ecs --output-on-failure
# 100% tests passed, 0 tests failed out of 3
```

The CMake path also confirms `-- EnTT found at .../external/entt/single_include`.

---

## 3. Errors encountered and resolution

| # | Error | Cause | Resolution |
| - | ----- | ----- | ---------- |
| 1 | `external/entt` dangling symlink → `/mnt/D/projects/...` | Committed absolute symlink from the original Windows machine | Replaced with relative `../codes/entt-main`; CMake additionally falls back to `codes/entt-main` |
| 2 | `entt::registry` has no `alive()`/`size()`; multi-pool `view.size()` missing | Vendored EnTT is 3.16.0, not the 4.0.0 dev tree in `src/` | Entity counting via the always-present `Tag` pool; multi-pool view counted with `std::distance` |
| 3 | `AddComponent<TransformComponent>` asserted when re-adding | `CreateEntity` already attaches a transform | `AddComponent` now uses `emplace_or_replace` and marks transforms dirty |
| 4 | `StructuralThermalSystem(Config = {})` rejected by GCC | Nested aggregate NSDMI cannot be used in a default argument of the enclosing class | Split into default ctor + explicit `Config` ctor |
| 5 | Physics test flagged danger after a temperature-only assertion | Test left the sample at 389 K, so the *thermal* ratio tripped the flag | Reset temperature before the stress assertion; physics was correct |
| 6 | `ctest` reports `POST .../enabled` route not found | Test helper matches Express route patterns exactly (`:name`) | Test invokes `/api/ecs/systems/:name/enabled` with `params.name` |
| 7 | CMake `FetchContent` download fails | Sandbox TLS interception on github release downloads | Verification used `FETCHCONTENT_SOURCE_DIR_*` against the already-present `build2/_deps` sources; no repo change needed |
| 8 | `find_package(X11 REQUIRED)` in `src/AI/CMakeLists.txt` fails | Sandbox has no X11 dev headers | Local verification used a stub include/lib; CI installs `libx11-dev`, so the real build is unaffected |
| 9 | `ecs_api_test` pulled the whole AI/WebViewer chain and failed on the X11 stub | Test linked `SZM_WebAPI_Module` | Split `EcsApi` into its own small `SZM_EcsApi` library (now shared with the WebAPI module) so the REST test links only what it needs |
| 10 | ImGui headers absent (`external/imgui` submodule empty) | Submodule not initialised in sandbox | Panel syntax-checked against upstream ImGui `docking` headers; CI clones the pinned submodule |

No compiler warnings remain in the new/changed translation units under
`-Wall -Wextra -Wpedantic`.

---

## 4. Issues and limitations (tracked, non-blocking)

1. **`SZM_ENABLE_ENTT_ECS=OFF` is unsupported.** The scene layer includes
   `<entt/entt.hpp>` unconditionally, so configure now fails fast with an
   explicit message instead of a later "target `entt` not found".
2. **Web dashboard without the engine.** `webui/backend/ecsInspector.js` derives a
   catalog-based snapshot (tagged `backend: "web-estimate"`); only the C++ engine
   returns `backend: "entt"`. This is by design, and the UI labels it.
3. **`componentTypes` counts registered types**, not only non-empty pools (11 for
   a typical scene). Documented in `docs/ECS_INTEGRATION.md`.
4. **Pre-existing TypeScript errors** remain in `Viewport3D.tsx`,
   `CadWorkbench.tsx`, `KnowledgeGraphExplorer.tsx` and `AssemblyBomView.tsx`.
   They predate this work; the Vite production build succeeds and the new
   `EcsInspectorView.tsx` type-checks cleanly.
5. **`webui/dist/index.html` is a tracked build artifact** (5.4 MB) and was
   rebuilt to include the ECS tab, following the repository's existing
   convention of committing `dist`.
6. **No engine-side per-frame locking around the registry.** UI panels read the
   scene from the render thread, as they did before; Plan 08
   (`ECS Multithreading`) is the right place to add the shared/exclusive lock
   strategy using the already-exposed `Scene::GetMutex()`.

---

## 5. Follow-ups unlocked by this work

* **Plan 07 (undo/redo)** — snapshot by `IdComponent::id`, not entity handles.
* **Plan 08 (multithreading)** — shard `StructuralThermalSystem` and use
  `Scene::GetMutex()` for shared reads.
* **Plan 09 (serialization)** — `Scene::GetEntityInfos()` +
  `ComponentCatalog` give the schema to serialize against.
* **Plans 30/31** — the `/api/ecs/systems` timings are ready for a profiler
  overlay in the docked React workspace.

---

## 6. How to reproduce

```bash
./scripts/test_ecs.sh                          # core + bridge + REST
node webui/backend/ecsInspector.verify.js      # backend module
cd webui/backend && npm test                   # jest suite
cd webui && npm ci && npm run build            # dashboard bundle
```

CMake path (requires the standard Linux deps used by CI):

```bash
cmake -S . -B build -DSZM_ENABLE_ENTT_ECS=ON -DBUILD_TESTING=ON
cmake --build build --target ecs_core_test ecs_bridge_test ecs_api_test
ctest --test-dir build -R ecs --output-on-failure
```
