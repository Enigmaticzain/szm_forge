# 7.001 handoff — derived result invalidation

## Revision and scope

- Task: 7.001, Invalidate and recompute dependent results.
- Working product/base: `1210168c92e41c690a2d3568bb72335bcbf074e5` (current active Arena branch).
- Issued baseline recorded by the dispatcher: `86967f4b900bfefca1635a841a4810d6dd13e23f`; the user authorized refreshing the task against the active branch product. `scripts/plan.py --context 7.001 --base 1210168c92e41c690a2d3568bb72335bcbf074e5` now resolves product SHA to the active base and retains the earlier SHA as approved product. No approval is implied.
- Changed paths: `cad_service/documents.py`, `cad_service/main.py`.
- No tests or acceptance records changed. No out-of-scope edits proposed.

## Reproduction, action, and reuse

Before this change, persisted CAD documents had a single document revision and derived mesh stamp. The service had no persisted dependency-scoped result records or API to reject a late derived-result reply. The baseline contract test is `tests/test_cad_service_contract.py::test_document_save_reopen_and_revision_invalidates_derived_mesh`; the planned API-level extension could not be run because FastAPI is absent from this environment.

Skill actions: used `szm-feature-reconstruction` to trace document update → atomic JSON persistence → mesh/mass routes, then used the prescribed graph-tool fallback (`code-review-graph` is unavailable) by direct caller/source inspection. `debug-issue` graph functions were unavailable, so direct `rg` tracing was used instead. The debug workflow identified the first divergence at persistence: document edits cleared a single mesh stamp, but no per-input revision vector or durable derived-result state existed.

The pinned FreeCAD references were inspected as design evidence for links and undo dependency behavior: `PropertyLinkSub::setValue` and `Document::undo` at `86967f4b900bfefca1635a841a4810d6dd13e23f`; the bundled FreeCAD license is LGPL-2.1 (file headers still govern). No FreeCAD code was copied or linked. The implementation independently extends Forge's existing `DocumentStore` revision/atomic-write model. Existing Forge mass property routines are called for recompute rather than substituting another solver.

## Implementation

- CAD document schema 2 migrates existing schema 0/1 records and persists geometry, material, placement, and membership input revision counters plus immutable derived-result references.
- Updating density/material advances only the material counter. A placement-only spec edit advances placement, not geometry. Geometry and membership changes advance their respective counters. Mesh state is invalidated on geometry change, not density-only change.
- `POST /cad/documents/{id}/derived/recompute` recomputes mass, volume, or envelope from the saved spec and records the captured dependency vector and `KERNEL` solver identity. Publishing is atomic against current revisions; stale jobs receive HTTP 409.
- `GET /cad/documents/{id}/derived` returns immutable results with validity computed against current input revisions and a `recompute_required` flag. Records and validity survive reopen.

## Verification evidence

- `python3 -m py_compile cad_service/documents.py cad_service/main.py` — passed.
- Inline `DocumentStore` regression using a saved 20 × 10 × 5 mm box, density 7850 → 2700 kg/m³, followed by placement `[0,0,0]` → `[10,0,0]` — passed. Exact assertions: volume result remains valid after density and placement changes; mass becomes invalid after density change; envelope becomes invalid after placement change; publishing an envelope result with pre-move revisions raises `RevisionConflict`; reopened storage still marks the old envelope invalid. This tests revision behavior, not CAD numerical accuracy. Values were synthetic test payloads, not solver-measured geometry; no numerical tolerance applies to these metadata assertions.
- `git diff --check` — passed.
- `python3 -m unittest tests.test_cad_service_contract -v` — blocked before tests: `ModuleNotFoundError: No module named 'fastapi'` (exit 1). No dependency installation attempted.
- An initial manual race-control assertion incorrectly expected a placement-independent geometry-only result to reject; that assertion failed as designed. The control was corrected to use the envelope's geometry+placement dependencies; stale publication then rejected as expected.

## Limits / follow-up

- The backend recompute/results API is implemented, but there is no integrated inspector control in `ProjectContext` to display persisted `recompute_required` or invoke recompute on reopen. The existing ProjectContext's solver revision guard applies to its structural solve path, not these CAD-document results. The UI and offline persistence files in the task scope therefore remain unchanged; end-to-end inspector acceptance is incomplete.
- API integration tests, actual kernel mass/envelope outputs, asynchronous HTTP race execution, and undo-driven CAD graph invalidation remain unverified because FastAPI/kernel dependencies and a matching UI document workflow are not present in the runnable environment.
- Schema-2 backend migrations and added endpoints require API contract regression coverage before acceptance. Existing contract test currently expects schema version 1 and must be updated by an authorized integration test change.
- Resource costs: no installs or large downloads; only Python compilation and small temporary-directory tests.
