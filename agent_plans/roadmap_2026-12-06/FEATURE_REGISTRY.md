# SZM Forge Feature Registry

**Status:** Evidence-backed baseline inventory · **Owner:** product/engineering · **Rule:** no capability is “complete” based on a file, endpoint, button, or isolated test.

## Status vocabulary

- **Unverified:** code/docs or a review claim exists, but user-visible behavior and results have not been reproduced.
- **Implemented (source):** implementation is present in inspected source; end-to-end behavior is not implied.
- **Integrated:** real application path connects UI, project data and engine/service, but engineering validation or breadth may remain incomplete.
- **Verified:** stated acceptance criteria pass in a reproducible environment, including UI path where applicable.
- **Experimental:** runs with explicit limitations and must not be used as qualified engineering output.
- **Unavailable:** deliberately disabled or missing; UI/API must report this clearly.
- **Blocked:** cannot proceed; record the specific dependency and owner.
- **Deprecated:** scheduled for removal or replacement; migration and compatibility plan is required.

Every status entry must include evidence and a verification date. An empty evidence field means **Unverified**.

## Required record fields

| Field | Meaning |
|---|---|
| ID / capability | Stable key and narrow user capability |
| Domain / owner | Mechanical, CAD, electrical, etc.; named team or module |
| User workflow | Reachability and steps in the actual supported application |
| Inputs / outputs | Types, units, bounds, provenance and errors |
| Implementation | Paths, services, dependencies and exact versions |
| Status | One of the defined terms; status scope must be precise |
| Evidence | Test, benchmark, UI capture/log, commit and reproducible command |
| Limitations | Unsupported cases, assumptions, uncertainty and known defects |
| License / data provenance | Source, exact release/commit, notices, dataset/model terms |
| Resource profile | CPU/RAM/GPU/storage/runtime and mode |
| Next gate | Acceptance criteria still required |

## Initial evidence-backed entries

These are deliberately narrow records. Directory presence/configuration is not a verified user capability.

