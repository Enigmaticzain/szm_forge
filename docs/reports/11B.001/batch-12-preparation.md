# Batch 12 readiness · what is already true when 11B.001 merges

[11B.001](README.md) · [Return](return.json) · [Laptop handoff](laptop-handoff.md) · [Plan](../../../agent_plans/README.md) · [Batch 12 briefs](../../../agent_plans/sets/12/)

Measured on the current PR head `3a53ae20fb09a62f84be1627462b892d2ad3a5ef` (product commit `074d4221d`), which is what batch 12 will inherit once 11B.001 merges.

## The gate, and why batch 12 cannot start yet

```
$ python3 -B scripts/plan.py --next            → 11.001   (batch 11 is still the current batch)
$ python3 -B scripts/plan.py --set 12          → "PREVIEW ONLY. Run --next to continue the current batch.
                                                  The 11B integrator issues the next working revision
                                                  through the normal reviewed PR."
$ python3 -B scripts/plan.py --context 12.001  → product_sha: null
$ python3 -B scripts/plan.py --context 12B.001 → product_sha: null
```

Batch 12 is five workers whose inputs are batch-11 returns (`12.001` lists all 24). The dispatch only issues them after the batch-11 integration return is **ready and merged**, because that merge commit is their working source. Nothing in this document changes that; it removes the discovery work from their first hour.

Dispatch after merge, from clean main:

```sh
git fetch --no-tags origin main && git merge --ff-only origin/main
python3 -B scripts/plan.py --check
python3 -B scripts/plan.py --next --live          # issues 12.001-12.005 at the merge commit
python3 -B scripts/plan.py --context 12.001       # must print a product_sha, not null
```

Set 12B is issued only after all five have returned or stopped (`plan.py --set 12B`).

## Worker-by-worker readiness

| ID | Title | Scope paths | State on this head | Baseline measured now |
|---|---|---|---|---|
| 12.001 | Reconcile the mechanical branches | `src/Assembly/AssemblyGraph.cpp`, `new ui/src/components/MechanicalWorkspace.tsx`, `tests/test_cad_service_contract.py` | all three exist (8.0 KB / 27.5 KB / contract suite) | contract suite 43 passed in the exact runtime, 39 passed + 4 skipped in a mesh-only runtime; `MechanicalWorkspace.test.tsx` 8 passed |
| 12.002 | Record redistribution rights for each part source | `cad_service/standard_parts.py`, `data/knowledge/standards.json`, `cad_service/main.py` | all three exist (115 KB / 935 B with `schemaVersion`+`entries` / 153 KB); `standard_parts.py` already mentions rights/licence in 3 places | `tests/test_cad_catalog_contract.py` 13 passed, 51 subtests |
| 12.003 | Recover and lock the real solver fixtures | `ai_service/solvers/registry.py`, `ai_service/external_engine_bridge.py`, `scripts/verify_plan04_physics.py` | all three exist (8.5 KB / 74 KB / 21 KB) | `ai_service/tests/test_cad_bridge*.py` 6 passed (exact runtime); `test_fea_solver_unavailable.py` + `test_calculix_fea_endpoint.py` 9 passed (mesh runtime) |
| 12.004 | Search, preview and insert an asset from the normal desktop | `new ui/src/components/assets/LibraryShelf.tsx`, `…/LibraryShelf.test.tsx`, `new ui/src/ModernApp.tsx`, `new ui/tests/e2e/asset-shelf.spec.ts` | `ModernApp.tsx` exists (48.7 KB); **`LibraryShelf.tsx`, `LibraryShelf.test.tsx` and the e2e spec must be created**. Sibling pattern to follow: `new ui/src/components/assets/GltfPreview.tsx` + `SurfaceSample.tsx` with their `.test.tsx`; e2e folder already holds 10 specs including `cad-units-usd.spec.ts` | `GltfPreview.test.tsx` 24 passed twice; full Workshop suite 484 passed / 1 skipped |
| 12.005 | Independently audit a package before allowing physics | `ai_service/assets/qualification.py`, `tests/test_asset_qualification.py` | both **must be created**; the closest existing machinery is `ai_service/assets/permissions.py` (rights evaluation + `dependency_tree_digest`, changed by this PR) and `ai_service/assets/registry.py` (staging receipts, added by 11.002) | `tests/test_asset_registry.py` 19 passed; `tests/test_asset_permissions.py` 22 passed |

## Things batch 12 must not re-learn the hard way

1. **`tests/test_cad_service_contract.py` was changed by 11B.001** (12.001's scope). The two 11.001 exact-kernel tests now carry the file's own `STEP_CAPABLE` skip guard. Keep them: without the guard a mesh-only runtime reports `503 Datum-referenced plates require the OpenCascade backend` and the file goes red. Expected counts: 43 passed in the exact runtime, 39 passed + 4 skipped in a mesh-only runtime.
2. **`ai_service/main.py` was changed by 11B.001** (12.002's scope). It now mounts the asset registry router. After editing it, re-run the registration probe rather than trusting the diff: `/api/assets/*` must stay at 6 routes and the app at 109 total (`evidence/service-registration.log`).
3. **`ai_service/assets/permissions.py` was changed by 11B.001** (12.005's neighbourhood). Cached approvals are bound to a `dependency_tree_digest`; a qualification module should reuse that digest instead of inventing a second one, and must fail closed when a nested dependency's bytes are unknown.
4. **`scripts/test_set_cycle.py` was changed by 11B.001.** It now tolerates ready returns in the tree and resumes a still-pending worker. Any plan-tool PR must keep `python3 -B -m unittest scripts.test_set_cycle` green with 12 ready returns present.
5. **Only four product paths changed in the whole batch-11 merge** (`ai_service/main.py`, `ai_service/assets/{permissions,__init__}.py`, `tests/test_cad_service_contract.py`, `scripts/test_set_cycle.py`). Everything else batch 12 touches is untouched since `6515c4fb`, so worker briefs written against that base still apply.

## Environment facts for the batch-12 prompts

| Need | State in this sandbox | Consequence |
|---|---|---|
| Exact OCCT kernel | `.venv-cad` + `.glstub` libGL stub, CadQuery 2.8.0 | CAD tests can run; no real GL |
| Mesh runtime + USD + MuJoCo | `.venv` (usd-core 26.11, MuJoCo 3.17) | asset/solver suites can run |
| cmake / Qt / C++ toolchain | **absent** | 12.001's `AssemblyGraph.cpp` change must be verified by the `Build C++ Engine` CI job, not locally |
| Playwright/Chromium | **absent, and the browser download host is outside this sandbox's egress list** | 12.004's `asset-shelf.spec.ts` and every browser row must be run on the laptop |
| Frozen Linux package | built by Full Build run 51720677573, artifact download blocked here | package rows move to the laptop (see handoff) |

## What I could not make ready

The six unrun 11B.001 rows (package identity/install/rollback, cold-warm budgets, 11.008/10.003/10.004/10.007 browser flows, 11.020 DOM proof, live NVIDIA/SimReady access) need a machine with the artifact and a browser. `docs/reports/11B.001/laptop-handoff.md` is the copy-paste prompt for that session; it ends by stamping the return and requesting independent review, which is the only step that unblocks batch 12.
