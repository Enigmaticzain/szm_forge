# 11.016 · Replay MuJoCo joints and mass — replay record

Report-only evidence for assignment 11.016 (scope `docs/reports/11.016` only).
No product, test, fixture, registry or shared file was edited.

## Identities

| Item | Value |
|---|---|
| Issued Set-11 product base | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` |
| Branch point / `origin/main` at run | `d460619d3b59452c34334a6e7846a3cb313b80fb` |
| Exercised product paths identical at both revisions | `ai_service/assets/mjcf.py` blob `738b2d885d4e3a7788090a20d010689b7171abbf`; `tests/test_mjcf_scene.py` blob `2c8eec9452a355bdd7eadc12aed6fff4cd8767b5`; fixture blob `f92bb8a720869de8a0c4df0fb5166d3d0ebabdd7` (`git diff 6515..d460 -- <paths>` empty) |
| Owned model | `tests/fixtures/mjcf_scene/two_link_arm.xml`, sha256 `1a4b2502ced2c82d60304eb8ac0cc64c541f97fb9f52b4c6aee253a08d391940`, 1879 bytes |
| Live solver | MuJoCo Python `4.2.0` (`mujoco.__version__`), installed from PyPI into an isolated venv outside the repository (`/tmp/szm-replay-venv`); not a repository dependency change |
| Runtime | CPython 3.11.2, Linux x86_64 (sandbox); pytest 9.2.0, numpy 2.4.6 in that venv |
| Tolerance | 0.01 mm = 1e-5 m on tip positions |

Prior-work check: `scripts/returns.py board 11 --github` after the
full-history fetch shows no merged return and no open PR for 11.016, and
`docs/reports/11.016/` did not exist on this branch. This is therefore the
first submission for the ID on GitHub; the earlier local agent session left
no pushed checkpoint to preserve.

## How to rerun

```sh
python3 -m venv /tmp/szm-replay-venv
/tmp/szm-replay-venv/bin/pip install mujoco==4.2.0 pytest==9.2.0 numpy
PYTHONPATH=. /tmp/szm-replay-venv/bin/python -B docs/reports/11.016/replay.py --json docs/reports/11.016/evidence.json
PYTHONPATH=. /tmp/szm-replay-venv/bin/python -B -m pytest -q tests/test_mjcf_scene.py -p no:cacheprovider
python3 -B docs/reports/11.016/replay.py --parser-only
```

Machine-readable result: `evidence.json` (44 checks, layers kept separate).

## Results — parser-only layer (no MuJoCo claim)

Stdlib `ElementTree` inspection of the owned fixture plus plain-Python
analytic forward kinematics (`python3 -B replay.py --parser-only`, 13/13):

- Compiler is `angle="radian"`, `autolimits="true"`; shoulder hinge axis
  `0 0 1` via default class `hinge_limited` (-pi/2..pi/2 rad); elbow hinge
  `limited="true" range="-1 1"` rad.
- Authored `<inertial>` masses: link1 1.0 kg, link2 0.25 kg, total **1.25 kg**.
  `base` and `visual_only` have no authored inertial.
- Every geom `mass` attribute is 0, including both identical
  visual/collision capsule pairs. The `visual_only` sphere (density 1000,
  r=5 mm) has a density-guessed mass of 0.000523599 kg which is **excluded**
  from the authored total.
- Analytic tip: 0 rad -> (100, 0) mm; +pi/2 -> (0, 100) mm (err 6.1e-15 mm);
  -pi/2 -> (0, -100) mm; +pi/4 -> (70.710678, 70.710678) mm.
- Failing controls (must fail, and do): reading 90 degrees as 90 radians
  gives tip (-44.807362, 89.399666) mm, error 46.044 mm; counting authored
  mass once per geom (visual+collision) gives 2.5 kg != 1.25 kg.

## Results — live MuJoCo layers (adapter and direct API, recorded separately)

Both layers ran with MuJoCo 4.2.0 and agree with the analytic FK:

| Case | Adapter tip (mm) | Direct MuJoCo tip (mm) | Error vs analytic |
|---|---|---|---|
| shoulder 0 | (100, 0) | (100, 0) | 0 mm |
| shoulder +pi/2 | (0, 100) | (0, 100) | 1.6e-14 mm |
| shoulder -pi/2 | (0, -100) | (0, -100) | 1.6e-14 mm |
| shoulder +pi/4 | (70.710678, 70.710678) | (70.710678, 70.710678) | 2.0e-14 mm |
| shoulder +pi/2, elbow +1.0 rad (link2 end) | (-84.147098, 154.030231) | (-84.147098, 154.030231) | <=8.3e-14 mm |

Headline brief assertion: tip moves from (100, 0) mm to (0, 100) mm with
error 2.22e-14 mm, far inside the 0.01 mm tolerance. Note the `arm_tip`
site is on link1, so elbow motion does not move it; link2-end positions
above cover the elbow transform.

Joint limits (adapter, engine-resolved ranges): shoulder
[-1.5707963267948966, +1.5707963267948966] rad, elbow [-1, 1] rad.
Exact boundary values (±pi/2, ±1.0) are accepted; values infinitesimally
outside are rejected (see negatives).

### Mass deduplication — three statements kept distinct

1. **Adapter (authored only):** total 1.25 kg. link1 = 1.0 kg (authored,
   diaginertia 0.0005/0.0005/0.001), link2 = 0.25 kg; `base` and
   `visual_only` report `status="unknown"`, `mass_kg=None`. Visual and
   collision geometry are separate collections (visual capsule visual-only;
   collision capsule in both sets) and contribute no mass here.
2. **Direct MuJoCo `body_mass`:** link1 exactly 1.0 kg and link2 exactly
   0.25 kg despite each body carrying an identical visual+collision geom
   pair — the visual mesh mass is not duplicated. Adding a third identical
   visual capsule (`mass="0"`, temp-root mutation) leaves link1 at exactly
   1.0 kg (ngeom 6 -> 7).
3. **Direct total is 1.2505235987755983 kg**, i.e. 1.25 kg authored plus
   0.0005235987755982989 kg that MuJoCo itself infers from the density of
   the `visual_only` sphere. That inferred value is recorded here and in
   `evidence.json` but is **not** presented as Forge/authored mass; the
   adapter deliberately reports that body as unknown. Conflating the two
   totals would be the duplication/guessing error this assignment guards
   against.

## Negative cases (all rejected, prior result retained)

Elbow 1.01 rad and -1-1e-9 rad, shoulder pi/2+1e-9 rad (`JointLimitError`);
unknown joint name `ghost` (`MjcfError`); NaN/+inf/-inf shoulder
(`MjcfError`, must be finite); ball-joint scalar position
(`MjcfError`: only scalar hinge/slide coordinates are accepted);
`<include>` escaping the approved root and a missing mesh asset
(`MjcfReferenceError`); malformed XML (`MjcfError`); source outside the
approved root (`MjcfReferenceError`). After the rejections the previously
accepted result object still holds its tip `[2.22e-17, 0.1, 0.0]` m
unchanged (each adapter call allocates its own `MjData`).

Separation check: with system python3 (no MuJoCo installed) full mode
records the live layers as unavailable and exits non-zero, while
`--parser-only` still passes 13/13 — parser evidence is never upgraded to
a live-solver claim.

## Sources and rights

- Product path under test (unmodified): `ai_service/assets/mjcf.py`
  (`read_mjcf_scene`, `JointLimitError`, `MjcfReferenceError`), owned
  fixture `tests/fixtures/mjcf_scene/two_link_arm.xml` (Forge-owned test
  fixture from input 10.017; no third-party model payload committed).
- Pinned reuse references inspected by metadata only (no code copied):
  microsoft/playwright @
  `bc164873ac80976fdef1f27fa9ca05a376ab712b` — `page.ts` blob
  `a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01`, `tracing.ts` blob
  `f4152f85eacf68f6f983959e10ed1553f24a55e0`, LICENSE blob
  `df112373eb2e23e459bf93ec412be1764dc5a38b` (Apache-2.0), matching
  `docs/engineering/REUSE.md` lines 84-85.
- MuJoCo is used as the maintained compatible library already adopted by
  the product adapter; engine version 4.2.0 observed/recorded above. No
  MuJoCo source or model files were copied into the repository.

## Defects / failed attempts

- No product defect observed: 44/44 replay checks and 9/9 existing
  `tests/test_mjcf_scene.py` tests pass on the exercised revision.
- One harness attempt failed before evidence was recorded: the temporary
  ball-joint MJCF initially omitted the `pos` attribute MuJoCo 4.2
  requires on `<inertial>`, so the engine rejected the fixture itself
  (43/44). Fixed in the harness only (`pos='0 0 0'` added); rerun 44/44.
- Environment note: replay ran on CPython 3.11.2 (sandbox); the qualified
  CI runtime is 3.12. A reviewer repeat on 3.12 is preferred at review.
- Shared-control defect found by PR CI (not a MuJoCo/product defect): the
  `tooling` job fails `test_dispatch_is_separate_from_review` with
  `23 != 24` on this branch. Causation verified three ways: clean
  `d460619` passes that test; this branch (same code plus a ready
  `return.json`) fails it, because `plan.py` treats a ready return in the
  checkout as published work and emits no "working commit" prompt for it,
  while the test hard-codes 24. Any ready Set-11 worker return triggers
  this on its own PR branch. This worker is report-only and must not edit
  `scripts/`, so a verified state-aware test fix is saved for the
  integrator as `proposed-tooling-fix.patch` (tested in a clean worktree:
  full `scripts.test_set_cycle` module passes with and without a ready
  11.016 return present). Recovery owner: 11B integrator / tooling owner.

## Remaining

- Independent reviewer repetition on the exact PR head and the delegated
  integrator's `--replay` record are still required before merge
  (workers never self-approve); `replay.py` above is the verbatim rerun
  command for that reviewer. Merge itself is via
  `scripts/finish.py NUMBER --integrate REVIEWED_HEAD --watch` by the
  delegated integrator, then the 11B.001 integrator consumes this return.
- Actuator dynamics remain unsupported by the adapter by design
  (`actuators.status == "unsupported"`); this replay makes no actuator or
  dynamics claim. Slide/free joint kinematics were not exercised (only
  their scalar-position rejection path for ball joints).
