# Set 13 independent replay on PR #216

The [independent review](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346) remains the decision on the earlier submission. This is a new draft for independent replay. The author has not signed it off.

## Current replay after receiving adoption

Use the latest head of this PR. The reviewed maintenance merges are #236, #235 and #247. The [previous return](evidence/return-3c6b6ba2.json) preserves the earlier failed and unrun observations verbatim. The earlier hashes and measurements below describe those checkpoints. Keep the original worker submissions and both ledger receipts intact.

The [second independent review](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8177083221) found that the server accepted a changed nested hash, duplicate solves, unknown asset IDs and incorrect input digests. Reproduce its six cases on the original head and the current candidate. Expect only valid and retry to read three blobs. The other cases must raise before the first read. Run the focused tests and the live staged transfer below. Check both HTTP endpoints for 422 on each malformed request and 200 on the unchanged retry. Check that two placements can still share a receipt and client rights cannot authorize the restricted mesh.

## Identify the candidate

| Input | Revision | Use |
| --- | --- | --- |
| Issued 13B input | `0ce7052bbedc9631c40f22b3e83373360ef70af0` | Remains the integration base |
| Receiving main | `ff73ca64526cb29b796ae9584efe8f7393f80638` | Includes #227 and subsequent controls |
| Earlier #216 | `49626091ad992ff7d7ea64bb15790cba5416b7ab` | Preserved parent of the main merge |
| Failing tree | `c72d95a23408d1a5a88a657786d5130a939644f1` | Main plus the earlier #216 |
| Earlier permission and recovery repair | `f0cb4272b4c2e10eeb9d3a1442282790afc8f034` | Tree `f63b364b43281ee1b315b04a0af09f58fcf57a9b` |
| Plate fixture product | `2640a7074234a2143b89106f2df12637a23f9a79` | Tree `718d4458690aa38c6d4ad1cfc0f2a7b6b36669df` |
| Combined product and worker histories | `53ff83260eba509e84698eaa6aa8f28847a1c0e7` | Tree `02395cc1189e35ea8aea3bcf8374070d806b13d9` |
| Complete #191 evidence restored | `e7fe9a801061dad7b246957d3afa51b4b9444b8b` | Same application, tests and worker returns as the combined replay |
| #234 | `20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98` | Disposable combination only |
| Earlier repair plus #234 | `b8faa2b78096217c36764ab9aba6a8c8facde891` | Reproducible Git tree, no manual resolution |
| Plate fixture product plus #234 | `91cc3a6cc1ca880b9d4f7b3817cf519068044dcd` | Merge-tree check only |
| Combined product plus #234 | `567d129b081d056c1d0607ffbe34fd6cb87eb726` | Disposable tree only |
| #236 | `364353a95621fe79927d197e252227661a716b80` | Proposed control only |
| #158 | `801bf36b86515243906c2b69841bfa2b20013f2d` | Unmodified research files, disposable export only |
| #156 and #235 | `b624142bc6eb05c150ae5959508129865453cd45` and `7e08cd0c855d67b1e683a99923334b4b0b10ecdc` | Planning and ownership context only |

From a clean full-history checkout, fetch the current main and PR head. Use a detached checkout of the latter. Record the actual remote head and compare it again before recording a decision. Stop if the tested product changed.

```bash
set -eu
git fetch origin main arena/491067c5-szm-forge fix/core-integration-2027 research/engineering-intelligence
product=b48d44def300ee0d3edef3ac7471009da8c5407d
arch=20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98
lib=801bf36b86515243906c2b69841bfa2b20013f2d
head=$(git rev-parse origin/arena/491067c5-szm-forge)
tested=$(git show "$head:docs/reports/13B.001/return.json" | python3 -c 'import sys,json; print(json.load(sys.stdin)["tested"])')
git merge-base --is-ancestor "$product" "$tested"
git merge-base --is-ancestor "$tested" "$head"
git diff --exit-code "$product" "$tested" -- . ':(exclude)docs/reports/13B.001/**'
git diff --exit-code "$tested" "$head" -- . ':(exclude)docs/reports/13B.001/return.json'
git diff --check origin/main..."$head"
git diff --exit-code origin/main "$head" -- docs/reports/13.001
test "$(git rev-parse "$head:docs/reports/13.001")" = 9049c46727d0d96bf61681e70af8aae1f80f1ddb
test "$(git rev-parse "$head:docs/reports/13.001/return.json")" = 3fdca93a7daca4e00628875fb28e945aebc03fb6
git merge-tree --write-tree "$product" "$arch"
git merge-tree --write-tree origin/main "$head"
```

