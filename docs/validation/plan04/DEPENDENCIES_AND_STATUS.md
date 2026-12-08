# Plan 04 — Cross-Plan Dependencies, Isolation & Execution Status

**Branch:** `arena/9f419b37-szm-forge` (dedicated Arena session branch)
**Worktree isolation:** `git worktree list` shows `/home/user/szm_forge` as the sole worktree in this sandbox, checked out on `arena/9f419b37-szm-forge` at base `659683126`. `ps aux` confirms no other agent processes share this sandbox; parallel agents ran in separate sandboxes (by final audit `git fetch origin`, sibling `arena/*` branches are no longer present on remote; `origin/docs/forge-roadmap-plans-2026-12-06` remains unmerged). Temporary build/test outputs go only to git-ignored paths (`build-plan04/`, `.venv/`, `__pycache__/`). Tracked `build2/` is never modified.

## 1. Concurrent branch ownership map (from `git diff --name-only main origin/<branch>`)

| Branch / plan | Observed scope | Files Plan 04 must NOT edit concurrently |
|---|---|---|
| `docs/forge-roadmap-plans-2026-12-06` / Plan 00 agent — Stabilize & Reconcile | Truthful CI, 503 containment of legacy ML endpoints, roadmap docs | `ai_service/main.py`, `.github/workflows/{verify-stack,szm_forge_pipeline,integration,full-build-release}.yml`, `webui/backend/server.js`, `agent_plans/roadmap_2026-12-06/*`, root `CMakeLists.txt` |
| `arena/4837937c-szm-forge` — CAD / body-first modeling & webui cleanup | Extrude/revolve, DXF import, WebGL containment, USDA export | `webui/**`, `ai_service/{main,agentic_system,knowledge_graph,kb_seed,ai/llm_provider}.py`, `cad_service/main.py`, `.gitignore`, `scripts/package_bundle.sh` |
| `arena/bf7e9fb9-szm-forge` — Plan 03/05 mechanical construction & multidisciplinary depth | 37 calculators, standard parts, assembly depth, electrical/chemistry/materials workbenches | `new ui/src/components/{SimulationWorkspace,InteractivePhysicsViewport,ModernApp,ProjectContext...}` (`ModernApp.tsx`, `store/*`, `offline/*`, `services/forgeApi.ts`), `new ui/package*.json`, `ai_service/{mechanical_endpoints,electrical_endpoints,materials_db,chemistry_endpoints,robotics_engine,routes/engine_routes,training_loop,data_ingestion}.py` |
| `arena/56452ae9-szm-forge` — Plan 09 virtual workshop (AR/VR) | XR workshop catalog/session/telemetry | `ai_service/virtual_workshop*.py`, `new ui/src/workshop/virtualWorkshop/*`, `new ui/src/components/{VirtualWorkshop*,ModernApp,TopCommandBar}.tsx`, `.planning/ROADMAP.md`, `README.md` |

**Rule applied:** Plan 04 writes new modules under `ai_service/solvers/`, new tests under `ai_service/tests/test_plan04_*.py` and `tests/plan04/`, documentation under `docs/validation/plan04/`, a single new script `scripts/verify_plan04_physics.py`, and a single additive workflow `.github/workflows/plan04-physics-validation.yml`. Existing-file edits are restricted to solver files absent from every other branch's diff (`ai_service/simulation_integration.py`, `ai_service/tests/test_group04_fea.py`, `ai_service/external_engine_bridge.py`, `ai_service/thermal_engine.py`, `src/FEA/*`, `src/Electrical/{MNASolver,NgspiceCircuitSolver}.*`, `src/Thermal/*`, `src/Physics/RigidBody.*`). Shared files (`CouplingManager.cpp`, `SimulationEngine.cpp`, `CircuitSolver.cpp`, `FastAPIBridge.cpp`, `StructuralSolveService.cpp`) were **audited only** — see `SOLVER_INVENTORY.md` §6.

## 2. Independent vs blocked work

