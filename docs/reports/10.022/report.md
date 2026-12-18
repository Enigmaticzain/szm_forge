# 10.022 — Supplier package index (partial, blocked)

- **Base:** `1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5`
- **Head:** working tree on `arena/00e7f7dc-szm-forge` (not committed)
- **Scope:** `ai_service/assets/supplier_index.py`, `tests/test_supplier_index.py`, two owned fixtures.
- **Replay:** `.venv/bin/python -B -m pytest -q tests/test_supplier_index.py`
- **Result:** 4 passed, 0 failed, 0 skipped. The system interpreter lacked pytest; created an isolated `.venv` and installed pytest from the configured package index to run the suite.

## Evidence and source decision

The issued base has no `ai_service/assets/supplier_index.py` or scoped supplier tests, so there was no active importer/caller to integrate. The source ledger (`docs/engineering/REUSE.md`, asset discovery section) names pinned NVIDIA SimReady Central entries and exact OnRobot and Franka Hub revisions, while recording that direct Hub access was denied and payload contents, terms and physical fidelity remain unverified. No provider payload or licensing assertion has been copied into this change. The fixtures are owned offline records explicitly labeling provider license/access as unverified; they are regression inputs, not provider data. The index keys namespace + object ID + immutable revision, keeps conditions/access metadata apart from physical ratings, rejects unavailable manifests explicitly, and quarantines same-revision hash conflicts.

NVIDIA's `read_submission_urls` and `read_packaging` are the pinned reviewed references (SimReady Central revision `51f2dcfe905d62aa8a0e33fc4570df139e2e9de4`, repository terms linked in the source ledger). No third-party implementation was reused; no downloaded payload/license was authenticated, so package-format/version/reference/license comparisons are not claimed. The `hf-cli` and `huggingface-datasets` skills were not run because neither the required Hub access nor the approved public manifest read could be confirmed here. Reconstruction workflow followed `szm-feature-reconstruction`: inspect active tree and ledger, choose independent code and owned fixtures.

## Before / after and limits

Before: missing importer/index and no regression behavior in the issued tree. After: API supports distinct publisher identities, revision pins, manifest SHA-256 conflict quarantine and unknown articulation (stroke/payload remain `None`). Access denial is surfaced as an error rather than silently treated as verified. The files currently do not wire into any application caller, and fixtures are not provider-authenticated manifests. Independent readback, actual provider packaging comparison, and normal user-action integration remain outstanding. No physical ratings can be derived from this metadata.

## Next integration steps

1. In an environment with permitted Hub access, inspect repository card/terms and file listing, fetch only the two named manifests at the pinned revisions, verify licenses and manifest schema against the source ledger, and add checked metadata without payloads.
2. Connect `load_manifests` to the actual asset discovery/import caller (currently absent at this SHA), record an exact registration diff, and test normal caller plus unavailable/access-denied control.
3. Install/use the project test environment and replay the command above plus the surrounding suite. Independent reviewer should record clean-state output and remaining access limitations.
