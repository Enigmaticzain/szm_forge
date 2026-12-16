# 1.014 · Report — competing edits and invalidation after a failed cut

**Job** 1.014 · **Owner** Revision contract tester · **Inputs** baseline
**Base SHA (plan)** `3d753bb174c902f7de9cc3dc02c317d8dab2e944` (origin/main = this session’s branch base)
**Output paths** `handoff/1.014/{revision_cases.json, report.md, revision_runner.py, evidence/*}`
**Reviewer** — pending owner assignment. Not self-approved; no branch, plan, owner record or product file was edited. No merge or acceptance is requested.

Conclusions are tied to the tested SHAs below. This is technical evidence for 3.001;
it does not certify the feature.

---

## 1. Review input and drift check

| Check | Command | Expected | Measured | Exit |
| --- | --- | --- | --- | --- |
| Plan current | `git fetch origin main` → `git rev-parse origin/main` | plan on current main | `3d753bb174c902f7de9cc3dc02c317d8dab2e944` | 0 |
| Brief current | `python3 -B scripts/plan.py --prompt 1.014` | matches `agent_plans/sets/1/1.014.md` | match | 0 |
| Review head | `git fetch origin 'refs/pull/48/head:refs/remotes/origin/pr-48'` → `git rev-parse refs/remotes/origin/pr-48` | pin `86967f4b900bfefca1635a841a4810d6dd13e23f` | `86967f4b900bfefca1635a841a4810d6dd13e23f` — **no drift** | 0 |

No drift → no changed paths, no rerun on a new head required. Context: `git
merge-base --is-ancestor 86967f4b9 origin/main` → **not an ancestor** — the pinned
product is delivered through the PR ref (per `agent_plans/record.json`), not through
main’s history; the isolated worktree was therefore checked out from
`refs/pull/48/head` exactly as the rules require. The datum-deletion leg additionally
uses source branch #37 @ `a9474cdccfae583483ab2ee634cef691738fd8b6` (fetched, no drift
in that session), because it is the only executable form of that ingredient — recorded
inside `revision_cases.json` case S.

## 2. Inputs and environment

- Debian 12, x86_64, Python **3.11.2**; venv `/tmp/szm_venv` (pins qualified on
  3.12.3 — noted as deviation).
- Isolated worktrees (main checkout used only for plan commands):
  - `git worktree add /tmp/szm_wt_48 origin/pr-48 --detach` → HEAD `86967f4b9` (exit 0)
  - `git worktree add /tmp/szm_wt_37 origin/pr-37 --detach` → HEAD `a9474cdcc` (exit 0)
- Dependencies, exit 0: `fastapi==0.165.2 numpy==2.4.6 shapely==2.2.0 trimesh==5.2.2
  uvicorn==0.55.0 manifold3d==3.5.5 mapbox-earcut==2.1.0 pytest 'httpx>=0.27,<0.28'`
  then `cadquery==2.8.0 cadquery-ocp==7.9.3.1.1`.
- **Exact kernel without a display:** the host has no `libGL.so.1` (verified: plain
  `import cadquery` → `ImportError: libGL.so.1`, exit 1). `cad_service/requirements.txt`
  states the dependency is link-time only (“Headless B-Rep/STEP operations do not call
  GL”), so a no-op `libGL.so.1` stub exporting the 119 `gl*`/`glX*` symbols referenced by
  `libTKOpenGl` was generated in `/tmp/glstub` (`gcc -shared -fPIC`, never committed):
  ```sh
  nm -D --undefined-only <libTKOpenGl…> | awk '{print $NF}' | grep -E '^(gl|glX)'   # 119 symbols
  # each emitted as `void <sym>(void) {}` into stub.c, then gcc -shared -fPIC -o libGL.so.1 stub.c
  ```
  Smoke test under `LD_LIBRARY_PATH=/tmp/glstub`, exit 0:
  `import cadquery` OK (2.8.0) · box volume **999.9999999999998 mm³** (10×10×10 mm) ·
  STEP export 15 426 bytes · STEP reimport volume **999.9999999999998 mm³** — no GL
  call occurs on any headless path. Both services then report
  `STEP_CAPABLE = True | OpenCascade (OCP) via cadquery 2.8.0`.
  Caveat: this is a linker stub, not a graphical stack; rendering/browser paths remain
  unverified (§7).

## 3. Commands, expected vs measured, exit codes

| # | Command | Expected | Measured | Exit |
| --- | --- | --- | --- | --- |
| 1 | `pytest -q tests/test_cad_document_persistence.py tests/test_plate_extrusion.py` in `/tmp/szm_wt_48` **without** kernel | non-exact pass, exact skip | `32 passed, 4 skipped` | 0 |
| 2 | same, **with** `LD_LIBRARY_PATH=/tmp/glstub` | all pass | **`36 passed`** (0 skipped) | 0 |
| 3 | `pytest -q tests/test_cad_plate_hole.py` in `/tmp/szm_wt_37` with kernel (datum source) | all pass | `25 passed` | 0 |
| 4 | `LD_LIBRARY_PATH=/tmp/glstub python -B handoff/1.014/revision_runner.py control --wt48 /tmp/szm_wt_48 --wt37 /tmp/szm_wt_37 --out-dir handoff/1.014/evidence` | all control groups met | **3/3** (`P1+P2+P3`, `S1`, `STEP_CAPABLE=1`) | 0 |
| 5 | failure probe (§5): POST datum `PlateSpec` to #48, assert 201 | 201 | **422, 35 errors, 0 files written** | **1** |
| 6 | `python -m py_compile handoff/1.014/revision_runner.py` | compiles | OK | 0 |