Inspect the receiving tree. If main has moved, rebuild and replay the receiving revision. Preserve tested ancestry. Do not reuse a review after any product change.

## Plate history and receipt checks

Use the actual head in a clean worktree. Run the Bash blocks separately. On current main the genuine worker diagnostic must now return 0. The historical negative control is described below. Compare the full selection on both runtimes. From the same repository, replay the baseline in a separate worktree at `c89d4d75de0dfed71af9950aab5ab4522a39ad76`. Its mesh plate file must first fail at HTTP 422 instead of 201. Confirm that the same input still refuses geometry validation on mesh after the fixture repair. Inspect all thirteen patches, the unchanged GET after each rejection and the missing extrusion chain. On exact, check STEP solids, both circular edges and independently fitted STL rims.

Verify the published #191 bytes and review. Recheck #190 and #193 with verify_workers.py below. The [worker handover](worker-recovery.md) is complete. The current main control replay reproduces the publication discrepancy. With #236 applied separately, the replay checks real worker bases, Git history and negative controls. Run `python3 -B -m unittest scripts.test_returns.ReceivingInputTests` there too. Neither a local trial nor an author replay supplies 13.003 C2. A different reviewer must replay the combined product from clean state, record actual values and units, the denial/substitution trace and reopening proof, and identify the exact reviewed head. A changed head needs another review.

## Defects and retest

| First affected work | Failure and cause | Correction and negative control |
| --- | --- | --- |
| 13.003, high | The reviewer tree produced 5 failures and 4 passes. The root lacked mandatory provenance and child nodes were evaluated as independent roots. HTTP staging accepted caller rights. | Evaluate each child under its real root, retain all ancestor denials and separate registry decisions. Inject reviewed model and registry declarations on the server, bound to provider, package, revision and SHA-256. No wildcard approvals. Missing metadata, changed bytes and invented browser credit cannot promote unknown rights. |
| 13.003, high | Duplicate asset ID returned 200. The old server began resolving bytes before it knew whether the project was valid. | Validate every reference and placement before any blob lookup. Reject duplicate asset IDs, package/path aliases, duplicate project occurrence IDs, malformed receipts and incompatible versions. Test the recovery snapshot, family placements, permissions, solve bindings and deterministic last-good archive. |
| 13.003, high | The browser fixture returned a constant receipt. A real second stage usually issues a different ID. | Request reuse only for the matching definition. Reinspect the source, permission restrictions and required file hashes against the stored receipt. A changed mesh must return 422. Two placements retain distinct poses and one receipt. |
| 13.002 and shared STEP adapter, high | Mixed-unit baseline lines 20 and 21 raised TS2322. A material revision could increment past the safe integer limit. | Reuse the exact STEP adapter and tests from #234. Validate numeric values before conversion. Check every increment with requireRevision, including occurrence overrides. The shared definition and sibling stay unchanged on failure. |
| Shared recovery, high | Chromium saw two writes after one failed autosave. A deterministic fake-timer test reproduced two calls where one was expected. Reconciling the legacy body rows scheduled the second write. | Suppress only the matching reconciliation update. A later edit can save. The test preserves the complete earlier snapshot and verifies recovery of the next deliberate edit. |
| Receiving controls, blocking | The ready worker copies lacked authenticated ownership and #191 was already published. Discovery and final validation disagree on a report-only base. | Preserve the submitted bytes, recompute in isolation and route the mismatch to Codex 1. No worker signature or receipt is inferred. |

## Independent procedures

### Reproduce the recovered worker checks

The combined product with the two authenticated worker histories is `53ff83260eba509e84698eaa6aa8f28847a1c0e7`. Refresh the remote-tracking refs in a full-history clone of this repository. Export CONTROL as the absolute path to a separate clean main checkout. The new head also restores the full #191 directory, checked against the main tree. Run the checker from the control root, with the explicit path to the report from the candidate worktree. It reads the live ledger, checks the original branches, compares published bytes and runs the selected checkout's receiving policy. No reservation, approval or stamp occurs.

