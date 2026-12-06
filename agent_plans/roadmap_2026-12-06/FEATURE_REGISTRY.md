# SZM Forge Feature Registry

**Status:** Initial inventory template · **Owner:** product/engineering · **Rule:** no capability is “complete” based on a file, endpoint, button, or isolated test.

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
| APP-UI-01 | Supported desktop/application entry point | **Unverified.** README describes a React desktop mode and legacy ImGui fallback; CMake exposes several UI/build options. | Launch intended entry point, identify services, record actual workflow and supported profile. |
| PROJ-01 | Shared project across workspaces | **Unverified / partial per supplied review.** Multiple frontends and project-state paths are present. | Complete save/reopen and cross-workspace identity test under Plan 01. |
| CAD-01 | Editable B-rep/parametric CAD | **Unverified.** `new ui/package.json` includes `occt-import-js`; root configuration mentions geometry integrations. | Trace actual solid ownership/history, edit/recompute, STEP fixture round trip and UI flow. |
| MECH-01 | Assembly/joints/gear motion | **Unverified.** Assembly/physics source directories exist and README describes related modules. | Gearbox assembly fixture and actual input-driven kinematic output. |
| SIM-01 | Engineering simulation accuracy | **Unverified.** FEA/physics/thermal/fluid modules/config entries exist. | Register each solver separately and pass benchmark/convergence requirements. |
| AI-MAT-01 | Material property estimation | **Unavailable pending validated model.** Current Plan 00 patch makes the legacy endpoint return HTTP 503; its regression test passed in GitHub Verify Engineering Stack run 47643657929. Baseline source returned random values. | Model needs dataset, calibration and external validation before re-enabling. |
| AI-FAIL-01 | Failure prediction | **Unavailable pending validated model.** Current Plan 00 patch makes the legacy endpoint return HTTP 503; its regression test passed in GitHub Verify Engineering Stack run 47643657929. Baseline source returned a fixed 0.12 probability and canned modes. | Define data/model validation before re-enabling. |
| AI-OPT-01 | Legacy design optimization endpoint | **Unavailable pending validated optimizer.** Current Plan 00 patch makes the endpoint return HTTP 503; its regression test passed in GitHub Verify Engineering Stack run 47643657929. Alternative engine exists but input/output equivalence is unverified. | Audit alternative engine before any adapter is enabled. |
| CI-PY-01 | Python tests gate required workflows | **Verified.** GitHub Verify Engineering Stack run 47643657929 passed (68 passed, 5 skipped); optional HF dataset checks skip explicitly when their dependency is absent, and required Python test failures now propagate. | Keep optional dependencies and skips explicit; add tests with each capability. |
| CI-UI-01 | Frontend unit/E2E gates | **Pending verification.** Plan 00 patch removes npm-test failure suppression. | Run unit/E2E suites and confirm required failures propagate. |
| CI-INT-01 | Integrated checks gate | **Verified.** GitHub Integration Checks run 47644184873 passed with the aggregate script's failures propagating. | Keep system build dependencies and the tracked EnTT fallback aligned with the lightweight build. |
| CAM-01 | G-code generation | **Unverified.** User assessment reports an early pipeline; current machine/profile assumptions and runtime are not independently validated. | Machine-profile, simulator, golden-file and fail-closed acceptance tests. |
| TWIN-01 | Digital twin telemetry | **Unverified.** Source directories exist; supplied assessment reports simulated telemetry. | Distinguish simulated/recorded/live data and verify calibration/identity. |

## Update and review procedure

1. Create a narrow record before implementation.
2. Record pre-change evidence and exact supported scope.
3. Update status only after required tests, benchmark and UI acceptance pass.
4. If a regression occurs, revert status to the appropriate lower state and link the failing evidence.
5. Review the registry during release; unsupported/unknown cases remain visible.

The registry is a starting point, not an exhaustive audit. Add one row per actual user capability, not one row per directory or broad subsystem.
