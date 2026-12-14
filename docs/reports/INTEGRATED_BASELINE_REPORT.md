# SZM Forge — Integrated Baseline Report

> **Historical integration snapshot (2026-12-07).** Branch names, SHAs, test/package evidence, and agent instructions below describe that earlier candidate, not the current integration authority. Do not use its old `integration/forge-unified-baseline` or divergent-`main` instructions for new work. Start with [current repository status](CURRENT_STATUS.md), the [current roadmap](../../agent_plans/roadmap_2026-12-07/plan.md), and [baseline gates](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md); verify the exact current SHA and gates before acting. The detailed report is retained as historical evidence.

**Branch:** `integration/forge-unified-baseline`  
**Verified Code & Build Baseline SHA:** `6dda44467a73a20e77f694b7effb57846d25f8eb` (Batch 8 — code, build, tests, desktop binary smoke, and AppImage packaging verified)  
**Starting Baseline (Plan 00 Stabilization):** `docs/forge-roadmap-plans-2026-12-06` (`7f0984bb3303687677df4e2952fbb1004b07e090`, tagged locally as `backup/plan00-baseline-2026-12-07`)  
**Legacy Divergent `main`:** local `659683126e0a12a4bde361011c3b22a435fff926` / `origin/main` `369402bb52d03288d541f0abe6dcf7fc0cbc72bc` (not used as integration base)  
**Date:** 2026-12-07  
**Registry Updated:** [`agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md`](../../agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md)

---

## 1. Executive Summary & Protection Record

`integration/forge-unified-baseline` consolidates Plan 00 stabilization, recovered Plan 01 project authority, recovered Plan 10 helical gearbox demonstrator, Plan 04 validated physics & containment, OpenCascade / Manifold CAD service & DocumentStore persistence, CalculiX FEA deck/parser & Tet4 solver integration, EnTT 3.16.0 ECS & Gmsh CAD-to-FEA pipeline, Plan 5 Machine Learning end-to-end ECS wiring, shared-file simulation safety fixes, Virtual Workshop AR/VR foundation, Multidisciplinary workbenches (mechanical, electrical, chemistry, materials, CAD standard parts), the Mechanical Attachment & Fastener Placement system, and Agent Resource Sharing infrastructure onto one verified buildable application baseline.

No features were stripped out simply for lacking an external solver binary; instead, real math/physics/CAD/ML/ECS paths are active and tested, while endpoints requiring unbacked ML surrogates or absent external solvers (`ccx`, `ngspice`, `OpenFOAM`, port `8003` slicer) fail visibly with structured HTTP `503` / `501` responses.

### Restorable Safety Snapshot (Step 1)
- Local safety tag: `backup/plan00-baseline-2026-12-07` at `7f0984bb3303687677df4e2952fbb1004b07e090`
- Verified full repository bundle (`git bundle verify` passed): `scratch/szm_forge_backup_2026-12-07.bundle` (session scratch dir)
- Pre-existing `stash@{0}` preserved as `scratch/stash0_backup.patch`
- Unpublished Codex Plan 01 (`recovery/plan-01-unified-project` `42f9d0a62`) and Plan 10 (`recovery/plan-10-gearbox` `2594e3483`) commits and implementation reports recovered intact without deleting or resetting any worktrees.

