# Independent replay and recovery · PR 160

Use Linux, Bash, a clean checkout and temporary copies of synthetic projects. No installer, GPU, paid service or physical asset is needed. Run the blocks below from the repository root in the same shell. Record the PR head and compare it with GitHub before attributing any observation to this candidate.

## Identity and scope

```bash
set -euo pipefail
git status --short --branch
git fetch --no-tags origin main work refs/pull/{156,157,158,160}/head
git ls-remote origin refs/heads/{main,work,repair/core-engineering-2027} refs/pull/{156,157,158,160}/head
id=ops-core-repairs-2027
report=docs/reports/$id
arc=docs/engineering/core-architecture
tests=tests/core_engineering
core=experimental/core_engineering
base=0b025df5bba1f5231579585f610ba5debab4b39b
product=02370ffb4fc3a880b08400abec9a2974ce17e9a8
head=$(git rev-parse HEAD)
test "$head" = "$(gh pr view 160 --json headRefOid --jq .headRefOid)"
tested=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["tested"])' "$report/return.json")
git merge-base --is-ancestor "$base" "$product"
git merge-base --is-ancestor "$product" "$tested"
git merge-base --is-ancestor "$tested" "$head"
git diff --exit-code "$product" "$head" -- . ":(exclude)$report" ":(exclude)$arc/repair-manifest.json"
git diff --exit-code "$tested" "$head" -- . ":(exclude)$report/return.json"
git diff --exit-code 6de89d968 "$head" -- "$report/baseline.json"
git diff --name-status "$base" "$head"
git diff --check "$base" "$head"
python3 -B scripts/returns.py check "$id"
python3 -B scripts/plan.py --check
```

If the checkout differs, preserve it and use a separate checkout of the exact PR head. The original [prototype replay](../ops-core-architecture-2027/CONTINUE.md) describes the older catalog and dependencies. In a **separate** checkout of the base run the following after bootstrap to reproduce the failures. The old HTTP harness prints both erroneous successes with a zero exit. Do not apply historical patches to the candidate.

```bash
test "$(git rev-parse HEAD)" = 0b025df5bba1f5231579585f610ba5debab4b39b
rc=0
PATH="$PWD/.venv-cad/bin:$PATH" bash tests/core_engineering/native/run.sh || rc=$?
test "$rc" = 1
PYTHONPATH=.:ai_service .venv-cad/bin/python -B tests/core_engineering/test_jobs.py --http
node --test tests/core_engineering/ui/*.test.mjs
```

Compare the nine named FAIL lines and HTTP values with [baseline.json](baseline.json). A fixture failure, missing binary or different failing case cannot substitute for reproduction.

## Candidate dependencies

Tested on x86-64 Linux, Python 3.12.14, Node 24.22.3, g++ 14.2.0 and Chromium 156. Use an existing bootstrapped checkout when available. Fresh setup needs libGL, C++20, pkg-config, zlib, OpenSSL, Brotli development libraries and a Chromium executable. Use [the repository quickstart](../../development/QUICKSTART.md) for system packages.

```bash
python3 -m venv .venv-cad
.venv-cad/bin/python -m pip install -r cad_service/requirements-test.txt pytest==9.2.0 httpx==0.27.2 cmake==3.31.10 jsonschema==4.26.0
PUPPETEER_SKIP_DOWNLOAD=1 PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix "new ui" ci --no-audit --no-fund
bash scripts/bootstrap_agent_env.sh
bash scripts/bootstrap_ci_env.sh
```

Return to the candidate checkout and use an empty scratch directory for process state. Use free loopback ports 8003 and 8041. The native live client expects the STEP bridge at 8003. Stop only test processes started by this shell.

```bash
scratch=$(mktemp -d)
export PATH="$PWD/.venv-cad/bin:$PATH"
.venv-cad/bin/python -m pip install --no-deps --target "$scratch/cad-extras" networkx==3.2
bash tests/core_engineering/run.sh
.venv-cad/bin/python -B scripts/forge_dev.py check cad --run
PYTHONPATH="$scratch/cad-extras:.:ai_service" .venv-cad/bin/python -B -m pytest -q --tb=short -rs \
  ai_service/tests/test_cad_bridge{,_contract}.py \
  tests/test_cad_{capability_probe,catalog_contract,drawing_9001,plate_hole,thread_contract}.py
```

