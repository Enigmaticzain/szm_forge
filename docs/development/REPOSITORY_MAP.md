# Repository map — active code and ownership

The approved baseline is current fetched origin/main. For exact maturity, use the [current roadmap](../../agent_plans/roadmap_2026-12-07/plan.md) and [baseline evidence](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md).

| Area | Start here | Owner |
|---|---|---|
| Native startup and shell | src/main.cpp, src/Core/Application.cpp, root CMakeLists.txt | 00/01 |
| React desktop shell | desktop-ui/src/ModernApp.tsx, desktop-ui/src/store/ProjectContext.tsx | 01 |
| Project persistence | desktop-ui/src/offline/projectPersistence.ts; native WebAPI/project services; CAD document store | 01/02 |
| CAD | cad_service/, ai_service/cad_kernel.py, ai_service/cad_mesher.py, src/Geometry/ | 02 |
| Assembly and mechanical | src/Assembly/, src/Workshop3D/, desktop-ui/src/workshop/ | 03 |
| Validated physics | ai_service/solvers/, src/FEA/, src/Physics/, src/Simulation/, src/Thermal/ | 04 |
| Multidisciplinary | ai_service/mechanical_endpoints.py, electrical_endpoints.py, chemistry_endpoints.py, materials_db.py | 05 |
| Engineering AI | ai_service/main.py, src/AI/, React AI panels | 06 |
| Robotics/twins | src/DigitalTwin/, ai_service/robotics_engine.py | 08 |
| Virtual Workshop | desktop-ui/src/workshop/virtualWorkshop/, ai_service/virtual_workshop_engine.py | 09 |
| Dashboard/backend | webui/, webui/backend/ | 00/01 |
| Shared API bridges | src/WebAPI/FastAPIBridge.cpp, ai_service/external_engine_bridge.py | 00 + domain owner |
| Testing and packaging | tests/, ai_service/tests/, desktop-ui/tests/, scripts/, .github/workflows/ | 00/10 |
| Resources/handoffs | docs/agent-resource-sharing/, scripts/agent_handoff.py | 11 |

These are entry points, not proof of a single canonical project authority across all shells. Verify imports, call sites and runtime before changing contracts.

## Reference and experimental code is separated from active source

- **agent_plans/roadmap_2026-12-07/**: current execution order; older plans are technical history and crosswalk.
- **codes/** and **external_projects/**: mixed third-party references/dependencies; do not delete or relocate without build and license tracing. Root CMake directly searches codes/entt-main, and Bullet is optional.
- **archive/**: historical UI snapshots, recovered sources, raw code drops and media. See [archive index](../../archive/README.md); never compile or overlay these as current code.
- **experimental/**: isolated CAD contract, visualization UI and autonomous AI UI prototypes. See [experimental index](../../experimental/README.md).
- **website/**: separate public website project; not the native desktop UI.
- **build2/**: removed from the checkout and ignored; use a fresh ignored build directory.
- **desktop-ui/dist/** and other built assets: currently involved in desktop packaging; do not remove until the build/launch contract is independently verified.

The retired module_* prototypes are accessible through [historical references](../history/README.md). See [repository cleanup inventory](REPOSITORY_HYGIENE.md). The former root UI is now desktop-ui/. Keep webui/, src/, Python packages and vendor paths stable; coordinate any subsequent migration with active agents.
