# Set 13 independent replay on PR #216

The [independent review](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8117475346) remains the decision on the earlier submission. This is a new draft for independent replay. The author has not signed it off.

## Identify the candidate

| Input | Revision | Use |
| --- | --- | --- |
| Issued 13B input | `0ce7052bbedc9631c40f22b3e83373360ef70af0` | Remains the integration base |
| Receiving main | `ff73ca64526cb29b796ae9584efe8f7393f80638` | Includes #227 and subsequent controls |
| Earlier #216 | `49626091ad992ff7d7ea64bb15790cba5416b7ab` | Preserved parent of the main merge |
| Failing tree | `c72d95a23408d1a5a88a657786d5130a939644f1` | Main plus the earlier #216 |
| Earlier permission and recovery repair | `f0cb4272b4c2e10eeb9d3a1442282790afc8f034` | Tree `f63b364b43281ee1b315b04a0af09f58fcf57a9b` |
| Plate fixture product | `2640a7074234a2143b89106f2df12637a23f9a79` | Tree `718d4458690aa38c6d4ad1cfc0f2a7b6b36669df` |
| #234 | `20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98` | Disposable combination only |
| Earlier repair plus #234 | `b8faa2b78096217c36764ab9aba6a8c8facde891` | Reproducible Git tree, no manual resolution |
| Plate fixture product plus #234 | `91cc3a6cc1ca880b9d4f7b3817cf519068044dcd` | Merge-tree check only |
| #158 | `801bf36b86515243906c2b69841bfa2b20013f2d` | Unmodified research files, disposable export only |
| #156 and #235 | `b624142bc6eb05c150ae5959508129865453cd45` and `7e08cd0c855d67b1e683a99923334b4b0b10ecdc` | Planning and ownership context only |

From a clean full-history checkout, fetch the current main and PR head. Use a detached checkout of the latter. Record the actual remote head and compare it again before recording a decision. Stop if the tested product changed.

```bash
set -eu
git fetch origin main arena/491067c5-szm-forge fix/core-integration-2027 research/engineering-intelligence
product=2640a7074234a2143b89106f2df12637a23f9a79
arch=20c50ff7546f9a5c2827d0c0a9fadb0d7f0a2d98
lib=801bf36b86515243906c2b69841bfa2b20013f2d
head=$(git rev-parse origin/arena/491067c5-szm-forge)
tested=$(git show "$head:docs/reports/13B.001/return.json" | python3 -c 'import sys,json; print(json.load(sys.stdin)["tested"])')
git merge-base --is-ancestor "$product" "$tested"
git merge-base --is-ancestor "$tested" "$head"
git diff --exit-code "$product" "$tested" -- . ':(exclude)docs/reports/13B.001/**'
git diff --exit-code "$tested" "$head" -- . ':(exclude)docs/reports/13B.001/return.json'
git diff --check origin/main..."$head"
git diff --exit-code origin/main "$head" -- docs/reports/13.001/{return,review}.json
test "$(git rev-parse "$head:docs/reports/13.001/return.json")" = 3fdca93a7daca4e00628875fb28e945aebc03fb6
git merge-tree --write-tree "$product" "$arch"
git merge-tree --write-tree origin/main "$head"
```

Inspect the receiving tree. If main has moved, rebuild and replay the receiving revision. Preserve tested ancestry. Do not reuse a review after any product change.

## Plate history and receipt checks

Use the actual head in a clean worktree. Compare the full selection on both runtimes. From the same repository, replay the baseline in a separate worktree at `c89d4d75de0dfed71af9950aab5ab4522a39ad76`. Its mesh plate file must first fail at HTTP 422 instead of 201. Confirm that the same input still refuses geometry validation on mesh after the fixture repair. Inspect all thirteen patches, the unchanged GET after each rejection and the missing extrusion chain. On exact, check STEP solids, both circular edges and independently fitted STL rims.

Verify the published #191 bytes and review, not just the parsed status. Recheck #190 and #193 by SHA and ownership receipt using the [worker handover](worker-recovery.md). The current main control replay reproduces the publication discrepancy. With #236 applied separately, the replay checks real worker bases, Git history and negative controls. Run `python3 -B -m unittest scripts.test_returns.ReceivingInputTests` there too. Neither a local trial nor an author replay supplies 13.003 C2. A different reviewer must replay the combined product from clean state, record actual values and units, the denial/substitution trace and reopening proof, and identify the exact reviewed head. A changed head needs another review.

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

Set `EXACT`, `MESH` and `RESEARCH` to absolute interpreter paths and `scratch` to a new temporary directory. Use CPython 3.12, Linux, the service requirements, optional adapter dependencies and separate CAD environments. The exact run used CadQuery 2.8.0 and OCP 7.9.3.1.1. The mesh environment used requirements-mesh-test.txt, pytest, networkx 3.2 and ezdxf. Use Pint 0.25.2 and CoolProp for the material reference. Networkx and ezdxf were required by additional drawing checks. Keep checkout-relative imports on PYTHONPATH. Install the locked dependencies in new ui, webui and webui/backend. Use local temporary storage for each run.

```bash
r=docs/reports/13B.001
export PYTHONPATH=.:ai_service OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m pytest -q tests/test_asset_bundle.py tests/test_asset_transfer.py
python3 -B -m pytest -q -rs tests/test_asset*.py tests/test_{supplier_index,usd_scene,sdf_scene,simready_manifest,mjcf_scene,family_occurrence,traceable_materials}.py tests/security
python3 -B "$r/replay_staged_transfer.py"
python3 -B "$r/replay_asset_overlay.py"
python3 -B "$r/replay_receiver.py"
"$EXACT" -B -m cad_service.capability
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

### Cross-owner trial

Use another clean disposable directory for the combined tree. Use the separate 46-package interpreter from #158. The research head advanced from `febc50c87879c2da950b908efec2d9b30ccaf668` during testing. The repeated capture and 26 library checks used the later pin in the table. The capture command checks every declared product input against Git. No registered research receipt or migration changes in this procedure.

```bash
tree=$(git merge-tree --write-tree "$product" "$arch")
test "$tree" = 91cc3a6cc1ca880b9d4f7b3817cf519068044dcd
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

1. **Codex 1 and the control maintainer** should resolve [the receiver discrepancy](https://github.com/Enigmaticzain/szm_forge/pull/216#issuecomment-8145539114). Compare dispatch.base_accepted, returns.carried, returns.require_batch and finish.candidate. Require the same verified report-only ancestry everywhere. Retain rejection of any product delta or unverified lineage. Establish the authenticated recovery path for #190 and #193. The current integration claim excludes concurrent worker claims.
2. **A different maintainer** should replay #216 on the exact receiving revision, including C2 on 13.003. Only the designated owners can complete the missing receipts. The integrator can then restamp, recheck, and request fresh review of the final head. Keep the PR in draft while blocked. Preserve #190 and #193 until accepted integration is verified.
3. **The delegated integrator** can land #216 with tested history intact only after approval and green checks. Recheck the product on main. Then refresh #234 against that exact main, repeat both kernels, solver checks, typed arrays, geometry fingerprints, occurrence material override and research replay. Obtain separate authorization for its landing. Do not activate migrations or dispatch a batch as part of this replay.
4. If #234 lands first, repeat the receiving merge in isolation before updating #216. In either order the shared STEP files must match exactly. The combined part contract must retain both geometry imports, material selection, all checked increments and the new recovery guard. Any changed input reopens verification.
