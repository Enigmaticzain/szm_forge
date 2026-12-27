# Independent replay and recovery for PR 234

Use a clean Linux checkout with full history, a separate writable scratch directory and synthetic documents. Follow [current controls](../../../AGENTS.md). This unnumbered maintenance candidate stages PRs 157 and 160 in order. It cannot authorize adoption. Do not apply their deltas again over this tree. The [repair guide](../ops-core-repairs-2027/CONTINUE.md) describes the original repair branch. Its branch checks and older conflict trial belong to that branch.

The product below is the revision used for the two kernel suites and editing trials. The UI, architecture rerun and both research captures use `2bf76cf45a88a84121f5037edaf091d72e1ad95f`. Only the inspection test teardown and reports differ. The verifier checks these boundaries against the committed head.

## Review the actual trees

Run these blocks from the combined checkout in one Bash shell with Python 3.12.14. Record discrepancies before changing a pin. Keep generated files out of commits.

```bash
set -euo pipefail
git status --short --branch
git fetch --no-tags origin main refs/pull/{156,157,158,160,234}/head
git ls-remote origin refs/heads/main refs/pull/{156,157,158,160,234}/head
id=ops-core-integration-2027
ir=docs/reports/$id
main=ff73ca64526cb29b796ae9584efe8f7393f80638
base=0b025df5bba1f5231579585f610ba5debab4b39b
prior=a32664bf323eac3d0cce969742111b00a366c751
repair=18867c4aeb29e6c5cf91f1c3c017e1b2154c5723
code=bc6b5ab7b9920fed0c1f848dcc03069bee7acf5a
plan=d396f27d51d3c5d6165ee61451f1bbeca435b36c
lib=d5606278c452f451328a0df5cd17a0c2a23e83b8
root=$PWD
scratch=$(mktemp -d)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
git fetch --no-tags origin "$main" "$base" "$repair" "$plan" "$lib"
git diff --check "$main" HEAD
python3 -B scripts/returns.py check "$id"
python3 -B "$ir/verify.py"
git diff "$main" "$code" -- cad_service/main.py
git diff "$repair" "$code" -- cad_service/main.py cad_service/measurement_validation.py
```

To see the overlap without altering a checkout, apply both reviewed diffs in a temporary index. Only the CAD entry point should be unresolved. Review stage 2 (including main) and stage 3 (repair) against the candidate. The actual resolution is committed. No merge or branch update is required.

```bash
(
  export GIT_INDEX_FILE="$scratch/trial.index"
  git read-tree "$main"
  git diff --binary "$(git merge-base "$base" "$main")" "$base" | git apply --cached --3way -
  rc=0
  git diff --binary "$base" "$prior" | git apply --cached --3way - || rc=$?
  test "$rc" = 1
  test "$(git diff --cached --diff-filter=U --name-only)" = cad_service/main.py
  for stage in 1 2 3; do git show ":$stage:cad_service/main.py" > "$scratch/$stage"; done
  rc=0
  git merge-file -p "$scratch/2" "$scratch/1" "$scratch/3" > "$scratch/conflicts" || rc=$?
  test "$rc" = 4
  git show "$code:cad_service/main.py" > "$scratch/resolved"
)
```

## Two service environments

