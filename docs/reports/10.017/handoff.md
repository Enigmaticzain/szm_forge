# 10.017 · Jointed MuJoCo scene handoff

**Status:** Implemented on this active branch as a combined Set 9 + 10.017 candidate. The Set 9 owner submission is independently replayed here; this does **not** update its acceptance record or self-approve PR #87. An independent release reviewer is still required.

## Combined-base blocker resolved for this candidate

The earlier checkpoint correctly found no combined Set 9 handoff on `main`: PR #87 (`9.001`) was open and based on older main `1210168c92e41c690a2d3568bb72335bcbf074e5`. I resolved that missing-input issue on this task branch rather than consuming the owner branch in isolation:

- Current branch/base: `arena/308f7554-szm-forge`, branched from `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`.
- Combined Set 9 + 10.017 product/test head: `eaac015076bf15f11a5a76a3241eaf6ffb3a914f` (this report follows in a documentation-only commit).
- Set 9 owner return: PR #87 head `5b1f7992c0324054ddebbedf292a5506ab6217ec` (product commit `e8295b09536359d1bafb0557c05da4d0f2a19005`, then handoff report).
- Verified merge base: `1210168c92e41c690a2d3568bb72335bcbf074e5`.
- A clean merge-tree against the current branch found no conflicts. The full PR head (both product/tests and handoff) is incorporated into this branch; its changes were not cherry-picked from an isolated PR diff.
- Set 9 replay on the resulting tree: `13 passed` across `tests/test_cad_drawing_9001.py` and `tests/test_cad_service_contract.py`; Set 9 UI reader test `15 passed`; full `new ui` suite `144 passed`; TypeScript check passed; `webui` production build passed. The generated DXF fixture linetype descriptions were trimmed only to remove four trailing-space hygiene warnings; the independent DXF readback tests still pass.

This branch supplies the combined Set 9 candidate needed to continue 10.017. It remains a review candidate—not an approved/accepted product SHA—until the integrator/release reviewer reviews the GitHub PR and records the decision. Do not treat open PR #87 alone as the combined handoff; use the combined revision from this report once it is published.

## Revisions and scope

- Starting SHA: `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`.
- Combined head: see the PR head containing this report; record the full SHA in this section when published.
- 10.017 product scope: `ai_service/assets/mjcf.py`, `tests/test_mjcf_scene.py`, `tests/fixtures/mjcf_scene/`.
- Additional permitted report scope: this directory.
- Set 9 prerequisite paths are included as the prerequisite's combined product/tests/report, not as a replacement of the current main tree.

## Baseline, reproduction and result

At the starting SHA all 10.017 scope targets were absent, there was no active MJCF caller, and the system Python did not have pytest or MuJoCo. The exact requested command initially stopped at `/usr/bin/python3: No module named pytest`; `import mujoco` raised `ModuleNotFoundError`. I installed the test-only dependencies in `/tmp/szm-forge-10.017-env` (outside Git), including MuJoCo 4.2.0. No new runtime dependency was added to project requirements. To recreate the Python replay environment:

```sh
python3 -m venv /tmp/szm-forge-10.017-env
/tmp/szm-forge-10.017-env/bin/python -m pip install fastapi==0.165.2 uvicorn==0.55.0 manifold3d==3.5.5 trimesh==5.2.2 numpy==2.4.6 shapely==2.2.0 ezdxf==1.4.5 scipy==1.17.1 networkx==3.6.1 httpx pytest mujoco==4.2.0
```

Replay from the repository root with that environment:

```sh
PATH=/tmp/szm-forge-10.017-env/bin:$PATH python3 -B -m pytest -q tests/test_mjcf_scene.py
PATH=/tmp/szm-forge-10.017-env/bin:$PATH python3 -B -m pytest -q tests/
```

Results: `9 passed` for the reserved 10.017 tests; `26 passed` for the surrounding Python suite; zero skips. The new negative cases reject out-of-root includes, missing local assets and joint-limit violations. A rejected joint update uses a fresh `MjData` and leaves the prior result unchanged.

The owned fixture's engine-measured tip:

| Joint position | MuJoCo site result (m) | Result (mm) | Expected |
|---|---:|---:|---:|
| `shoulder = 0 rad` | `[0.1, 0, 0]` | `[100, 0, 0]` | `[100, 0, 0]` |
| `shoulder = π/2 rad` | `[2.2204460492503132e-17, 0.1, 0]` | `[2.220446049250313e-14, 100, 0]` | `[0, 100, 0]` |

