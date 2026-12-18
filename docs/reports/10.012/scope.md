# 10.012 scope declaration

- Owner: CAD history engineer (this session).
- Working base: `5b1f7992c0324054ddebbedf292a5506ab6217ec` (Set 9 handoff; usable working revision, not an approval).
- Approved product SHA remains `999b7a9db195b078de492828cf5419fbb72f895f`; this task does not alter approval records.
- Product scope: `cad_service/result_validity.py`, `tests/test_result_validity.py`, and `tests/fixtures/document_revisions/`.
- Evidence scope: `docs/reports/10.012/`.
- Shared read-only paths: `cad_service/documents.py`, `cad_service/main.py`, `agent_plans/**`, existing contracts. A proposed hook stays in the handoff patch; it is not registered here.
- Validation overlay: temporary and untracked; no shared production path changes.
- Reviewer: independent reviewer is not assigned here. No self-approval.
- Acceptance: historical schema migration and no resurrection; separate geometry/material/pose fingerprints; source revision/request provenance; density/BOM, translation/bounds, idempotence, future-version and reopen/late-result proofs; scoped tests, surrounding suite and normal service action.