Bootstrap the exact venv, UI and native support using [candidate dependencies](../ops-core-repairs-2027/CONTINUE.md#candidate-dependencies). Keep the kernel environments separate. Install the additional test requirements in scratch. Use the earlier **Mesh and exact challenge** in the repair guide on PR 160 for before-and-after records. This combined check uses the same probe against actual combined code.

```bash
ep=$root/.venv-cad/bin/python
python3 -m venv "$scratch/mesh-only"
mp=$scratch/mesh-only/bin/python
"$mp" -m pip install -r cad_service/requirements-mesh-test.txt pytest==9.2.0
"$ep" -m pip install --no-deps --target "$scratch/cad-extras" networkx==3.2
"$ep" -B -c 'import cadquery; assert cadquery.__version__ == "2.8.0"'
"$mp" -B -c 'from importlib.util import find_spec; assert not find_spec("cadquery") and not find_spec("OCP")'
git show "$lib:docs/engineering/research/trials/products/assembly.py" > "$scratch/probe.py"
for backend in mesh exact; do
  (
    unset SZM_REQUIRE_EXACT
    py=$mp
    if [[ "$backend" == exact ]]; then py=$ep; export SZM_REQUIRE_EXACT=1; fi
    export PYTHONPATH=".:$scratch/cad-extras" SZM_CAD_DOCUMENT_DIR="$scratch/store-$backend"
    "$py" -B "$scratch/probe.py" --backend "$backend"
    "$py" -B -m pytest -q -p no:cacheprovider -rs --tb=short \
      tests/test_{measurement_integrity,assembly_integration_integrity,bom_integrity,result_validity,cad_service_contract,gear_sketch_integrity,part_contract,mate_reference_preservation,contact_classification,family_occurrence,cad_document_*,cad_mass_properties,cad_thread_contract,part_source_rights,asset_permissions}.py
  )
done
bash tests/core_engineering/run.sh
PYTHONPATH="$scratch/cad-extras" bash tests/core_engineering/run_integrity.sh
"$ep" -B -m pytest -q tests/security/test_service_boundaries.py
PYTHONPATH=ai_service "$ep" -B -m pytest -q ai_service/tests/test_plan04_{jobs,integrity,solvers}.py
"$ep" -B -m experimental.core_engineering.benchmark --compare > "$scratch/comparison.json"
```

For the red combined controls, export commit `424bcad5c` to scratch and run `tests/test_assembly_integration_integrity.py` with each interpreter. Expect four named failures and two passes. Candidate expectations are six passes in each environment. Inspect the negative cases and the saved-file bytes. Run the [extra solver commands](../ops-core-repairs-2027/CONTINUE.md#extra-mesh-service-and-solver-replay) with `product=$code` in a separate shell. Include **both** `scripts/verify_plan04_physics.py` and `scripts/verify_external_solvers.py` in that export. For all three binary checks use the Ubuntu package pins in [the physics workflow](../../../.github/workflows/plan04-physics-validation.yml) and `--require-all`. Missing local executables are not positive solver evidence.

Use [application-level checks](../ops-core-repairs-2027/CONTINUE.md#application-level-checks) for the loopback services, UI, Chromium, native readback and CTests. In this checkout build **three additional targets** before CTest.

```bash
PATH="$PWD/.venv-cad/bin:$PATH" cmake --build build-ci-lightweight --parallel 2 \
  --target test_mechanical_library test_assembly_bearing_seat_fit test_assembly_bearing_seat_mate
PATH="$PWD/.venv-cad/bin:$PATH" ctest --test-dir build-ci-lightweight --no-tests=error --output-on-failure
```

## Cross-owner rehearsals

The [research comparison](replay_research.py) uses a clean export and separate storage, checks all 46 package manifests and verifies all declared product hashes before each 100-case capture. Inspect [the proposed selector change](selector.patch) against the exact research source before running. Do not apply it to an owner branch. This needs about 5 GB of temporary space. A different host, Python or package snapshot needs an owner-reviewed replay.

```bash
python3 -m venv "$scratch/research"
rp=$scratch/research/bin/python
git show "$lib:docs/engineering/research/trials/environment.json" > "$scratch/environment.json"
python3 - "$scratch/environment.json" >"$scratch/requirements.txt" <<'PY'
import json, sys
for name, item in json.load(open(sys.argv[1]))["packages"].items():
    print(name + "==" + item["version"])
PY
"$rp" -m pip install -r "$scratch/requirements.txt"
"$rp" -B "$ir/replay_research.py" "$scratch/captures"
python3 - "$scratch/captures/proposed.json" "$ir/research-replay.json" <<'PY'
import json, sys
capture, report = [json.load(open(path)) for path in sys.argv[1:]]
assert report["observations"] == {k:v["actual"] for k,v in capture["results"].items()}
PY
```

Review PR 156's historic pins first. Its original live verifier must flag the new 160 head. Test the [four pin substitutions](planning-pins.patch) only in a disposable detached checkout. Review future upstream movement separately. Additional frozen Git inputs referenced from `annual_handoff.py` may need fetching by full SHA in a partial clone.

```bash
git worktree add --detach "$scratch/plan" "$plan"
(
  cd "$scratch/plan"
  PYTHONPATH=scripts python3 -B -c 'import annual_handoff; annual_handoff.verify()'
  git apply --check "$root/$ir/planning-pins.patch"
  git apply "$root/$ir/planning-pins.patch"
  PYTHONPATH=scripts python3 -B -c 'import annual_handoff; annual_handoff.verify(live=True)'
)
```

## Recovery

Keep the two original PR histories. Leave the draft unapplied to retain main unchanged. Use synthetic store copies only, stop test processes and restore the entire pretrial project, solver spool and V1 export together. Retain rejected evidence and prior revisions. After any separately authorized integration use an owner-reviewed revert, never a force push. Restart verification at the exact resulting main tree. Do not enable the staged editor, migration or physical-device functions from this report.
