# Assignment 014 — editable exact plate extrusion (candidate)

## Base and prerequisite status

- Task branch: `arena/ca0fb500-szm-forge` (Arena-provided isolated branch).
- Fetched `origin/main` and task base: `01ec4673050d1b47bb5f8c9ba3a04b2523cbda41`.
  Difference from planning baseline: none.
- Accepted prerequisite SHAs for assignments 004 / 010 / 013: **not available**.
  Main has kernel and document contracts, but no accepted 013 constrained-sketch
  contract was found. This is a reviewable additive adapter, not certification
  that those prerequisite gates passed. Release owner must reconcile it with 013.
- Read AGENTS, current roadmap/execution, repository map, architecture/validation
  contracts and quick-start/handoff guidance. Ran `python3 scripts/forge_dev.py doctor`
  (exit 0). CMake/CTest and Code Review Graph unavailable.

## Scope and implementation

`POST /cad/documents/{id}/extrusion` accepts `expected_revision`, positive finite
`thickness` (mm), direction `positive | negative | symmetric`, and `suppressed`.
Create from a saved `sketch`; edit, suppress, unsuppress, or recompute an existing
extrusion. Recompute with only expected_revision leaves unchanged inputs/revision
unchanged. A stable feature UUID and the source sketch document ID/revision are
stored alongside the preserved sketch snapshot in the **existing** document spec.
The snapshot is necessary because the existing store does not retain history.
No secondary project store, mesh-based exact properties, or silent fallback.

Candidate profile and OCCT solid are validated **before** the document CAS update.
Open/degenerate/self-crossing profiles, nonpositive thickness, invalid directions,
invalid holes and unavailable exact runtime fail visibly without persisting changes.
Generic PUT validates extrusion specs too. Properties use existing OCCT GProp.
Display STL uses the exact B-Rep, bounded disposable export cache and existing
source-revision mesh stamps. Suppression retains inputs and invalidates display
stamps; export of a suppressed feature returns 409. Fixed existing OCCT export
adapter to use temporary filenames (CadQuery writers do not accept BytesIO).

Dashboard `CadWorkbench` provides thickness/direction, create/edit/recompute and
suppress/unsuppress beside saved documents. Save a sketch, then create; reopen
saved extrusion to restore controls. Failed commands preserve prior preview.
All requests use the existing relative `/api/cad` proxy.

## Baseline and reuse inspection

- Baseline command absent: POST extrusion path returned 404.
- Baseline `python -m pytest tests/test_cad_service_contract.py -q`: 8 passed.
- Inspected GitHub PR list, remote branches, current document implementation and
  branch `arena/4837937c-szm-forge` at
  `6e2a1077e764030fc93433d51fe6e74e9badcb45` (offline profile loop/extrusion).
  Its triangulated offline geometry is not compatible exact-kernel authority;
  no code copied or unreviewed branch merged.
- Reused already-pinned CadQuery 2.8.0 (Apache-2.0), cadquery-ocp 7.9.3.1.1
  (OCCT LGPL-2.1 with exception; preserve distribution notices), Shapely 2.2.0
  (BSD-3-Clause) and existing Forge DocumentStore. Upstreams:
  https://github.com/CadQuery/cadquery,
  https://github.com/CadQuery/OCP,
  https://github.com/shapely/shapely.
  No vendored code or dependency pin changes.
- Modeling guide supplied by assignment:
  https://dev.opencascade.org/doc/overview/html/occt_user_guides__modeling_algos.html
  Direct access unavailable under sandbox host allowlist; actual pinned adapter
  uses CadQuery extrusion, OCCT validity, solid count and GProp APIs.

## Local validation (2026-12-12)

Environment: Linux x86_64 sandbox, Python 3.11.2, bounded single test process.
Installed `cad_service/requirements.txt`, pytest 9.2.0 and httpx 0.29.0 in ignored
`.venv`. OCCT wheel cannot import: **libGL.so.1 missing**. Tested same-version
novtk wheel experimentally; same failure, restored prescribed wheel.
No native library stubs or untrusted binary downloads used.

- `.venv/bin/python -m pytest tests/test_plate_extrusion.py tests/test_cad_service_contract.py -q`:
  exit 0, **18 passed, 4 skipped**, approximately 1.2 seconds. Skips are exact
  volume/edit/persistence/suppress/mesh and three direction/STEP tests, not passes.
- Exact acceptance has independent analytical oracle `100 * 60 * thickness`,
  absolute volume/bounds tolerance 1e-6 mm³/mm, expected 36,000 then 48,000 mm³.
  `SZM_REQUIRE_EXACT=1` turns unavailable-kernel skips into failures.
- `SZM_REQUIRE_EXACT=1 .venv/bin/python -m pytest tests/test_plate_extrusion.py -q`:
  exit 1, 10 passed / 4 failed at explicit runtime prerequisite assertion, proving
  the mandatory exact gate cannot silently pass on this host.
- `.venv/bin/python -m compileall -q cad_service/main.py tests/test_plate_extrusion.py`:
  exit 0. `git diff --check`: exit 0.
- `npm ci --prefix webui`: exit 0 (audit warnings; no unrelated dependency updates).
- `npm run build --prefix webui`: exit 0, production bundle built (~4.5s).
- `cd webui && npx tsc --noEmit`: exit 2, existing errors in AssemblyBomView,
  KnowledgeGraphExplorer, MechanicalView, Viewport3D; none in changed workbench.
- Added scoped GitHub Actions exact acceptance job on Ubuntu with real `libgl1`;
  its result is separate from local fallback checks and must be inspected on PR.

## Incomplete / next owner

- **Independent second-agent verification has not occurred.** Chief reviewer must
  rerun exact acceptance on PR head and inspect actual UI/persistence behavior.
- Local exact checks blocked by missing libGL; do not approve on fallback results.
- Desktop `new ui/GeometryWorkspace.tsx` remains its separate offline-first path;
  this change integrates the normal saved-document dashboard workbench only.
  No UI-browser automation or native desktop build performed.
- 013 authored constrained-sketch integration awaits accepted contract. This slice
  accepts the current saved XY polygon/circular-hole SketchSpec with explicit
  closed flag (legacy profiles default closed). No arbitrary sketch planes,
  tapered/oblique extrusions, dependent feature history or live cross-document
  sketch updates. Source snapshot remains editable through existing generic PUT.
- Existing store locking is process-local, not a multi-worker/cross-process CAS;
  unchanged from baseline. Run service as one worker pending persistence owner.
- Route registration/UI/.github workflow changes require CAD + shared owner review;
  no release promotion or main merge performed.

Handoff generated using `python3 scripts/agent_handoff.py --task 014` (exit 0).
PR/commit identity and CI updates are recorded in the PR and final report.

## Candidate publication

Draft PR: https://github.com/Enigmaticzain/szm_forge/pull/29

Initial implementation commit: `e6f10869b4e3c028c5119657269322a357eaf825`.
Follow-up adds analytic circular-hole clearance checks, hole-coordinate validation,
invalid-hole tests and clearing stale preview when reopening a suppressed feature.
Exact CI run https://github.com/Enigmaticzain/szm_forge/actions/runs/48954818307
was still queued at local handoff; no remote pass is claimed.
