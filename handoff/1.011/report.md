# 1.011 · Report — datum hole adapter evidence

**Job** 1.011 · **Owner** Feature history engineer · **Base SHA (plan)** `3d753bb174c902f7de9cc3dc02c317d8dab2e944` (origin/main, matches this session’s branch base)
**Output paths** `handoff/1.011/{adapter.md, report.md, adapter_check.py, payloads/*, evidence/*}`
**Reviewer** — pending owner assignment. Not self-approved; no branch, plan, owner record or product file was edited. No merge or acceptance is requested.

All conclusions are tied to the tested SHAs below. This report is technical evidence
for 3.001; it does not certify the feature.

---

## 1. Review input and drift check

| Check | Command | Expected | Measured | Exit |
| --- | --- | --- | --- | --- |
| Plan current | `git fetch origin main` → `git rev-parse origin/main` | plan on current main | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | 0 |
| Brief current | `python3 -B scripts/plan.py --prompt 1.011` | output matches `agent_plans/sets/1/1.011.md` | match (job text identical; header dispatch lines prepended) | 0 |
| Source head | `git fetch origin 'refs/pull/37/head:refs/remotes/origin/pr-37'` then `git rev-parse refs/remotes/origin/pr-37` | pin `a9474cdccfae583483ab2ee634cef691738fd8b6` | `a9474cdccfae583483ab2ee634cef691738fd8b6` — **no drift** | 0 |
| Product head | `git fetch origin 'refs/pull/48/head:refs/remotes/origin/pr-48'` then `git rev-parse refs/remotes/origin/pr-48` | pin `86967f4b900bfefca1635a841a4810d6dd13e23f` | `86967f4b900bfefca1635a841a4810d6dd13e23f` — **no drift** | 0 |

Both heads equal their pins, so there are no changed paths to report and no rerun on a
new head is required. Relationship of the two heads (for tracing only):

