# 11.017 · Replay Gazebo visual, collider and inertial geometry — evidence

**Disposition:** worker replay complete, parser-only. Independent reviewer
replay (acceptance check 1) is still required before this can be marked
`ready` or merged; see `return.json` row `[C2]`. No live Gazebo run was
performed or is claimed (check 2 satisfied by explicit non-claim).

This supersedes the blocked checkpoint in PR #129
(head `e681d18880ff6fb9199870666a0c3775b39a1c77`, branch
`arena/1b21f171-szm-forge`, `docs/reports/11.017/preparation.md` there).
That checkpoint stopped because its checkout reported
`product_sha: null`. After fetching full history
(`git fetch --unshallow --no-tags origin main`) the issued context is
non-null, so the replay it prepared was executed here. Its static fixture
inventory was verified and is reused below; its unrun checks are now run
except the separate-reviewer and live-Gazebo items, which remain open.

## Exact revisions (identities kept distinct)

| Role | SHA |
|---|---|
| Issued Set 11 product (`plan.py --context 11.017` → `product_sha`) | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` |
| Prior Linux package source (distinct, not this replay's HEAD) | `b820db30d80e690c9a2c93386ebfff835a00dc05` |
| Branch base / current main tip at replay start | `d460619d3b59452c34334a6e7846a3cb313b80fb` |
| Approved SHA (explicitly **not** substituted) | `999b7a9db195b078de492828cf5419fbb72f895f` |

Relevant file blobs are byte-identical between the issued product and the
branch base, so both revisions were replayed and gave identical output:

```
ai_service/assets/sdf.py                                        6d0f0cab06604b31ee6821b9ff9af3c09e336d3a
tests/test_sdf_scene.py                                         ffd75d6e66efc4041d35c48efb82b681d59c3705
tests/fixtures/sdf_scene/owned_offset_scene/model.sdf           1a5135ede34ab34844997785ebb1354ac925ea23
tests/fixtures/sdf_scene/owned_offset_scene/meshes/plate.stl    e969066f113f13a038d59a4e0359072bb92064d3
git diff 6515c4fb..d460619d3 -- ai_service/assets/sdf.py tests/test_sdf_scene.py tests/fixtures/sdf_scene/   → empty
```

Fixture digests (SHA-256 of file bytes):

```
model.sdf   ade2f7e7c59d76ca7bf12bf4005b2f76407acc8ddd0967a210d2942f5c6977a6
plate.stl   3dd86fad75d95adf7a2f7bf93cbec4c59c49df097f159233a57944c2e3fc7b79
```

## Fixture (owned, unchanged — report-only assignment)

`tests/fixtures/sdf_scene/owned_offset_scene/model.sdf` (input 10.018,
authored in this repository; no third-party payload):

- Model pose yaw `1.5707963267948966` rad (90°).
- `plate`: local pose `(0.1, 0, 0)` m; display mesh
  `model://owned_offset_scene/meshes/plate.stl`; primitive box collider
  `0.2 × 0.1 × 0.01` m; inertial mass `2.0` kg, COM `(0, 0, 0.005)` m in
  link frame, inertia diagonal
  `(0.0016833333, 0.0066833333, 0.0083333333)` kg·m².
- `broken`: same display mesh, collider mesh URI
  `.../meshes/missing_collider.stl` (absent), mass `0.5` kg, inertia
  `(1, 1, 3)` kg·m² — violates the rigid-body triangle inequality (`1+1 < 3`).
- `ghost`: display mesh URI `.../meshes/missing_visual.stl` (absent), no
  `<inertial>` at all.

## Commands run

Environment: Python 3.11.2; disposable venv `/tmp/szm11017-venv` with
`pytest 9.2.0` and `mujoco 4.2.0` (PyPI). System python has no pytest;
the test file is `unittest`-based and was also run via stdlib unittest.

```sh
# issued-product worktree (detached at 6515c4fb) and branch base (d460619d3):
python -m pytest -q tests/test_sdf_scene.py
#   → 19 passed, 4 skipped   (both revisions, exit 0)
#   skips: ProviderGearPartTests ×4 — SZM_SDF_PROVIDER_ROOT unset (provider
#   payload never committed; counted as skip, never as pass)

python -m pytest -q tests/test_sdf_scene.py tests/test_asset_permissions.py \
    tests/test_mjcf_scene.py tests/test_usd_scene.py
#   → 47 passed, 5 skipped   (both revisions, exit 0; after installing the
#   optional mujoco engine — without it, 7 MJCF tests fail with
#   MuJoCoUnavailableError, an environment gap unrelated to SDF)
#   skips: 4× SDF provider + 1× USD (usd-core optional runtime absent)

python3 -B docs/reports/11.017/replay.py
#   → exit 0, RESULT: PASS (parser-only) — output identical (byte-for-byte,
#   incl. JSON summary) when the same script is run in the 6515c4fb worktree
```

## Measured results (independent expectations, tolerances stated)

`replay.py` recomputes expectations from first principles — `Rz(yaw)` via
`math.cos/sin`, solid-box inertia `m/12·(b²+c²)`, triangle inequality —
and compares them with `ai_service/assets/sdf.py` output. It does not use
the adapter's quaternion helpers to form the expectation.

### Transform — 0.1 m at 90° gives 100 mm perpendicular (tol 1e-9 m)

```
plate world translation_m   = [1.3877787807814457e-17, 0.1, 0.0]
independent Rz(90°)·(0.1,0,0) = [6.123233995736766e-18, 0.1, 0.0]
max error = 7.755e-18 m
in mm: X = 1.39e-14 mm, Y = 100.000000000 mm, Z = 0;  |shift| = 100.000000000 mm
```

