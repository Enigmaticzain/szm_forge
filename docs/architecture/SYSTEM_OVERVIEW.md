# System and source overview

**Reviewed:** 2026-12-14 against the checked-out repository tree, root CMake configuration, package manifests, workflows, and targeted source references.

This document is a navigation map, not a certification. It records where implementation/configuration is present and how the repository names its surfaces. It does not claim every path is enabled, called at runtime, mutually integrated, or validated. Check the current feature evidence and exact build/test path before changing a contract.

## Observable application surfaces

### 1. Native C++ application and modules

- `CMakeLists.txt` is the primary root CMake entry point. It defines build options, source modules, and test targets; the active source set differs between the lightweight and full-desktop configurations.
- `src/` contains the native module directories below. These groups are for navigation only; they are **not** a dependency graph.

| Concern | Directories present under `src/` |
|---|---|
| Application, interaction, rendering, and data | `Core/`, `Input/`, `UI/`, `Graphics/`, `Scene/`, `Data/`, `Math/` |
| CAD, geometry, assembly, and workshop | `CAD/`, `Geometry/`, `Assembly/`, `Workshop3D/` |
| Analysis and engineering domains | `Physics/`, `FEA/`, `Simulation/`, `Thermal/`, `Electrical/`, `Fluids/`, `Chemistry/`, `Materials/` |
| Services and integration surfaces | `AI/`, `Knowledge/`, `DigitalTwin/`, `WebAPI/`, `WebViewer/`, `CLI/`, `Omniverse/` |

The root build contains both light and full-desktop paths and multiple optional integrations. A directory or CMake target does not prove that a solver binary, hardware runtime, external kernel, or user workflow is available. See the [current baseline gates](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md) and [solver inventory](../validation/plan04/SOLVER_INVENTORY.md).

### 2. React desktop UI

- [`new ui/`](<../../new ui/>) is the React/Vite desktop UI path referenced by the root build, desktop packaging, and UI workflows.
- Its package scripts define production build, Vitest, and Playwright entry points. The UI path contains a space; quote it in shell commands.
- A packaged UI asset under `new ui/dist/` is tracked and participates in existing packaging/launch paths. It is not safe to replace or remove until a clean build, packaged launch, and provenance/reproducibility checks pass.
- PR #22 proposes a move to `desktop-ui/`; that migration was not applied here because the full-app job was cancelled before packaging was verified. Keep the current path stable until a reviewed migration proves the whole build/launch contract.

See [developer quick start](../development/QUICKSTART.md), [UI package manifest](<../../new ui/package.json>), and [release/rollback guidance](../development/RELEASE_AND_ROLLBACK.md).

### 3. Python and CAD services

- `ai_service/` contains Python route, engine, solver, data, evidence, requirements, and test subtrees. The repository configures a Python service surface; tests and optional native/third-party dependencies have separate gates.
- `cad_service/` is a separate CAD service tree. Its coexistence with `ai_service` and C++ geometry code does not, by itself, establish a single CAD document authority or a live cross-service call path.
- `src/WebAPI/` and `src/WebViewer/` provide native-side web/API modules. Their contracts must be checked against the specific client and workflow in scope.

Start with `ai_service/pyproject.toml`, `ai_service/requirements.txt`, `cad_service/requirements.txt`, their tests, and [CAD bridge guidance](../CAD_BRIDGE.md). Check exact runtime availability; an adapter or route definition is not proof the backing engine is installed.

### 4. Dashboard and website

- `webui/` has a React/Vite frontend and a distinct `webui/backend/` Node/Express package. Do not treat this dashboard as the React desktop UI or assume its project state is shared without a traced/tested contract.
- `website/` is another React/Vite package. The checkout contains its source and package scripts; deployment and production ownership were not established by this tree audit.
- `visualization new/` and `szm-autonomous-offline-system/` also contain standalone frontend project manifests. No default root-CMake or current release-workflow ownership was established for these paths in the inspected configuration; preserve and classify them as separate/unverified rather than folding them into the desktop app.

### 5. Tests, validation, and packaging

- `tests/` contains native and integration suites, including Plan 04 engineering checks. `ai_service/tests/` contains the Python service test suite. `new ui/tests/` contains UI unit/E2E tests. Dashboard/backend tests are scoped to their own packages.
- `scripts/forge_dev.py` provides read-only diagnostics, scoped check previews/execution, canonical-document validation, task listing, and optional read-only GitHub inventory. The standard-library local status service is [`scripts/dev_server.py`](../../scripts/dev_server.py); categorized tools and archived helpers are indexed in [`scripts/README.md`](../../scripts/README.md). These tools do not install dependencies or decide merge/release readiness.
- `.github/workflows/` contains multiple CI, physics-validation, full-app, and release workflows. A pass is attached to the exact tested commit and job scope. Review requiredness, approvals, skipped jobs, artifacts, and release-environment policy separately.

See [validation and handoff](../development/VALIDATION_AND_HANDOFF.md), [current repository status](../reports/CURRENT_STATUS.md), and [GitHub Actions](https://github.com/Enigmaticzain/szm_forge/actions).

## Repository data and provenance boundaries

- `codes/` is a large collection of vendored/reference source trees (over 4 GiB of tracked blob content at the reviewed snapshot). A local directory suffix such as `-main` or `-master` is not a revision pin. Use each upstream `README` and license/notice file; see the [third-party inventory](../../codes/README.md).
- `external/` contains local aliases to selected `codes/` trees, tracked GLAD source, and the GLFW/ImGui gitlinks recorded by `.gitmodules`. The pinned gitlinks were uninitialized in this checkout. See [external aliases](../../external/README.md).
- `external_projects/` contains stable-name aliases for the `codes/code 4`–`codes/code 8` trees; the aliases must resolve before optional build/docs commands are used. See its [index](../../external_projects/README.md).
- `data/`, `assets/`, `machine_data/`, `training/`, `notebooks/`, and `generated/` contain distinct knowledge, media/shader, dataset, compute, and generated-output material. Retained video/narration assets are grouped under [`assets/demo-media/`](../../assets/demo-media/README.md) and are presentation material, not solver evidence. Preserve included source/attribution records and check whether a path is a sample, fixture, generated artifact, or runtime input before changing it.
- `old_versions/` (including the preserved `offline_ui_snapshot/`), `upgrades/`, and [`docs/history/imported_code/`](../history/imported_code/README.md) are retained historical/imported material, not automatic active-source directories. The archived `retired-typescript-bundle.txt` is a manifest-like record of retired `module_*` paths; the layout verifier checks its archival form instead of expecting those retired paths in active source.

The complete top-level disposition and preservation rules are in the [repository map](../development/REPOSITORY_MAP.md) and [hygiene inventory](../development/REPOSITORY_HYGIENE.md). Historical paths and claims remain available for audit; they are not silently promoted to current contracts.
