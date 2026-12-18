# 8.001 checkpoint — baseline reproduction

**State: implementation started; acceptance remains open.**

## Assignment and source tree

- Job: 8.001, “Distinguish clearance, contact and interference”.
- Working branch: `arena/92fc5390-szm-forge`, starting at `1210168c92e41c690a2d3568bb72335bcbf074e5`.
- The plan dispatcher (`python3 -B scripts/plan.py --prompt 8.001`) issued product revision `86967f4b900bfefca1635a841a4810d6dd13e23f`. That commit was fetched and checked out in an isolated detached worktree at `/tmp/szm-8.001`; the worktree is not the active feature branch.
- The active branch now contains uncommitted implementation changes in the service, UI, and contract tests; this file records baseline evidence and ongoing work, not acceptance.

## Baseline path traced

The active service caller is `webui/src/components/CadWorkbench.tsx` → `POST /api/cad/assembly-clash` (and separately `/api/cad/interference`). The service implementation is `cad_service/main.py::assembly_clash_route` / `interference_route`.

`assembly_clash_route` expands an `AssemblySpec`, builds display meshes, applies each occurrence transform via `_item_placement`, prunes using expanded AABBs, then uses manifold3d boolean intersection volume and `min_gap`. It reports labels and array indices, but does not report stable occurrence IDs, source revision, transform, explicit touching state, or a caller-declared numerical tolerance. The single-pair endpoint also uses manifold3d and a hard-coded `1e-6 mm³` volume threshold. The UI presents positive overlap volume and a near-contact list, but cannot inspect the affected pair by stable occurrence identity. This is mesh/Manifold behavior, not the requested OCCT exact-shape refinement.

There is also a disconnected native C++ implementation in `src/Assembly/InterferenceCheck.cpp`: `RunStaticCheck` uses AABB pruning and boolean intersection, but a zero-volume common solid is discarded, so exact face contact is not classified. It is not the live web service path traced above.

## Reproduction attempt / failing control

Command attempted on the current product checkout:

```sh
python3 - <<'PY'
from cad_service.main import KERNEL, STEP_CAPABLE
print(KERNEL, STEP_CAPABLE)
PY
```

Observed failure: `ModuleNotFoundError: No module named 'fastapi'`. Consequently the service fixture and endpoints could not be exercised in this environment. The baseline source inspection establishes the missing classification/data behavior, but does not substitute for runtime evidence.

## Reuse decision

The source plan pins OCCT `BRepExtrema_DistShapeShape::Perform` (LGPL-2.1) and Bullet `btGjkPairDetector::getClosestPoints` (Bullet license). No source was copied. Bullet’s closest-point approach is suitable as a broad-phase/shortlist design reference, but its convex results cannot replace exact B-Rep classification; the current live path has no demonstrated Bullet runtime. The intended refinement is OCCT distance plus common-solid volume, with an explicit tolerance and representation in results. Before implementation, verify whether the product's installed OCP version exposes the required APIs and preserve its applicable OCCT notices. No graph connector is configured, so call-path exploration used direct source inspection and grep.

## Initial next step (completed below)

Provision the repository's supported test/runtime dependencies, then rerun a reproducible endpoint fixture against the issued product SHA. Include a translated block sweep at gap, exact face contact, and overlap on either side of the chosen tolerance; repeat with swapped pair order and assert stable IDs, transforms, revision, distance, volume, and classification. Also run the 8 mm cylinder / 9 mm hole clearance controls. Only then implement and verify the service-to-UI path. Resolve the saved-occurrence/revision data contract before claiming placement-aware persistent results. The two plan inputs (3.001, 4.001, 5.002) were not independently verified in this session and remain a gate.


## Follow-up implementation and measured results

Installed the exact pinned `cad_service/requirements.txt` into an isolated `/tmp/szm-cad-venv`; installed `httpx2` for the FastAPI TestClient (it is not a production dependency). Service import now works, but the installed OCP cannot load because this host lacks `libGL.so.1`; active backend is therefore `manifold` and the endpoint truthfully reports `triangulated_solid`.

