# 10.018 · Separate Gazebo visual, inertial and collision geometry

**Owner** Industrial model importer · **Base** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (main, Set 9 handoff tree carrying the published review, Set 10 repairs and machine lifecycle plan) · **Branch** `arena/eb1e5627-szm-forge` · **Implementation checkpoint** `651ed4180614785a925fe5f9bc5eb422500691f3` (product files) / `ea2c7dfaf796e15a1d12e98d43168bcc164578c2` (registration diff fix, overlay replay target) · **Head** the commit adding this report (branch tip; exact SHA recorded on the PR) · **Reviewer** unassigned — never self-approved.

## Scope

Reserved by the brief and nothing else was written on the branch:

- `ai_service/assets/sdf.py` — SDF scene adapter (new; `ai_service/assets/` is a namespace package, no `__init__.py` needed or added).
- `tests/test_sdf_scene.py` — reserved tests.
- `tests/fixtures/sdf_scene/` — one small owned fixture (`owned_offset_scene/model.sdf`, `owned_offset_scene/meshes/plate.stl`).
- `docs/reports/10.018/` — this evidence, the proposed registration diff, its overlay replay script and the separate provider result.

Shared files outside scope were **not** modified. The exact registration diff for the integrator is `docs/reports/10.018/registration.patch` (see “Exact integration steps”).

## Reproduction command

From the product root, with the project environment:

```sh
python3 -B -m pytest -q tests/test_sdf_scene.py
# separate provider run (payload fetched to a scratch dir, never committed):
SZM_SDF_PROVIDER_ROOT=/tmp/szm_provider python3 -B -m pytest -q tests/test_sdf_scene.py
# isolated overlay replay of the proposed registration hook:
sh docs/reports/10.018/overlay_replay.sh "$(git rev-parse HEAD)"
```

## Test counts (including skips)

| Run | Command | Result | Exit |
|---|---|---|---|
| Reserved suite, product root | `python3 -B -m pytest -q tests/test_sdf_scene.py` | **19 passed, 4 skipped** (provider checks skip without a provider payload) in 0.10 s | 0 |
| Reserved suite + provider payload | `SZM_SDF_PROVIDER_ROOT=/tmp/szm_provider python3 -B -m pytest -q tests/test_sdf_scene.py` | **23 passed** in 0.09 s | 0 |
| Surrounding Python suite | `python3 -B -m pytest -q tests/test_material_synthesis.py` | 1 passed | 0 |
| Surrounding Python suite | `python3 -B -m pytest -q tests/test_server.py` | 3 passed | 0 |
| Surrounding Python suite | `python3 -B -m pytest -q tests/test_cad_service_contract.py` | **not run — collection error** `ModuleNotFoundError: No module named 'fastapi'` (unavailable dependency in this worker environment; recorded, not suppressed) | 2 |
| Overlay replay (hook + reserved suite) | `sh docs/reports/10.018/overlay_replay.sh ea2c7dfaf…` | hook exercise ok; 19 passed, 4 skipped | 0 |
| Repository hygiene | `python3 -B scripts/repo_guard.py --base 1f637b3bc… --head HEAD --scope ai_service/assets/sdf.py --scope tests/test_sdf_scene.py --scope tests/fixtures/sdf_scene --scope docs/reports/10.018` | 7 changed paths, 0 findings | 0 |

`python3 -B -m pytest -q tests/` as a whole is blocked at collection by the missing `fastapi` dependency of `tests/test_cad_service_contract.py`; the per-file rows above record what actually ran.

## Before and after evidence

**Before (failing measurement on the base).** `python3 -B -c "import ai_service.assets.sdf"` on `1f637b3bc` → `ModuleNotFoundError: No module named 'ai_service.assets'`. The nearest working path is `ai_service/robotics_engine.py:parse_urdf_detailed` (URDF link masses via `urdfpy`, called from `ai_service/mechanical_endpoints.py:/api/mechanical/robot/urdf`): it reads masses and COMs from URDF only, has no SDF reader, no visual/collision separation and no bounded resolver. Nothing in `ai_service/` parses SDF.

