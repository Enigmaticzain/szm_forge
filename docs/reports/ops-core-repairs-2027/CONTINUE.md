# Independent replay and recovery · PR 160

Use Linux, Bash, a clean checkout and temporary copies of synthetic projects. No installer, GPU, paid service or physical asset is needed. Run the blocks below from the repository root in the same shell. Record the PR head and compare it with GitHub before attributing any observation to this candidate.

Read the [current integrity register](engineering-integrity.md) and [first repairs](README.md) together. Keep migration, project editing and experimental storage outside production. This candidate extends the prior management replay. The original 18 cases stay pinned.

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
prior=a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8
product=028f6e9a56e09f881c6d30779ce98f011f2200ac
previous_product=19cd30637e7d2979ef071a75e4e3aeeaf98b75bf
planner=534e4340d0a28c7eef06442cd15be605967133e0
research=a3ea301045a4481003437538c64ecf5142b87d3e
head=$(git rev-parse HEAD)
test "$head" = "$(gh pr view 160 --json headRefOid --jq .headRefOid)"
tested=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["tested"])' "$report/return.json")
git merge-base --is-ancestor "$base" "$prior"
git merge-base --is-ancestor "$prior" "$product"
git diff --exit-code "$prior" "$head" -- "$arc/ARCHITECTURE_MANIFEST.json" "$arc/planning.json" "$arc/research.json" docs/reports/ops-core-architecture-2027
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

## BOM failure reproduction

After candidate bootstrap, reproduce the historical producer fault on a separate export of the previous repair. Commit `70378368e` introduced just the four red tests used here. Do not issue these writes against a user store.

```bash
red=$(mktemp -d)
git archive "$prior" cad_service cad_kernel ai_service data/knowledge/materials.json tests/fixtures | tar -xC "$red"
git show 70378368e:tests/test_bom_integrity.py >"$red/tests/test_bom_integrity.py"
python_bin=$PWD/.venv-cad/bin/python
rc=0
(cd "$red" && PYTHONPATH=. "$python_bin" -B -m pytest -q -s --tb=short tests/test_bom_integrity.py) || rc=$?
test "$rc" = 1
```

Require exactly [four failed expectations](bom-baseline.json), HTTP 201 on both wrong totals, current on a fresh store and no stale reason on either digestless record. Import or fixture errors are not reproductions. The [solver](solver-integrity.md), [gear and sketch](gear-sketch.md), [editor and benchmark](edit-integrity.md) and [migration](migration-rehearsal.md) reports identify their own pins, controls and independent replay commands.

## Mesh and exact challenge

Use separate Python 3.12 virtual environments. Use the exact bootstrap below for CadQuery 2.8.0. Keep CadQuery and OCP out of the mesh environment. The historical probe expects structured refusals and must exit 1 on the old mesh path only. Check the individual values in `meshFollowUp.observations`. Do not substitute setup errors for the three 200 responses.