Unit conventions: length mm, volume mm³, mass kg, density 7 850 kg/m³, revision
dimensionless ≥ 1, digest = SHA-256 hex of the stored document file.

## 4. The sequence (specification + measured in `revision_cases.json`)

Two logical sessions, A and B, each holding its own `expected_revision` over one
document. 22 steps, **22/22 measured == expected** (`revision_cases.json`,
`summary.all_ok = true`); raw per-leg records in `evidence/{product,source}_steps.json`.

**Case P — product head `86967f4b9` (14 steps):**

| Step | Session | Action | Measured |
| --- | --- | --- | --- |
| P1.0 | – | create sketch doc 100×60×6 mm | 201, rev 1, stamps `not_generated`/`not_measured` |
| P1.1 | A | establish extrusion, thickness 6 mm | 200, rev 2, volume **36 000.0 mm³**, `feature_id` minted `82ea0c13-81a6-4f12-8a98-e0a52666c128`, `sketch_ref {doc,1}`, stamps → `invalidated_by_source_revision`, digest D1→D2, audit 2 |
| P1.2 | B | **stale** `expected_revision=1` on `/extrusion` | 409, detail **string** `stale document revision 1; current revision is 2`, snapshot byte-identical |
| P1.3 | B | **invalid cut** 10 mm box cut by 30 mm box | 422 `geometry_build_failed`, `current_revision: 2`, digest unchanged, rev 2, audit unchanged |
| P1.4 | B | open-profile save (`closed:false`) | 422 `open sketch perimeter…`, digest unchanged |
| P1.5 | A | valid edit 6→8 mm at base 2 | 200, rev 3, volume **48 000.0 mm³**, `feature_id` and `sketch_ref` **unchanged**, stamps invalidated, audit 3 |
| P1.6 | B | reload rev 3, measure | 200, volume **48 000.0 mm³**, mass **0.3768 kg**, `derived_results current@3`, **revision stays 3** (stamp write only, digest changes) |
| P1.7 | B | mesh export | 200, `x-szm-source-revision: 3`, `derived_mesh current@3`, 684-byte STL, revision stays 3 |
| P1.8 | – | **reopen** (fresh `DocumentStore`, same dir) | rev 3, `feature_id`/`sketch_ref` survive, both stamps `current@3` survive, **digest byte-identical** (v3 read does not rewrite) |
| P1.9 | B | **stale** `expected_revision=2` after reopen | 409, string detail `…current revision is 3`, snapshot unchanged |
| P2.0 | B | stale **PUT** at base 2 | 409, **structured** payload `{error: revision_conflict, expected: 2, current: 3, next_actions: {reload, reapply}}`, snapshot unchanged |
| P2.1 | B | explicit `on_conflict:"reapply"` | 200, rev 4, `x-szm-conflict-override: true`, audit `{strategy: reapply, base: 2, superseded: 3, applied: 4}`, `feature_id` preserved, stamps invalidated |
| P2.2 | A | measure rev 4 + reopen | volume **60 000.0 mm³**, `derived_results current@4`, audit entry survives restart |
| P3.1 | – | **failure**: datum `PlateSpec` POST | 422, 35 errors, **no file written** (§5) |

**Case S — source head `a9474cdcc` (8 steps, datum deletion):**

| Step | Session | Action | Measured |
| --- | --- | --- | --- |
| S1.0 | – | create plate `pad-7`+`mid-4`+`bore-A` | 201, rev 1, report ready |
| S1.1 | A | measure at rev 1 | 200, volume **35 618.296493 mm³** (analytic 35 618.296492589, Δ ≤ 1e-6), bore Ø**9.0 mm** at (**50, 30, 3**) mm, `face_ref bore-A/wall`, z-range [0, 6] mm, `derived_measurements current@1`, rev 1 |
| S1.2 | B | **datum deletion** (history without `mid-4`) | 200, rev 2, report `needs_repair`, `bore-A blocked_by [mid-4]`, both stamps invalidated, digest changed |
| S1.3 | A | **stale** `expected_revision=1` measure | 409 `source revision 1 is stale; current revision is 2`, snapshot unchanged |
| S1.4 | B | products at rev 2 | mass-properties **422** and mesh **422**, `code: missing_feature_reference`, digest unchanged, no stamp written |
| S1.5 | B | repair (restore datum) | 200, rev 3, report ready, ids unchanged, stamps invalidated |
| S1.6 | – | **reopen** | rev 3, ids `pad-7/mid-4/bore-A` intact, digest byte-identical |
| S1.7 | A | measure after reopen | volume **35 618.296493 mm³** — identical to S1.1, bore identical, `derived_measurements current@3` |