### Integration Batch History (`7f0984bb3..6dda44467`)
| Batch | Commit SHA | Summary |
|---|---|---|
| Base | `7f0984bb3` | Plan 00 verified stabilization baseline (`docs/forge-roadmap-plans-2026-12-06`) |
| Batch 1 | `fb1bb257a`, `e64cb77a5` | Plan 01 project authority + Plan 10 gearbox study (`2594e3483`) + `ProjectContext.tsx` / `FurnitureWorkshopPanel.tsx` / UI bundle reconciliation |
| Batch 2 | `0e29e1ead` | Plan 04 validated physics, SI solver registry, 21 benchmarks, 118 C++ checks (`e38699cfd`), CI `requests`/`httpx` deps & `CXX` runner support |
| Batch 3a | `290617c60` | OpenCascade CAD import/rendering (`4fd5f86ee`) |
| Batch 3b | `49286c1ec` | CAD DocumentStore v1 persistence, LRU mesh cache, explicit B-Rep vs manifold fallback contract (`47dd0046e`) |
| Batch 4 | `c05290e0d` | CalculiX FEA (`13afdb1ab`) reconciled with Plan 04 1D idealizations and Tet4 mesh validation |
| Batch 5a | `b6e7dd007` | EnTT 3.16.0 ECS, Gmsh CAD-to-FEA pipeline (`a13e79f04`), Thermal/Modal safety panel fixes |
| Batch 5b | `181d51adb` | Plan 5 Machine Learning end-to-end (`/ai/train`, `/ai/generate` -> ECS, `3c22483ab`) + `SZM_Omniverse_Module` static link order fix |
| Batch 6 | `3b45f9afc` | Shared-file simulation & WebAPI fixes (`CouplingManager`, `CircuitSolver` -> `MNASolver`, `StructuralSolveService`, `FastAPIBridge`, `test_shared_simulation_fixes.cpp`) |
| Batch 7a | `417be74d1` | Agent resource sharing, handoffs, Kaggle/Colab smoke utilities (`306f80029`) |
| Batch 7b | `cc8c25617` | Virtual Workshop AR/VR foundation (`4305e861e`) + `.gitignore` reconciliation + rebuilt `new ui/dist/index.html` |
| Batch 7c | `652278b49` | Multidisciplinary Mechanical/Electrical/Chemistry/Materials/CAD Standard Parts (`f2c840372`) + `cad_service/main.py` & `CadWorkbench.tsx` reconciliation |
| Batch 7d | `b86154d63` | Mechanical Attachment & Precision Placement cherry-pick (`bc5d8b215`) + `WorkshopManager.hpp` / `Assembly` include reconciliation |
| Batch 8 | `6dda44467` | Full-desktop build fixes (`FEA` before `Simulation` in `CMakeLists.txt` -> `SZM_HAS_FEA_MODULE=1`, `AttachmentManager`/`Renderer`, `EcsInspectorPanel`, `smoke_desktop_linux.sh` GIO env unset, `.github/workflows/verify-stack.yml` `"httpx>=0.25,<0.28"`) |

---

## 2. Branch Reconciliation Matrix