**After (the three proofs, measured).**

1. **A 0.1 m local offset rotated 90° gives a 100 mm perpendicular shift.** Owned fixture: model pose `0 0 0 0 0 1.5707963267948966`, link `plate` pose `0.1 0 0 0 0 0`. The occurrence stores the local-to-parent translation `[0.1, 0, 0]` in metres (normalized exactly once at the scene boundary); `world_transforms` composes `parent_world × local` and returns `[6.1e-18, 0.1, 0]` m — `to_mm(0.1) = 100.0 mm` along **+Y**, perpendicular to the local +X offset (dot with X ≈ 0). The same composition order as Three.js `updateWorldMatrix` (`matrixWorld = parent.matrixWorld × matrix`). SDF pose-element semantics (translation lives in the parent frame and is not rotated by its own rotation) are pinned separately.
2. **An owned mesh with a primitive collider uses its mass only once.** Link `plate` carries an owned display mesh (`plate.stl`, resolved, SHA-256 recorded) **and** a primitive box collider `0.2 × 0.1 × 0.01 m` as separate fields, plus one declared inertial of 2.0 kg. The dynamics-eligible mass of the scene sums to exactly **2.0 kg** — the declared mass once — and every mass record has source `declared` or `missing`; no mass is ever derived from a display mesh or a collider.
3. **A missing URI and invalid inertia produce explicit diagnostics.** Link `broken` declares a resolved display mesh, a collision mesh URI that does not exist and an inertia `ixx=1, iyy=1, izz=3`. The record carries error diagnostics `missing_uri` (names `missing_collider.stl` and `missing_visual.stl`), `invalid_inertia` (names the violated triangle inequality `ixx + iyy < izz`) and `collision_unavailable` stating the **display mesh is NOT substituted** as collider; the collider entry stays `status: unavailable` with no resolved payload and no digest, and scene `eligible.dynamics` is false. Link `ghost` (missing display mesh, no inertial) keeps `mass_kg` at `status: unknown, value: null` — missing properties remain unknown.

Additional reserved checks: exchange-shape keys and real SHA-256 of fixture bytes; stable occurrence paths/prototypes across loads; JSON round-trip re-verified in a **fresh interpreter** (reopens the persisted record and re-derives the 100 mm shift); resolver rejections of `model://` escapes, absolute paths, `http/https/file/fuel` schemes and sources outside the allowlisted root; non-uniform mesh scale rejected explicitly while uniform `0.25` scale is preserved; cross-package dependencies recorded with their own path, digest and permission record.

**Failing control / rejected input (acceptance check 2).** Malformed XML (`b"<sdf"`) and an unsupported root (`<world>`) raise `ValueError` and never return a partial record; the previously loaded record compares equal afterwards (no corruption of prior work). The rejected-input cases above exercise the bounded resolver. “Reopen in another process” is demonstrated by `ReopenInAnotherProcessTests` (fresh `python -B` subprocess loads the persisted JSON and repeats the measurement). An unavailable dependency stays visible in the verdict: the `model://arm_part/materials/…` references resolve to `status: unavailable` entries with `unresolved_dependency` diagnostics in both the owned manifest case and the provider result.

## Source decision (reuse proof)