```bash
candidate="$PWD"
(cd "$CONTROL" &&
git fetch --no-tags origin main arena/491067c5-szm-forge arena/64f9eae6-szm-forge arena/1c4cd734-szm-forge &&
PYTHONPATH=. python3 -B "$candidate/docs/reports/13B.001/verify_workers.py" "$(git rev-parse origin/arena/491067c5-szm-forge)")
```

On the historical control `ff73ca645` expect exit 1 after verifying both receipts, with “Wrong input for 13.001” and “Wrong input for 13.003”. On main containing #236 and #235 verify all three inputs and reject the unfinished 947f2248 checkpoint. A diagnostic trial can use a disposable detached worktree at the combined product. Merge the pinned #236 and #235 there, then run the same check from that root. The trial accepts all three rows. Supplying the old `947f2248` checkpoint instead rejects unfinished 13.002. Never push the trial, issue work from it or substitute it for the receiving branch.

### Reproduce the environments

Use Bash on Linux x86-64. The [version inventory](evidence/plate-retest.json) records exact installed distributions and hashes of the initial local builds. The optional test environment extends the exact set in a separate venv. Gmsh was used only in local tests. No packages, models or supplier assets are redistributed. Use a new scratch directory and run from the combined product root. The following uses uv and CPython 3.12.14.

```bash
export scratch=$(mktemp -d)
export PYTHONPATH=.:ai_service OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
python3 -B - "$scratch" <<'PY'
import json, pathlib, sys
versions = json.loads(pathlib.Path('docs/reports/13B.001/evidence/plate-retest.json').read_text())['python_distributions']
versions['option'] = dict(versions['exact'], **versions['option'])
for name, pins in versions.items():
    (pathlib.Path(sys.argv[1]) / (name + '.txt')).write_text(''.join(f'{k}=={v}\n' for k, v in pins.items()))
PY
for v in mesh exact ai option; do
  uv venv --python 3.12.14 "$scratch/$v"
  uv pip install --python "$scratch/$v/bin/python" -r "$scratch/$v.txt"
  uv pip check --python "$scratch/$v/bin/python"
done
export MESH="$scratch/mesh/bin/python" EXACT="$scratch/exact/bin/python"
"$scratch/ai/bin/python" -B -c 'import ai_service.main as ai; print(len(ai.app.routes))'
HF_HUB_OFFLINE=1 HF_HOME="$scratch/hf" "$scratch/option/bin/python" -B -m pytest -q -rs ai_service/tests
for d in 'new ui' webui webui/backend; do (cd "$d" && PUPPETEER_SKIP_DOWNLOAD=1 npm ci); done
(cd 'new ui' && npx playwright install chromium)
```

Run the Python transfer, adapter and overlay commands below with the mesh interpreter. Run the control replay with the checkout on PYTHONPATH. Keep separate document directories. The capability CLI must exit 2 in the mesh environment and 0 on exact. The mesh report must deny STEP and exact B-Rep. The CAD commands exercise identical files with each environment.

### Product suites

The optional cross-owner research procedure uses a separate `RESEARCH` interpreter. Use CPython 3.12, Linux, the service requirements, optional adapter dependencies and separate CAD environments. The exact run used CadQuery 2.8.0 and OCP 7.9.3.1.1. The mesh environment used requirements-mesh-test.txt, pytest, networkx 3.2 and ezdxf. Use Pint 0.25.2 and CoolProp for the material reference. Networkx and ezdxf were required by additional drawing checks. Keep checkout-relative imports on PYTHONPATH. Install the locked dependencies in new ui, webui and webui/backend. Use local temporary storage for each run.

