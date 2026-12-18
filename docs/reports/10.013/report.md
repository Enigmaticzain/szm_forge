# 10.013 · Qualify contact classification under transformed geometry — return

**Owner** Contact mechanics engineer · **Status** implementation complete, awaiting independent review (never self-approved)

| | |
|---|---|
| Base | `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5` (origin/main at dispatch; the Set 9 combined handoff SHA is not yet identified by the integrator, so the control checkout is current main per [the plan](../../agent_plans/README.md#dispatch-set-10-after-set-9)) |
| Head (code) | `7814be58fb271ddde8caa66e5fb3e7dd0e9c5493` (branch `arena/7c0916b0-szm-forge`; this report follows in the next commit) |
| Scope written | `cad_service/contact_classification.py`, `src/Assembly/InterferenceCheck.cpp` (+ its paired interface `src/Assembly/InterferenceCheck.hpp`, required to return the report), `tests/test_contact_classification.py` |
| Evidence written | `docs/reports/10.013/` (this directory) |
| Inputs verified | 8.001 (#85 `ab6bd780f`, fetched via `refs/pull/85/head`), 5.002 (mate/port conventions), [SET_7 return comparison](../engineering/reviews/SET_7.md), [defects](../engineering/DEFECTS.md) |

## Reproduction

```sh
# product root, project environment (.venv with cad_service/requirements.txt + pytest + httpx)
python3 -B -m pytest -q tests/test_contact_classification.py          # reserved suite
python3 -B -m pytest -q tests/test_contact_classification.py tests/test_cad_service_contract.py  # combined replay
python3 -B -m pytest -q tests/                                        # whole Python suite
```

Exact-kernel replay (see “environment note” below for the libGL stub):

```sh
LD_LIBRARY_PATH=/tmp/glstub python3 -B -m pytest -q tests/test_contact_classification.py
```

Route-hook overlay replay (only while `route-hook.diff` is applied):

```sh
git apply --check docs/reports/10.013/route-hook.diff
git apply docs/reports/10.013/route-hook.diff
python3 -B docs/reports/10.013/overlay_route_replay.py docs/reports/10.013/overlay-replay-mesh.json
git apply -R docs/reports/10.013/route-hook.diff
```

## Test counts (actual, this host)

| Command | Result |
|---|---|
| `pytest -q tests/test_contact_classification.py` (default env, OCP unloadable) | **12 passed, 3 skipped** — the 3 skips are the exact-kernel tests, reason `cadquery/OCP unavailable on this host (libGL.so.1 missing)` |
| `pytest -q tests/test_contact_classification.py tests/test_cad_service_contract.py` | **20 passed, 3 skipped** |
| `pytest -q tests/` (whole Python suite, default env) | **24 passed, 3 skipped** |
| same combined command with `LD_LIBRARY_PATH=/tmp/glstub` (exact kernel active) | 14 + 5 = **19 passed, 1 skipped, 3 failed** — the 3 failures are parent contract tests, see “parent failures” |
| `pytest -q tests/test_contact_classification.py` with exact kernel | **14 passed, 1 skipped** (the skip is now the “exact unavailable” control) |
| overlay replay, mesh env / exact env | **23/23 checks passed** in each (`overlay-replay-mesh.json`, `overlay-replay-exact.json`) |
| pristine base `1f637b3bc` + exact kernel, `tests/test_cad_service_contract.py` | 5 passed, **3 failed — the identical three** (control for the parent failures) |
| #85 `ab6bd780f` + exact kernel, its contract suite | 9 passed, **3 failed — the identical three** (cited-older-work control) |

## Before evidence (missing behaviour on the base)

`before-probe.txt` — recorded before any edit:

- `importlib.util.find_spec("cad_service.contact_classification")` → `False` (module absent).
- `POST /cad/assembly-clash` on the three cube cases returned labels and array indices only: **no occurrence IDs, no transforms, no revision, no declared tolerance, no units block, no representation**, and face contact at 10.0 mm came back as an unlabelled `near_contacts` entry with `min_gap_mm: 0.0` instead of a touching classification (recorded values: 0.5 mm clearance, 0.0 mm, 50.0 mm³ overlap).
- Cited older work #85 was fetched and compared against this tree before porting: `cad_service/` and `tests/` are byte-identical between `1210168c9` (#85’s parent) and this base, so its diff applies cleanly; its own suite ran **12 passed** here. SET_7 line for 8.001 assigns the retest to this job.

## After evidence (measured values, units as reported)

Mesh response (manifold3d, label `triangulated_solid`, `approximate: true`):

| Case | State | Measured | Reference |
|---|---|---|---|
| 10 mm cubes, centres 10.5 / 10.0 / 9.5 mm | separated / touching / intersecting | 0.500 mm clearance / 0.000 mm / 50.000 mm³ | 0.5 mm / ≤ 0.01 mm / 50 mm³ |
| same pair after a common 30° world-Z rotation + (120, −40, 25) mm translation | unchanged for all three states | ≤ 1e-4 mm, ≤ 1e-3 mm³ drift | invariance |
| cube B rotated 45° about z (gap = s − 5 − 5√2) | separated / touching / intersecting | 0.500 mm / 0.000 mm / > 0 mm³ | analytic |
| Ø8 cylinder centred in Ø9 bore, search 2 mm | separated | 0.4994 mm | 0.5 mm ± 0.08 mm tessellation |
| Ø8 cylinder offset 1 mm | intersecting | 28.99 mm³ | > 0 |
| gaps 0.005 mm / 0.02 mm at tolerance 0.01 mm | touching / separated | as stated | tolerance semantics |
| pair at 60 mm with search length 5 mm | pruned | `pairs_tested: 0` | AABB broad phase |

Exact response (OCCT via cadquery, label `opencascade_brep`, `approximate: false`) — executed with the environment note below: clearance exactly **0.500000 mm** (Δ 1e-6), overlap exactly **50.000000 mm³** (Δ 1e-6), cylinder clearance **0.500000 mm** (Δ 1e-6), and exact/mesh agree on state and quantity for every case (independent `responses.exact` and `responses.mesh` blocks, each with its own representation/method/approximate label).

Native checker (`native-harness-output.txt`, compiled from the committed test):

| Config (same IDs 1, 2) | State | Distance | Notes |
|---|---|---|---|
| translated 10.5 mm | separated | 5.000000000e-04 m | exact triangle-mesh method, `approx=0` |
| translated 10.0 mm | touching | 0 | boolean common solid unavailable → probe |
| translated 9.5 mm | intersecting | 0 | **volume `na`** with note `boolean common solid unavailable (open or non-manifold result)` |
| B rotated 45°, analytic 0.5 mm gap | separated | 5.000000000e-04 m | transformed geometry |
| pair 1 m apart, search 50 mm | no row | — | AABB broad phase prune |
| instance without geometry | indeterminate | AABB bound, `approx=1` | unavailable geometry stays visible |
| tolerance 0 | rejected | — | `std::invalid_argument` |

Every row carries both instance IDs, `tolerance_m = 1e-5`, `repr=triangle_mesh_solid`, `units=m,m3`.

## Skill action and source decision

Applied [szm-feature-reconstruction](../../.agents/skills/szm-feature-reconstruction/SKILL.md): traced command → handler → store → output (`webui/src/components/CadWorkbench.tsx` → `POST /api/cad/assembly-clash` → `cad_service/main.py::assembly_clash_route`), captured the failing/missing measurement first (`before-probe.txt`), compared the cited older work (#85 `ab6bd780f`) against this tree before porting, then reused rather than reimplemented. The [debug-issue](../../.claude/skills/debug-issue/skill.md) graph tools are not configured in this checkout; exploration used direct source tracing (same fallback #85 recorded).

| Source | Revision / symbol | Terms | Decision |
|---|---|---|---|
| PR #85 (8.001) | `ab6bd780f`, `cad_service/main.py::assembly_clash_route` classification core, `_placed_exact_shape`, `MateRule`, `AssemblyClashRequest` | project code | **Ported** into `cad_service/contact_classification.py` against the real `AssemblySpec`; route registration supplied separately (`route-hook.diff`); UI hunks rejected as out of scope |
| OCCT | `BRepExtrema_DistShapeShape::Perform` (pinned link in the brief), reached through cadquery `Shape.distance` / `Shape.intersect` | OCCT LGPL-2.1, cadquery Apache-2.0 — [REUSE.md](../engineering/REUSE.md) | **API use only, no source copied**; exercised on this host (see environment note) |
| Bullet | `btGjkPairDetector::getClosestPoints` (pinned) | Bullet license | **Design reference only, not integrated** — the broad phase is the project’s existing AABB prune, matching the brief (“AABB broad phase”) |
| Project | `main._build_mesh`, `main._item_placement`, `main._expand_items`, `main._to_manifold`, `BooleanCSG`, `BRepQueries::IsPointInside` | in-tree | Reused as the single geometry authority; second implementations rejected |

Rejected alternatives: copying #85’s route body wholesale (logic now lives in the scoped module); classifying native penetration from `BooleanCSG::Intersect` alone (it returns an **open shell** for the 50 mm³ case — first diverging value, below); vertex-to-surface distance approximation (rejected in favour of exact triangle/triangle distance).

## First diverging value and repair (native path)

On the base, `InterferenceChecker::RunStaticCheck` reports **no clash** for two boxes overlapping by 50 mm³: `BooleanCSG::Execute(Intersect)` returns a non-closed 4-face shell, `NarrowPhaseBoolean` requires `IsClosed()` and discards it, and zero-volume face contact is never classified at all (#85 checkpoint recorded this too). `ClassifyContacts` repairs the classification without touching the CSG: exact triangle/triangle minimum distance decides separated vs contact, a closed boolean common solid is used for volume **when available**, and otherwise an inward solid-interior probe (`BRepQueries::IsPointInside`, δ = tolerance) decides touching vs intersecting while the row records `InterferenceVolume_m3 = nullopt` with the reason. The existing `RunStaticCheck` and test T14 are unchanged (regression preserved; the working path that was already correct was not rewritten).

## Environment note (visible, not hidden)

This host has no `libGL.so.1`, so `import cadquery` fails and the exact path is off by default — the suite then **skips the three exact tests with that reason** and the report states `exact_unavailable_reason`. To execute the exact path as the brief requires, a **link-only no-op `libGL.so.1`** (119 undefined GL symbols, generated in `/tmp/glstub`, never committed) was placed on `LD_LIBRARY_PATH` so the pinned OCP 7.9.3.1.1 modelling libraries load. Only modelling APIs were exercised (distance, common solids); no OpenGL rendering ran, GL-dependent OCCT paths remain unqualified, and the system library is still absent. All exact numbers above came from OCCT itself.

## Parent failures (not introduced here)

With the exact kernel active, three `tests/test_cad_service_contract.py` tests fail: `test_document_save_reopen_and_revision_invalidates_derived_mesh`, `test_mesh_export_cache_is_parameter_keyed_and_bounded`, `test_step_export_does_not_fabricate_a_mesh_as_step`. Cause: `StlAPI_Writer.Write(shape, BytesIO)` — pinned OCP 7.9.3.1.1 requires a filename `str`; `cad_service/main.py` export path passes a stream. Reproduced **identically** on pristine base `1f637b3bc` (5 passed / 3 failed) and on #85 `ab6bd780f` (9 passed / 3 failed) — this matches the “three parent failures” already noted in SET_7. Not repaired here (main.py export path is outside this scope); owner: CAD service/export.

## Remaining defects and limits

1. Native intersection volume unavailable while `BooleanCSG::Intersect` yields open shells — state is probe-based and the row says so; the 50 mm³ number is only claimed where a working boolean exists (Python mesh/exact paths).
2. Native triangle-pair distance is brute force after the AABB prune (fine for the fixtures; needs face-level BVH for large meshes) and the interior probe is O(faces²) per contacting pair.
3. Native penetration shallower than the tolerance classifies as touching (tolerance semantics); open shells make the probe return `Indeterminate` rather than a guess.
4. Mesh numbers carry tessellation error (cylinder clearance 0.4994 mm vs 0.5 mm analytic; declared Δ 0.08 mm); exact numbers were verified to 1e-6 only with the stubbed-libGL environment above.
5. The route hook and the webui display of `contacts`/`mate_exclusions` are not in this branch: `cad_service/main.py` and `webui/` are untouched. Pattern occurrence-ID suffixing lives in the hook’s `_expand_items` hunk.
6. Without the hook, assembly-level IDs default to `occurrence-<index>` (or caller-supplied `ids=`); `AssemblyItem.id` exists only after the hook is applied.
7. Set 9 combined handoff SHA still missing; this return is based on current main as instructed. Independent acceptance and any acceptance-record update remain with the reviewer.

## Exact integration steps for the integrator

```sh
# 1. on the combined product SHA
git apply --check docs/reports/10.013/route-hook.diff
git apply docs/reports/10.013/route-hook.diff
#    If the merged tree already carries a newer /cad/assembly-clash route, port
#    only these three pieces from the diff instead of applying it wholesale:
#      a) AssemblyItem.id + MateRule + AssemblySpec.mate_rules
#      b) AssemblyClashRequest: spec optional, document_id/expected_revision/
#         revision/tolerance_mm
#      c) route body = one call to contact_classification.classify_assembly(...)
#         (ClassificationInputError -> HTTP 422); delete the inline loop.
# 2. registration only — no logic lives in main.py; everything else is already
#    in cad_service/contact_classification.py on this branch.
python3 -B -m pytest -q tests/test_contact_classification.py tests/test_cad_service_contract.py
python3 -B docs/reports/10.013/overlay_route_replay.py   # 23/23 expected while applied
# 3. optional exact kernel replay; record skips if libGL is absent
LD_LIBRARY_PATH=/tmp/glstub python3 -B -m pytest -q tests/test_contact_classification.py
# 4. webui display of contacts/mate_exclusions remains #85's CadWorkbench
#    change (out of this scope) — adopt it separately if the UI should show
#    the touching list; the response keys it needs are already present.
```

Replay of the rejected-input control without the hook:

```sh
python3 -B -m pytest -q tests/test_contact_classification.py::test_rejected_input_is_visible_and_prior_result_survives
```

## Handoff

Common instructions followed ([how to work](../../README.md#how-to-work)). One isolated branch, one writer, scope paths only plus this evidence directory. `python3 -B scripts/repo_guard.py` run against the head with repeated `--scope` for every written path (output recorded in the PR). Never self-approve: a reviewer other than the author must repeat the proof from a clean state, compare the numbers above, and record the first failing assertion if any.
