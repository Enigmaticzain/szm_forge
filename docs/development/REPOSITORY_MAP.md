# Repository map — active code and ownership

Use [the single plan](../../agent_plans/README.md) on main for assignments. Its [owner decisions](../../agent_plans/record.json) specify the separate receiving product SHA.

| Area | Start here | Owner |
|---|---|---|
| Native startup and shell | src/main.cpp, src/Core/Application.cpp, root CMakeLists.txt | Integration and project |
| React desktop shell | desktop-ui/src/ModernApp.tsx, desktop-ui/src/store/ProjectContext.tsx | Project |
| Project persistence | desktop-ui/src/offline/projectPersistence.ts; native WebAPI/project services; CAD document store | Project and CAD |
| CAD | cad_service/, ai_service/cad_kernel.py, ai_service/cad_mesher.py, src/Geometry/ | CAD |
| Assembly and mechanical | src/Assembly/, src/Workshop3D/, desktop-ui/src/workshop/ | Assembly |
| Validated physics | ai_service/solvers/, src/FEA/, src/Physics/, src/Simulation/, src/Thermal/ | Solvers |
| Multidisciplinary | ai_service/mechanical_endpoints.py, electrical_endpoints.py, chemistry_endpoints.py, materials_db.py | Domains |
| Engineering AI | ai_service/main.py, src/AI/, React AI panels | AI |
| Robotics/twins | src/DigitalTwin/, ai_service/robotics_engine.py | Digital twin |
| Virtual Workshop | desktop-ui/src/workshop/virtualWorkshop/, ai_service/virtual_workshop_engine.py | Workshop |
| Dashboard/backend | webui/, webui/backend/ | Integration and project |
| Shared API bridges | src/WebAPI/FastAPIBridge.cpp, ai_service/external_engine_bridge.py | Integration and domain owner |
| Testing and packaging | tests/, ai_service/tests/, desktop-ui/tests/, scripts/, .github/workflows/ | Release verification |
| Resources/handoffs | docs/agent-resource-sharing/, scripts/agent_handoff.py | Resources |

These are entry points, not proof of a single canonical project authority across all shells. Verify imports, call sites and runtime before changing contracts.

## Fast task discovery

`python3 -B scripts/plan.py --context N.XXX` prints the selected assignment’s working SHA, approved baseline, scope, inputs and brief path as JSON. Every set is available. Use `--set N` for a complete batch and run one batch at a time. Use the same `--base FULL_HANDOFF_SHA` across agents when working from a newer combined handoff. Run `--prompt N.XXX` for the actual implementation requirements. Search within the listed scope first (for example `git grep -n -F 'symbol' -- 'new ui/src/offline'` in the issued product worktree). Follow imports/call sites only as needed; do not scan the entire repository by default.

## Supporting surfaces (not core desktop)

| Directory | Responsibility |
|---|---|
| `webui/website/` | Standalone website; independent package and lockfile, not the engineering dashboard |
| `training/notebooks/` | Compute smoke notebook, not product runtime |
| `scripts/deployment/docker/` | Optional infrastructure stack, not an instruction to start services |

## Keep reference code separate from active source mentally

- **agent_plans/README.md** holds the only execution order. Read technical constraints in **docs/engineering/**.
- **codes/** and **external_projects/**: mixed third-party references/dependencies; do not delete or relocate without build and license tracing. Root CMake directly searches codes/entt-main, and Bullet is optional.
- **archive/**: historical UI under `archive/legacy-ui/`, imported code drops under `archive/imported-code/`, original media scripts under `archive/demo-tools/`. **experimental/**: isolated CAD contract and prototype apps. Neither directory is the current application.
- **build2/**: tracked historical build outputs/dependencies; inspect references and licenses before removal.
- **desktop-ui/dist/** and other built assets: currently involved in desktop packaging; do not remove until the build/launch contract is independently verified.

The retired module_* prototypes are accessible through [historical references](../history/README.md). See [repository cleanup inventory](REPOSITORY_HYGIENE.md). Do not rename active paths in bulk while other agents are using them.

For branch lifecycle, the 2026-12-16 audit and integration order, see [repository consolidation](REPOSITORY_CONSOLIDATION.md).

Historical code bundles and demo assets: [layout migration candidate](REPOSITORY_LAYOUT_CANDIDATE.md).

> Path note: `desktop-ui/` is the migration candidate's active UI. Historical approved product revisions may still use `new ui/`; follow the exact issued revision and scope, not a path from another checkout.
