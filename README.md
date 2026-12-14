# SZM Forge

**Imagine Further. Build the Future.**

Physics-driven engineering platform for CAD, assemblies, simulation, engineering AI, digital twins and virtual workshops.

**Status:** active engineering prototype. The unified baseline was promoted through [PR #16](https://github.com/Enigmaticzain/szm_forge/pull/16) after the full Linux desktop build, AppImage launch, integration, engineering stack and physics validation passed. This is not a production certification. External engines, hardware and individual workflows have separate acceptance gates.

## Start here

| I want to… | Read / run |
|---|---|
| Work on a feature | [Current roadmap](agent_plans/roadmap_2026-12-07/plan.md) |
| Assign an AI agent | [AGENTS.md](AGENTS.md) and [parallel execution](agent_plans/roadmap_2026-12-07/EXECUTION.md) |
| Understand the repository | [Repository map](docs/development/REPOSITORY_MAP.md), [documentation index](docs/README.md) |
| Build and test | [Developer quick start](docs/development/QUICKSTART.md) |
| Check what actually works | [Baseline and gates](agent_plans/roadmap_2026-12-07/BASELINE_AND_GATES.md), [feature evidence](agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md) |
| Review engineering limitations | [Integration report](docs/reports/INTEGRATED_BASELINE_REPORT.md), [physics evidence](docs/validation/plan04/BENCHMARK_REPORT.md) |
| Contribute safely | [Contribution guide](CONTRIBUTING.md), [agent workflow](docs/development/AGENT_WORKFLOW.md) |
| Report a security issue | [Security policy](SECURITY.md) |
| Release / rollback | [Release and rollback guidance](docs/development/RELEASE_AND_ROLLBACK.md) |
| Check CI | [GitHub Actions](https://github.com/Enigmaticzain/szm_forge/actions) |

## Development quick start

Use the maintainer-approved exact base SHA (normally a freshly fetched `origin/main`) in an isolated task branch. A cached ref is not merge or release approval. Start with read-only diagnostics (Python 3, Git):

```bash
python3 scripts/forge_dev.py doctor
python3 scripts/forge_dev.py check ui
python3 scripts/forge_dev.py check python
```

Checks print the exact commands by default. After installing the required dependencies as described in the [quick start](docs/development/QUICKSTART.md), add `--run` to execute the selected profile. The helper does not install dependencies, modify Git, start cloud jobs or download models. Native builds can fetch normal CMake dependencies; review the commands first.

Lightweight C++ build and CTest:

```bash
python3 scripts/forge_dev.py check native --run --jobs 2
```

Full desktop verification uses the [full build workflow](.github/workflows/full-build-release.yml). Local desktop setup, CAD bridge and frontend-only development are documented in the quick start. Do not mistake a standalone frontend, a terminal demo or an analytical benchmark for a fully verified application.

## Main source surfaces

| Path | Responsibility |
|---|---|
| `src/`, `CMakeLists.txt` | C++20 native desktop, geometry, assembly, simulation, ECS and WebAPI |
| `new ui/` | Active React desktop interface and browser-side engineering tools |
| `ai_service/` | Python engineering solvers and AI services |
| `cad_service/` | CAD document and geometry service |
| `webui/` | Separate dashboard and Node backend |
| `tests/`, `scripts/`, `.github/workflows/` | Tests, developer tools, CI and packaging |
| `agent_plans/`, `docs/` | Current plans, contracts, feature evidence and historical references |

The original detailed README is preserved in [historical reference](docs/history/README_pre_navigation.md). The legacy numbered technical plans and December 6 roadmap are references, not the current execution sequence. Keep third-party licenses and pinned source revisions intact.

## Contribution principles

Reuse validated open-source components; maintain one project authority and explicit units, revisions and provenance; fail visibly for unavailable solvers; do not fabricate engineering results. Use scoped branches, independent tests, clear handoffs and reviewed integration. See [AGENTS.md](AGENTS.md).
