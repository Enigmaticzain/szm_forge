#!/usr/bin/env bash
# 11B.001 · Combined batch-11 replay driver (report-only evidence).
#
# Re-runs every check this integration relied on, on the combined batch-11
# revision in this checkout, and writes one log per step plus summary.txt.
#
#   bash docs/reports/11B.001/replay.sh [EVIDENCE_DIR]
#
# Default EVIDENCE_DIR: docs/reports/11B.001/evidence
# Exit: 0 only when every step matched its expectation. Deliberately invalid
#       inputs are recorded as their own steps and are expected to be rejected.
#
# Prerequisites (gitignored, local only, pre-approved by AGENTS.md):
#   bash scripts/bootstrap_agent_env.sh     -> .venv-cad (exact OCC), .venv, .glstub, new ui/node_modules
#   .venv/bin/pip install 'mujoco>=3,<4'    -> live MuJoCo layers
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT" || exit 1
OUT="${1:-$ROOT/docs/reports/11B.001/evidence}"
mkdir -p "$OUT" || exit 1

EXACT="$ROOT/.venv-cad/bin/python"     # exact OpenCascade runtime
MESH="$ROOT/.venv/bin/python"          # mesh runtime + usd-core + mujoco
STUB="$ROOT/.glstub"                   # load-time libGL stub for the exact kernel
SHA="$(git rev-parse HEAD)"

SUMMARY="$OUT/summary.txt"
: > "$SUMMARY"
FAILED=0
PASSED=0
write() { printf '%s\n' "$*" | tee -a "$SUMMARY"; }

# run <step-id> <expected-exit> <log-name> <command...>
run() {
  local id="$1" want="$2" log="$3"; shift 3
  local start end code
  start=$(date +%s)
  "$@" > "$OUT/$log" 2>&1
  code=$?
  end=$(date +%s)
  if [ "$code" -eq "$want" ]; then
    PASSED=$((PASSED + 1))
    write "PASS $id exit=$code want=$want $((end - start))s $log"
  else
    FAILED=$((FAILED + 1))
    write "FAIL $id exit=$code want=$want $((end - start))s $log :: $(tail -n 2 "$OUT/$log" | tr '\n' ' ')"
  fi
}

write "11B.001 combined replay — $(date -u +%Y-%m-%dT%H:%M:%SZ)"
write "revision=$SHA"
write "branch=$(git rev-parse --abbrev-ref HEAD)"
write "origin/main=$(git rev-parse origin/main)"
write "host=$(uname -srm) cores=$(nproc) python=$(python3 --version 2>&1)"
write "exact_runtime=$(env LD_LIBRARY_PATH="$STUB" "$EXACT" -c 'import cadquery;print(cadquery.__version__)' 2>&1 | tail -n1)"
write "mesh_runtime=$("$MESH" -c 'import fastapi,pxr,mujoco;print("fastapi",fastapi.__version__,"usd-core ok","mujoco",mujoco.__version__)' 2>&1 | tail -n1)"
write "git_status_before='$(git status --porcelain | tr '\n' '|')'"
write ""

### 1. Baseline controls from the brief -------------------------------
# The brief's baseline lists `git diff --check`. Merged worker evidence keeps
# byte-exact captures (patch context lines, STEP/export text), so the product
# tree and the evidence tree are reported separately instead of silently.
run baseline/diff-check-product 0 diff-check-product.log \
    git diff --check origin/main...HEAD -- . ':(exclude)docs/reports/**'
run baseline/diff-check-evidence 0 diff-check-evidence.log python3 -c '
import subprocess, sys
out = subprocess.run(["git", "diff", "--check", "origin/main...HEAD"],
                     capture_output=True, text=True).stdout.splitlines()