| Source | Revision / blob verified | Symbol and call site | Terms | Used as | Rejected behavior |
|---|---|---|---|---|---|
| Gazebo models `gear_part/model.sdf` | repo `8163eb4b5e7e21985c6591d1c0bfb56468c0093f`; file blob `8aa17e131a2197331685f8183efd3e7e8f1bff74`, verified with `git hash-object` on the fetched bytes against [REUSE.md](../../engineering/REUSE.md#asset-discovery-and-physical-models) | `<collision name="collision">` primitive-cylinder tag (line 18) — the visual/inertial/collision separation pattern reproduced by `ai_service/assets/sdf.py:_parse_geometry` / `_parse_inertial` | CC BY 3.0 (Copyright 2012 Nathan Koenig); nested mesh attribution unconfirmed → `rights.redistribute: unknown`, `eligible.redistribution: false` | Inspected **as provider data** and parsed by the adapter; no code copied; no payload committed | Using the model.sdf/mesh as a repo fixture; treating material scripts as licensed payload; deriving gear tooth parameters; substituting the display mesh for the collider |
| Three.js `Object3D.updateWorldMatrix` | repo copy `codes/three.js-dev` at `86967f4b…` path, blob `6499505ac5e579540ed9f814ccaba75851b0fb4a` | L1212 `matrixWorld.multiplyMatrices(parent.matrixWorld, this.matrix)` — referenced at `world_transforms` → `compose_pose` in `ai_service/assets/sdf.py` | MIT (`codes/three.js-dev/LICENSE`) | Independent behavioral reference for `world = parent_world × local`; math implemented from the specification | Copying matrix/quaternion source; adopting `matrixAutoUpdate` statefulness |

The provider payload was fetched only into a scratch directory (`/tmp/szm_provider`) and hashed: `model.sdf` SHA-256 `bfa166af8cffca79979bef986d7cb66a093f9dcb9acac5f9efff70a7676d449f`, `meshes/gear.dae` (26,020 B, blob `838c79fee911f551e4a740762b4a6f3b06110576`) SHA-256 `6b0078df2072ea6f83c7ca391c1a85dc4375bcf00dca7932b9e2da4b52eacc3e`. The parsed **result** (no payload) is submitted separately as [`provider_result.json`](provider_result.json).

## Skill action

- **szm-feature-reconstruction** — traced the running path (`ai_service/robotics_engine.py:parse_urdf_detailed`, `ai_service/mechanical_endpoints.py:/api/mechanical/robot/urdf`) and captured the failing probe before editing; fetched only the pinned provider files and verified each git blob against the REUSE.md ledger; chose “terms unclear / independent implementation from documented behavior” for the SDF semantics (pose order, `model://` resolution, inertia validity) with owned fixtures and an input/output table in the tests; kept third-party payloads out of Git; returned fixture, commands and expected-vs-observed values in this report.
- **anatomy-mechanical-visualization** — applied its geometry-audit rule that gear mechanics (module, pitch radius = 2·radius/teeth) may only be claimed with independently witnessed tooth parameters. `gear_part` is therefore carried as a **scene reference only**: `eligible.manufacture` is false and no `teeth`/`module`/`pitch_radius` fields exist in the record (asserted in `test_gear_stays_a_scene_reference_without_invented_parameters`). Its isometric viewer is out of this backend scope; no viewer code touched.

## Provider result (separate submission)

`docs/reports/10.018/provider_result.json` — normalized record for the pinned `gear_part` scene. Measured values: link `/gear_part/link`, display mesh `model://gear_part/meshes/gear.dae` resolved at uniform scale `0.25`, collider `primitive_cylinder` r = 0.0392125 m, length = 0.012 m (both from the declared collision tag, not the mesh), declared mass **0.5 kg used once**, COM `[0, 0, 0.005875]` m from the inertial pose, inertia `ixx = iyy = 0.00019820251`, `izz = 0.00038440503` kg·m². The declared tensor is witnessed to the **collision cylinder** (solid-cylinder formulas agree to < 1e-9: `izz = ½mr²`, `ixx = m/12·(3r² + h²)`), not to the display mesh — the separation claim in one number. Eligibility: preview true, collision true, dynamics true, manufacture **false** (tooth parameters unwitnessed), redistribution **false** (rights `redistribute: unknown`). The two `model://arm_part/materials/…` references stay visible as `unresolved_dependency` entries with per-dependency `unknown` rights. CC BY 3.0 attribution (Copyright 2012 Nathan Koenig) is recorded in `attribution`.

## Isolated overlay hook exercise

`docs/reports/10.018/registration.patch` adds the shared registration file `ai_service/assets/registry.py` (proposed owner 11.002). `docs/reports/10.018/overlay_replay.sh` checks out the exact head into a throwaway worktree, applies that diff there (never on this branch) and dispatches a scene load **through the registered entrypoint**:

```text
registered hook ok: owned_offset_scene {'preview': True, 'collision': True, 'dynamics': False, 'manufacture': False, 'redistribution': True}
unknown adapter rejected: no registered adapter for 'nope'; known: ['gazebo_sdf']
19 passed, 4 skipped
```

## Remaining defects and limits

- SDF surface is deliberately bounded: `<include>`, nested models, `<world>`, `pose relative_to` frames and plane/heightmap geometry are unsupported (explicit `unsupported_*` diagnostics or `ValueError` rejection), never guessed.
- Redistribution for gear_part stays `unknown` until the nested mesh attribution is witnessed; commercial/training use of provider payloads is unreviewed and cannot proceed from `unknown`.
- The normal product user action (menu/assistant import) requires the registration of 11.002 and the insertion demo of 12.004; this return exercises the hook through the adapter entrypoint and the proposed registry in overlay only.
- `tests/test_cad_service_contract.py` and the FastAPI route layer could not run in this worker environment (`fastapi` missing); rerun in the project environment during the combined replay.
- No physics claim: the inertia-consistency witness shows internal agreement of the declared tensor with the declared primitive, not ground-truth dynamics.

## Exact integration steps

1. Merge the scoped files from the branch tip: `ai_service/assets/sdf.py`, `tests/test_sdf_scene.py`, `tests/fixtures/sdf_scene/**`, `docs/reports/10.018/**`. No other file changes are proposed on the branch.
2. (Owner 11.002) Apply `docs/reports/10.018/registration.patch` when the adapter registry lands, alongside the other Set 10 providers; `ADAPTERS["gazebo_sdf"] = sdf.load_scene` is the complete hook for this job. Keep `CAPABILITIES["gazebo_sdf"]["manufacture"] = False`.
3. Replay from the product root: `python3 -B -m pytest -q tests/test_sdf_scene.py` (expect 19 passed, 4 skipped). For the provider legs, fetch `gear_part/` from `osrf/gazebo_models` at `8163eb4b5e7e21985c6591d1c0bfb56468c0093f` into a reviewed read-only root and run with `SZM_SDF_PROVIDER_ROOT` set (expect 23 passed). Verify `git hash-object model.sdf` = `8aa17e131a2197331685f8183efd3e7e8f1bff74` before trusting the provider leg.
4. Never commit provider payloads; the exchange record, diagnostics and per-use rights are the deliverable.

## Resource costs

pytest runs ≤ 0.1 s per suite; overlay worktree checkout ~30 s (repository size, not the job). Provider fetch: 1,342 B + 26,020 B into `/tmp` only. No training, paid APIs or large downloads.

## Addendum · 2026-12-18 — re-verified on the Set 9 combined handoff (issue #91 resolution)

The blocker in [issue #91](https://github.com/Enigmaticzain/szm_forge/issues/91) (Set 9 combined handoff unavailable) was resolved after this job's return: the handoff is published as combined SHA `25379344472159be142972e98e4043b49e1a0f4d` on branch `set-9-combined-handoff` (drawing `5b1f7992c` independently reviewed and merged into the integrated product `6c89ea7b9`; evidence `docs/reports/9.001/combined_handoff.md` on that branch). Per the brief's “start from the owner's single Set 9 handoff”, this 10.018 return was then replayed against that combined tree:

- `git merge origin/arena/eb1e5627-szm-forge` onto `253793444` (merge-base `1210168c9`): **clean merge, zero conflicts** — the scope is purely additive (`ai_service/assets/sdf.py`, `tests/test_sdf_scene.py`, `tests/fixtures/sdf_scene/**`, `docs/reports/10.018/**`).
- `python3 -B -m pytest -q tests/test_sdf_scene.py` on the merged tree: **19 passed, 4 skipped** (provider payload not present in that environment; the provider leg remains as recorded above).

No change to the adapter, tests or fixtures was needed. The registration proposal in `registration.patch` is unchanged and remains for 11.002.