**Invariants specified per step** (`changes.may_change` / `changes.must_not_change`
in every step of `revision_cases.json`, summarised under `conventions`):

- **Stable IDs.** `document_id` never changes. `feature_id` is minted once and
  survives valid edits, conflicts, failed cuts and reopen. `sketch_ref {document_id,
  revision:1}` never changes after minting. Source-side authored ids
  (`pad-7/mid-4/bore-A`) survive datum deletion, repair and reopen.
- **Bytes.** The file digest changes **iff** a revision bump (spec/name/material edit)
  or a derived-stamp write occurs. It never changes on 409, 422, or a plain GET;
  reopen of a v3 record is read-only (digest identical).
- **Derived states.** `not_generated`/`not_measured` → `invalidated_by_source_revision`
  (any successful edit) → `current@N` (product run stamped at revision N; the stamp
  write changes bytes but **not** the revision) → invalidated again on the next edit.
  A stale product request (M ≠ N) is refused 409 and writes no stamp.
- **Conflict payload differs by route** (measured P1.2 vs P2.0): `/extrusion` returns a
  plain string, `PUT`/`mesh`/`mass-properties` return the structured payload — a
  client parsing `detail.error` will break on the feature command route.

## 5. Meaningful failure (reproducible)

**The datum-deletion ingredient has no executable form on the pinned product.**

```sh
cd /tmp/szm_wt_48 && LD_LIBRARY_PATH=/tmp/glstub python - <<'EOF'
# …POST the #37 datum PlateSpec payload to /cad/documents, then:
assert r.status_code == 201, "expected 201, datum PlateSpec is not representable on #48"
EOF
# measured: status: 422 · errors: 35 · files written: 0
# PROBE_EXIT=1
```

`kind: "plate"` is not a member of the product `Spec` union, so the two-session
sequence around a datum can only be *specified* (case S, measured on the source
branch) and not executed at `86967f4b9`. Closing this gap — a feature graph the
product can persist, block and repair — is exactly 3.001’s scope; this report gives
the revision contract that implementation must satisfy (cases P + S together).

## 6. Passing control

1. **Source suites, unchanged:** `tests/test_cad_document_persistence.py` +
   `tests/test_plate_extrusion.py` → **36 passed, exit 0** with kernel (32 passed +
   4 exact skips without kernel); datum suite `tests/test_cad_plate_hole.py` →
   **25 passed, exit 0**.
2. **Sequence control:** `revision_runner.py control …` → **3/3 groups, exit 0**
   (product sequence P1+P2+P3, source sequence S1, kernel gate `STEP_CAPABLE=1`);
   `evidence/control_summary.json`.
3. **Numerical control with units:** 36 000.0 / 48 000.0 / 60 000.0 mm³ exact-OCCT on
   the product; 35 618.296493 mm³ measured vs 35 618.296492589 mm³ analytic on the
   source (Δ ≤ 1e-6 mm³), bore Ø9.0 mm at (50, 30, 3) mm before and after
   deletion+repair — identical to 1e-6 mm.

## 7. Unavailable checks

1. **Real graphical GL / browser verification** (`verify-plate-hole.cjs`, Chromium):
   not run. The kernel ran on a linker stub; no display, rendering or WebGL path was
   exercised. A real `libGL` (e.g. distro `libgl1` or libglvnd build) is still required
   before any graphical claim.
2. **No-kernel mode of the feature legs:** without the stub, `/extrusion` returns
   501 and the exact tests skip (measured: `32 passed, 4 skipped`); the sequence’s
   kernel-dependent steps were therefore only executed in stub-kernel mode.
3. **Datum deletion on the product head:** not executable (§5) — specified, not run.
4. **Python version:** pins qualified on CPython 3.12.3; sandbox runs 3.11.2.
5. **Multi-host / real two-process editor sessions:** sessions are logical
   (sequential requests, independent `expected_revision` holders). The suites’
   thread/process race tests passed (part of the 36), but no genuine second machine
   or browser session was involved.

## 8. Limitations

- Evidence only: no model, route, store or plan file was changed; the runner lives in
  this handoff. Downstream implementation is 3.001’s job and must not start from this
  brief beyond the specified contract.
- The source leg (case S) runs on PR #37 @ `a9474cdcc`, labelled as such inside
  `revision_cases.json`; the product leg (case P) is the acceptance-relevant contract
  at `86967f4b9`. If either head moves, re-run §1’s drift check and §3’s commands.
- The libGL stub satisfies the linker only; it is not evidence for GL-dependent code.

## 9. Delivered files

| File | Role |
| --- | --- |
| `handoff/1.014/revision_cases.json` | the specification + measured results: 22 steps, may/must-not-change rules, conventions, ingredient map, meaningful failure |
| `handoff/1.014/report.md` | this report |
| `handoff/1.014/revision_runner.py` | executable sequence runner (`product` / `source` / `control`) |
| `handoff/1.014/evidence/product_steps.json` | raw product-leg step records |
| `handoff/1.014/evidence/source_steps.json` | raw source-leg step records |
| `handoff/1.014/evidence/control_summary.json` | 3/3 control result |