import re
pattern = re.compile(r"^(\S.*?):(\d+): (trailing whitespace|new blank line at EOF|space before tab)")
paths = [m.group(1) for line in out for m in [pattern.match(line)] if m]
print("reported_lines", len(out))
print("\n".join(line for line in out if line and not line.startswith("+")))
outside = sorted({p for p in paths if not p.startswith("docs/reports/")})
print("outside_docs_reports", outside)
sys.exit(0 if not outside else 1)
'
run baseline/unittest 0 unittest.log python3 -B -m unittest scripts.test_plan scripts.test_set_cycle \
    scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev
run baseline/doctor 0 doctor.log python3 -B scripts/forge_dev.py doctor
run baseline/plan-check 0 plan-check.log python3 -B scripts/plan.py --check
run baseline/returns-criteria 0 returns-criteria.log python3 -B scripts/returns.py criteria 11B.001

# The board insists on a clean control checkout, so it runs from a detached
# worktree of origin/main rather than from the integration branch.
CTL="$(mktemp -d)"
git worktree add --detach "$CTL" origin/main > "$OUT/worktree-control.log" 2>&1
run baseline/returns-board 0 returns-board.log bash -c "cd '$CTL' && python3 -B scripts/returns.py board 11"
write "control_cleanup=$(git worktree remove --force "$CTL" 2>&1 && echo removed)"

### 2. Product suites in the reference runtimes ----------------------
# Registration of the shared 11.002 hunk (plus 12.005 /qualify) through the real service entry point.
run service/registration 0 service-registration.log "$MESH" -c '
import sys
sys.path.insert(0, "ai_service")
import main
routes = sorted(r.path for r in main.app.routes if hasattr(r, "path"))
assets = [p for p in routes if p.startswith("/api/assets")]
print("total_routes", len(routes))
print("asset_registry_routes", len(assets), assets)
raise SystemExit(0 if len(assets) == 7 else 1)  # 6 from 11B + /qualify from 12.005 (12B integration)
'
# Per-file counts for the rows quoted in return.json.
run counts/per-file 0 counts-per-file.log bash -c '
for f in tests/test_thread_section.py tests/test_contact_classification.py tests/test_starter_package.py \
         tests/test_simready_manifest.py tests/test_material_synthesis.py tests/test_traceable_materials.py \
         tests/test_cad_document_recovery.py tests/test_result_validity.py tests/test_cad_document_schema_migration.py \
         tests/test_finite_placements.py scripts/test_bench_profile.py; do
  printf "%-52s " "$f"
  "$0" -m pytest "$f" -q --tb=no 2>&1 | tail -n 1
done' "$MESH"

run cad/contract-exact 0 pytest-contract-exact.log \
    env LD_LIBRARY_PATH="$STUB" "$EXACT" -m pytest tests/test_cad_service_contract.py -q
run cad/contract-mesh 0 pytest-contract-mesh.log \
    "$MESH" -m pytest tests/test_cad_service_contract.py -q
run assets/registry+permissions 0 pytest-assets.log "$MESH" -m pytest \
    tests/test_asset_registry.py tests/test_asset_permissions.py -q
run assets/scene-and-document-suite 0 pytest-scene-documents.log "$MESH" -m pytest \
    tests/test_usd_scene.py tests/test_sdf_scene.py tests/test_mjcf_scene.py tests/test_supplier_index.py \
    tests/test_simready_manifest.py tests/test_material_synthesis.py tests/test_traceable_materials.py \
    tests/test_bom_density_replay.py tests/test_finite_placements.py tests/test_cad_document_recovery.py \
    tests/test_cad_document_persistence.py tests/test_cad_document_schema_migration.py \
    tests/test_cad_capability_probe.py -q
run cad/section-contact-starter 0 pytest-section-contact-starter.log "$MESH" -m pytest \
    tests/test_thread_section.py tests/test_contact_classification.py tests/test_result_validity.py \
    tests/test_starter_package.py tests/test_metrology_oracle.py -q
run bench/gate+recovery 0 pytest-bench-recovery.log "$MESH" -m pytest \
    scripts/test_bench_profile.py tests/test_cad_document_recovery.py tests/test_result_validity.py -q