The runner starts temporary Uvicorn workers on ephemeral ports. Compare a valid result after restart, the 409 wrong revision, 500 invalid worker record and stale CAD value with [the observed outcomes](README.md). The unit suites also require 422 on invalid measurement publication. Check the old CAD request remains stale after the replacement succeeds.

## Application-level checks

```bash
SZM_CAD_DOCUMENT_DIR="$scratch/cad" .venv-cad/bin/python -B -m uvicorn cad_service.main:app \
  --host 127.0.0.1 --port 8041 >"$scratch/cad.log" 2>&1 &
cad_pid=$!
PYTHONPATH=.:ai_service SZM_FORGE_SOLVER_STATE="$scratch/bridge" .venv-cad/bin/python -B -m uvicorn external_engine_bridge:app \
  --host 127.0.0.1 --port 8003 >"$scratch/bridge.log" 2>&1 &
bridge_pid=$!
trap 'kill -TERM "$cad_pid" "$bridge_pid" 2>/dev/null || true' EXIT
curl --retry 45 --retry-delay 1 --retry-connrefused -fsS http://127.0.0.1:8041/cad/documents >/dev/null
curl --retry 45 --retry-delay 1 --retry-connrefused -fsS http://127.0.0.1:8003/api/plan04/jobs >/dev/null
kill -0 "$cad_pid" "$bridge_pid"
SZM_CAD_SERVICE_URL=http://127.0.0.1:8041 python3 -B scripts/forge_dev.py check ui --run
npm --prefix "new ui" run build -- --outDir "$scratch/web"
SZM_CHROMIUM="$(command -v chromium)" node tests/core_engineering/ui/browser.mjs "$scratch/web/index.html"
```

The browser test serves the built HTML via Playwright interception. It blocks other requests. It selects the right occurrence through the tree and checks displayed mass and bounds, downloads through Save project file, opens those bytes in a fresh context and compares all three V1 arrays. A separate Node process tests restored provider state.

```bash
.venv-cad/bin/python -B -c "import cadquery as cq; cq.exporters.export(cq.Workplane('XY').box(10,10,10).faces('>Z').workplane().hole(4), '$scratch/drilled.step')"
pin=$(git rev-parse HEAD:external/imgui)
test "$pin" = a31071573b34d7b7e2e9e23857070e1f881b4ade
curl -fsSL "https://codeload.github.com/ocornut/imgui/tar.gz/$pin" -o "$scratch/imgui.tar.gz"
tar xzf "$scratch/imgui.tar.gz" -C "$scratch"
IMGUI_DIR="$scratch/imgui-$pin" SZM_WORKSHOP_STEP="$scratch/drilled.step" bash tests/core_engineering/native/run.sh
cmake --build build-ci-lightweight --parallel 2 --target \
  test_ai_modification_preview ecs_core_test ecs_bridge_test ecs_api_test \
  test_fea_static_benchmark test_simulation_tet4_job test_assembly_world_bounds \
  simulation_test test_kinematic_solver_phase02 test_shared_simulation_fixes
ctest --test-dir build-ci-lightweight --no-tests=error --output-on-failure
kill -TERM "$cad_pid" "$bridge_pid"
trap - EXIT
```

Require all nine original expectations and the extended controls, including the challenge process. Check the two HTTP 200 CAD import requests, drilled opening, ImGui draw, sensor round trip and all ten CTests. Omitting the live variables runs only the headless core and misses two live workflows. The X11 link stub does not exercise an installed graphical desktop.

## Check coordination pins without running another branch's code

