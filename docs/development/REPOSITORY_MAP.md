# Repository map and ownership boundaries

Start with the [root README](../../README.md), [architecture index](../architecture/README.md), and [current project/repository status](../reports/CURRENT_STATUS.md). This map distinguishes active entry points from retained imports and history; it does not certify runtime capability.

For new work, fetch and record the exact maintainer-approved base SHA. A cached `origin/main`, green check, or draft PR is not merge or release approval. See the [current roadmap](../../agent_plans/roadmap_2026-12-07/plan.md), [baseline gates](../../agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md), and [validation/handoff guide](VALIDATION_AND_HANDOFF.md).

## Code ownership and starting points

| Area | Source/configuration entry point | Plan lane |
|---|---|---|
| Native startup, CMake, CI, and release integration | `CMakeLists.txt`, `src/main.cpp`, `.github/workflows/` | 00 |
| Native shell, application state, and project contracts | `src/Core/`, `src/Scene/`, `src/Data/`, `src/WebAPI/` | 01 |
| React desktop UI | `new ui/src/`, `new ui/package.json` | 01 |
| CAD and geometry | `cad_service/`, `src/CAD/`, `src/Geometry/`, relevant `ai_service` routes | 02 |
| Mechanical parts and assemblies | `src/Assembly/`, `src/Workshop3D/`, `new ui/src/workshop/` | 03 |
| Physics, FEA, and external solvers | `src/Physics/`, `src/FEA/`, `src/Simulation/`, `src/Thermal/`, `ai_service/solvers/` | 04 |
| Electrical, thermal, fluids, chemistry, and materials | `src/Electrical/`, `src/Thermal/`, `src/Fluids/`, `src/Chemistry/`, `src/Materials/`, `ai_service/` | 05 |
| Engineering AI | `src/AI/`, `ai_service/`, UI AI panels | 06 |
| Manufacturing and optimization | `src/`, service routes, UI workspaces; verify actual call sites | 07 |
| Digital twins, robotics, and assets | `src/DigitalTwin/`, `ai_service/`, `machine_data/` | 08 |
| Virtual Workshop | `src/Workshop3D/`, `new ui/src/workshop/`, related Python routes | 09 |
| End-to-end engineering acceptance | `tests/`, service/UI suites, package/build workflows | 10 |
| Resource records and agent handoffs | `docs/agent-resource-sharing/`, `training/`, `notebooks/`, `scripts/agent_handoff.py` | 11 |
| Dashboard/backend | `webui/`, `webui/backend/` | 00/01 |

These are investigation entry points, not proof that one shell, service, or project store is authoritative across the repository. Verify imports, callers, IDs, persistence, runtime, and tests before changing cross-boundary contracts. See the [system/source overview](../architecture/SYSTEM_OVERVIEW.md).

## Root-level organization

The following labels describe the current checkout after the 2026-12-14 root-file organization. The changes moved root-level helper scripts, test fixtures, imported bundles, superseded notes, offline UI material, and demo media into role-specific directories. Active C++/React/service module roots were deliberately kept stable because their build/package paths and cross-surface callers require a separate, validated migration.

| Category | Paths | Disposition |
|---|---|---|
| Main application and service source | `src/`, `new ui/`, `ai_service/`, `cad_service/`, `webui/` | Active code surfaces with separate build/test/runtime gates. Preserve their current paths until dependency-aware migration and full launch verification. |
| Separate front-end projects | `website/`, `visualization new/`, `szm-autonomous-offline-system/` | Distinct package manifests. Deployment/integration is not inferred from presence; see the [system overview](../architecture/SYSTEM_OVERVIEW.md). |
| Engineering tests and automation | `tests/`, `scripts/`, `.github/workflows/` | Preserve acceptance evidence. A scoped suite is not a product-wide release pass. |
| Current plans and technical references | `agent_plans/`, `.planning/`, `docs/` | Current plan registry is `agent_plans/roadmap_2026-12-07/`; prior roadmap, numbered plans, and `.planning/` contents remain context, not a second assignment board. |
| Third-party/reference source | `codes/`, `external/`, `external_projects/` | Retain source and license/notice files. `external/` and `external_projects/` aliases are documented in their own READMEs; no broad vendor cleanup. |
| Data, assets, and generated examples | `data/`, `assets/` (including `assets/demo-media/`), `machine_data/`, `training/`, `notebooks/`, `generated/` | Trace runtime/test use and provenance before changing; distinguish sample/generated output from verified input data. `training/DATASET_SOURCE_STATUS.md` records current dataset gaps; [`assets/demo-media/README.md`](../../assets/demo-media/README.md) describes retained presentation media. |
| Historical/imported/experimental material | `old_versions/` (including the preserved offline UI snapshot), `upgrades/`, `docs/history/imported_code/`, `experimental/` | Preserve until unique work, inbound references, and provenance are reviewed. `experimental/cad_contract/` explicitly states its limits. The archived import bundles are not active build inputs; `code 3` is retained as a TypeScript manifest under `docs/history/imported_code/`. |
| Tool/agent configuration | `.agents/`, `.claude/`, `.continue/`, `.cursor/`, `.gemini/`, `.kiro/`, `.qoder/`, `.roo/`, `.github/` | Keep adapters thin and subordinate to [AGENTS.md](../../AGENTS.md); do not treat optional integrations as always installed. |
| Root build/launch and presentation artifacts | Root `CMakeLists*`, `build*.sh`, launch scripts; presentation media is under `assets/demo-media/` | `CMakeLists.txt` is the primary CMake entry point. Alternate build/launch helpers remain until callers and clean-build paths are reviewed; inspect scripts before execution. Media provenance and generation limits are recorded in [`assets/demo-media/README.md`](../../assets/demo-media/README.md). |

## Keep reference code separate from active source mentally

- `agent_plans/roadmap_2026-12-07/` is the current execution order. The December 6 plan and numbered Plan_*.md files are technical history/crosswalk; their numbers are not interchangeable.
- `codes/` is a large set of upstream/reference snapshots. Exact upstream commit IDs are not established by folder names. Root licenses are not a substitute for each package's notices; see [`codes/README.md`](../../codes/README.md).
- `external/glfw` and `external/imgui` are pinned gitlinks, uninitialized in the audited checkout. Do not initialize or bump them implicitly. Other `external/` links are local aliases; verify they resolve before relying on them.
- `new ui/dist/` and other generated-looking bundles participate in existing packaging/launch paths. Preserve until reproducible clean-build packaging, launch, and provenance are verified.
- `old_versions/` (including `offline_ui_snapshot/`), `upgrades/`, and `docs/history/imported_code/` are not cleanup-by-age candidates. The [hygiene inventory](REPOSITORY_HYGIENE.md) records counts, evidence, and deferred review criteria.

Do not rename active paths in bulk while other agents are using them. PR #22 proposes a `new ui/` to `desktop-ui/` migration, but its full-app job was cancelled before packaging verification; keep this migration unintegrated until a clean end-to-end path is demonstrated.