### Independently executable now (no Plan 00/01/02/03 prerequisite)
- **WP1:** Complete solver inventory & defect audit (`SOLVER_INVENTORY.md`).
- **WP2 / WP4:** Unit-checked solver contract, provenance envelope, validation tiers, per-fixture tolerance records, and capability registry with explicit `unavailable` entries for fatigue, nonlinear material/contact, 3D CFD and coupled multiphysics.
- **WP3:** Async job manager with bounded workers (≤2), immutable persisted input snapshots, cooperative cancellation, progress, RAM/disk resource gate, restart recovery (`INTERRUPTED`), and opaque `source_revision` stale-result rejection.
- **WP5 / WP6:** Reference solvers + analytical/reference/convergence/conservation fixtures for:
  - `MEC-01` gear ratio/direction/assumed-efficiency power (Plan 10 Batch A: 1440 RPM, 10 N·m, 6:1, η=0.95 assumed).
  - `MEC-02` cantilever beam: Euler–Bernoulli/Timoshenko closed form + Hermite cubic FE static & consistent-mass modal solver with mesh refinement (`O(h^4)` modal convergence vs exact `cos βL cosh βL = -1` roots).
  - `MEC-03` linear spring (Hooke, series/parallel, strain energy) + spring-mass(-damper) transient RK4 vs analytic underdamped solution.
  - `MEC-04` free fall (semi-implicit Euler `O(dt)` vs RK4/Verlet `O(dt^2/p^4)`) & nonlinear pendulum RK4 (small-angle & finite-amplitude series period, energy conservation, step refinement).
  - `ELEC-01` DC Modified Nodal Analysis (divider, Wheatstone bridge, superposition, KCL residual, floating-node singularity) in Python and C++ `MNASolver`.
  - `THM-01` steady 1D conduction FV (Dirichlet, flux, convection film, internal generation, convective fin `O(h^2)` mesh convergence, energy balance).
  - `FLU-01` Darcy–Weisbach pipe pressure loss (Hagen–Poiseuille exact laminar, Blasius smooth turbulent range, Colebrook–White rough turbulent with declared transition-regime limits).
- **WP6/WP7 (C++ track):** Compile and benchmark existing C++ solvers with `g++ -std=c++20` + vendored Eigen 3.4.0 (`tests/plan04/`); fix reproduced silent-fallback / convergence defects while preserving `main_test.cpp` T13/T13B contracts.
- **WP7/WP8 (adapter track):** Separate mesher/solver/adapter boundaries; validated CalculiX `.inp` writer + real-format `.dat`/`.frd` parsers and ngspice netlist builder/parser tested against recorded format fixtures; live external execution honestly reports `SOLVER_UNAVAILABLE` when binaries are absent.
- **WP9/WP10:** Field summaries (units, extrema, locations, undeformed/deformed + explicit display magnification, warnings, non-certification disclaimer), versioned saved-case round-trip, and cross-version regression comparison.
- **Containment:** Remove fabricated success outputs in `simulation_integration.py`, `external_engine_bridge.py` and `thermal_engine.py` without changing their route signatures.

### Blocked / gated integration tasks (deferred with named prerequisite)
| Blocked task | Prerequisite / owner | Interim safe artifact |
|---|---|---|
| Mount solver job routes in `ai_service/main.py` & proxy in `FastAPIBridge.cpp` | Plan 00 owns `main.py` stabilization; Plan 01 owns service/command wiring | Framework-agnostic `ai_service/solvers/service.py` handlers + CLI `python3 -m solvers` with identical JSON envelopes |
| Wire `SimulationWorkspace.tsx` / `ProjectContext.tsx` to real project entities, BCs & field plots (Tier 6 UI acceptance) | Plan 01 canonical project/revision store + `arena/bf7e9fb9-szm-forge` active edits to `SimulationWorkspace.tsx` & `forgeApi.ts` | Typed result envelope + `FieldSummary` + explicit `stale` semantics ready for UI binding |
| B-rep face → Gmsh mesh → 3D FEA BC/material/load mapping | Plan 02 stable B-rep face/datum IDs & tessellation + WP7 mesh/BC verification gate | Tet4 solver validated on analytic patch/bar/beam meshes; Gmsh kept strictly separate as mesher candidate |
| Live CalculiX / ngspice / OpenFOAM / Elmer execution & license-pinned SBOM | External binaries absent in sandbox; outbound hosts limited to GitHub/PyPI/npm; pinned-release license audit required | Capability probes (`SOLVER_UNAVAILABLE`) + input decks + parser fixtures; CI marks live external runs `skipped` with explicit reason, never `passed` |
| Fatigue, nonlinear material/contact, friction, 3D CFD, coupled multiphysics | Each requires its own validated fixture & convergence study (WP6) | Separate `unavailable` registry entries returning `UNSUPPORTED_CAPABILITY` |
| Update shared `FEATURE_REGISTRY.md` on the roadmap branch | `agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md` owned by Plan 00 / docs branch | Plan-local status table in §3 below, ready to merge without overwriting concurrent rows |

## 3. Plan-local feature status table

Status vocabulary matches `FEATURE_REGISTRY.md`. Updated as commits land; see `BENCHMARK_REPORT.md` for measured numbers.