```bash
r=docs/reports/13B.001
export SZM_CAD_DOCUMENT_DIR="$scratch/cad-docs"
export PYTHONPATH=.:ai_service OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
"$MESH" -B -m pytest -q tests/test_asset_bundle.py tests/test_asset_transfer.py
"$MESH" -B -m pytest -q -rs tests/test_asset*.py tests/test_{supplier_index,usd_scene,sdf_scene,simready_manifest,mjcf_scene,family_occurrence,traceable_materials}.py tests/security
"$MESH" -B "$r/replay_staged_transfer.py"
"$MESH" -B "$r/replay_asset_overlay.py"
python3 -B "$r/replay_receiver.py"
python3 -B -m unittest scripts.test_plan scripts.test_set_cycle scripts.test_agent_handoff scripts.test_repo_guard scripts.test_forge_dev
"$EXACT" -B -m cad_service.capability
if "$MESH" -B -m cad_service.capability; then exit 1; else test "$?" = 2; fi
"$EXACT" -B "$r/replay_mass.py" exact
"$MESH" -B "$r/replay_mass.py" mesh
"$MESH" -B "$r/replay_mesh_history.py"
"$MESH" -B docs/reports/13.002/replay.py "$scratch/cube.json"
node docs/reports/13.002/replay.mjs "$scratch/cube.json"
unset SZM_REQUIRE_EXACT
"$MESH" -B -m pytest -q -rs tests/test_cad_plate_hole.py
SZM_REQUIRE_EXACT=1 "$EXACT" -B -m pytest -q -rs tests/test_cad_plate_hole.py
cad_files=(tests/test_{cad_*,plate_extrusion,sketch_plate_013,exact_primitive_exports,open_sketch_mass,family_occurrence,part_contract,mate_reference_preservation,contact_classification}.py)
SZM_CAD_DOCUMENT_DIR="$scratch/exact-docs" SZM_REQUIRE_EXACT=1 "$EXACT" -B -m pytest -q -rs "${cad_files[@]}"
SZM_CAD_DOCUMENT_DIR="$scratch/mesh-docs" "$MESH" -B -m pytest -q -rs "${cad_files[@]}"
(cd webui && npm run test:catalog && npx tsc --noEmit && npm run build -- --outDir "$scratch/dashboard")
(cd webui/backend && npm test -- --runInBand)
(cd 'new ui' && npx tsc --noEmit && npm test && npm run build -- --outDir "$scratch/workshop")
(cd 'new ui' && SZM_CAD_TEST_PYTHON="$MESH" SZM_REQUIRE_MESH=1 bash ../scripts/with_cad_service.sh npm run test:e2e -- --retries=0)
```

Replay the native commands in the #191 report. Compare the 10 mm cube at 7.85 g/cm³ and 7850 kg/m³, the density change to 2700, missing density and the 422 negative control. Check that the live ZIP restores the SDF by digest without mesh bytes. Repeat the failed import and interrupted autosave from a clean browser profile and reopen in a separate process.

### Packaged dashboard and native checks

After building both web packages above, run the separate dashboard cases from the repository root. Use an unused local port and a disposable document directory. This session used system Chromium 156.0.8078.79 via a local Playwright launch option. The documented invocation uses the Playwright browser installed for the lockfile.

```bash
for py in "$MESH" "$EXACT"; do
  (
    export SZM_DASHBOARD_DIST="$scratch/dashboard" SZM_WORKSHOP3D_DIST="$scratch/workshop"
    export SZM_FORGE_DATA_DIR=$(mktemp -d) HOST=127.0.0.1 PORT=18331
    export SZM_DASHBOARD_URL=http://127.0.0.1:18331 CAD_SERVICE_URL=http://127.0.0.1:8010
    node webui/backend/server.js >"$scratch/dashboard-server.log" 2>&1 &
    pid=$!
    trap 'kill "$pid" 2>/dev/null || true' EXIT
    cd 'new ui'
    SZM_CAD_TEST_PYTHON="$py" bash ../scripts/with_cad_service.sh npm run test:e2e -- --reporter=list --retries=0 world-bounds.spec.ts
  )
done
g++ -std=c++20 -Wall -Wextra -I src src/Assembly/AssemblyGraph.cpp src/Data/SceneGraph.cpp src/Mechanical/{Library,Ports,Compatibility}.cpp tests/test_assembly_family_occurrence.cpp -o "$scratch/family"
"$scratch/family"
g++ -std=c++20 -I src -I "codes/code 7/src/3rdParty/json/single_include" src/Mechanical/{Ports,Compatibility,Json,Library}.cpp tests/test_mechanical_library.cpp -o "$scratch/mech"
"$scratch/mech"
cmake -S . -B "$scratch/native" -G Ninja -DSZM_BUILD_WEBUI=OFF -DBUILD_TESTING=ON
cmake --build "$scratch/native" --parallel 2 --target $(ctest -N --test-dir "$scratch/native" | awk '/Test *#/{print $NF}')
ctest --test-dir "$scratch/native" --output-on-failure
```