The parent model's 90° yaw carries the plate's local +X offset to +Y:
100 mm perpendicular to the local axis, no residual along +X.

### Separate records (visual ≠ collider ≠ inertial)

```
plate : display=mesh/resolved  collider=primitive_box/resolved [0.2,0.1,0.01]
        mass=2.0 kg/valid(declared, once)  com=[0,0,0.005] m link/valid
        inertia=valid {ixx 0.0016833333, iyy 0.0066833333, izz 0.0083333333}
broken: display=mesh/resolved  collider=mesh/unavailable (missing_collider.stl)
        mass=0.5 kg/valid  inertia=invalid (1+1 < 3)
ghost : display=mesh/unavailable (missing_visual.stl)  mass=unknown/None
```

- Display mesh resolved with the real `plate.stl` SHA-256 above.
- Collider is the declared primitive box; it is a distinct record from the
  display mesh and borrows nothing from it.
- Dynamics mass accounting: only `plate` has valid mass **and** valid
  inertia, so summed dynamics mass = `2.0` kg, counted exactly once even
  though the link has both a mesh and a collider. No mass is ever derived
  from geometry.
- Declared inertia matches the independent solid-box tensor for
  `m=2 kg, 0.2×0.1×0.01 m` (`m/12·(0.1²+0.01²)`, `m/12·(0.2²+0.01²)`,
  `m/12·(0.2²+0.1²)`) to `1.735e-18` kg·m² (tol 1e-12).
- Scene eligibility: `preview=true, collision=true, dynamics=false`
  (because `broken` declares an invalid inertia), `manufacture=false`,
  `redistribution=true` (owned fixture rights allowed).

### Diagnostics for missing / invalid data

Record diagnostics, in order: `missing_uri`, `collision_unavailable`,
`invalid_inertia`, `missing_uri` — all severity `error` where applicable:
missing collider URI, missing visual URI, triangle-violating inertia.
The missing collider stays `unavailable` with `resolved=None`; the display
mesh is explicitly **not** substituted (`collision_unavailable` message).
`ghost` mass stays `unknown/None` — missing data is not invented.

### Deliberate failing controls

| Control | Expected | Observed |
|---|---|---|
| Yaw mutated 90°→0°, same 0.1 m offset | 100 mm-in-Y check must fail | Y = 0.0 mm, error = 100.0 mm → control behaved |
| Mutated copy: empty mesh URI + mass −2.0 kg + izz 9.0 | diagnosed, never valid dynamics | codes `missing_uri`, `invalid_mass`, `invalid_inertia`; mass/inertia `invalid`, display `rejected` |
| Foreign scheme `https://example.com/a.stl` | rejected, unresolved | `status=rejected, code=unsupported_uri_scheme` |
| (suite) malformed XML / `<world>` root / source outside allowlisted root | `ValueError`, no partial record, prior record unchanged | covered by `ResolverTests` in the 19 passed |

The yaw-0 control is the failing control for the headline measurement: it
proves the 100 mm-perpendicular assertion discriminates (an unrotated
offset lands at `(100, 0)` mm and would fail by 100.0 mm).

## Live Gazebo — explicitly not run, not claimed

`shutil.which` for `gz`, `gazebo`, `ign` → all `None` in this sandbox
(`/usr/bin/gzexe` is gzip 1.12, not Gazebo). Evidence above is Forge
parser evidence only (input 10.018 adapter). Any live-simulator claim
requires actually running Gazebo against this fixture — not done here.
The provider `gear_part` tests (4) are skipped because
`SZM_SDF_PROVIDER_ROOT` is unset; they are reported as skips, not passes.

## Sources and rights

- Owned fixture + adapter + test: repository-authored (input 10.018);
  unchanged by this report-only assignment.
- Brief reuse pins verified at exact blobs (Apache-2.0, no code copied or
  run — no browser was involved):
  Playwright `page.ts · locator` (L770) blob
  `a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01` and `tracing.ts · start`
  (L48) blob `f4152f85eacf68f6f983959e10ed1553f24a55e0`, both at
  `microsoft/playwright@bc164873ac80976fdef1f27fa9ca05a376ab712b`,
  matching `docs/engineering/REUSE.md` (github.com API blob check).
- Transform composition order reference cited by the adapter: Three.js
  `Object3D.updateWorldMatrix` at
  `szm_forge@86967f4b900bfefca1635a841a4810d6dd13e23f`
  (blob `6499505ac5e579540ed9f814ccaba75851b0fb4a`, MIT per REUSE.md);
  no Three.js code copied — `replay.py` uses plain rotation matrices.
- Gazebo `gear_part/model.sdf` (osrf/gazebo_models@8163eb4…, CC-BY-3.0):
  link-only reference for the separation pattern; payload not imported,
  redistributed, or replayed here (provider tests skipped).

## For the independent reviewer

Re-run, on a clean checkout of the tested commit (and ideally of
`6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`):

```sh
python3 -B docs/reports/11.017/replay.py            # expect exit 0, RESULT: PASS
python -m pytest -q tests/test_sdf_scene.py         # expect 19 passed, 4 skipped
```

Then confirm transform (100 mm in +Y, tol above) and mass accounting
(`2.0` kg once, valid links only) independently, run one invalid case
(e.g. the mutated copy inside `replay.py`, or `https://` URI), and record
the verdict on the PR head — never on a superseded head. Do not claim a
live Gazebo run from this parser evidence.