```bash
git fetch --no-tags origin 9edd4571e03f28d70ea8011803c792e2b97858ba fb6b8b3a165a2a48c326599202d5428560fbf345
python3 -B -m experimental.core_engineering.catalog --pins
python3 -B - <<'PY'
import ast, hashlib, json, subprocess
from pathlib import Path
def show(rev, path):
    return subprocess.check_output(["git", "show", f"{rev}:{path}"])
m = json.loads(Path("docs/engineering/core-architecture/repair-manifest.json").read_text())
c = m["coordination"]
source = show(c["planner"], "scripts/annual_handoff.py")
pins = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(source).body
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id in {"ARCH", "LIBRARY", "RESERVED"}}
assert pins["ARCH"] == m["base"] and pins["LIBRARY"] == c["research"]
review = json.loads(show(c["research"], "docs/engineering/research/manifest.json"))["architecture_review"]
path = m["suppliesEvidenceFor"]
original = show(m["base"], path)
assert original == Path(path).read_bytes()
assert review["manifest"].endswith(m["base"] + "/" + path)
assert hashlib.sha256(original).hexdigest() == review["sha256"]
owners = json.loads(original)["owners"]
assert {r["owner"] for r in c["reservations"]} == set(owners) == set(review["owners"])
assert {r["slot"] for r in c["reservations"]} == set(pins["RESERVED"])
for r in c["reservations"]:
    key = r["owner"]
    assert pins["RESERVED"][r["slot"]][:2] == (key, r["path"])
    assert r["path"] == owners[key] and Path(r["path"]).is_file()
    assert r["references"] == review["owners"][key]["references"]
    print(r["slot"], key, review["owners"][key]["constraint"])
for value in m["evidence"].values():
    assert Path(value.split("#")[0]).is_file()
before = json.loads(Path(m["evidence"]["baseline"]).read_text())
assert before["base"] == m["base"] and before["nativeExit"] == 1
ids = [i for group in m["confirmedRepairs"] for i in group["ids"]]
assert len(ids) == 18 and set(ids) == ({v.split()[0] for v in before["failed"]}
       | {"JOB-01", "JOB-02"} | {f"UI-{i:02}" for i in range(1, 8)})
for group in [*m["confirmedRepairs"], m["staging"]]:
    for path in group["tests"]:
        assert show(m["testedProduct"], path) == Path(path).read_bytes()
print("Four reservations and 18 regression IDs checked")
PY
```

Use the same scope for the guard on this branch.

```bash
python3 -B scripts/repo_guard.py --base "$base" --head HEAD \
  --scope "$arc" \
  --scope "$report" \
  --scope "$tests" \
  --scope "$core/geometry.py" \
  --scope src/Workshop3D \
  --scope src/Simulation \
  --scope src/Scene \
  --scope src/DigitalTwin \
  --scope src/WebAPI/TableProjectService.cpp \
  --scope src/WebAPI/FastAPIBridge.cpp \
  --scope "new ui/src" \
  --scope cad_service/main.py \
  --scope cad_service/part_contract.py \
  --scope cad_service/result_validity.py \
  --scope ai_service/external_engine_bridge.py \
  --scope ai_service/solvers/jobs.py \
  --scope ai_service/tests/test_cad_bridge_contract.py \
  --scope ai_service/tests/test_plan04_jobs.py \
  --scope tests/test_result_validity.py
python3 -B scripts/agent_handoff.py --task "$id" --base "$base" --target work
gh pr checks 160
```

## Independent challenge and rollback

Recheck with two same-named part definitions, a deleted highest-numbered instance, a noncommuting transform, an invalid remesh and a late sample on a second asset. Verify both successful and rejected changes from the UI or service and inspect saved records. Record the exact SHA, discrepancies and unexecuted checks on the same task. Do not count an older successful review or the PR check alone as independent acceptance.

Until integration, leaving PR 160 unapplied keeps PR 157 intact. Test only on copies. Restore an untouched complete project directory, solver state and UI export together if a trial fails. Retain damaged copies for diagnosis. Keep the original STEP sidecar. Do not resave an extended project through a legacy writer. After integration, use an owner-reviewed revert on the target branch and restore verified pretrial copies. Do not rewrite shared history or promote a worker result lacking fresh evidence.