The largest coordinate error is about `2.22e-14 mm`, well below the required `0.01 mm`. An `elbow = 1.01 rad` request is rejected against the compiled `[-1, 1] rad` limit. The inherited `shoulder` default class resolves to `[-π/2, π/2] rad` in MuJoCo. The explicit link inertial remains `1.0 kg` with the visual/collision geoms present; those geoms are not counted a second time. Bodies without an authored `<inertial>` report `unknown` with null mass/inertia, not a guessed value.

## Implementation and caller path

`read_mjcf_scene(source, approved_root=..., joint_positions=..., rights=..., dependency_rights=...)` in `ai_service/assets/mjcf.py` is the scoped entry point. It is deliberately a local-file adapter, not a network provider or an endpoint. No existing active asset-catalogue registration/caller exists in this base. The later asset integration owner should register this entry point in the common adapter registry (planned 11.002), supplying the bounded approved root and independently resolved per-file rights. A suggested call is:

```python
record = read_mjcf_scene(
    local_model_path,
    approved_root=approved_asset_root,
    joint_positions={"joint_name": radians},
    rights={"view": "allowed", "redistribute": "unknown"},
    dependency_rights={"meshes/link.stl": {"view": "allowed", "redistribute": "unknown"}},
)
```

No registration diff is needed in a shared file because the current checkout has no registered adapter hook to edit. This lack of a caller remains an integration limitation; this is not a claim that MJCF is available from the Forge UI today.

The adapter uses MuJoCo's compiled model and `mj_forward` for body/site/geom frames, defaults, hinge limits and inertial frames. Output IDs use named body paths; translations are metres, hinge coordinates are radians and slide coordinates are metres. Output rotations use xyzw (scalar last). Visual geometry lists all declared geoms; collision geometry is a separate, potentially overlapping subset selected by nonzero `contype` or `conaffinity`. Actuators are reported individually as `unsupported`; no dynamics capability is asserted. Each source/dependency is hashed, file references are confined to `approved_root`, and unresolved rights withhold preview/collision eligibility. The adapter does not infer the world up axis; MJCF does not declare one.

## Independent provider result and reuse decision

The separate provider result is [`provider-result.json`](provider-result.json). It is a compact record and dependency digest manifest, not a mesh/model payload.