```bash
trial=$(mktemp -d)
python3 -m venv "$trial/mesh"
"$trial/mesh/bin/python" -m pip install -r cad_service/requirements-mesh-test.txt pytest==9.2.0
exact=$PWD/.venv-cad/bin/python
old=a32664bf323eac3d0cce969742111b00a366c751
probe=d5606278c452f451328a0df5cd17a0c2a23e83b8
git fetch --no-tags origin "$probe"
git show "$probe:docs/engineering/research/trials/products/assembly.py" >"$trial/assembly.py"
for rev in "$old" "$product"; do
  mkdir "$trial/$rev"
  git archive "$rev" cad_service cad_kernel ai_service tests data | tar -xC "$trial/$rev"
  for backend in mesh exact; do
    python_bin=$trial/mesh/bin/python
    if [[ "$backend" == exact ]]; then python_bin=$exact; fi
    (
      cd "$trial/$rev"
      export PYTHONPATH=. SZM_CAD_DOCUMENT_DIR="$trial/store-$rev-$backend"
      rc=0
      "$python_bin" -B "$trial/assembly.py" --backend "$backend" || rc=$?
      expected=0
      if [[ "$rev" == "$old" && "$backend" == mesh ]]; then expected=1; fi
      test "$rc" = "$expected"
      rc=0
      "$python_bin" -B -m pytest -q -p no:cacheprovider -rs --tb=short \
        tests/test_{measurement_integrity,bom_integrity,result_validity,cad_service_contract,gear_sketch_integrity,part_contract}.py || rc=$?
      test "$rc" = "$expected"
    )
  done
done
```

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
PYTHONPATH="$scratch/cad-extras" bash tests/core_engineering/run_integrity.sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=. .venv-cad/bin/python -B tests/core_engineering/measure_integrity.py
```

The supplemental script separates the CAD package and the same-named worker module. Run the exact-kernel path first. Its single conditional skip runs explicitly at the end in a fresh process without the optional CadQuery import. No production module or test is edited. Follow [the edit tests](edit-integrity.md) for the paired 100 to 100,000 occurrence benchmark. Compare snapshot digests and all world values before interpreting timings.

### Extra mesh, service and solver replay

For local test use only, the optional Gmsh wheel in `ai_service/requirements/extras-gpl.txt` requires libGLU. Keep it in scratch. An installation using pip `--target` may omit the library. Use the Python 3.12 prefix layout below. The adapter tests generate a CalculiX input deck without executing a CalculiX solver.

```bash
py=$PWD/.venv-cad/bin/python
"$py" -m pip install --no-deps --only-binary=:all: --prefix "$scratch/mesh" gmsh==4.13.1
"$py" -m pip install --target "$scratch/stack" 'requests>=2.32,<3' hypothesis
mesh=$scratch/mesh/lib/python3.12/site-packages
PYTHONPATH="$mesh" "$py" -B -c 'import gmsh; assert gmsh.libpath'
PYTHONPATH=".:ai_service:$mesh" "$py" -B -m pytest -q --tb=short -rs \
  ai_service/tests/test_cad_mesh*.py ai_service/tests/test_fea_solver_unavailable.py tests/test_material_synthesis.py
HYPOTHESIS_STORAGE_DIRECTORY="$scratch/hypothesis" PYTHONPATH=".:$scratch/cad-extras:$mesh:$scratch/stack" \
  "$py" -B -m pytest ai_service/tests/ -q --tb=short -rs
root=$PWD
dest=$(mktemp -d "$scratch/plan04.XXXXXXXX")
git archive "$product" src tests "codes/code 8" scripts/verify_plan04_physics.py ai_service cad_kernel cad_service data/knowledge/materials.json | tar -xC "$dest"
mkdir -p "$dest/external" "$dest/build2/_deps/nlohmann_json-src"
ln -s "$root/.native-deps/cpp-httplib-0.14.3" "$dest/external/cpp-httplib"
ln -s "$root/external/entt" "$dest/external/entt"
ln -s "$root/.native-deps/json-3.11.3/include" "$dest/build2/_deps/nlohmann_json-src/single_include"
(cd "$dest" && EIGEN_INCLUDE_DIR="$root/.native-deps/eigen-3.4.1" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  "$py" -B scripts/verify_plan04_physics.py --jobs 2)
```

The header links point at bootstrapped dependencies. Keep mutation checks in this disposable tree. If the optional service-wide dataset integration is absent, record those four exclusions separately.

The runner starts temporary Uvicorn workers on ephemeral ports. Compare a valid result after restart, the 409 wrong revision, 500 invalid worker record and stale CAD value with [the observed outcomes](README.md). The unit suites also require 422 on invalid measurement publication. Check that the old CAD request stays stale after the replacement succeeds. The BOM restart must retain both historical errors and recover 36,000 mm³ and 0.27 kg with a new request. Inspect the wrong-asset and wrong-unit controls as well.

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

The next historical stack and selector examples use the original integrity product for matching the recorded tree IDs. Use PR 234 for the current combined test.

## Disposable stacked replay against the issued product

The original PR target remains `work`. On 27 December 2026, `scripts/plan.py --context 13.001` from a separate clean `main` at the pin below returned the issued SHA under `product_sha`. Never substitute the approval pin. First apply the PR 157 delta, then the PR 160 delta, in temporary indexes. No branch is checked out, updated or merged by the following verification. Recheck the plan and pins when repeating this later. A different source needs a new observation.

```bash
issued=0ce7052bbedc9631c40f22b3e83373360ef70af0
primary=87d74bdfa2f33cd3582ba32a1b3a93b7569efb97
git fetch --no-tags origin "$issued" "$primary"
root=$PWD
for pin in "$issued" "$primary"; do
  dest=$(mktemp -d "$scratch/staged.XXXXXXXX")
  (
    export GIT_INDEX_FILE="$dest/index"
    git read-tree "$pin"
    git diff --binary "$(git merge-base "$base" "$pin")" "$base" | git apply --cached --3way -
    git diff --binary "$base" "$previous_product" | git apply --cached --3way -
    git write-tree >"$dest/tree"
  )
  tree=$(cat "$dest/tree")
  echo "$pin $tree"
  git archive "$tree" .data ai_service tests experimental docs scripts cad_kernel cad_service data "new ui" src "codes/code 8" | tar -xC "$dest"
  ln -s "$root/.venv-cad" "$dest/.venv-cad"
  ln -s "$root/new ui/node_modules" "$dest/new ui/node_modules"
  (
    cd "$dest"
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
    bash tests/core_engineering/run.sh
    cases=(tests/test_{bom_integrity,measurement_integrity,result_validity,gear_sketch_integrity,cad_document_*,cad_service_contract}.py)
    if [[ "$pin" == "$primary" ]]; then cases+=(tests/test_family_occurrence.py); fi
    PYTHONPATH=".:$scratch/cad-extras" .venv-cad/bin/python -B -m pytest -q --tb=short -rs "${cases[@]}"
  )
