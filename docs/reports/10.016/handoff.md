# 10.016 · OpenUSD hierarchy import handoff

**Status:** implementation candidate; independent review and production route registration remain pending. This report is not a self-approval.

## Base recovery / the previous blocker

- Issued branch began at `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`. It had neither `ai_service/assets/usd_scene.py` nor `tests/test_usd_scene.py`; the plan's supplied `999b7a9db195b078de492828cf5419fbb72f895f` also lacked these paths.
- The one Set 9 return found was [PR #87](https://github.com/Enigmaticzain/szm_forge/pull/87), at `5b1f7992c0324054ddebbedf292a5506ab6217ec`. It was open and awaiting independent review; it was not treated as approved.
- To unblock **this task only**, I carried its product commit `e8295b09536359d1bafb0557c05da4d0f2a19005` and its handoff commit `5b1f7992c0324054ddebbedf292a5506ab6217ec` onto the current main base, yielding the task-local Set 9 working base `8fe8c6935dee50f18ac9b5705ed90edb3ef61474`. These are recorded as commits `10b6141ed` and `8fe8c6935dee` on this branch. The return was compared before reuse: the PR changes 11 paths, and `1f637b3` changes 85 paths relative to its cited base `1210168c9`; **there are no overlapping changed paths**. The Set 9 Python, UI, typecheck and dashboard build checks were replayed on this combined tree.
- Reissued the prompt with `python3 -B scripts/plan.py --prompt 10.016 --base 8fe8c6935dee50f18ac9b5705ed90edb3ef61474`. The plan correctly identifies that working SHA while retaining approved product `999b7a9d`; this derived base grants no new approval. The public main branch and PR #87 remain unchanged. Do not infer that Set 9 is accepted or merged from this task-local replay.

This resolves the missing-input blocker for this 10.016 working branch, not for every Set 10 job. A later worker should use the published task-local base only after checking its own prerequisites and coordinating with the Set 9 owner. The open PR #87 still needs an independent owner review.

## Reproduction and implementation

**Tested code head:** `05f77118fe6a9d85ce7cc5a2c9f05faa7c5184df`
**Task base:** `8fe8c6935dee50f18ac9b5705ed90edb3ef61474`
**Changed code/test paths:**

- `ai_service/assets/__init__.py`
- `ai_service/assets/usd_scene.py`
- `tests/test_usd_scene.py`
- `tests/fixtures/usd_scene/`

The previous baseline had no importer or reserved test. The closest active service path is `ai_service/main.py` → `routes.engine_routes.register_engine_routes()` → `POST /api/import/step`. There is no registered USD import route. The new module returns a read-only `ProviderResult`; it does not mutate project state. `tests/test_usd_scene.py` exercises the call through an isolated FastAPI overlay, including path confinement. The exact proposed registration for the shared `ai_service/routes/engine_routes.py` is in [`engine_routes.integration.patch`](engine_routes.integration.patch); `git apply --check` passes. Applying this patch to the production router is outside this task's declared scope and remains an integration action for the integrator.

OpenUSD handling in the adapter:

- Reject non-local asset identifiers. Preflight root and referenced layer files against an exact local dependency allow-list before composing. Open with `Usd.Stage.LoadNone`; payloads stay unloaded by default. When explicitly requested, load a payload only if its layer is present in the allow-list.
- Require authored `metersPerUnit` metadata before calling `UsdGeom.GetStageMetersPerUnit`; do not mistake OpenUSD's fallback for authored scale. Missing units return `review_required`; missing layers return `incomplete` and the authored unresolved identifier.
- Convert Y-up source coordinates to Forge's right-handed Z-up frame; retain source scale/up/hand metadata. Convert local-to-parent translations and geometry bounds to metres exactly once. Use `UsdGeom.Xformable.GetLocalTransformation` for hierarchy transforms and `UsdGeom.BBoxCache.ComputeWorldBound(...).ComputeAlignedRange()` for world-aligned geometry bounds.
- Preserve source-authored prototype references as stable chains, use deterministic UUID5 IDs from package ID plus occurrence path, and keep visible and collision geometry as separate records. Reject reflected, singular, perspective or sheared transforms visibly instead of silently flattening them.
- Keep rights and dependency permissions explicit. Unknown rights do not enable preview/collision. Mass, inertia, joints, dynamics and manufacture remain unknown/ineligible; no engineering properties are invented.

## Numerical proof and controls

Two owned USDA stages, `engineering_scale_y_up.usda` and `engineering_scale_z_up_cm.usda`, independently describe the same nested-instanced 100 mm box. One declares 1 metre/unit and Y-up; the other 0.01 metre/unit and Z-up. They include a 90-degree placement rotation, a visible mesh and a guide-purpose collider. `provider_result.json` is a separately authored analytic reference, not a generated adapter result.

| Measurement in Forge frame | Reference | Actual on both stages | Tolerance |
|---|---:|---:|---:|
| Occurrence local translation | `[0.1, 0, 0.02] m` | `[0.1, 0, 0.02] m` | `0.00001 m` |
| Occurrence quaternion XYZW | `[0, 0, 0.70710678, 0.70710678]` | matches | `0.00001` |
| Visible world bounds | min `[0.15, -0.05, -0.05] m`; max `[0.45, 0.05, 0.15] m` | matches | `0.00001 m` = 0.01 mm |
| Collision world bounds | min `[0.25, -0.05, 0] m`; max `[0.35, 0.05, 0.1] m` | matches | `0.00001 m` = 0.01 mm |
| Prototype chain | `/Prototypes/Box` → `/Prototypes/Leaf` | preserved | exact |

Controls: the missing-scale fixture returns `review_required` even though OpenUSD itself supplies a 0.01 fallback; the missing-layer fixture returns `incomplete` with `./not_shipped.usda`; an HTTPS reference is refused without resolver access; an unlisted payload is refused, while an explicitly allow-listed payload loads. The missing-layer source hash is unchanged after rejection. A missing Python OpenUSD runtime returns a visible `unavailable` result. No state is written by the provider.

## Source, reuse and licensing decision

The linked source blobs were fetched by GitHub blob ID and their Git blob hashes matched `docs/engineering/REUSE.md`:

- OpenUSD `UsdGeomBBoxCache::ComputeWorldBound`, pinned commit `002504b4341baec8941d6dd83f6e3c9804f7ed28`, blob `599f21502c883cbbefbe6922dd64ec6c787df6ee`.
- OpenUSD `UsdGeomGetStageMetersPerUnit`, same commit, blob `43d0e76911fec8e05f11f50c1b39dd3bbdf6c9b9`.
- USD Mini Car Kit root layer `4wdFullAsset.usda`, pinned commit `091bb5c6f8eb665ad4cf9d6c10025cecc07eda88`, blob `9f4a0d7535a70c8ee6f90bf62af42adb452dd3a0`. Its header declares `metersPerUnit = 1`, `upAxis = "Y"`, a default prim and nested relative layer references/transforms. Only this small text layer was inspected; no vehicle payload or third-party asset was committed.

I used the documented APIs/behavior rather than copying OpenUSD source. The pinned OpenUSD license was reviewed (Tomorrow Open Source Technology License 1.0, including its trademark-section difference from Apache-2.0); no OpenUSD code, license text or sample payload is redistributed here. The project already lists `usd-core>=24.8,<27` in `ai_service/requirements/base.txt`; this work adds no dependency. Tests used `usd-core 24.11`. The upstream sample asset's Apache-2.0 notice was checked; no sample asset data was copied.

Behavior rejected: OpenUSD's silent missing-unit fallback and default payload loading. The earlier advice in an isolated worker branch is not treated as authority; the current-main path comparison above is the basis for the Set 9 port.

## Skill action

- **szm-feature-reconstruction:** traced the active engine-router registration and nearest file import action, checked the exact test/fixture baseline, verified the pinned source blobs and rights, then implemented the smallest provider module plus an isolated HTTP overlay rather than mutating the shared router. The overlay demonstrates the expected request/response path; the production route patch remains pending integration.
- **anatomy-mechanical-visualization:** applied its coordinate/scale comparison to the composed source geometry and its output bounds. No viewport rendering or physical visualization was performed; visual approval remains unverified.

## Replay commands and results

Environment: Python 3.11.2; isolated ignored `.venv`; `usd-core 24.11`, `pytest 8.4.2`, FastAPI 0.104.0, HTTPX 0.27.0. `usd-core` was already an application requirement; dependencies were installed only in the ignored local environment. Set 9 test environment also used its declared NumPy/Shapely/trimesh/manifold/SciPy/networkx/ezdxf packages. No dependency files changed.

```sh
.venv/bin/python -B -m pytest -q tests/test_usd_scene.py
# 8 passed, 0 skipped

.venv/bin/python -B -m pytest -q tests/test_usd_scene.py tests/test_cad_drawing_9001.py
# 13 passed, 0 skipped; 7 dependency deprecation warnings (HTTPX and Shapely)

.venv/bin/ruff check ai_service/assets tests/test_usd_scene.py
# passed

.venv/bin/python -m compileall -q ai_service/assets tests/test_usd_scene.py
# passed

git apply --check docs/reports/10.016/engine_routes.integration.patch
# passed; patch not applied to the shared production router

cd 'new ui' && ./node_modules/.bin/tsc --noEmit
# passed
npm --prefix 'new ui' test
# 144 passed across 22 files; jsdom Canvas warnings, no test failures
cd 'new ui' && npm run build
# passed; Vite reported existing unresolved /grid-pattern.svg and browser-externalized path/crypto warnings
npm --prefix webui run build
# passed
python3 -B scripts/plan.py --check
# 231 jobs verified
```

The combined Set 9 replay on the derived working base passed `tests/test_cad_drawing_9001.py` (5 passed), the full `new ui` suite (144 passed), TypeScript, and `webui` production build. An initial attempt exposed missing local test dependencies (SciPy, then NetworkX); after installing the versions already named in the project requirements, the suite passed. This records an environment setup gap, not a source-code failure.

## Remaining work / exact integration

1. Independently review the Set 9 base and 10.016 evidence. PR #87 remains open; this branch does not accept or merge it.
2. Integrate `docs/reports/10.016/engine_routes.integration.patch` into `ai_service/routes/engine_routes.py` on the authorized combined product, then replay the actual `ai_service.main:app` endpoint `POST /api/import/usd` with the two USDA stages and negative controls. Do not expose arbitrary local paths: retain `_resolve_safe_path`, the dependency allow-list and bounded input checks.
3. Re-run `python3 -B -m pytest -q tests/test_usd_scene.py tests/test_cad_drawing_9001.py` on the combined SHA and independently compare the reference numbers above. Test the packaged service as well as the isolated route overlay.
4. No separate reviewer repeated this run. Full-service Python tests and installed-browser visualization were not run. The production router is not yet registered, geometry textures are not promoted as engineering geometry, and all unknown permissions/physical properties remain unavailable.