- Provider/model: MuJoCo Menagerie [`franka_emika_panda`](https://github.com/google-deepmind/mujoco_menagerie/tree/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda), exact commit `c78175e250ba36b0c131b8886bdce64eb77bb22a`.
- Verified source: [`panda.xml`](https://github.com/google-deepmind/mujoco_menagerie/blob/c78175e250ba36b0c131b8886bdce64eb77bb22a/franka_emika_panda/panda.xml); `git hash-object` exactly matches ledger blob `9592be16b71b25b3591d4dc8aadc6343ede3b38b`; SHA-256 `c047a49f3c770ff2393e2a74f7e0fbd9d99080a305407254f8ff53ac053cde3b`.
- Verified model-specific `README.md` identifies Apache-2.0. The `LICENSE` was inspected at the same revision; its Git blob is `d9a10c0d8e868ebf8da0b3dc95bb0be634c34bfe`. Redistribution requires retaining/providing the license and notices. Rights for the model and each of 67 referenced files are recorded as allowed in the result; redistribution remains subject to those obligations.
- MuJoCo 4.2.0 compiled the Panda: 11 links, 9 joints, 81 declared geoms (58 contact-disabled and 23 contact-enabled), 8 actuators marked unsupported. `joint1` resolves as a z-axis hinge in radians with range `[-2.8973, 2.8973]`; `link1` authored mass is `4.970684 kg`. This verifies parsing/kinematics only, not robot accuracy, control behavior, or manufacturing suitability.
- Menagerie mesh files were read from a temporary sparse checkout and **no third-party payloads were added to Git**. The Bullet [`getHingeAngle`](https://github.com/Enigmaticzain/szm_forge/blob/86967f4b900bfefca1635a841a4810d6dd13e23f/codes/code%204/src/BulletDynamics/ConstraintSolver/btHingeConstraint.cpp#L317) pointer was reviewed as a comparison lead only; no Bullet code was copied or needed because MuJoCo itself is the kinematics reference.

Provider replay (temporary directory only; no assets enter the repository):

```sh
git init /tmp/mujoco-menagerie-provider
git -C /tmp/mujoco-menagerie-provider remote add origin https://github.com/google-deepmind/mujoco_menagerie.git
git -C /tmp/mujoco-menagerie-provider config core.sparseCheckout true
git -C /tmp/mujoco-menagerie-provider config index.sparse true
printf 'franka_emika_panda/\n' > /tmp/mujoco-menagerie-provider/.git/info/sparse-checkout
git -C /tmp/mujoco-menagerie-provider fetch --depth=1 --filter=blob:none origin c78175e250ba36b0c131b8886bdce64eb77bb22a
git -C /tmp/mujoco-menagerie-provider checkout --detach FETCH_HEAD
git -C /tmp/mujoco-menagerie-provider hash-object franka_emika_panda/panda.xml
```

After installing the test environment and running from the Forge root, this reproduces the provider parse (the package's pinned Apache-2.0 terms are the basis for the explicit rights input):

```sh
PATH=/tmp/szm-forge-10.017-env/bin:$PATH python3 - <<'PY'
from pathlib import Path
from ai_service.assets.mjcf import read_mjcf_scene
package = Path('/tmp/mujoco-menagerie-provider/franka_emika_panda')
allowed = {'view': 'allowed', 'redistribute': 'allowed'}
rights = {
    path.relative_to(package).as_posix(): allowed
    for path in (package / 'assets').iterdir() if path.is_file()
}
scene = read_mjcf_scene(package / 'panda.xml', approved_root=package,
                        rights=allowed, dependency_rights=rights)
assert next(j for j in scene['joints'] if j['name'] == 'joint1')['range']['max'] == 2.8973
print(len(scene['links']), len(scene['joints']), len(scene['visual_geometry']),
      len(scene['collision_geometry']), len(scene['actuators']['items']))
PY
```

The source ledger and planned citations were checked: MuJoCo Menagerie `joint1` and its per-model terms; Bullet `getHingeAngle` under the repository's zlib license. The `szm-feature-reconstruction` skill was applied by searching the active paths and verifying the caller was absent before adding the scoped adapter. The mechanical visualization skill was read; this adapter has no current view caller, so no UI/rendering changes are claimed.

## Test inventory

| Replay | Result |
|---|---:|
| `pytest -q tests/test_mjcf_scene.py` | 9 passed, 0 skipped |
| `pytest -q tests/` | 26 passed, 0 skipped |
| Set 9 CAD drawing + CAD contract Python tests | 13 passed, 0 skipped |
| Set 9 focused offline DXF reader test | 15 passed |
| Full `new ui` suite | 22 files, 144 passed |
| `new ui`: `npx tsc --noEmit` | passed |
| `webui`: `npm run build` | passed, 74 modules |
| `python3 -B scripts/plan.py --check` | 231 jobs verified |
| `python3 -m py_compile ai_service/assets/mjcf.py` | passed |
| `ruff check ai_service/assets/mjcf.py tests/test_mjcf_scene.py` | passed |
| `git diff --check` | clean after fixture-description cleanup |

Warnings observed: FastAPI/Starlette deprecation warning for `httpx` and five Shapely `resolution` deprecations in the Set 9 replay; JS full-suite emitted non-fatal jsdom canvas notices and OCCT's expected malformed-STEP diagnostic. No test skipped or failed in the final runs.

## Remaining work / reviewer handoff

1. A reviewer other than the Set 9 owner and this implementer must inspect the merged Set 9 + 10.017 candidate and its evidence. The release owner, not this task, records acceptance. This report does not change `agent_plans/record.json`.
2. Register the scoped adapter in the later common asset catalogue and exercise it from the actual provider workflow. This base has no caller/registry hook, so UI integration remains unverified.
3. Keep all unprovided rights `unknown`, unsupported actuators non-dynamic, and missing inertias unknown. No physical robot validation, manufacture, or exact CAD/B-Rep claim is made.
4. The first local test failures while developing were the invalid owned fixture's renamed top-level default class and a MuJoCo binding mismatch when converting geom matrices; the corrected nested class and NumPy-backed `mju_mat2Quat` path now pass the full suite.