done
```

Compare the two trees with `integrityFollowUp.stackReplay` in the manifest. The application may not write a family-bearing file through the experimental projection. The static record with no family and known mm provenance can be inspected on copies. Recheck all changes after PR 157 is integrated by its authorized maintainer.

### Additional integration trial for the 17.001 mate references

This later main snapshot conflicts at four sites in one file. The following combination is for a **throwaway index only**. It keeps feature resolution, filtered exclusions and diagnostic details. It restores both publication gates, revision checks and partial contact status. It requires the exact preimage and outcome below. The independent integrator must review both sides afresh on any other target.

```bash
pin=5cc2c222dbda18180f8c05571dd58a9a0303f378
git fetch --no-tags origin "$pin"
dest=$(mktemp -d "$scratch/mates.XXXXXXXX")
(
  export GIT_INDEX_FILE="$dest/index"
  git read-tree "$pin"
  git diff --binary "$(git merge-base "$base" "$pin")" "$base" | git apply --cached --3way -
  rc=0
  git diff --binary "$base" "$previous_product" | git apply --cached --3way - || rc=$?
  test "$rc" = 1
  test "$(git diff --cached --diff-filter=U --name-only)" = cad_service/main.py
  for i in 1 2 3; do git show ":$i:cad_service/main.py" > "$dest/$i"; done
  git merge-file -p --ours "$dest/2" "$dest/1" "$dest/3" > "$dest/main.py"
  test "$(git hash-object "$dest/main.py")" = 3c52aa44f304fe6f41ed2ffb7f7983f7b5c966d5
  patch -s -F0 "$dest/main.py" <<'PATCH'
--- main.py
+++ main.py
@@ -60,0 +61,2 @@
+from cad_service import measurement_validation
+from cad_service.bom_validation import EngineeringValueError
@@ -2866,0 +2869,3 @@
+        measurement_validation.assembly(report, occurrences=occurrences)
+        if req.document_id and DOCUMENT_STORE.get(req.document_id)["revision"] != revision:
+            raise HTTPException(409, "assembly changed while measuring")
@@ -2870,0 +2876,3 @@
+    except EngineeringValueError as exc:
+        raise HTTPException(422, {"code": "INVALID_ENGINEERING_RESULT", "kind": "assembly_report",
+                                  "reason": str(exc)}) from exc
@@ -2961 +2969,6 @@
-        return {**report, "mate_references": mate_references}
+        if req.document_id and DOCUMENT_STORE.get(req.document_id)["revision"] != revision:
+            raise HTTPException(409, "assembly changed during classification")
+        if report.get("errors"):
+            return {**report, "mate_references": mate_references, "complete": False}
+        measurement_validation.contact(report, {"spec": assembly.model_dump(mode="json")})
+        return {**report, "mate_references": mate_references, "complete": True}
PATCH
  blob=$(git hash-object -w "$dest/main.py")
  test "$blob" = ecfb4fc998d05d9f0919ae96a68e365958bd56d1
  git update-index --cacheinfo "100644,$blob,cad_service/main.py"
  git write-tree > "$dest/tree"
)
test "$(cat "$dest/tree")" = 2d28e1718cb04564acd0d777f9ee4a88891bf5e7
```

Repeat the export and test steps of the preceding loop using this `dest` and its `tree`. Include both `tests/test_family_occurrence.py` and `tests/test_mate_reference_preservation.py` in the focused CAD cases.

### Solver challenge and research impact

The [third research checkpoint](https://github.com/Enigmaticzain/szm_forge/blob/a3ea301045a4481003437538c64ecf5142b87d3e/docs/engineering/research/trials/products/README.md) recorded 34 failures against the interim draft. Recheck those exact tests on candidate code and then the expanded suites. The selector only checks stored inputs. It cannot replace a full experiment capture by Codex 2.

```bash
checkpoint=0b1521e7ce6740aeac45c9090207a5701f830957
frozen=$(mktemp -d "$scratch/solver.XXXXXXXX")
git archive "$previous_product" ai_service cad_service cad_kernel data | tar -xC "$frozen"
cases=(ai_service/tests/test_plan04_{jobs,integrity,solvers}.py)
git archive "$checkpoint" "${cases[@]}" | tar -xC "$frozen"
(cd "$frozen" && PYTHONPATH=ai_service "$py" -B -m pytest -q -p no:cacheprovider "${cases[@]}")
PYTHONPATH=ai_service "$py" -B -m pytest -q -p no:cacheprovider "${cases[@]}"
inputs=$(mktemp -d "$scratch/receipts.XXXXXXXX")
git archive "$previous_product" | tar -xC "$inputs"
git archive "$research" docs/engineering/research | tar -xC "$inputs"
for reference in "$checkpoint" "$prior"; do
  (cd "$inputs" && python3 -B -m docs.engineering.research.trials.revalidate --status "$reference")