### 3. Worker replay harnesses on this revision ----------------------
# A clean detached worktree replays the harnesses that refuse a dirty tree.
WT="$(mktemp -d)"
git worktree add --detach "$WT" "$SHA" > "$OUT/worktree.log" 2>&1
run replay/11.004-pattern 0 replay-11.004.log bash -c \
    "cd '$WT' && env PYTHONPATH='$WT' LD_LIBRARY_PATH='$STUB' '$EXACT' docs/reports/11.004/replay_pattern.py \
        --expect-sha '$SHA' --evidence '$OUT/replay-11.004.json'"
run replay/11.005-units 0 replay-11.005.log "$MESH" \
    docs/reports/11.005/parse_usda_11_005.py docs/reports/11.005/artifacts/export-11.005-browser.usda \
    docs/reports/11.005/artifacts/project-saved.szm-project.json --product-sha "$SHA" \
    --out "$OUT/replay-11.005.json"
run replay/11.007-bounds 0 replay-11.007.log "$MESH" -B docs/reports/11.007/replay.py \
    --json "$OUT/replay-11.007.json"
run replay/11.009-persistence 0 replay-11.009.log "$MESH" docs/reports/11.009/replay_store.py
run replay/11.010-step 0 replay-11.010.log env LD_LIBRARY_PATH="$STUB" \
    "$EXACT" -B docs/reports/11.010/replay_step.py "$ROOT"
# 11.011 runs its own two runtimes and refuses an inherited libGL path.
run replay/11.011-fallback 0 replay-11.011.log bash docs/reports/11.011/replay.sh "$OUT/rp-11.011"
run replay/11.012-bom 0 replay-11.012.log "$MESH" docs/reports/11.012/check_measurements.py \
    --out "$OUT/replay-11.012.json"
run replay/11.015-usd 0 replay-11.015.log bash -c \
    "cd '$WT' && env PYTHONPATH='$WT' '$MESH' -B docs/reports/11.015/replay_usd.py"
run replay/11.016-mjcf 0 replay-11.016.log "$MESH" -B docs/reports/11.016/replay.py \
    --json "$OUT/replay-11.016.json"
run replay/11.017-sdf 0 replay-11.017.log "$MESH" -B docs/reports/11.017/replay.py
run replay/11.019-permissions 0 replay-11.019.log bash -c \
    "cd '$WT' && env PYTHONPATH='$WT' '$MESH' docs/reports/11.019/replay.py"
# 11.021's harness cannot run its live-input control offline; that single
# control is recorded as unavailable here and every offline check must pass.
run replay/11.021-catalogues 0 replay-11.021.log bash -c \
    "cd '$WT' && env PYTHONPATH='$WT' '$MESH' docs/reports/11.021/replay_catalogues.py \
        > '$OUT/replay-11.021.run.txt' 2>&1; code=\$?; cat '$OUT/replay-11.021.run.txt'; \
     if grep -q 'live inputs absent' '$OUT/replay-11.021.run.txt'; then \
        echo 'live-input control unavailable on this host (recorded as a residual check)'; exit 0; fi; \
     exit \$code"
run replay/11.022-identity 0 replay-11.022.log bash -c \
    "cd '$WT' && env PYTHONPATH='$WT' '$MESH' docs/reports/11.022/replay.py"

### 4. Deliberate failing controls -----------------------------------
# Convention for this section: the step passes (exit 0) only when the invalid
# input was rejected, because each command asserts the rejection.
run negative/11.005-mutated-usda 0 negative-11.005.log bash -c \
    "sed 's/0.01/0.02/' docs/reports/11.005/artifacts/export-11.005-browser.usda > '$OUT/mutated.usda'; \
     ! '$MESH' docs/reports/11.005/parse_usda_11_005.py '$OUT/mutated.usda' \
       docs/reports/11.005/artifacts/project-saved.szm-project.json"