| ID | Capability | Status | Evidence |
|---|---|---|---|
| P04-WP1 | Solver inventory & honest classification | **Completed** | `SOLVER_INVENTORY.md` §§1–4 (base audit) + §5 (remediation log at `05f5710d6`/`f1adaf456`) + §6 (shared-file blockers) |
| P04-WP2 | Unit/provenance/registry contract | **Completed** | `SOLVER_CONTRACT.md`; `ai_service/solvers/{contracts,units,registry}.py`; `test_plan04_contracts.py`; strict SI + affine °C/K & Hz/rad/s checks |
| P04-WP3 | Async jobs, cancel, resource gate, stale rejection | **Completed** | `ai_service/solvers/jobs.py` (≤2 lazy workers, RAM/disk admission, atomic fsync JSON, restart `INTERRUPTED`, stale revision gate); `service.py` + `__main__.py`; `test_plan04_jobs.py` |
| P04-WP4/5 | 8 cross-domain fixtures + refinement/conservation | **Completed** | **21/21** frozen Python benchmarks (10 Tier-2, 5 Tier-3, 6 Tier-4) pass in ~0.31 s; all 21 fail-visibly negative controls pass; `BENCHMARK_REPORT.md` §§4–6, 8 |
| P04-WP6 | Separate capability entries (statics, modal, dynamics, thermal, fluids, electrical; fatigue/nonlinear/contact/CFD/coupled unavailable) | **Completed** | Registry `available` vs `unavailable` (`UNSUPPORTED_CAPABILITY` / HTTP 501); `test_plan04_solvers.py` |
| P04-WP7 | Tet4 FEA hardening & Gmsh/CalculiX separation | **Completed (scoped)** / **Blocked for B-rep→Gmsh** | C++ `LinearStaticSolver` strict Tet4 + patch/refinement tests (**118/118** `plan04_cpp_tests` at `f1adaf456`, ASan/UBSan clean); Tet4 shear locking `[0.289, 0.460, 0.765]` documented (`BENCHMARK_REPORT.md` §7.2); B-rep meshing awaits Plan 02 |
| P04-WP8 | Thermal/fluid/electrical adapters with conservation | **Completed (in-process + format fixtures)** / **Unavailable (live external)** | 1D FV thermal, Darcy–Weisbach/Colebrook, Python+C++ MNA KCL/Tellegen `~1e-17`; CalculiX/ngspice/OpenFOAM/Elmer absent → explicit `SOLVER_UNAVAILABLE`, never `passed` |
| P04-WP9 | Field visualization payload (units, extrema, undeformed/deformed, warnings) | **Payload Completed** / **Tier-6 UI Blocked** | `FieldSummary` (`contracts.py:353`) enforces units, extrema/argmin/argmax, `deformed == undeformed + display_scale*displacements`, magnification warnings; React binding + panel labeling fixes (`ThermalAnalysisPanel.cpp:153` false green SAFE when `dangerEvaluated==false`; `ModalAnalysisPanel.cpp:178,213` mislabeled wavelength) blocked on UI reconciliation |
| P04-WP10 | Saved cases & cross-version regression | **Completed** | `ai_service/solvers/cases.py` (`CASE_FORMAT_VERSION="1.0.0"`, SHA-256 integrity, per-output `abs_tol=1e-12, rel_tol=1e-9`); `test_saved_cases_regression_and_integrity` |
| P04-VERIFY | Single-command verifier + additive hard-fail CI | **Completed** | `scripts/verify_plan04_physics.py` (6/6 stages PASS: 21 benchmarks, 4 CLI negatives, 77 pytest, 118 C++, 106 `main_test`, 2/2 C++ mutants killed); `.github/workflows/plan04-physics-validation.yml` (`38b8f276f`) |

## 4. Commit ledger (pushed to `origin/arena/9f419b37-szm-forge`)

| Commit | Scope | Verification at commit |
|---|---|---|
| `adf6d91ce` | WP1/WP2/WP4 docs (`SOLVER_INVENTORY.md`, `SOLVER_CONTRACT.md`, `DEPENDENCIES_AND_STATUS.md`) | Source audit |
| `00d33823e` | Python solver contracts, units, registry, reference domain solvers | Unit/solver tests |
| `3987328cf` | 21 frozen benchmark manifests, async `jobs.py`, `cases.py`, `service.py`, stdlib CLI | 21/21 benchmarks |
| `05f5710d6` | Containment of `simulation_integration.py`, `external_engine_bridge.py`, `thermal_engine.py` + group04/05 tests | 77/77 pytest |
| `f1adaf456` | C++ MNA / Ngspice / Tet4 FEA / CCX modal & thermal / ThermalSolver / RigidBody hardening + 118-check suite | 118/118 (`-O2` & ASan/UBSan), 106/106 `main_test`, 2/2 mutants killed |
| `38b8f276f` | `scripts/verify_plan04_physics.py` + `.github/workflows/plan04-physics-validation.yml` | All 6 stages PASS (29.3 s incremental / ~95 s cold) |