done
```

## Check coordination pins without running another branch's code

The historical `coordination` object stays frozen because PR 156 verifies its exact contents. The new `integrityFollowUp` object records current review pins. The planning checker still pins the prior repair and research snapshot. The separate selector compares the new research receipt to the tested product. Its owner must update the three revision constants and manifest digest together after replay. Keep PR 158's measurements on the original source. A replay against a changed dependency needs a separate receipt.

```bash
git fetch --no-tags origin "$planner" "$research" 9edd4571e03f28d70ea8011803c792e2b97858ba fb6b8b3a165a2a48c326599202d5428560fbf345
python3 -B -m experimental.core_engineering.catalog --pins
python3 -B - <<'PY'
import ast, hashlib, json, subprocess
from pathlib import Path
def show(rev, path):
    return subprocess.check_output(["git", "show", f"{rev}:{path}"])
m = json.loads(Path("docs/engineering/core-architecture/repair-manifest.json").read_text())
c = m["coordination"]
follow = m["integrityFollowUp"]
pins_at_review = follow["reviewedPullRequests"]
source = show(pins_at_review["156"], "scripts/annual_handoff.py")
pins = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(source).body
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id in {"ARCH", "LIBRARY", "RESERVED", "EXPANDED", "REPAIR", "REPAIR_TESTED", "REPAIR_PRODUCT"}}
assert pins["ARCH"] == m["base"] and pins["LIBRARY"] == c["research"]
assert pins["EXPANDED"] == follow["codex1"]["pinnedResearch"] and pins_at_review["157"] == m["base"]
assert pins["REPAIR"] == follow["priorRepair"] and pins["REPAIR_PRODUCT"] == follow["priorTestedProduct"]
assert pins["REPAIR_TESTED"] == follow["priorTestedWithReports"]
previous = json.loads(show(follow["priorRepair"], "docs/engineering/core-architecture/repair-manifest.json"))
assert previous["coordination"] == c and not c["activated"] and not follow["productionMigrationEnabled"]
assert "36000" in pins["RESERVED"][71][2] and "1 mm³" in pins["RESERVED"][71][2]
mesh = m["meshFollowUp"]
assert follow["testedProduct"] == json.loads(show(mesh["priorHead"], "docs/engineering/core-architecture/repair-manifest.json"))["testedProduct"]
assert mesh["testedProduct"] == m["testedProduct"]
diff = lambda a,b: subprocess.check_output(["git", "diff", "--name-only", a,b],text=True).splitlines()
assert mesh["changedFiles"] == diff(mesh["priorHead"], mesh["testedProduct"])
changed = diff(follow["priorRepair"], follow["testedProduct"])
assert follow["changedProductionFiles"] == [p for p in changed if p.startswith((
    "cad_service/", "cad_kernel/", "src/", "ai_service/", "new ui/src/"))
    and "/tests/" not in p and ".test." not in p and not p.endswith(".md")]