| Branch | Source SHA | Disposition | Batch / Target | Notes & Observed Deltas |
|---|---|---|---|---|
| `docs/forge-roadmap-plans-2026-12-06` | `7f0984bb3303687677df4e2952fbb1004b07e090` | **Base** | Base (`backup/plan00-baseline-2026-12-07`) | Plan 00 stabilization: ImGui/GLM fixes, `.staging_github` removal, truthful CI, explicit HTTP `503` on unsupported legacy AI predictions. |
| `main` (local) / `origin/main` | `659683126e0a12a4bde361011c3b22a435fff926` / `369402bb52d03288d541f0abe6dcf7fc0cbc72bc` | **Superseded / Not Base** | Draft PR base | `origin/main` merges Plan 00 stabilization after diverging `659683126`. Integration started cleanly from `7f0984bb3`. |
| `recovery/plan-01-unified-project` | `42f9d0a62ffb5b1f36e242c6cc5bc8e0af2ec71d` | **Integrated** | Batch 1 (`fb1bb257a`) | `ProjectContext.tsx`, `projectPersistence.ts` v1 codec, stale-result invalidation, chromium round-trip tests. (Included via `recovery/plan-10-gearbox`.) |
| `recovery/plan-10-gearbox` | `2594e3483baaa74c687a6447955336495b6b64dd` | **Integrated** | Batch 1 (`fb1bb257a`, `e64cb77a5`) | Helical gearbox operating study (`updateGearboxStudy`), `MEC-01` benchmark, `gearbox-study.spec.ts`. Reconciled with Plan 00 furniture presets. |
| `arena/9f419b37-szm-forge` | `e38699cfd8d6d7c48867be7d5fccaf262261ce9b` | **Integrated** | Batch 2 (`0e29e1ead`) | Plan 04 SI solver registry, 12 reference domain solvers, 21 benchmarks, async job store, C++ hardening & 118-check suite, fail-visibly mutants. |
| `arena/1e8bd304-szm-forge` | `4fd5f86ee9c50a3df0693af5a050169fa1cb0bfb` | **Integrated** | Batch 3a (`290617c60`) | OpenCascade/OCCT import & B-Rep rendering support. |
| `arena/bcaac371-szm-forge` | `47dd0046e35ff8ed4673fc82e92bc736260212f8` | **Integrated** | Batch 3b (`49286c1ec`) | `cad_service/documents.py`, parameter-keyed mesh cache, explicit B-Rep vs manifold fallback, `CadWorkbench.tsx` document CRUD. |
| `arena/c4164d50-szm-forge` | `13afdb1ab1b57ff063914d33ced7b9f3cc8e89ed` | **Integrated** | Batch 4 (`c05290e0d`) | CalculiX C3D4 deck builder & `.dat` parser, Tet4 solver hardening, C++ async FEA dispatch; reconciled with Plan 04 unit/1D contracts & 503 when `ccx` missing. |
| `arena/b542ccbc-szm-forge` | `a13e79f04cf90c48a44556b0d0ba9665ca156d49` | **Integrated** | Batch 5a (`b6e7dd007`) | EnTT 3.16.0 scene graph/systems, `/api/ecs/*`, `EcsInspectorPanel`/`EcsInspectorView`, Gmsh B-Rep -> Tet4 meshing (`POST /cad/mesh`), `ThermalAnalysisPanel` & `ModalAnalysisPanel` fixes. |
| `arena/c5180c44-szm-forge` | `3c22483ab9c2777956da27b0527d6e0444fa6775` | **Integrated** | Batch 5b (`181d51adb`) | `MachineLearningSystem` `/ai/train` & `/ai/generate` wired to ECS + `MLLabsView`; fixed `SZM_Omniverse_Module` static library order in `src/AI/CMakeLists.txt`. |
| `arena/bf7e9fb9-szm-forge` | `f2c84037225398b13c4f8db845440a729d4fac85` | **Integrated** | Batch 7c (`652278b49`) | 37 Mechanical calculators, 25 Electrical calculators + RF lab + netlist solver UI, Chemistry workbench (`CC-BY-SA-3.0` periodic table preserved), 88 Materials library + mixer, CAD 15 standard parts / DXF / array patterns, ML Labs panel. |
| `arena/56452ae9-szm-forge` | `4305e861ebef6a02ec35b1bc89a5d499d2219db3` | **Integrated** | Batch 7b (`cc8c25617`) | Virtual Workshop AR/VR React workbench, catalog, session/acceptance/custom machine tests (`Vitest` 22 files / 140 tests). Physical WebXR headset hardware remains unverified in CI. |
| `feature/mechanical-attachments-precision-placement` | `bc5d8b215a87a60175a071060d297a5fb9a6c5ec` | **Integrated (with build fixes)** | Batch 7d (`b86154d63`) + Batch 8 (`6dda44467`) | `AttachmentManager`, `AttachmentPanel`, `AttachmentRenderer`, `FastenerDataTypes`, `WorkshopManager` integration compiled & linked cleanly into full `SZM_Forge`. Interactive UI click-through E2E remains open in backlog. |
| `infra/agent-resource-sharing` | `306f800290686167cc2b40ee436f0aa536229ab8` | **Integrated** | Batch 7a (`417be74d1`) | `scripts/agent_handoff.py`, `scripts/agent_compute_smoke.py`, `scripts/setup_agent_resources.sh`, `docs/agent-resource-sharing/*`, skill definition. |
| `origin/arena/4837937c-szm-forge` | `6e2a1077e` | **Ancestor (covered)** | Included via Plan 06 (`a13e79f04`) | Already an ancestor of `HEAD` (`ahead/behind=93/0`). |
| `origin/feature/ai-vision-observation-machine-learning-system` | `da2a7166b` | **Ancestor (covered)** | Included via Plan 00 (`7f0984bb3`) | Already an ancestor of `HEAD`. |
| `origin/feature/circuit-designer-chemistry-lab-views` | `54c8522ad` | **Ancestor (covered)** | Included via Plan 00 (`7f0984bb3`) | Already an ancestor of `HEAD`. |
| `origin/refactor/arch-cleanup` | `ac252689b` | **Ancestor (covered)** | Included via Plan 00 (`7f0984bb3`) | Already an ancestor of `HEAD`. |
| `origin/arena/integration-2026-12-07` | `4b744cef3` | **Superseded** | — | Parallel early Plan 01/10 integration on old `main`; superseded by Batches 1–8. |
| `origin/arena/integration-plan04-2026-12-07` | `e7e3daa5a` | **Superseded** | — | Parallel Plan 04 integration candidate; superseded by Batch 2 & Batch 6–8. |
| `origin/cursor/engineering-stack-integration` | `75273e1e2` | **Deferred / Reference** | — | 1 commit (`fix(ci): repair workflow definitions...`); Plan 00 + Batch 2/8 CI workflows already verified. |
| `origin/recovery/plan-06-grounded-ai` | `7d4b24d63` | **Backlog (separate track)** | Future increment | Parallel Plan 06 "grounded AI / OpenUSD" work (5 commits); not mixed with Plan 06 EnTT ECS (`a13e79f04`). |
| `origin/maintenance/agent-portability-2026-12-07` | `1e3b16935` | **Backlog (optional)** | Future increment | Worktree hook portability cleanup (`14b62090c`, `4c2a193fd`, `1e3b16935`). |

