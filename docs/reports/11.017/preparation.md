# 11.017 replay preparation (blocked)

**Disposition:** blocked before product replay. This is a report-only checkpoint; no code, tests, fixtures, registry entries, or shared files were changed. The assigned plan is preview-only and has no working `product_sha`. Do not treat the local base or the plan's `approved_product_sha` as the issued execution product.

## Revisions and coordination state

- Control/base revision: `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`.
- `python3 -B scripts/plan.py --context 11.017` returned `product_sha: null`, `approved_product_sha: 999b7a9db195b078de492828cf5419fbb72f895f`, and the note: `PREVIEW ONLY. Finish execution batch 10B and publish its tested product, or supply the owner's working SHA with --base before editing.` The approved SHA was not substituted.
- `python3 -B scripts/returns.py board 11 --github` reports **0 published handoffs; next 10B**. The `10B.001` draft records `checks_passed: false`; its `10.018` row says the visual/inertial/collision behavior has not been independently replayed with a live simulator and remains `passed: false`.
- Input 10.018 is still an open draft PR, [#89](https://github.com/Enigmaticzain/szm_forge/pull/89), head `854bf6f26500b79cccfded01590e0abc2a7f9cb4`. Its body reports parser tests and a prior local fixture run, but that is upstream submission evidence, not an independent replay for this assignment or proof of the 10B handoff.
- The GitHub board lists no 11.017 return or PR at the time checked; parallel blocked returns exist for 11.004, 11.005, 11.006 and 11.008.

## Read-only fixture inventory

The owned input is already present at the inspected base:

- SDF: `tests/fixtures/sdf_scene/owned_offset_scene/model.sdf`, Git blob `1a5135ede34ab34844997785ebb1354ac925ea23`.
- Owned display mesh: `tests/fixtures/sdf_scene/owned_offset_scene/meshes/plate.stl`.
- Test entrypoint: `tests/test_sdf_scene.py` (read only; not run for this checkpoint).
- The SDF declares model yaw `1.5707963267948966` rad; `plate` local translation `(0.1, 0, 0)` m, a display mesh, a `0.2 × 0.1 × 0.01` m box collider, and declared mass `2.0` kg with a link-frame COM offset `z=0.005` m.
- `broken` declares the same valid display-mesh URI but a missing collider URI and diagonal inertia `(1, 1, 3)` kg·m². Its principal-moment triangle bound fails (`3 > 1 + 1`). `ghost` references a missing display mesh and has no inertial record.

**Expected values only, not replay observations:** applying the parent model's 90° yaw to the `plate` local +X displacement predicts world displacement `(0, 0.1, 0)` m = `100` mm in +Y. The fixture test also expects one valid `2.0` kg link mass, not mass inferred from either geometry role. Its negative assertions expect `missing_uri`, `invalid_inertia`, and `collision_unavailable`, with unavailable geometry remaining unavailable and absent mass remaining unknown. These values were read from the fixture and test assertions; this checkpoint did not execute the parser or independently measure them.

## Rights and reuse

The owned fixture identifies itself as authored in this repository; no provider model or external mesh payload was added or redistributed here. The task's pinned Playwright `page.ts` and `tracing.ts` references (Apache-2.0 per the plan) were not fetched or used because no browser trace was run. The 10.018 submission cites Three.js `Object3D.updateWorldMatrix` as an MIT-licensed transform-order reference; no Three.js source was copied or executed for this blocked checkpoint. The reuse ledger's Gazebo `gear_part/model.sdf` entry is link-only/reference data; it was not imported into the fixture or used to claim live Gazebo compatibility.

## Resume/replay sequence once unblocked

1. On clean current main, run `python3 -B scripts/plan.py --check && python3 -B scripts/plan.py --context 11.017 && python3 -B scripts/plan.py --prompt 11.017`; require a non-null `product_sha` and verify the issued commit and all required inputs before any replay. Keep the common issued product read-only.
2. Run `python3 -B -m pytest -q tests/test_sdf_scene.py` on that exact issued product. Preserve the full output and distinguish provider skips from failures. Confirm visual, collider, mass, COM, and inertia records separately for the owned mesh/primitive pair; exercise the missing-URI and invalid-inertia cases; compare the composed transform against `(0, 100, 0)` mm within the existing test tolerance; account for valid mass exactly once.
3. Have a separate reviewer repeat the transform and mass accounting. Do not claim a live Gazebo run unless Gazebo was actually run against the same fixture. Keep findings, diagnostics, commands, exit codes, and the exact product SHA in this report/return.
4. Update this same draft return and PR. Leave the assignment blocked until the issued product and mandatory independent replay evidence exist.