assert follow["testedCode"] == follow["testedProduct"]
assert set(diff(m["testedProduct"], "HEAD")) <= {
    m["evidence"]["observations"], m["evidence"]["replay"], "docs/engineering/core-architecture/repair-manifest.json",
    m["evidence"]["testedWithReports"].split("#")[0]}
assert follow["codex2"]["reviewed"] == pins_at_review["158"]
assert len(follow["affectedExperiments"]) == 42
assert all(x["storedReceiptCounts"]["outdated"] == len(x["replay"]) for x in follow["codex2"]["selection"])
assert {e["id"] for e in follow["affectedExperiments"]} >= {"EXP-0231","EXP-0232","EXP-0241","EXP-0242"}
for path in follow["changedProductionFiles"] + follow["changedPrototypeFiles"] + follow["changedRegressionFiles"]:
    assert show(m["testedProduct"], path) == Path(path).read_bytes()
review = json.loads(show(pins_at_review["158"], "docs/engineering/research/manifest.json"))["architecture_review"]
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
  --scope scripts/verify_plan04_physics.py --scope "$arc" --scope "$report" --scope "$core" --scope "$tests" \
  --scope src/Workshop3D --scope src/Simulation --scope src/Scene --scope src/DigitalTwin \
  --scope src/WebAPI/TableProjectService.cpp --scope src/WebAPI/FastAPIBridge.cpp \
  --scope "new ui/src" --scope cad_service --scope cad_kernel/constraints.py \
  --scope ai_service/external_engine_bridge.py --scope ai_service/solvers \
  --scope ai_service/simulation_integration.py --scope ai_service/tests/test_cad_bridge_contract.py \
  --scope ai_service/tests/test_plan04_jobs.py --scope ai_service/tests/test_plan04_integrity.py \
  --scope ai_service/tests/test_plan04_containment.py --scope ai_service/tests/test_telemetry_integrity.py \
  --scope tests/test_result_validity.py --scope tests/test_bom_integrity.py \
  --scope tests/test_gear_sketch_integrity.py --scope tests/test_measurement_integrity.py
python3 -B scripts/agent_handoff.py --task "$id" --base "$base" --target work
gh pr checks 160
```

## Independent challenge and rollback

Recheck with two same-named part definitions, a deleted highest-numbered instance, a noncommuting transform, an invalid remesh and a late sample on a second asset. Verify both successful and rejected changes from the UI or service and inspect saved records. Record the exact SHA, discrepancies and unexecuted checks on the same task. Do not count an older successful review or the PR check alone as independent acceptance.

Until integration, leaving PR 160 unapplied keeps PR 157 intact. Test only on copies. Restore an untouched complete project directory, solver state and UI export together if a trial fails. Retain damaged copies for diagnosis. Keep the original STEP sidecar. Do not resave an extended project through a legacy writer. After integration, use an owner-reviewed revert on the target branch and restore verified pretrial copies. Do not rewrite shared history or promote a worker result lacking fresh evidence.
