# SZM Forge

**Imagine Further. Build the Future.**

Physics-driven engineering platform for CAD, assemblies, simulation, engineering AI, digital twins and virtual workshops.

**Status:** active engineering prototype. The unified baseline was promoted through [PR #16](https://github.com/Enigmaticzain/szm_forge/pull/16) after the full Linux desktop build, AppImage launch, integration, engineering stack and physics validation passed. This is not a production certification. External engines, hardware and individual workflows have separate acceptance gates.

## Start here

**[Continue work from GitHub](docs/reports/README.md)** · [Project knowledge and research](docs/engineering/PROJECT_MEMORY.md) · [Working agreement](AGENTS.md) · [Single execution plan](agent_plans/README.md)

**[Latest assignment packets](https://github.com/Enigmaticzain/szm_forge/actions/workflows/forge-dispatch.yml)** · [Set 11 recovery map](docs/engineering/reviews/SET_11.md)

**[2027 annual planning guide](agent_plans/annual/guide.md)** · [Operations and prerequisites](docs/reports/ops-planning-2027/OPERATIONS.md) · [Technology and measured results](docs/engineering/annual/RESULTS.md)

Annual execution is disabled until the documented prerequisites pass. Use `python3 -B scripts/plan.py --next --live` for the next eligible assignment.

From any existing Forge checkout run the following. Substitute your ID for `next` to resume one tab. Keep that tab’s branch and edits. Read and execute the returned assignment.

```sh
git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- next
```

**[Finish the assignment on main](docs/reports/README.md#finish-on-main)** · Keep one PR through fixes, independent replay and integration. Use `python3 -B "$CONTROL/scripts/finish.py" NUMBER` to check its current state. Only `DONE` confirms delivery.

One batch runs at a time. Set 11 uses the same source as the existing worker branches. Its agents carry forward outstanding review checks. After each integration PR merges with a ready return, the next batch gets its working revision automatically. The final audit is **57B**. Release and acceptance decisions remain independent.

| I want to… | Read / run |
|---|---|
| Work on a feature | [All sets and individual briefs](agent_plans/README.md) |
| Assign an AI agent | [Working rules](AGENTS.md) and [dispatch instructions](agent_plans/README.md#how-to-work) |
| Understand the repository | [Repository map](docs/development/REPOSITORY_MAP.md), [documentation index](docs/README.md) |
| Build and test | [Developer quick start](docs/development/QUICKSTART.md) |
| Check what actually works | [Acceptance evidence](agent_plans/record.json), [feature inventory](docs/engineering/FEATURE_REGISTRY.md) and [failure cases](docs/engineering/DEFECTS.md) |
| Review engineering limitations | [Integration report](docs/reports/INTEGRATED_BASELINE_REPORT.md), [physics evidence](docs/validation/plan04/BENCHMARK_REPORT.md) |
| Check CI | [GitHub Actions](https://github.com/Enigmaticzain/szm_forge/actions) |

## Fast navigation for people and agents

- Get only the current task's allowed paths, owner, dependencies and product SHA: `python3 -B scripts/plan.py --context N.XXX`. Then run `--prompt N.XXX` for the full brief and validation instructions. Use the scope, not the entire repository, as the initial search boundary.
- Start with the [short module map](docs/development/REPOSITORY_MAP.md) and inspect the nearest implementation and tests. Do not read the full vendor, historical or generated trees for routine tasks.
- Optional resources: [website](webui/website/README.md), [compute notebook](training/notebooks/agent_compute_smoke.ipynb), [container configuration](scripts/deployment/docker/).

## Development quick start

Use current `origin/main` for plan commands. For engineering work, use the exact product SHA issued by the plan in an isolated checkout. Start with read-only diagnostics (Python 3, Git):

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
| `agent_plans/`, `docs/` | One execution plan, engineering contracts, validation and history |

The [historical README](docs/history/README_pre_navigation.md) records earlier context. Only [the execution plan](agent_plans/README.md) assigns work. Keep third-party licenses and pinned source revisions intact.

## Contribution principles

Read [CONTRIBUTING.md](CONTRIBUTING.md) for the current human/agent workflow and [SECURITY.md](SECURITY.md) for security reporting.

Reuse validated open-source components; maintain one project authority and explicit units, revisions and provenance; fail visibly for unavailable solvers; do not fabricate engineering results. Use scoped branches, independent tests, clear handoffs and reviewed integration. See [AGENTS.md](AGENTS.md).

## Historical and experimental material

- [Archive](archive/README.md): previous versions, recovered snapshots and imported code drops.
- [Experimental prototypes](experimental/README.md): isolated research applications, not the production UI.
- [Contribution guide](CONTRIBUTING.md) and [security policy](SECURITY.md).
