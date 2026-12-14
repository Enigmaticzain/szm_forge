# Developer quick start

## 1. Inspect before editing

```bash
python3 scripts/forge_dev.py doctor
git fetch origin
git worktree add -b feat/roadmap-02-02a ../forge-02a origin/main
```

The worktree command is an example for a new, unused branch and destination; use `origin/main` only when the maintainer has approved that exact base. Keep existing dirty worktrees intact. Assign a real batch from the [current roadmap](../../agent_plans/roadmap_2026-12-07/plan.md). Do not create a second branch for an already claimed batch.

## 2. Choose the smallest validation profile

The helper is standard-library Python. It defaults to printing commands; `--run` executes them in the current checkout. It never installs dependencies or changes Git. Use an activated Python virtual environment, Python 3.12 for matching current CI, Node.js 22, and CMake 3.21+ with a C++20 compiler. Local native builds default to two jobs.

| Profile | What it runs | Prerequisites |
|---|---|---|
| ui | React type check, unit tests | npm ci in new ui/ |
| ui-build | React production build | npm ci in new ui/ |
| e2e | Browser workflows | UI dependencies and Playwright Chromium installed |
| python | ai_service test suite with both package import roots | Python dependencies and pytest, HTTPX compatibility |
| native | Lightweight configure, build and CTest | compiler, CMake, system headers; normal CMake dependency retrieval may occur |
| integration | Existing dashboard/backend and lightweight C++ integration suite | npm ci in webui/ and webui/backend/, native dependencies |
| physics | Plan 04 reference and negative tests | dependencies in physics workflow |
| repo | Canonical links, agent JSON/adapters, machine-specific agent paths, disabled Git helpers | Python standard library only |

Examples:

```bash
python3 scripts/forge_dev.py check ui
python3 scripts/forge_dev.py check ui --run
python3 scripts/forge_dev.py check native --run --jobs 2
python3 scripts/forge_dev.py check physics --run --jobs 2
python3 scripts/forge_dev.py validate
python3 scripts/forge_dev.py tasks
python3 scripts/forge_dev.py tasks --card 00B
```

`tasks` reads planned batch IDs from the current roadmap; it is not a live assignment board, readiness decision, or reservation. GitHub branch/PR inventory is opt-in and read-only; it requires `gh` authentication and does not merge, close, or delete anything:

```bash
python3 scripts/forge_dev.py inventory --github --compare --format json --output /tmp/forge-inventory.json
```

The explicit `--output` path is written as JSON. Inventory is a point-in-time snapshot; verify current PR heads, checks, approvals, and target ancestry before acting.

Do not interpret a scoped profile as a full release gate. A missing command, test failure or missing required dependency is a blocker, not a pass.

## 3. Install only the needed dependencies

For React desktop work:

```bash
npm --prefix "new ui" ci
npm --prefix "new ui" run dev
```

For browser tests, install Chromium from the project's Playwright version (may download a browser):

```bash
cd "new ui"
npx playwright install chromium
```

For Python work from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r ai_service/requirements.txt pytest 'httpx>=0.27,<0.28'
python scripts/forge_dev.py check python --run
```

For native lightweight work on Ubuntu, the integration workflow installs libeigen3-dev, libglm-dev and libx11-dev. Install CMake, a C++20 compiler and any missing prerequisites according to the [integration workflow](../../.github/workflows/integration.yml). CMake may fetch dependencies. Do not automatically install optional solver/model stacks.

For full desktop, consult the exact Ubuntu dependencies, CMake flags and smoke/package steps in [Full App Build & Release](../../.github/workflows/full-build-release.yml). Use a separate build directory and bounded parallelism. For the CAD bridge see [CAD_BRIDGE.md](../CAD_BRIDGE.md). Desktop startup and packaged execution are separate gates.

## 4. Finish

Use [validation and handoff](VALIDATION_AND_HANDOFF.md); preserve evidence and report limits. The helper does not fetch Git refs, push, train models, or start cloud jobs. Use GitHub Actions for expensive release gates after scoped local checks.