---

## 3. Conflict Resolution Record

| File(s) | Conflicting Sources | Resolution Decision |
|---|---|---|
| [`ai_service/external_engine_bridge.py`](../../ai_service/external_engine_bridge.py) | Plan 00 vs Plan 04 (`e38699cfd`) vs CalculiX FEA (`13afdb1ab`) vs Gmsh (`a13e79f04`) | Preserved Plan 04 SI unit checks, 1D idealization contracts, and HTTP `422` invalid-input rejections while merging CalculiX C3D4 deck/parser & explicit `Tet4` mesh acceptance; absent `ccx` returns explicit HTTP `503` instead of falling back to analytical estimates. |
| [`ai_service/main.py`](../../ai_service/main.py) | Plan 00 (`503` guards) vs Plan 04 vs Plan 5 ML (`3c22483ab`) vs Multidisciplinary (`f2c840372`) | Preserved Plan 00 `503` responses on legacy `/ai/predict/*` stubs while registering validated Plan 04 `/simulation/*` routes, `/ai/train` & `/ai/generate`, and Multidisciplinary chemistry/mechanical/electrical routes (45 total `ai` routes verified). |
| [`src/FEA/LinearSolver.hpp`](../../src/FEA/LinearSolver.hpp) & [`src/FEA/LinearSolver.cpp`](../../src/FEA/LinearSolver.cpp) | Plan 04 hardening (`e38699cfd`) vs CalculiX Tet4 additions (`13afdb1ab`) | Merged `Tet4` mesh validation, orientation checks, and rejection of unsupported `Tet10` elements while preserving Plan 04 boundary-condition, positive-definiteness, and singular-matrix fail-closed safeguards. |
| [`src/WebAPI/FastAPIBridge.cpp`](../../src/WebAPI/FastAPIBridge.cpp) | Plan 00 vs Batch 6 shared-file safety fixes | Added shared `proxyBridgePost` helper; removed duplicate `/api/simulation/submit` registration; routed `/api/simulation/{circuit,thermal,modal}/run` to `:8003`; propagated downstream HTTP `503`/error statuses on CFD/Slicer/USD/OptiX/FreeCAD/STEP instead of returning HTTP `200`; replaced fabricated `ok: true` stubs on `/api/robotics/simulate`, `/api/simulation/surrogate/*`, `/api/chemistry/md`, `/api/pipeline/run` with HTTP `503` (`status: "unavailable"`) while keeping deterministic math on `/api/robotics/urdf/parse` and `/api/optics/raytrace`. |
| [`src/WebAPI/StructuralSolveService.cpp`](../../src/WebAPI/StructuralSolveService.cpp), [`src/Simulation/CouplingManager.cpp`](../../src/Simulation/CouplingManager.cpp), [`src/Electrical/CircuitSolver.cpp`](../../src/Electrical/CircuitSolver.cpp) | Shared-file simulation safety fixes (Batch 6) | `StructuralSolveService`: cleared hardcoded `"MAT-STEEL-STRUCT"` member fallback so unknown/invalid materials fail (`ok: false`) and tagged outputs `"solver_scope": "simplified_tributary_euler_bernoulli"`. `CouplingManager`: looked up `MaterialDatabase` (`thermalExpansion`, `youngsModulus`), failed closed (`0.0f`) when missing, removed `0.01f` attenuation, clamped convective cooling at `T_env = 293.15 K`. `CircuitSolver`: delegated `SolveDC()` to validated `SZM::Electrical::MNASolver`, failed closed on reactive/nonlinear/singular topologies, and removed fabricated `50.0f` junction temperature rise in `CheckThermalStress()`. |
| [`CMakeLists.txt`](../../CMakeLists.txt) | Plan 00 vs Plan 04 vs EnTT vs Attachments vs Batch 8 Desktop Fix | Kept Plan 00 ImGui/GLM/EnTT discovery and lightweight `SZM_BUILD_WEBUI=OFF` build (`SZM_HAS_FEA_MODULE` conditionally enabled when Eigen3 is available, `tests/test_shared_simulation_fixes.cpp` registered), and **moved `add_subdirectory(src/FEA)` before `add_subdirectory(src/Simulation)`** so `TARGET SZM_FEA_Module` defines `SZM_HAS_FEA_MODULE=1` in full desktop builds (`test_simulation_tet4_job` passes in desktop builds). |
| [`src/Assembly/CMakeLists.txt`](../../src/Assembly/CMakeLists.txt), [`src/Workshop3D/CMakeLists.txt`](../../src/Workshop3D/CMakeLists.txt), [`src/AI/CMakeLists.txt`](../../src/AI/CMakeLists.txt) | Batch 5b & Batch 7d/8 build fixes | Added `${CMAKE_SOURCE_DIR}/src` include dirs and linked `SZM_Assembly_Module` into `SZM_Workshop3D_Module`; fixed static library link order (`SZM_Omniverse_Module`) in `src/AI/CMakeLists.txt`. |
| [`src/Workshop3D/WorkshopManager.hpp`](../../src/Workshop3D/WorkshopManager.hpp), [`src/Workshop3D/AttachmentRenderer.hpp`](../../src/Workshop3D/AttachmentRenderer.hpp), [`src/Assembly/AttachmentManager.hpp`](../../src/Assembly/AttachmentManager.hpp), [`src/Core/Application.cpp`](../../src/Core/Application.cpp), [`src/UI/panels/EcsInspectorPanel.hpp`](../../src/UI/panels/EcsInspectorPanel.hpp) | Batch 7d/8 integration compile fixes | Broke circular `Assembly <-> Workshop3D` header includes, made `AttachmentRenderer` self-contained (`AttachmentColor4`, `AttachmentMat4`), qualified `SZM::Assembly::` types, replaced nonexistent `Math::GenerateUUID()` with `UUIDGenerator::Generate()`, and fixed `UI::EcsInspectorPanel` include paths and namespace qualification in `Application.cpp:248`. |
| [`.gitignore`](../../.gitignore) | Plan 00 vs Virtual Workshop AR/VR (`4305e861e`) | Preserved both `.venv-cad/` and `workshop_sessions*.json` entries. |
| [`cad_service/main.py`](../../cad_service/main.py) & [`webui/src/components/CadWorkbench.tsx`](../../webui/src/components/CadWorkbench.tsx) | Batch 3b (`47dd0046e`) vs Batch 7c (`f2c840372`) | Retained `DocumentStore` CRUD, `PositiveMM`, `_HAS_MANIFOLD`, cache headers, and fallback warnings alongside standard-parts, pattern/clash, revolve, section/beam, and DXF export controls (21 `cad_service` routes). |
| [`scripts/smoke_desktop_linux.sh`](../../scripts/smoke_desktop_linux.sh) & [`.github/workflows/verify-stack.yml`](../../.github/workflows/verify-stack.yml) | Plan 00 vs Batch 8 host/CI stability | Added `-u GIO_MODULE_DIR -u GIO_EXTRA_MODULES` to clean desktop smoke launch environment; pinned `"httpx>=0.25,<0.28"` in `verify-stack.yml` for FastAPI `TestClient` compatibility. |

