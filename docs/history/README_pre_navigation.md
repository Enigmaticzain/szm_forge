> **Historical reference.** The old planning files named below have been retired. Use the [single SZM Forge plan](../../agent_plans/README.md) for every current assignment.

# SZM Forge

**Physics-Driven Engineering Platform — C++20**

**Status: active engineering prototype; not a certified simulation or production design tool.**

SZM Forge aims to combine CAD, mechanical construction, validated physics, engineering AI and digital twins in a unified project workflow. The integrated baseline is documented in [the integration report](docs/reports/INTEGRATED_BASELINE_REPORT.md); verify its exact commit and CI evidence before treating a capability as ready.

Contributors and agents: read [AGENTS.md](AGENTS.md), the [validation guide](docs/development/VALIDATION_AND_HANDOFF.md), [roadmap](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/plan.md) and [feature registry](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md). Unsupported or unvalidated functionality must be clearly identified.

---

## Quick Start (Presentation Mode)

```bash
cd szm_forge
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/SZM_Forge
```

The default build runs a terminal-based mechanical demo with three scenarios:
1. Normal operation
2. Mechanical overload
3. Thermal overload

---

## Desktop Mode with React UI

To build with the modern React-based UI (default for desktop mode):

```bash
cd szm_forge
cmake -B build -DCMAKE_BUILD_TYPE=Release -DSZM_BUILD_FULL_DESKTOP=ON
cmake --build build --parallel
./build/SZM_Forge
```

