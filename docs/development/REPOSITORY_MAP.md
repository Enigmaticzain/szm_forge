# Repository map — active code and ownership

For new work, fetch and record the exact maintainer-approved base SHA; a cached `origin/main` ref is not approval to merge or release. For exact maturity, use the [current roadmap](../../agent_plans/roadmap_2026-12-07/plan.md) and [baseline evidence](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md).

| Area | Start here | Owner |
|---|---|---|
| Native startup and shell | src/main.cpp, src/Core/Application.cpp, root CMakeLists.txt | 00/01 |
| React desktop shell | new ui/src/ModernApp.tsx, new ui/src/store/ProjectContext.tsx | 01 |
| Project persistence | new ui/src/offline/projectPersistence.ts; native WebAPI/project services; CAD document store | 01/02 |
| CAD | cad_service/, ai_service/cad_kernel.py, ai_service/cad_mesher.py, src/Geometry/ | 02 |
| Assembly and mechanical | src/Assembly/, src/Workshop3D/, new ui/src/workshop/ | 03 |
| Validated physics | ai_service/solvers/, src/FEA/, src/Physics/, src/Simulation/, src/Thermal/ | 04 |
| Multidisciplinary | ai_service/mechanical_endpoints.py, electrical_endpoints.py, chemistry_endpoints.py, materials_db.py | 05 |
| Engineering AI | ai_service/main.py, src/AI/, React AI panels | 06 |
| Robotics/twins | src/DigitalTwin/, ai_service/robotics_engine.py | 08 |
| Virtual Workshop | new ui/src/workshop/virtualWorkshop/, ai_service/virtual_workshop_engine.py | 09 |
| Dashboard/backend | webui/, webui/backend/ | 00/01 |
| Shared API bridges | src/WebAPI/FastAPIBridge.cpp, ai_service/external_engine_bridge.py | 00 + domain owner |
| Testing and packaging | tests/, ai_service/tests/, new ui/tests/, scripts/, .github/workflows/ | 00/10 |
| Resources/handoffs | docs/agent-resource-sharing/, scripts/agent_handoff.py | 11 |

These are entry points, not proof of a single canonical project authority across all shells. Verify imports, call sites and runtime before changing contracts.

## Keep reference code separate from active source mentally

- **agent_plans/roadmap_2026-12-07/**: current execution order; older plans are technical history and crosswalk.
- **codes/** and **external_projects/**: mixed third-party references/dependencies; do not delete or relocate without build and license tracing. Root CMake directly searches codes/entt-main, and Bullet is optional.
- **old_versions/**: historical UI snapshots. **upgrades/**, **temp_offline_extract/**: review before reuse or cleanup.
- **build2/**: tracked historical build outputs/dependencies; inspect references and licenses before removal.
- **new ui/dist/** and other built assets: currently involved in desktop packaging; do not remove until the build/launch contract is independently verified.

The retired module_* prototypes are accessible through [historical references](../history/README.md). See [repository cleanup inventory](REPOSITORY_HYGIENE.md). Do not rename active paths in bulk while other agents are using them.
