# Developer quick start

## 1. Inspect before editing

```bash
python3 scripts/forge_dev.py doctor
git fetch origin
python3 -B scripts/plan.py
```

Choose one unclaimed job from the [single plan](../../agent_plans/README.md). Run `python3 -B scripts/plan.py --prompt N.XXX` with that ID. For a compact JSON routing packet first run `python3 -B scripts/plan.py --context N.XXX`. Read only the issued brief, the relevant contracts and scoped code/tests. Create a new worktree at the product SHA in the brief. Keep existing worktrees intact.

## 2. Choose the smallest validation profile

The helper is standard-library Python. It defaults to printing commands; `--run` executes them in the current checkout. It never installs dependencies or changes Git. Use an activated Python virtual environment, Python 3.12 for matching current CI, Node.js 22, and CMake 3.21+ with a C++20 compiler. Local native builds default to two jobs.

| Profile | What it runs | Prerequisites |
|---|---|---|
| ui | React type check, unit tests | npm ci in new ui/ |
| ui-build | React production build | npm ci in new ui/ |
| e2e | Browser workflows | UI dependencies and Playwright Chromium installed |
| python | ai_service test suite with both package import roots | Python dependencies and pytest, HTTPX compatibility |
| cad | CAD service contract suite (`tests/test_cad_service_contract.py`) | `.venv-cad` from the bootstrap (pinned fastapi/cadquery) and libGL or its stub |
| native | Lightweight configure, build and CTest | compiler, CMake, system headers; normal CMake dependency retrieval may occur |
| integration | Existing dashboard/backend and lightweight C++ integration suite | npm ci in webui/ and webui/backend/, native dependencies |
| physics | Physics reference and negative tests | dependencies in physics workflow |

Examples:

```bash
python3 scripts/forge_dev.py check ui
python3 scripts/forge_dev.py check ui --run
python3 scripts/forge_dev.py check native --run --jobs 2
python3 scripts/forge_dev.py check physics --run --jobs 2
```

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

For CAD service and exact-kernel work (contract suite, mass properties, STEP), use the one-shot bootstrap instead of the AI venv — the two requirement sets pin conflicting versions and must not share one environment:

```bash
source scripts/bootstrap_agent_env.sh
python3 scripts/forge_dev.py check cad --run
```

The bootstrap creates `.venv-cad` from `cad_service/requirements.txt` (fastapi plus the pinned cadquery/OpenCascade pair), runs `npm ci` in `new ui/` with browser downloads skipped, and supplies a documented load-time `libGL` stub for hosts where `sudo apt-get install -y libgl1` is unavailable. The stub covers headless kernel paths only; visualization and packaged-desktop acceptance still require system GL. These installs are pre-approved by the working agreement — a missing module is a reason to install the pinned set, not a reason to stop.

For native lightweight work on Ubuntu, the integration workflow installs libeigen3-dev, libglm-dev and libx11-dev. Install CMake, a C++20 compiler and any missing prerequisites according to the [integration workflow](../../.github/workflows/integration.yml). CMake may fetch dependencies. Do not automatically install optional solver/model stacks.

For full desktop, consult the exact Ubuntu dependencies, CMake flags and smoke/package steps in [Full App Build & Release](../../.github/workflows/full-build-release.yml). Use a separate build directory and bounded parallelism. For the CAD bridge see [CAD_BRIDGE.md](../CAD_BRIDGE.md). Desktop startup and packaged execution are separate gates.

## 4. Build, run and install the desktop app (Linux x86_64, the tested platform)

One supported path. Other platforms are untested on this branch.

```bash
# prerequisites: the apt packages listed in .github/workflows/full-build-release.yml, Node.js 22, CMake >= 3.21
git submodule update --init --depth 1 external/glfw external/imgui
cmake -S . -B build-final -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DSZM_BUILD_FULL_DESKTOP=ON -DSZM_BUILD_WEBUI=ON -DSZM_USE_REACT_WEBVIEW=ON \
  -DSZM_ENABLE_THREEJS_INTEGRATION=ON -DSZM_ENABLE_ENTT_ECS=ON \
  -DSZM_ENABLE_FASTAPI_SERVER=ON -DSZM_ENABLE_BULLET_BACKEND=OFF -DBUILD_TESTING=ON
cmake --build build-final --parallel 2      # also runs `npm ci` + `vite build` into build-final/ui
ctest --test-dir build-final --output-on-failure
./build-final/SZM_Forge                     # works from any working directory
```

The UI is built into `build-final/ui` at build time from the locked dependencies. A failed UI build fails the build. The committed `new ui/dist` is **not** used by the desktop.

**Which build am I looking at?** The splash and Settings show `UI <sha> · <date>` (with `+modified` for uncommitted sources). Ask the running app for the full record:

```bash
curl -s http://127.0.0.1:8000/api/status | python3 -m json.tool | sed -n '/"build"/,$p'
```

`build.ui.same_commit_as_native` and `manifest_matches_served_bytes` must both be `true`, and `warning` must be empty. Only one instance can run: a second instance shows "could not start its local server" instead of another build's UI.

**Package and install for daily use** (versioned, with rollback; does not touch other launchers):

```bash
bash scripts/package_bundle.sh --build-dir build-final --output-dir dist
bash scripts/install_desktop_linux.sh dist/szm-forge-linux-x86_64.tar.gz   # ~/.local/share/szm-forge-app/current
# rollback: ln -sfn ~/.local/share/szm-forge-app/releases/<previous-sha> ~/.local/share/szm-forge-app/current
```

Development mode: `SZM_UI_DEV=1 ./build-final/SZM_Forge` uses the Vite dev server (port 5173). `SZM_NATIVE_WORKSHOP_UI=1` forces the native ImGui workshop. `SZM_UI_DIST=/path/to/ui` overrides the bundle location.

Host note (Ubuntu 26.04): if `pkg-config --exists gtk+-3.0` fails with "Package bzip2 was not found", the distro's `libbz2-dev` lacks `bzip2.pc`. Provide a local one through `PKG_CONFIG_PATH`; do not edit the repository.

### Smallest checkout for a new agent

`codes/` holds about 4 GB of vendored third-party trees. The build needs only `codes/entt-main` (and the workshop optionally reads `codes/code 8`):

```bash
git clone --filter=blob:none --no-checkout https://github.com/Enigmaticzain/szm_forge.git
cd szm_forge
git sparse-checkout init --no-cone
printf '%s\n' '/*' '!/codes/' '/codes/entt-main/' '/codes/code 8/' > .git/info/sparse-checkout
git checkout <approved integration SHA>
```

Fallback: a full `git clone` (about 1.7 GB of history). Then read `AGENTS.md` and this file, and run `python3 scripts/forge_dev.py doctor`.

## 5. Finish

Use [validation and handoff](VALIDATION_AND_HANDOFF.md); preserve evidence and report limits. The helper does not fetch Git refs, push, train models, or start cloud jobs. Use GitHub Actions for expensive release gates after scoped local checks.