| ID | Capability | Current evidence/status | Required next gate |
|---|---|---|---|
| APP-UI-01 | Supported desktop/application entry point | **Verified for Linux x86_64 (2026-12-07).** [Full App Build & Release run 47790496548](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496548) on `6dda44467` built `SZM_Forge` + `dist/SZM_Forge-x86_64.AppImage` + `.tar.gz`, passed 13/13 CTests and clean-env binary & AppImage smokes (5/5 Playwright each). Local `scripts/smoke_desktop_linux.sh build-full-check/SZM_Forge` passed after isolating host Snap `LD_LIBRARY_PATH`/`GTK_PATH`/`GIO_MODULE_DIR` injection (`GLIBC_PRIVATE`). | Validate Windows/macOS packaging; document clean-env launcher wrapper for Snap-injected Linux shells. |
| PROJ-01 | Shared project across workspaces | **Verified for React `new ui` + C++ project persistence (2026-12-07).** `ProjectContext.tsx` + `projectPersistence.ts` v1 codec verified via Vitest (140/140) and Playwright `project-file.spec.ts` / `furniture.spec.ts` / `gearbox-study.spec.ts` across fresh browser reloads; C++ desktop smoke verified `/api/project` update & restart persistence (`smoke_desktop_linux.sh`). | Converge `webui` Express state and native C++ `TableProjectService` onto one cross-shell project authority schema. |
| CAD-01 | Editable B-rep/parametric CAD & standard parts | **Integrated with explicit fallback labeling (2026-12-07).** `cad_service` provides OpenCascade/CadQuery B-Rep path + `manifold3d` (`3.5.5`) / `trimesh` (`5.2.2`) fallback, `DocumentStore` v1 persistence, LRU mesh cache, 15 standard parts, DXF/section tools, and `CadWorkbench.tsx` (`webui` bundle 1,227.67 kB, `tsc` 0 errors, `tests/test_cad_service_contract.py` + `ai_service/tests`: 187 passed, 18 skipped). STEP export returns HTTP 501 when OCCT/CadQuery runtime (`libGL.so.1` / `OCP`) is absent rather than fabricating B-Rep. | Exercise full OCCT/CadQuery B-Rep persistence & persistent topology selection in a host image with `libGL.so.1` + CadQuery runtime installed. |
| CAD-02 | Mixed-unit project-file recovery and metre-stage USD export | **Verified for Assignment 003 acceptance (2026-12-12)** on candidate `7e13a2189eed2382f431918e9077756256d62c09`; Chromium save/reopen and independent OpenUSD world-bound measurement passed. See the [Assignment 003 report](../../docs/reports/ASSIGNMENT_003_CAD_REPAIRS.md). | Independent reviewer rerun and packaged desktop acceptance; separately exercise mixed-unit viewport edits/booleans and non-mm STEP sources. |
| CAD-03 | Right-/left-hand M8 threaded-rod mesh geometry | **Verified for 20 mm M8 PLY export (2026-12-12)** on candidate `7e13a2189eed2382f431918e9077756256d62c09`; measured 8.000 mm major diameter, 1.25 mm pitch and opposite signed winding from 137 mesh cross-sections per hand. See the [Assignment 003 report](../../docs/reports/ASSIGNMENT_003_CAD_REPAIRS.md). | Repeat against exact CadQuery/OCP solid export; test additional sizes/lengths/tolerance classes and packaged UI routing. |
| MECH-01 | Assembly/joints/gearbox study & mechanical attachments | **Integrated & partially verified (2026-12-07).** Plan 10 helical gearbox (`updateGearboxStudy`, `MEC-01` benchmark + Playwright save/reopen) and 37 mechanical calculators (`arena/bf7e9fb9`) verified. `feature/mechanical-attachments-precision-placement` (`AttachmentManager`, `AttachmentPanel`, `AttachmentRenderer`, `WorkshopManager`) compiled and linked into full `SZM_Forge` (`13/13` CTest pass in run `47790496548`). | Add dedicated interactive Playwright/unit assertions for fastener snap/torque UI workflows and couple gearbox tooth/shaft edits to 3D B-Rep CAD + FEA. |
| SIM-01 | Validated 1D physics & Tet4 CAD-to-FEA simulation | **Verified for 12 reference solvers & in-house Tet4 linear static FEA (2026-12-07).** `verify_plan04_physics.py` passed 6/6 stages both locally (329.5s) and in [Plan 04 Physics Validation run 47792379534](https://github.com/Enigmaticzain/szm_forge/actions/runs/47792379534) (21/21 Python benchmarks, 4/4 CLI negatives, 77 pytest, 118 C++ Plan 04 checks, 106 `main_test`, 2/2 mutants killed). Shared-file hardening (`3b45f9afc`) eliminated hardcoded steel `E`/`alpha` defaults in `CouplingManager` and `StructuralSolveService`, delegated DC circuit solves to `MNASolver`, and enabled `SZM_HAS_FEA_MODULE=1` (`test_simulation_tet4_job`) in full desktop builds. | External `ccx` (CalculiX), `ngspice` transient, and OpenFOAM binaries remain **Unavailable / Blocked** (absent in Linux runner & sandbox; deck builder verified against synthetic `.dat` and returns explicit HTTP 503 when `ccx` missing). |
| ECS-01 | EnTT ECS scene graph, systems pipeline & inspector | **Verified (2026-12-07).** Vendored EnTT 3.16.0 drives `SceneManager`, `TransformHierarchySystem`, `StructuralThermalSystem`, `/api/ecs/*` routes, `EcsInspectorPanel`, and `EcsInspectorView` (`8/8` Jest tests, `13/13` CTest pass in `47790496548`). | Wire all legacy panel direct-mutations through typed ECS commands. |
| ARVR-01 | Virtual Workshop AR/VR foundation | **Verified for React Virtual Workshop unit/build flows (2026-12-07).** Integrated from `arena/56452ae9`; covered by `VirtualWorkshop.test.tsx`, `session.test.ts`, `catalog.test.ts`, `customMachines.test.ts` inside `new ui` Vitest (`22 files, 140 tests passed`). | Verify physical WebXR device headset sessions and native C++ XR runtime hooks beyond headless jsdom tests. |
| ML-01 | Machine Learning dataset ingestion & capability generation | **Integrated (2026-12-07).** `arena/c5180c44` (`MachineLearningSystem`, `/ai/train`, `/ai/generate` -> ECS entities, `MLLabsView`) compiled into desktop build (`13/13` CTest) and verified in Python service route tests; CMake static link order fixed (`181d51adb`). Legacy `/api/simulation/surrogate/{train,predict}` remain HTTP 503 until trained surrogate artifacts exist. | Add golden dataset calibration & quantitative accuracy gates for generated machine templates. |
| AI-MAT-01 | Material property estimation (legacy AI endpoint) | **Unavailable pending validated model (2026-12-07).** Legacy `/ai/predict/material` (and C++ bridge fallbacks) returns HTTP 503 rather than fabricated values; validated material lookup + mixing lives in `MaterialDatabase` and `MaterialsWorkbench` (88 curated materials). | Dataset, calibration and external validation before enabling ML prediction. |
| AI-FAIL-01 | Failure prediction (legacy AI endpoint) | **Unavailable pending validated model (2026-12-07).** Legacy endpoint reports HTTP 503 rather than canned modes; deterministic safety checks use yield/thermal bounds in `CouplingManager` and FEA solvers. | Model validation & uncertainty bounds before re-enabling. |
| AI-OPT-01 | Legacy design optimization & unbacked simulation stubs | **Unavailable (`503`) pending validated solvers (2026-12-07).** Legacy `/api/simulation/optimize` (`simulation-optimizer.spec.ts` Playwright verified) and unbacked C++ FastAPIBridge stubs (`/api/robotics/simulate`, `/api/simulation/surrogate/*`, `/api/chemistry/md`, `/api/pipeline/run`, `/api/simulation/cfd/run` without OpenFOAM, `/api/manufacturing/slicer/run` without port 8003 backend) return HTTP 503 (`status: "unavailable"`) instead of fabricated `ok: true`. | Implement/connect validated external backends and benchmark equivalence before enabling. |
| CHEM-01 | Chemistry workbench & periodic/compound data | **Integrated (2026-12-07).** Integrated real open-data periodic table (`periodic_table.json` with `LICENSE-PeriodicTable-CC-BY-SA-3.0.md` preserved), `ChemistryAnalyzer.tsx`, and Python chemistry service endpoints tested in `ai_service/tests`. | Complete offline PubChem/ChEMBL cache verification and C++ native panel parity. |
| CI-PY-01 | Python tests gate required workflows | **Verified (2026-12-07).** `ai_service/tests` + `tests/test_cad_service_contract.py` passed locally (187 passed, 18 skipped) and in [Verify Engineering Stack run 47790496841](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496841) (`179 passed, 18 skipped`); [Plan 04 Physics Validation run 47792379534](https://github.com/Enigmaticzain/szm_forge/actions/runs/47792379534) passed 6/6 stages (`httpx>=0.25,<0.28` compatibility preserved). | Keep optional skips explicit; install optional heavyweight solvers only in dedicated runners. |
| CI-UI-01 | Frontend unit/E2E gates (`new ui` & `webui`) | **Verified (2026-12-07).** `new ui` Vitest passed 140/140 (22 files) locally and in `47790496548`; `new ui` Playwright passed 5/5 standalone + 5/5 binary smoke + 5/5 AppImage smoke; `webui/backend` Jest passed 8/8; `webui` Vite built (1,227.67 kB, `tsc` 0 errors). | Add headless Playwright specs covering `webui` `CadWorkbench`, `MechanicalView`, and `ElectricalWorkbench`. |
| CI-INT-01 | Integrated C++/Node/Python checks gate | **Verified (2026-12-07).** [SZM Forge Integration Checks run 47790496693](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496693) passed lightweight CTest (8/8), Jest (8/8), and Python checks; [Full App Build & Release run 47790496548](https://github.com/Enigmaticzain/szm_forge/actions/runs/47790496548) passed full desktop CTest (13/13) and packaging. | Keep lightweight (`SZM_BUILD_WEBUI=OFF`) and full desktop `CMakeLists.txt` module ordering aligned (`FEA` before `Simulation`). |
| CAM-01 | G-code generation | **Experimental (2026-12-07).** Node backend `/api/manufacturing` CNC milling toolpath route passes `server.test.js` unit test; full Slicer/CAM port 8003 proxy returns HTTP 503 when external service is absent. | Machine-profile, collision simulator, golden-file G-code verification and fail-closed acceptance tests. |
| TWIN-01 | Digital twin telemetry | **Unverified.** Source directories exist; supplied assessment reports simulated telemetry. | Distinguish simulated/recorded/live data and verify calibration/identity. |
| INFRA-01 | Cross-agent resource sharing & handoff utilities | **Integrated (2026-12-07).** Integrated `infra/agent-resource-sharing` (`306f80029`): `scripts/agent_handoff.py`, `scripts/agent_compute_smoke.py`, `scripts/setup_agent_resources.sh`, `docs/agent-resource-sharing/README.md`, `.agents/skills/forge-agent-resource-sharing/SKILL.md`; `py_compile` clean. | Owner runs live Kaggle/Colab/Lightning smoke tests where external credentials are provisioned. |

## Assignment 003 evidence update — 2026-12-12

**Exact verified candidate:** `7e13a2189eed2382f431918e9077756256d62c09`, based on `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`. The reviewed mailbox SHA-256 matched `a96d8411da4090671b86966a8f76c0c627839f50030edb9348bb921922d93416`; all three stable patch IDs matched and were applied: `9072edbc7f463a76326847d5666fd5d2a1371e80` (F04), `660b28d0da045f56b505ee3fe22e4947d67a1747` (F02), and `416008652592dabc57afb244b7376adc98aff19c` (TypeScript cleanup). The desktop UI remains at `new ui/` on this main-based line; the separate PR #22 path-migration proposal targets another integration branch and was not mixed in. PR #24 (Assignment 001) and PR #27 (Assignment 002) are still open drafts with no review decision; this candidate is verified on the task-pinned main baseline and does not mark either prerequisite accepted. Full commands and evidence are in the [Assignment 003 report](../../docs/reports/ASSIGNMENT_003_CAD_REPAIRS.md).

### CAD-02 · Unit-preserving project recovery and USD export

- **Domain / owner:** CAD · release integrator.
- **User workflow:** In Chromium, create a 100 mm manual block, position it at +50 mm, import the real 10 mm STEP fixture, save a project file, reopen it in a fresh browser context, and export USDA.
- **Inputs / outputs:** Manual millimetre-authored `Box 1`; imported metre-authored `Cube 10x10`; `.szm-project.json`; USDA metre stage. Legacy untagged project records retain their old interpretation and produce a warning naming the part.
- **Implementation:** `new ui/src/offline/projectPersistence.ts`, `new ui/src/offline/usdExport.ts`; regression coverage in `new ui/src/offline/usdExport.test.ts` and `new ui/tests/e2e/cad-units-usd.spec.ts`; independent reader in `scripts/verify_assignment_003_usd.py`.
- **Status / evidence:** **Verified for this scope.** Two Chromium E2E specs passed. OpenUSD `usd-core==26.11` independently opened the browser-exported file (`metersPerUnit = 1`) and measured `Box_1` at 0.100000001 m on each axis with x-center 0.050000001 m, and reopened `Cube_10x10` at 0.0099999998 m on each axis. An old project with `Box 1.lengthUnit` removed showed the visible warning `"Box 1" has no recorded length unit`. The USDA SHA-256 and exact commands are recorded in the report.
- **License / data provenance:** The test uses the existing `occt-import-js@0.0.23` npm package's `Cube 10x10.stp` test fixture (fixture SHA-256 `d9022a4f2d38577451ccb9b6c6b4381d1405e21c28d65b151694e80fecb1d993`; package license LGPL-2.1). No fixture or runtime dependency was added. Temporary Chromium and OpenUSD packages were verification-only.
- **Resource profile:** Local Linux x86_64 sandbox; Node `22.22.3`; headless Chromium `138.0.2`; CPU/SwiftShader browser path. No CPU/RAM benchmark or packaged-desktop measurement was made.
- **Limitations / next gate:** A second assigned agent has not independently rerun this candidate. The browser test covers the live Vite app and fresh-context project-file path, not a packaged desktop build. Mixed-unit viewport operations, booleans, inch-authored sources and broader exchange compatibility are separate gates.

### CAD-03 · Right- and left-hand M8 threaded-rod mesh

- **Domain / owner:** Mechanical CAD standard parts · release integrator.
- **User workflow:** Request 20 mm M8 right- and left-hand rods from `/cad/standard-part`, export each through `/cad/export` as PLY, and independently measure the output mesh.
- **Implementation:** `cad_service/standard_parts.py`, `tests/test_cad_service_contract.py`, and the reproducible cross-section verifier `scripts/verify_assignment_003_m8_mesh.py`.
- **Status / evidence:** **Verified for the 20 mm M8 PLY mesh scope.** The CAD contract suite passed (9 tests, 2 subtests). Both meshes bound to `[-4,-4,0]..[4,4,20]` mm (8 × 8 × 20 mm) and were watertight. A 137-section phase fit measured right-hand pitch `1.249822` mm with slope `+5.027266 rad/mm` (`R²=0.999966`) and left-hand pitch `1.250076` mm with slope `−5.026241 rad/mm` (`R²=0.999965`). Fitted turns were 16.0023 and 15.9990 over 20 mm. The independent report does not treat mesh triangle count or declared metadata as the geometry measurement.
- **License / data provenance:** No external CAD geometry or dataset was added. The existing CAD service and its existing mesh fallback produce the PLY under test.
- **Resource profile:** Python `3.11.2`, NumPy `2.4.6`, trimesh `5.2.2`, CPU-only service test. No performance/RAM benchmark was made.
- **Limitations / next gate:** CadQuery/OCP was absent, so this measurement used the existing `manifold3d` tessellated-mesh fallback, not an exact B-rep/OCCT standard-part export. Re-run against exact-kernel export when that runtime is available; verify other sizes, lengths, tolerance classes and packaged UI routing. One Starlette/httpx deprecation warning was emitted by the test harness.

## Update and review procedure

1. Create a narrow record before implementation.
2. Record pre-change evidence and exact supported scope.
3. Update status only after required tests, benchmark and UI acceptance pass.
4. If a regression occurs, revert status to the appropriate lower state and link the failing evidence.
5. Review the registry during release; unsupported/unknown cases remain visible.

The registry is a starting point, not an exhaustive audit. Add one row per actual user capability, not one row per directory or broad subsystem.