Changed `cad_service/main.py`, `webui/src/components/CadWorkbench.tsx`, and `tests/test_cad_service_contract.py`. The assembly-clash route now accepts `tolerance_mm` and optional revision, includes occurrence IDs (caller ID or deterministic request-local fallback), transformed world matrices and revisions for each reported pair, splits results into intersecting/touching/separated states, preserves AABB pruning, and keeps old `clashes` / `near_contacts` response lists usable. Patterned occurrence IDs are suffixed by copy index. The UI displays a dedicated touching list and uses `clearance_mm`.

Command: `/tmp/szm-cad-venv/bin/python -m unittest tests.test_cad_service_contract -v` — 10 tests passed. Verified values: 10 mm blocks at x=10.5 give 0.5 mm clearance; x=10 gives 0 mm / touching; x=9.5 gives 50 mm³ intersection. For an annular 9 mm hole (inner radius 4.5) and 8 mm cylinder (radius 4), centered clearance is 0.5 mm (within 0.08 mm mesh tessellation tolerance); axis offset 1 mm classifies as intersecting. Swapped block input preserves overlap volume. Tolerance tests classify 0.005 mm gap as touching and 0.02 mm as separated for 0.01 mm tolerance. Results include the request revision, IDs, and 4x4 transforms.

Remaining limits after the latest follow-up: the route now has an OCCT exact B-Rep refinement path for supported specs when CadQuery/OCP is available; this host still cannot load OCP because `libGL.so.1` is absent, so that exact path could not be executed here. The route also accepts a saved `document_id` plus mandatory `expected_revision`, validates the current document revision, and uses that saved assembly spec and occurrence IDs. The UI still submits the live in-memory assembly spec, not a saved document reference. There is no explicit mate-rule filter. The pinned Bullet source is treated only as broad-phase design reference; no Bullet code/dependency was introduced. These remain open acceptance gaps, not completed claims.


### Latest follow-up verification

Added a conditional OCCT path: when CadQuery/OCP is active and all occurrence specs have exact builders, the route applies Rx/Ry/Rz then translation to B-Reps, obtains minimum distance with CadQuery shape distance, and computes common-solid volume with OCCT. Unsupported exact specs fall back as an entire check to meshes and the result representation identifies the fallback. Added the saved-document request form (`document_id`, mandatory `expected_revision`) and stale-revision rejection. `python -m unittest tests.test_cad_service_contract -v` — 11 passed in a fresh minimal test environment. This run exercises the mesh path only; exact B-Rep remains unverified due to missing system `libGL.so.1`.

## Completion pass for the requested workflow

The UI now sends `document_id` and `expected_revision` when the loaded assembly still matches its saved spec; saving an assembly assigns UUID occurrence IDs where absent, so saved pair identities survive reopen. Unsaved/changed assemblies continue through the explicit-spec API. An optional `mate_rules` list identifies two occurrence IDs for an intended touching pair: only that touching pair is listed under `mate_exclusions`; intersecting volume remains an interference even when a mate rule exists. Unknown IDs and self-pairing rules are rejected. The UI labels excluded touching pairs as intentional mates.

Latest commands:

- `/tmp/szm-test-env/bin/python -m unittest tests.test_cad_service_contract -v` — 12 passed.
- `/tmp/szm-test-env/bin/python -m py_compile cad_service/main.py tests/test_cad_service_contract.py` — passed.
- `npm ci --ignore-scripts --no-audit --no-fund && npm run build` in `webui/` — build passed; generated `webui/dist/index.html` was restored and is not part of the patch.
- `git diff --check` — passed.

The native C++ `InterferenceCheck.cpp` remains a disconnected mesh/boolean implementation and was not changed: it has no exact OCCT shape owner, persistent document revision, or proven live caller in the web route. The integrated product path is `CadWorkbench` → assembly-clash endpoint → saved `DocumentStore` or explicit assembly spec. The OCCT path remains conditional and unexecuted because this host lacks `libGL.so.1`. Bullet's pinned closest-point source was inspected as a design reference but not linked/copied; the actual broad phase is the existing placement-aware AABB prune. Consequently do not treat OCCT runtime, C++ native parity, Bullet integration, or independent review as qualified. No acceptance record has been edited.