The desktop mode uses the **new ui/** React app (default):

- **Theme 2 — Modern** — 3D viewport, project hierarchy, analysis, AI workspace
- **Theme 2 — Classic (Theme 1)** — Telemetry / FEA dashboard layout (switch in Settings → Appearance)
- **Tooltips** — Global on/off in Settings → Accessibility; works in both themes
- **C++ backend** — Simulation, Workshop3D, WebAPI on localhost:8000

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release -DSZM_BUILD_FULL_DESKTOP=ON
cmake --build build --parallel
./build/SZM_Forge
```

For a lightweight local status service, run:

```bash
python3 server.py --host 127.0.0.1 --port 8000
```

Then visit http://127.0.0.1:8000/health for a JSON health payload or http://127.0.0.1:8000/ for a simple status page.

Dev UI only: `cd "new ui" && npm run dev` → http://localhost:3000

Legacy ImGui workshop fallback: `SZM_NATIVE_WORKSHOP_UI=1 ./build/SZM_Forge`  
Older UI snapshots: see [old_versions/README.md](old_versions/README.md)

For the local OpenCascade bridge, native CAD import and boolean API, see [CAD bridge setup](docs/CAD_BRIDGE.md).

## Project Structure

```
szm_forge/
├── CMakeLists.txt                   ← Root build (wires all modules)
├── config/szm_forge.json            ← Module registry & project config
├── assets/shaders/
│   ├── PBR.vert                     ← Cook-Torrance BRDF vertex shader
│   └── PBR.frag                     ← PBR fragment shader (GGX/Smith/Fresnel)
├── external/imgui/                  ← Clone docking branch here
└── src/
    ├── main.cpp                     ← Unified entry point (all modes)
    ├── Core/                        ← Application singleton + main loop
    ├── Input/                       ← EventBus, Event system, InputManager
    ├── Graphics/                    ← GraphicsContext (OGL/Vulkan), Camera,
    │                                   MeshGenerator, PBR shaders
    ├── UI/                          ← UIManager, DockSpace, panels
    ├── Data/                        ← UUID-128, SceneGraph, SceneGraphManager
    ├── Math/                        ← ConstraintSolver2D (Newton-Raphson, Eigen)
    ├── Geometry/                    ← SolidBody (B-Rep), Extrude, Revolve, CSG
    ├── Materials/                   ← IMaterial, MaterialDatabase (thread-safe)
    ├── Physics/                     ← RigidBody (inertia from mesh), GJK+EPA
    ├── Assembly/                    ← AssemblyGraph, BOM, KinematicSolver,
    │                                   InterferenceChecker (multi-threaded)
    └── FEA/                         ← FEADataTypes, LinearStaticSolver (PCG),
                                        VolumetricMesher (Gmsh)
```

### Web / UI layer (`new ui/src`)

```
new ui/src/
├── workshop/virtualWorkshop/      ← Virtual Workshop domain core (AR/VR)
│   ├── types.ts                   ← session / run / telemetry / XR contracts
│   ├── catalog.ts                 ← virtual store room (22 SKUs)
│   ├── profiles.ts                ← acceptance & commissioning procedures
│   ├── telemetry.ts               ← deterministic machine simulator + evaluator
│   ├── session.ts                 ← reducer, free-slot layout, persistence
│   ├── xr.ts                      ← WebXR probe + session lifecycle
│   └── sceneBuilder.ts            ← procedural Three.js workshop + machines
├── components/VirtualWorkshop.tsx        ← workspace chrome
├── components/VirtualWorkshopViewport.tsx ← Three.js viewport + WebXR
└── services/virtualWorkshopApi.ts        ← offline-first API + backend sync

ai_service/
├── virtual_workshop_engine.py    ← dependency-free engine (same physics)
├── virtual_workshop.py            ← FastAPI router: catalog/evaluate/sessions
└── data/virtual_workshop_*.json   ← snapshots generated from the TS source
```

---

## Historical module inventory — v0.3.0

This historical inventory is not current validation evidence. Consult the feature registry and test reports.

| ID  | Module                    | Domain        | Status      | Library                   | v    |
|-----|---------------------------|---------------|-------------|---------------------------|------|
| 010 | Core / Window             | Control       | ✅ Complete | `SZM_Core`                | 0.1  |
| 020 | UI / ImGui DockSpace      | Control       | ✅ Complete | `SZM_UI_Module`           | 0.1  |
| 030 | Input / Events / EventBus | Control       | ✅ Complete | `AppCore_Input_Event_Bus` | 0.1  |
| 040 | Graphics (OGL+Vk+Camera)  | Control       | ✅ Complete | `SZM_Graphics_Module`     | 0.2  |
| 050 | Scene Graph / Data        | Mechanical    | ✅ Complete | `DataCore_SceneGraph`     | 0.1  |
| 060 | 2D Constraint Solver      | Math          | ✅ Complete | `SZM_Constraint_Solver`   | 0.1  |
| 070 | Geometry Ops (B-Rep)      | Mechanical    | ⚠️ Partial  | `SZM_Geometry_Module`     | 0.1  |
| 110 | Material Database         | All domains   | ✅ Complete | `SZM_Materials_Module`    | 0.2  |
| 120 | Assembly + Kinematics     | Mechanical    | ✅ Complete | `SZM_Assembly_Module`     | 0.2  |
| 130 | Physics (RigidBody/GJK)   | Mechanical    | ✅ Complete | `SZM_Physics_Module`      | 0.2  |
| 320 | FEA Linear Static Solver  | Mechanical    | ✅ Complete | `SZM_FEA_Module`          | 0.2  |
| 300 | Thermal Engine            | Thermal       | 🔲 Pending  | `SZM_Thermal_Module`      | -    |
| 400 | Electrical Engine         | Electrical    | 🔲 Pending  | `SZM_Electrical_Module`   | -    |
| 500 | CEA AI Assistant          | Control       | ✅ Complete | `SZM_AI_Module`           | 0.3  |

---

## Build Modes

### 1. Lightweight Presentation Mode (default)
No GLFW, Eigen, or ImGui dependencies required.

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/SZM_Forge
```

Run simulation demo tests:

```bash
./build/SZM_TestRunner
```

### 2. Full Desktop Mode (optional)
Builds the desktop stack with Graphics/UI/Core modules.

Required dependencies:
1. GLFW/X11 development packages
2. Eigen3 >= 3.4
3. Dear ImGui docking branch cloned into `external/imgui`

```bash
cmake -B build-full -DCMAKE_BUILD_TYPE=Release -DSZM_BUILD_FULL_DESKTOP=ON
cmake --build build-full --parallel
./build-full/SZM_Forge
```

---

## Adding a New Module

1. Create `src/<ModuleName>/` with `.hpp` / `.cpp` files
2. Add `CMakeLists.txt` inside defining `SZM_<ModuleName>_Module`
3. Add `add_subdirectory(src/<ModuleName>)` to root `CMakeLists.txt`
4. Link to `SZM_Forge` and `SZM_TestRunner` targets
5. Hook tick into `Application::TickSystems()` in `src/Core/Application.cpp`
6. Publish results via `SZM::EventBus::GetInstance().Publish("YourEvent", payload)`
7. Register status in `config/szm_forge.json`

---

## Architecture Principles

| Principle | Implementation |
|-----------|----------------|
| **Singleton Host** | `Application` owns the OS window, delta-time, and system tick |
| **Zero-coupling** | All modules communicate through `EventBus` — no raw cross-module pointers |
| **Load-once** | `MaterialDatabase` and `BasePart` registries follow the flyweight pattern |
| **Thread-safe reads** | `MaterialDatabase` uses `std::shared_mutex` — FEA threads read concurrently |
| **Manifold guarantee** | Every geometry operation calls `SolidBody::Stitch()` + `VerifyManifold()` |
| **Stable numerics** | All iterative solvers use Eigen BDCSVD or PCG — graceful failure on rank deficiency |
| **Physics accuracy** | Inertia tensors computed analytically from mesh via signed-tetrahedron integration |

---

## New in v0.4.0 — Virtual Workshop (AR / VR)

**Build machines in a virtual workshop, then test them like a real commissioning bay.**

- **Immersive workshop** — procedural 3D bay with floor grid, lighting, safety
  markings and fixed furniture; desktop orbit, **WebXR VR/AR**, and a
  **Simulated HMD** (1.6 m eye height) rehearsal mode when no headset exists
- **Virtual store room** — 22 SKUs across machines, tools, material stock,
  components and safety, each with real footprint, mass, power and capability data
- **Build your own machine** — specify axes, spindle, power, accuracy, envelope
  and payload in the store-room builder; the custom machine is placed, powered and
  tested like any catalogue machine
- **Real layout work** — place, drag, rotate and remove equipment with
  collision-aware free-slot placement and per-item status beacons
- **Acceptance testing** — named procedures (run-in, ISO 10791 acceptance,
  thermal soak, overload ride-through), live RPM/temperature/power/vibration
  telemetry, fault injection, and a per-check pass/fail report
- **Deterministic & reproducible** — seeded physics model; browser and Python
  engines produce identical samples for the same seed
- **Offline-first with optional backend** — autosaves to the browser, exports /
  imports JSON, and can sync sessions + delegate evaluation to
  `/api/workshop/*` (FastAPI)

See [docs/guides/VIRTUAL_WORKSHOP.md](docs/guides/VIRTUAL_WORKSHOP.md).

## New in v0.3.0

- **CEA AI Assistant** — Integrated AI module with design analysis, failure prediction, and multi-agent system
- **AI Engine** — Design recommendations, reliability analysis, multi-objective optimization (cost/weight/reliability)
- **Agent System** — 7 specialized agents (Planner, Engineering, Review, Research, Memory, Simulation, Optimization)
- **Lightweight Build** — AI module now available in terminal mode without GUI dependencies
- **Predictions Module** — Failure predictor with feature extraction and stress analysis
- **Geometry Engine** — Python-based parametric solid modeling with build123d, trimesh, shapely:
  - Smart part creation (bracket, shaft, flange, housing, gear, plate)
  - 2D profile builder with shapely → 3D extrusion
  - Mesh processing (import, boolean ops, repair, analysis, simplification)
  - Format conversion (STEP ↔ STL ↔ DXF ↔ OBJ)
  - Geometry analysis (interference, clearance, bounding box, DFM checks)
  - Assembly support with compound STEP export
  - See [docs/GEOMETRY.md](docs/GEOMETRY.md) for full documentation

## New in v0.2.0

- **Camera** — quaternion trackball orbit/pan/zoom, Perspective ↔ Orthographic, gimbal-lock-free
- **MeshGenerator** — B-Rep→GPU tessellation with chordal-error dynamic LOD
- **PBR Shaders** — Cook-Torrance BRDF (GGX · Smith · Fresnel-Schlick), HDR Reinhard tonemapping
- **MaterialDatabase** — thread-safe singleton with Steel, Al-6061, Ti-6Al-4V built-in
- **AssemblyGraph** — instance-based part graph, BOM generation, mass/CG computation, instanced draw data
- **KinematicSolver** — 3-D Newton-Raphson mate solver using Eigen Isometry3d (6-DOF per body)
- **InterferenceChecker** — multi-threaded `std::jthread` AABB broad phase + Boolean narrow phase
- **RigidBody** — mass & inertia tensor from triangle mesh (Mirtich/Eberly polynomial integration)
- **CollisionDetection** — GJK + EPA narrow phase with warm-starting contact cache
- **FEA LinearStaticSolver** — global sparse [K], Preconditioned Conjugate Gradient, Von Mises post-processing
- **VolumetricMesher** — Gmsh-based Tet4/Tet10 generation with micro-edge healing

---

*SZM Forge — Integration Architecture | v0.2.0 | C++20 Desktop Engineering Suite*

---
## Colab Fine-Tuning Workflow (New)

Location: `training/colab_finetune_workflow.py`

Requirements (free T4 GPU recommended):
- `transformers>=4.35`, `datasets>=5.1`, `peft>=0.21`, `accelerate>=1.13`
- Python 3.10+

Quick start (Colab):
```python
# In Colab cell
!python /content/szm_forge/training/colab_finetune_workflow.py \
    --max-steps 100 --push-to-hub --hub-repo-id "yourname/szm-adapter"
```

Local CPU (honest mode — config only, no weights):
```bash
SZM_ALLOW_MODEL_DOWNLOAD=0 python training/colab_finetune_workflow.py --max-steps 3
```

Output:
- `training/adapter_output/adapter/` — LoRA adapter + tokenizer (resume from checkpoint)
- `training/adapter_output/training_config.json` — reproducible settings
- `dataset_report.json` — dataset verification + quality notes (honest: reports 2-example limitation)

Dataset: `machine_data/szm_unsloth_dataset.jsonl` (2 instruction examples currently). Pipeline is structured to accept larger dataset; replace file or pass `--dataset ./training_data/my_large_dataset.jsonl`.

Limitations (documented honestly):
- Dataset (2 examples) is inadequate for meaningful fine-tuning; expect overfit.
- Local machine has no GPU; real training should use Colab free T4.
- Adapter is small-model (SmolLM2-1.7B-Instruct, MIT); production requires larger base or domain-specific dataset.