---

## 4. Verification Evidence, Test Counts & CI Run URLs

All checks below ran cleanly after Batch 8 (`6dda44467a73a20e77f694b7effb57846d25f8eb`) with zero failing tests.

### 4.1 GitHub Actions Runs on `6dda44467a73a20e77f694b7effb57846d25f8eb`
| Workflow | Run ID | Conclusion | Exact Verified Results | Run URL |
|---|---|---|---|---|
| **Full App Build & Release** | `47790496548` | **success** | `webui` Vite build; `new ui` Vitest **22 files / 140 passed**; `new ui` Playwright **5 passed (42.6s)**; `webui/backend` Jest **1 suite / 8 passed**; `ai_service/tests` pytest **179 passed, 18 skipped**; Full Desktop CTest **13/13 passed**; Clean-profile Binary Smoke **5/5 Playwright passed (37.1s)**; `.tar.gz` bundle (16M); `dist/SZM_Forge-x86_64.AppImage`; Packaged AppImage Smoke (`APPIMAGE_EXTRACT_AND_RUN=1`) **5/5 Playwright passed (36.6s)** | [Run 47790496548](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496548) |
| **SZM Forge Integration Checks** | `47790496693` | **success** | Lightweight C++ CTest **8/8 passed**; `webui/backend` Jest **1 suite / 8 passed**; Python integration checks passed | [Run 47790496693](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496693) |
| **Verify Engineering Stack** | `47790496841` | **success** | `ai_service/tests` **179 passed, 18 skipped**; dependency stack group 2 verified (`httpx>=0.25,<0.28`) | [Run 47790496841](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496841) |
| **Plan 04 Physics Validation** (dispatch re-run) | `47792379534` | **success** | **6/6 stages passed (100.9s)**: **21/21** Python reference benchmarks, **4/4** CLI negative controls, **77 passed** pytest, **118 passed / 0 failed** C++ Plan 04 checks, **106 passed / 0 failed** `main_test`, **2/2** C++ mutants killed (`missing_convection_area`: 4 checks, `silent_200gpa_material`: 1 check). *(Prior automatic run `47791218038` failed once on transient CI runner latency `113.0 ms > 100.0 ms` in `test_submit_never_blocks_caller_and_runs_off_main_thread` while all other stages passed; dispatch re-run `47792379534` passed in full.)* | [Run 47792379534](https://github.com/Enigmaticzain/szm_forge/actions/runs/47792379534) |

### 4.2 Local Verification Counts on `6dda44467a73a20e77f694b7effb57846d25f8eb`
| Suite / Command | Outcome | Counts & Notes |
|---|---|---|
| Full C++ Desktop Build + CTest (`build-full-check`, `CC=gcc-13 CXX=g++-13`) | **PASS** | `SZM_Forge` desktop binary + `main_test` + all test binaries built; **13/13 CTests passed (`100% tests passed, 0 tests failed out of 13`, 6.70s)** including `test_simulation_tet4_job` & `test_shared_simulation_fixes` |
| Local Clean-Profile Desktop Smoke (`bash scripts/smoke_desktop_linux.sh build-full-check/SZM_Forge`) | **PASS** | App launched cleanly, HTTP `/api/status`, project save/reload, legacy `503` checks, and Playwright desktop smoke passed |
| Lightweight C++ Build + CTest (`build-batch5a`) | **PASS** | **8/8 CTests passed** |
| Plan 04 Suite (`CXX=g++-13 /tmp/szm-forge-plan00-venv/bin/python scripts/verify_plan04_physics.py --jobs 2`) | **PASS** | **6/6 stages passed (329.5s)**: **21/21** benchmarks, **4/4** CLI negatives, **77 passed** pytest, **118/118** C++ Plan 04, **106/106** `main_test`, **2/2** mutants killed |
| Combined Python Tests (`pytest tests/test_cad_service_contract.py ai_service/tests -q`) | **PASS** | **187 passed, 18 skipped** in 14.82s (18 skips correspond to optional un-installed heavyweight visualization/CAD packages in Plan 00 CI venv) |
| Workshop 3D Unit Tests (`npm --prefix "new ui" test`) | **PASS** | **22 Test Files passed (22), 140 Tests passed (140)** |
| Workshop 3D E2E (`CI=1 npm --prefix "new ui" run test:e2e -- --reporter=list`) | **PASS** | **5/5 Playwright specs passed (1.6m)** (`furniture`, `gearbox-study`, `observation-system`, `project-file`, `simulation-optimizer`) |
| WebUI Production Build & Typecheck (`webui`) | **PASS** | `tsc --noEmit` exit `0`; Vite bundle `1,227.67 kB` |
| WebUI Backend (`npm --prefix webui/backend test`) | **PASS** | **1 Test Suite passed, 8 Tests passed** (`server.test.js`) |

---

## 5. Non-Destructive Local WebKit / Snap `GLIBC_PRIVATE` Launch Investigation

- **Constraint obeyed:** No system libraries or global host packages were modified.
- **Observed Mechanism:** On this Ubuntu 24.04 workstation, the host user shell injects Snap runtime environment variables:
  - `LD_LIBRARY_PATH=/snap/blender/5768/lib/`
  - `GTK_PATH=/snap/core20/current/lib/gtk-3.0:/snap/core20/current/usr/lib/x86_64-linux-gnu/gtk-3.0`
  - `GIO_MODULE_DIR=/home/szm7226/.cache/vscode/gio-modules`
- **Reproduction:** Launching `build-full-check/SZM_Forge` with Snap runtime paths (`LD_LIBRARY_PATH=/snap/core20/current/lib/x86_64-linux-gnu build-full-check/SZM_Forge`) immediately fails dynamic linking because `core20`'s glibc 2.31 (`libc.so.6`) lacks `GLIBC_2.33`..`GLIBC_2.38`, `GLIBCXX_3.4.30`, and `LIBUDEV_247` required by host Ubuntu 24.04 shared libraries (`libwebkit2gtk-4.1.so.0`, `libgtk-3.so.0`, `libgio-2.0.so.0`), producing `GLIBC_PRIVATE` / symbol-version loader errors. Similarly, VS Code's Snap `GIO_MODULE_DIR` mixes incompatible GLib/GIO modules into host GTK/WebKit processes.
- **Non-Destructive Mitigation:** Always launch the desktop binary inside a scrubbed environment (`env -u LD_LIBRARY_PATH -u LD_PRELOAD -u GTK_PATH -u GTK_EXE_PREFIX -u GTK_IM_MODULE_FILE -u GTK_MODULES -u GDK_PIXBUF_MODULEDIR -u GDK_PIXBUF_MODULE_FILE -u GIO_MODULE_DIR -u GIO_EXTRA_MODULES -u SNAP ...`). [`scripts/smoke_desktop_linux.sh`](../../scripts/smoke_desktop_linux.sh) now includes `-u GIO_MODULE_DIR -u GIO_EXTRA_MODULES` alongside the Snap unsets and passes cleanly on this host.

---

## 6. Working, Experimental, Unavailable (`503`), and Blocked Feature Inventory

### Working / Verified
- **Desktop Application Shell & Packaging (Linux x86_64):** Native C++/WebKit + embedded HTTP server (`FastAPIBridge`), clean-env launch, `.tar.gz` bundle, and verified `SZM_Forge-x86_64.AppImage`.
- **Unified Project Authority (`new ui`):** `ProjectContext.tsx` + `projectPersistence.ts` v1 codec across Mesh, Assembly, Materials, Furniture Workshop, and Plan 10 Helical Gearbox study (`MEC-01` verified).
- **Plan 04 Physics & In-House FEA/Circuit Solvers:** 12 SI-enforced domain solvers, crash-safe async job queue, `LinearStaticSolver` (`Tet4` + 1D idealizations), `MNASolver` DC circuit solver (`CircuitSolver::SolveDC`), `MaterialDatabase`-backed `CouplingManager` & `StructuralSolveService`.
- **EnTT 3.16.0 ECS & Scene Pipeline:** `SceneManager`, `TransformHierarchySystem`, `StructuralThermalSystem`, `/api/ecs/*`, `EcsInspectorPanel`, `EcsInspectorView`.
- **CAD Service & DocumentStore:** `manifold3d`/`trimesh` solid engine, OpenCascade/CadQuery B-Rep integration path, `DocumentStore` v1 persistence, LRU mesh cache, 15 parametric standard parts, DXF/section tools, `POST /cad/mesh` -> `SimulationEngine::SubmitTet4Mesh`.
- **Virtual Workshop AR/VR Foundation & Multidisciplinary Workbenches:** React Virtual Workshop (`VirtualWorkshop.test.tsx`), Mechanical (37 calculators), Electrical (25 calculators + RF lab), Chemistry (`periodic_table.json` with `CC-BY-SA-3.0`), Materials (88 materials + mixer), Mechanical Attachment & Fastener Placement C++ module (`AttachmentManager`, `AttachmentPanel`, `AttachmentRenderer`).
- **Machine Learning End-to-End Wiring:** `MachineLearningSystem` `/ai/train` & `/ai/generate` -> ECS entity creation and `MLLabsView`.

### Intentionally Unavailable (`HTTP 503` / `501` — No Fabricated Fallback)
- `/ai/predict/material`, `/ai/predict/failure`, `/api/simulation/optimize` — blocked until calibrated models/optimizers exist.
- `/api/robotics/simulate`, `/api/simulation/surrogate/{train,predict}`, `/api/chemistry/md`, `/api/pipeline/run` — return HTTP `503` (`status: "unavailable"`) rather than fake `ok: true`.
- `/simulation/fea/run` CalculiX `ccx` execution — deck generator & `.dat` parser exist, but runtime returns HTTP `503` when `ccx` binary is absent.
- `/api/simulation/cfd/run` (OpenFOAM), `/api/manufacturing/slicer/run` (port `8003`), STEP B-Rep export when OCCT/`libGL.so.1` runtime is missing (`HTTP 501` / `503`).

### Experimental / Backlog
- **External Solver Binaries (`ccx`, `ngspice` transient, `OpenFOAM`):** Excluded from base Linux CI & host container; pending dedicated solver runner / container verification.
- **CadQuery / OCCT Runtime Verification:** Needs host image with `libGL.so.1` to execute B-Rep mass/STEP round trips live (currently tested via `manifold3d` fallback contract tests).
- **Physical WebXR Headset & Attachment Panel UI E2E:** Code compiled and unit-tested (`140/140` Vitest, `13/13` CTest); live XR hardware and Playwright UI walkthroughs for attachments/`webui` panels remain in backlog.
- **`recovery/plan-06-grounded-ai` (`7d4b24d63`):** Separate grounded-AI/OpenUSD track held for dedicated review.

---

## 7. Instructions for Other Agents Using This Baseline

All agents should work exclusively from **`integration/forge-unified-baseline`** (code baseline SHA `6dda44467`, docs tip commit on this branch) inside isolated `git worktree` checkouts rather than old `main` (`369402bb5` / `659683126`) or disconnected `arena/*` branches:

1. **Create an isolated worktree from the verified baseline:**
   ```bash
   git fetch origin integration/forge-unified-baseline
   git worktree add ../szm_forge-<task-id> -b feat/<task-id> origin/integration/forge-unified-baseline
   ```
2. **Respect toolchain & Python environment rules on Linux:**
   - Use GCC 13 for C++20/EnTT builds if the host default GCC is older: `CC=gcc-13 CXX=g++-13`.
   - Use an isolated Python 3.12 virtualenv with `"httpx>=0.25,<0.28"` (do not mutate system Python):
     ```bash
     PYTHONPATH="$PWD/ai_service:$PWD" pytest tests/test_cad_service_contract.py ai_service/tests -q
     CXX=g++-13 python scripts/verify_plan04_physics.py --jobs 2
     ```
   - Never run `SZM_Forge` inside a Snap-polluted terminal without scrubbing env vars; use:
     ```bash
     bash scripts/smoke_desktop_linux.sh build-full-check/SZM_Forge
     ```
   - Run Playwright non-interactively so report servers never block automation:
     ```bash
     CI=1 npm --prefix "new ui" run test:e2e -- --reporter=list
     ```
3. **Preserve safety contracts & handoff protocol:**
   - Do **not** restore hardcoded material defaults or HTTP `200` error masks; keep unsupported endpoints returning explicit HTTP `503`/`501`.
   - Do **not** merge into `main` directly; push feature branches, validate via CI, and record handoffs with:
     ```bash
     python3 scripts/agent_handoff.py --task <TASK-ID>
     ```
   - Update [`agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md`](../../agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md) only with directly observed test/CI evidence.
