# 10.012 baseline reproduction (before the helper integration)

## Revisions and decision boundary

- Issued working tree: Set 9 handoff `5b1f7992c0324054ddebbedf292a5506ab6217ec`.
- Approved product remains `999b7a9db195b078de492828cf5419fbb72f895f`. The planner explicitly describes `5b1f799…` as a working revision, not an approval. This task uses that handoff for code context without changing the approval ledger.
- Comparison points: PR #80 `c0249c22b60f6b292aba4c67010310bb50fcb498`; PR #84 `6c89ea7b9f2013a88797ccb5a8ef85075208d378`.

## Reproductions

1. **Current service / Set 9 handoff.** A FastAPI `TestClient` normal flow created a 100 × 60 × 6 mm box at 7,850 kg/m³, called `POST /cad/mass-properties`, then changed density to 9,000 kg/m³ through `PUT /cad/documents/{id}`. The measured mass was **0.2826 kg** (36,000 mm³), but the response contained no `document_id`, `source_revision`, `request_id`, or fingerprints. The saved schema-v1 document contained no `derived_results` or validity version before or after the edit. The service thus has no persisted, provenance-bearing measurement path to invalidate; the overlay must exercise the real calculator and persistence hook without changing shared files in this job.
2. **PR #80 result validator.** Replayed `DocumentStore.derived_result_valid` at `c0249c22…` with an old schema-v2 result containing only `id`, `kind`, and `value`, and an empty `input_revisions` object. Observed: `result_has_fingerprints=false`, `result_has_request_id=false`, `derived_result_valid=true`. First failure: the empty `all(...)` over absent revisions passes; the record is accepted despite lacking source/request provenance.
3. **PR #84 integrated schema migration.** Opened a schema-v2 document with `derived_results.state="current"`, source revision 4, and a 36,000 mm³ / 0.2826 kg summary in `DocumentStore` at `6c89ea7…`. Observed schema 3 after migration but result state still `current`, with no request ID or fingerprints. First failure: schema migration keeps a well-formed, current-looking result despite there being no evidence to verify it.

## Commands and evidence

- `PYTHONPATH=. /tmp/szm-forge-10-012-venv/bin/python -B -m pytest -q tests/test_cad_service_contract.py` — **8 passed** on the issued worktree. This confirms the normal CAD API path is callable; it does not cover derived-result provenance.
- The three small reproductions above were run as inline Python against the actual TestClient service or exact `git show SHA:path` sources. PR #84’s source bundle was loaded into a temporary package with its pinned `material_trace.py`; no historical branch was checked out.
- Environment: isolated Python 3.11 venv, pytest 9.2.0, current CAD service dependencies for the fallback. The project quick start requests Python 3.12; exact-version CI qualification is not claimed. TestClient emitted one Starlette deprecation warning concerning the installed httpx compatibility.

## Reuse checkpoint

The PR #80 implementation uses coarse input revision counters (`geometry`, `material`, `placement`, `membership`) and validates only the counters present on a result. Reuse its selective dependency idea and its mapped domains, not its acceptance predicate or persistence code. The task helper will replace coarse revisions with deterministic fingerprints and require explicit request/source provenance. PR #84 supplies the actual integrated-schema-3 shape, but its migration behavior is not copied because it revives unverifiable historical results.