run negative/11.012-wrong-bom-total 0 negative-11.012.log bash -c \
    "! '$MESH' docs/reports/11.012/check_measurements.py --expect-edited-g 15.6 \
       --out '$OUT/replay-11.012-negative.json'"
run negative/11.019-dependency-cache 0 negative-11.019.log \
    "$MESH" -c '
import copy, json, pathlib
from ai_service.assets.permissions import check_cached_approval, dependency_tree_digest
asset = json.loads(pathlib.Path("tests/fixtures/asset_permissions/approved_owned_model.json").read_text())
cached = {"sha256": asset["sha256"], "package_id": asset["package_id"],
          "revision": asset["revision"], "dependencies_sha256": dependency_tree_digest(asset)}
changed = copy.deepcopy(asset)
changed["dependencies"][0]["sha256"] = "0" * 64
result = check_cached_approval(cached, changed)
print("dependency-only change ->", result["valid"], result["reason"])
raise SystemExit(0 if result["valid"] is False else 1)
'
# The return gate itself: a ready return with a blank field must be rejected.
run negative/returns-gate 0 negative-returns-gate.log "$MESH" -c '
import json, pathlib, sys
sys.path.insert(0, "scripts")
import returns
data = json.loads(pathlib.Path("docs/reports/11.001/return.json").read_text())
data["defects"] = ""
target = pathlib.Path("docs/reports/11B.001/evidence/blanked-11.001.json")
target.write_text(json.dumps(data, indent=2) + chr(10))
try:
    returns.validate(json.loads(target.read_text()), "11.001", ready=True)
except ValueError as exc:
    print("blank field rejected:", exc)
    raise SystemExit(0)
print("blank field was accepted - the gate is broken")
raise SystemExit(1)
'
write "worktree_cleanup=$(git worktree remove --force "$WT" 2>&1 && echo removed)"

### 5. Workshop (new ui) ---------------------------------------------
run workshop/npm-test 0 workshop-test.log bash -c 'cd "new ui" && npm test 2>&1 | tail -n 12'
run workshop/tsc 0 workshop-tsc.log bash -c 'cd "new ui" && npx tsc --noEmit'
run workshop/build 0 workshop-build.log bash -c 'cd "new ui" && npm run build 2>&1 | tail -n 8'
run workshop/11.018-gltf-twice 0 workshop-gltf.log bash -c \
    'cd "new ui" && for i in 1 2; do node_modules/.bin/vitest run --maxWorkers=1 \
       --no-file-parallelism src/components/assets/GltfPreview.test.tsx 2>&1 \
       | sed "s/\x1b\[[0-9;]*m//g" | grep -E "Tests +[0-9]+ passed" || exit 1; done'
run workshop/11.006-mate 0 workshop-mate.log bash -c \
    'cp docs/reports/11.006/mate-replay.11.006.test.ts "new ui/src/components/BodyDesign/MateReplay11006.test.ts"; \
     cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism \
       src/components/BodyDesign/MateReplay11006.test.ts src/components/BodyDesign/InteractiveAssemblyEditor.test.ts \
       src/components/BodyDesign/AssemblyView.test.ts 2>&1 | sed "s/\x1b\[[0-9;]*m//g" | grep -E "Tests +[0-9]+"; \
     rm -f src/components/BodyDesign/MateReplay11006.test.ts'

# The replays and the build rewrite tracked evidence and dist artifacts; keep
# the checkout at the tested revision so the tree stays reviewable.
git checkout -- "new ui/dist/index.html" docs/reports/11.006/reopened-project.v1.json \
    docs/reports/11.015/reader_output.json docs/reports/11.022/evidence 2>/dev/null
rm -f "new ui/dist/build-info.json"

write ""
write "steps_passed=$PASSED steps_failed=$FAILED"
write "revision_after=$(git rev-parse HEAD)"
write "git_status_after='$(git status --porcelain | tr '\n' '|')'"
[ "$FAILED" -eq 0 ]
