# 3.001 handoff — no proposed out-of-scope diff

Scope was held exclusively to `cad_service/main.py`, `cad_service/documents.py`
(no changes needed), `webui/src/components/CadWorkbench.tsx` /
`PlateFeatures.tsx` (new), `cad_service/plate.py` (new) and
`tests/test_cad_plate_hole.py` (new), plus this set's report under
`docs/reports/3.001/`.

Notes for the integrator (informational, not proposed changes):

- `webui/dist/index.html` was regenerated as a side effect of `npm run build`
  during verification and discarded (`git checkout -- webui/dist/index.html`).
  The branch does not touch build output.
- `main` at report time is `2bb0fecd9decb22cb71b92cb85730fd5831b569f` (#71,
  plan-gating files, no CAD service files). The branch was issued from
  `142f8d83b02aeb0771fe35414c6c0992f0991a23` and was not rebased.
- The request-level `Spec` union in `cad_service/main.py` must list
  `PlateSpec`; that was the single root cause of the initial 24 failing tests.
  If this slice is rebased onto other pending work that edits that union, the
  member must be kept.
- No changes to the acceptance record, migration framework, catalog tables,
  materials, or the document store schema version are proposed by this set.