Use the repository's tracked EnTT checkout, X11 development files, GLM and Eigen. The local default native profile used Debian development headers in a user-local prefix, the system X11 library, the configured OpenCV fallback and CMake's pinned downloads. The full Linux desktop build runs separately in GitHub Actions. Neither is a device test.

### Optional cross-owner trial

This is a separate replay recipe. The new combined SHA was checked with merge-tree only against #234. Full research measurements below come from the earlier inputs and confer no credit on this revision. Use another clean disposable directory for the combined tree. Use the separate 46-package interpreter from #158. The research head advanced from `febc50c87879c2da950b908efec2d9b30ccaf668` during testing. The repeated capture and 26 library checks used the later pin in the table. The capture command checks every declared product input against Git. No registered research receipt or migration changes in this procedure.

```bash
tree=$(git merge-tree --write-tree "$product" "$arch")
test "$tree" = 159ce858e9fde55190020d854428d96f61fd3f6c
git worktree add --detach "$scratch/combined" "$product"
cd "$scratch/combined"
git merge --no-commit --no-ff "$arch"
test "$(git write-tree)" = "$tree"
git archive "$lib" docs/engineering/research | tar -xf -
"$RESEARCH" -IB docs/engineering/research/trials/environment.py --check
"$RESEARCH" -B -m unittest docs.engineering.research.knowledge.checks docs.engineering.research.trials.early.checks
"$RESEARCH" -B -m docs.engineering.research.trials.revalidate --capture "$tree" >"$scratch/capture.json"
for mode in exact mesh; do
  py=$EXACT
  if test "$mode" = mesh; then py=$MESH; fi
  export SZM_CAD_DOCUMENT_DIR="$scratch/combined-$mode"
  "$py" -B docs/engineering/research/trials/products/assembly.py --backend "$mode"
  "$py" -B -m pytest -q -rs tests/test_{measurement_integrity,assembly_integration_integrity,bom_integrity,result_validity,cad_service_contract,gear_sketch_integrity,part_contract,mate_reference_preservation,contact_classification,family_occurrence,cad_document_*,cad_mass_properties,cad_thread_contract,part_source_rights,asset_permissions}.py
done
"$EXACT" -B -m pytest -q ai_service/tests/test_plan04*.py ai_service/tests/test_telemetry_integrity.py tests/security/test_service_boundaries.py tests/core_engineering tests/test_step_two_pass.py
(cd 'new ui' && npm ci && npx tsc --noEmit && npm test -- src/offline/partContract src/offline/materialBinding src/offline/assetRefs src/offline/stepImport src/offline/mixedUnitBaseline src/store/ProjectContext.persistence src/offline/projectPersistence src/offline/familyOccurrence src/components/assets)
```

### Landing order and owners

1. **Completed on main.** #236 and #235 resolved [the receiver discrepancy](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8145539114). Compare dispatch.base_accepted, returns.carried, returns.require_batch and finish.candidate. Require the same verified report-only ancestry everywhere. Retain rejection of any product delta or unverified lineage. The authenticated #190 and #193 histories are now in the combined product. Recheck their receipts after maintenance adoption.
2. **A different maintainer** should replay #216 on the exact receiving revision, including C2 on 13.003. The integrator can then restamp, recheck, and request fresh review of the final head. Keep the PR in draft while blocked. Preserve #190 and #193 until accepted integration is verified.
3. **The delegated integrator** can land #216 with tested history intact only after approval and green checks. Recheck the product on main. Then refresh #234 against that exact main, repeat both kernels, solver checks, typed arrays, geometry fingerprints, occurrence material override and research replay. Obtain separate authorization for its landing. Do not activate migrations or dispatch a batch as part of this replay.
4. If #234 lands first, repeat the receiving merge in isolation before updating #216. In either order the shared STEP files must match exactly. The combined part contract must retain both geometry imports, material selection, all checked increments and the new recovery guard. Any changed input reopens verification.