- `git merge-base origin/pr-37 origin/pr-48` → `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`
  (the parent of `a9474cdcc`; contained in #48’s history).
- Source delta is exactly one commit: `git show --stat a9474cdcc` → 8 files,
  1 029 insertions / 94 deletions: `cad_service/{documents,main,plate}.py`,
  `docs/reports/ASSIGNMENT_015_HANDOFF.md`, `tests/test_cad_plate_hole.py`,
  `webui/scripts/verify-plate-hole.cjs`,
  `webui/src/components/{CadWorkbench,PlateFeatures}.tsx`.
- The source handoff itself states it does **not** consume the product’s extrusion
  spec (“Reconcile with their accepted interfaces and rerun before integration”) —
  the gap this job maps.

## 2. Inputs and environment

- Debian 12, x86_64, Python **3.11.2** (system). Venv: `/tmp/szm_venv`.
- Isolated worktrees (per execution rules; main checkout used only for plan commands):
  - `git worktree add /tmp/szm_wt_48 origin/pr-48 --detach` → HEAD `86967f4b9` (exit 0)
  - `git worktree add /tmp/szm_wt_37 origin/pr-37 --detach` → HEAD `a9474cdcc` (exit 0)
- Pins installed from each PR’s `cad_service/requirements.txt`, exit 0:
  `fastapi==0.165.2 numpy==2.4.6 shapely==2.2.0 trimesh==5.2.2 uvicorn==0.55.0
  manifold3d==3.5.5 mapbox-earcut==2.1.0` (+ `pytest`, `httpx>=0.27,<0.28` →
  pydantic 2.14.4).
- Exact kernel attempt: `pip install cadquery==2.8.0 cadquery-ocp==7.9.3.1.1` →
  exit 0, then `python -c "import cadquery"` → **exit 1,
  `ImportError: libGL.so.1: cannot open shared object file`**;
  `ldconfig -p | grep -i libgl` → no match. Both services consequently report
  `STEP_CAPABLE = False`, `cq = None` (exit 0). This matches the known exclusion in
  `agent_plans/record.json` (“no libGL.so.1 in the review environment”).
- Deliverables were written only under `handoff/1.011/` (declared scope). Experiments
  ran in the two `/tmp` worktrees; no product file, plan, owner record or other
  agent’s path was touched.

## 3. Commands, expected vs measured, exit codes

| # | Command (cwd noted) | Expected | Measured | Exit |
| --- | --- | --- | --- | --- |
| 1 | `pytest -q tests/test_cad_plate_hole.py` in `/tmp/szm_wt_37` | non-exact tests pass; exact-kernel tests skip without OCCT | `17 passed, 8 skipped, 1 warning in 1.24s` | 0 |
| 2 | `pytest -q tests/test_plate_extrusion.py` in `/tmp/szm_wt_48` | same pattern | `10 passed, 4 skipped, 5 warnings in 1.20s` | 0 |
| 3 | `python -B handoff/1.011/adapter_check.py convert --direction plate2extrusion …` | adapter output written | `wrote handoff/1.011/payloads/extrusion_48.json` | 0 |
| 4 | `python -B handoff/1.011/adapter_check.py control --wt37 /tmp/szm_wt_37 --wt48 /tmp/szm_wt_48` | all expectations met | **12/12 PASS** (details §4–§6) | 0 |
| 5 | `adapter_check.py validate --model 48 --worktree /tmp/szm_wt_48 payloads/plate_37.json` | raw source payload rejected | `INVALID under #48 Spec union (35 error(s))` | **1** |
| 6 | `adapter_check.py validate --model 37 --worktree /tmp/szm_wt_37 payloads/extrusion_48.json` | raw product payload rejected | `INVALID under #37 Spec union (41 error(s))` | **1** |
| 7 | success-path header probe (TestClient, both stores) | #48 sets revision header, #37 does not | #48: `200, X-SZM-Document-Revision: 2`; #37: `200, header absent` | 0 |
| 8 | cross-store schema probe (both `DocumentStore`s on one file tree) | product reads v1; source refuses v3 | `48-read of v1 doc: OK, migrated to schema_version 3, revision 1, unit mm` · `37-read of v3 doc: UnsupportedSchema → document schema 3 is newer than supported schema 1` | 0 |

All runs used `/tmp/szm_venv/bin/python` (or `pytest` from the same venv).

## 4. Passing control

The full control is `adapter_check.py control` (exit **0**, 12/12); raw results in
`evidence/control_results.json`.

- **C1** Authored `plate_37.json` validates under #37 `Spec` → `VALID` (exit 0).
- **C2** Adapter output `extrusion_48.json` validates under #48 `Spec` → `VALID` (exit 0).
- **C3** Round trip `extrusion_48.json → plate` validates under #37 and preserves
  geometry-bearing fields (points, height 6.0 mm, diameter 9.0 mm) → `VALID`
  (`evidence/roundtrip_plate_37.json`; id delta recorded in §7 U1).
- **C4 · geometry equivalence with units.** Both encodings built independently of
  either service (trimesh + shapely + manifold), 100 × 60 × 6 mm plate, Ø9 mm bore:

  | Quantity | Expected | Measured | Δ |
  | --- | --- | --- | --- |
  | Analytic volume | 35 618.296493 mm³ | – | – |
  | #37-style build (extrude + cylindrical cut) | 35 618.296493 mm³ | 35 618.334815 mm³ | +0.038322 mm³ |
  | #48-style build (polygon-with-hole extrude) | 35 618.296493 mm³ | 35 618.334814 mm³ | +0.038321 mm³ |
  | Cross difference | 0 mm³ | 0.000001 mm³ | ≤ 0.5 mm³ tolerance |
  | Bore centre / diameter | (50, 30) mm / 9.0 mm | (50, 30) mm / 9.0 mm (payload, constructed) | – |

  The +0.038 mm³ is the shared 256-segment tessellation of the circle, well inside
  the 0.5 mm³ bound and consistent with the source handoff’s ±0.158 mm³ STL figures
  at 64 segments. No OCCT number is claimed (§7).
- **S1 · #37 store probe** (`evidence/store_37.json`): create 201 (rev 1) → mesh
  stamp `derived_mesh = {state: current, source_revision: 1}` → whole-spec edit 200,
  **revision 1 → 2**, both `derived_measurements` and `derived_mesh` →
  `{state: invalidated_by_source_revision, source_revision: null}` → stale PUT
  **409**, plain-string detail `stale document revision 1; current revision is 2`
  → plate product **503** `Datum-referenced plates require the OpenCascade backend`
  (kernel absent, nothing fabricated). Expectations met.
- **S2 · #48 store probe** (`evidence/store_48.json`): create 201 (rev 1) → mesh
  stamp current → profile edit 200, **revision 1 → 2**, `derived_results` and
  `derived_mesh` invalidated (same state strings, `+ authority` / `+ role`),
  `write_audit` = 2 entries (create + change) → stale PUT **409**, structured
  detail `{error: revision_conflict, expected_revision: 1, current_revision: 2,
  next_actions: {reload, reapply}}` → extrusion command **501**
  `parametric extrusion requires the exact OpenCascade kernel; mesh fallback is not
  permitted` with `store_unchanged_after_gate: true`. Expectations met.

Measured parity: both stores share the CAS → 409, `revision + 1`, and
`invalidated_by_source_revision` state machine; they differ in conflict payload
shape (string vs structured), audit trail, revision header, stamp key names and
kernel-gate status code (503 vs 501) — all carried in `adapter.md` §4.

## 5. Meaningful failure (reproducible)

**F4 — off-centre hole has no faithful representation** (primary). Command:
`adapter_check.py control …` case F4, or inline:

```python
extrusion_to_plate(extrusion_with_hole_center_[20,15])
# AdapterError: offcenter_hole_unrepresentable —
# "PlateHistory pins the bore to the live bbox centre (measure_bore abs_tol
#  1e-06 mm); hole centre (20, 15) mm is 33.541020 mm from the profile centre
#  (50, 30) mm. The model has no field to carry the offset; dropping it would
#  move the bore"
```

Exit 1 (control marks the case PASS because the refusal is the contract). The shift
√(30² + 15²) = **33.541020 mm** is the distance the bore would silently move if the
adapter dropped the coordinate — #37’s `measure_bore` would then fail its own
1e-6 mm centre check at recompute. This is the concrete form of unresolved item U2
(live datum vs frozen centre).

Supporting failures, same run:

- **F1a/F1b** — raw payload exchange fails both ways: source payload → #48 union
  `INVALID (35 errors)` exit 1; product payload → #37 union `INVALID (41 errors)`
  exit 1. Neither model accepts the other’s bytes; an adapter is mandatory.
- **F2** — `feature_id: "pad-7"` (source string id) → #48
  `INVALID`, exit 1: the id spaces genuinely differ (UUID vs `^[a-zA-Z0-9_:-]{1,64}$`).
  `evidence/string_feature_id_invalid.json`.
- **F3a/F3b** — `direction: "negative"` → `AdapterError unsupported_direction`;
  `suppressed: true` → `AdapterError extrusion_suppressed_unrepresentable`.
  Also exercised: `direction: "symmetric"` refused identically.

## 6. Unavailable checks

1. **Exact OCCT kernel (libGL).** `cadquery`/`cadquery-ocp` pins install but cannot
   import (`libGL.so.1` absent; `ldconfig` has no libGL). Therefore not measured here:
   the 8 (#37) and 4 (#48) `@exact` tests (they skipped, suites still exit 0),
   `measure_bore`’s 1e-6 mm wall reselection, STEP export/reimport, exact B-Rep
   volumes, in-flight revision CAS during kernel compute, and the `/extrusion`
   command’s success path (observed only as the 501 gate with store unchanged).
   C4 substitutes independent trimesh/manifold builds — adapter-level equivalence,
   not kernel certification.
2. **Browser/UI verification** (`webui/scripts/verify-plate-hole.cjs`, Playwright +
   Chromium, three-service dashboard): not run in this job; it belongs to an
   acceptance fixture job (1.015) with its own evidence rules.
3. **Same fixture measured by both services end-to-end**: blocked by (1); the source
   handoff itself flags that its fixture was never run on both SHAs with the kernel.
4. **Python version drift:** pins are qualified on CPython 3.12.3; this sandbox runs
   3.11.2 (the source `requirements.txt` states “tested on Python 3.11”). Non-kernel
   suites pass; no 3.12 claim is made.

## 7. Limitations

- Design evidence only: no model, route, store or UI file was changed; the adapter is
  proposed as a diff in `adapter.md` §8 and lives in this handoff as
  `adapter_check.py`. Downstream implementation is 3.001’s job.
- Unresolved items U1–U10 (`adapter.md` §5) are owner decisions, not findings against
  either PR; U2 (datum liveness) is the one that changes measurable geometry if
  ignored.
- Store probes use FastAPI `TestClient` (in-process), not a live socket; both PRs’
  own suites were run unchanged as the primary behavioural evidence.
- Schema/identity conclusions are tied to `a9474cdcc…` and `86967f4b9…`; if either
  head moves, re-run §1’s drift check and this report’s commands on the new head
  before any acceptance recommendation.

## 8. Delivered files

| File | Role |
| --- | --- |
| `handoff/1.011/adapter.md` | adapter design: operation/field mapping, units, invalidation, U1–U10, example payload pair, proposed diff |
| `handoff/1.011/report.md` | this evidence report |
| `handoff/1.011/adapter_check.py` | executable adapter (convert/validate/storeprobe/control) |
| `handoff/1.011/payloads/plate_37.json` | example source payload (#37) |
| `handoff/1.011/payloads/extrusion_48.json` | example product payload (adapter output, #48) |
| `handoff/1.011/payloads/sidecar_plate2extrusion.json` | identities/references the product model cannot carry |
| `handoff/1.011/evidence/control_results.json` | 12/12 control results + geometry numbers |
| `handoff/1.011/evidence/store_37.json`, `store_48.json` | measured store probes (revision, invalidation, 409, kernel gate) |
| `handoff/1.011/evidence/roundtrip_plate_37.json` | C3 round-trip payload |
| `handoff/1.011/evidence/string_feature_id_invalid.json` | F2 input |
| `handoff/1.011/evidence/schema_compat.txt` | cross-store v1/v3 read probe |
