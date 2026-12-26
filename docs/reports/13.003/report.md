# 13.003 — Preserve source and eligibility when exchanging projects

## Identity and scope

- **Base:** `7eba4da4d17e317cf725381fb25022b128dc5ca4`
- **Implementation head clean-replayed:** `4e0d64725aae4ef0d331cc169aa64fdefd42d070`
- **Branch:** `arena/1c4cd734-szm-forge`
- **Pre-stamp evidence head tested from a clean archive:** `20aee8c0747dad5737337d4cd55e91d91933c619`.
- **Final evidence-only head / tested SHA:** recorded in `return.json` after the required stamp. Only return/report evidence changes after the pre-stamp head; no product code changes are made after the implementation head above.
- **Scoped product files:** `new ui/src/offline/assetRefs.ts`, `new ui/src/offline/assetRefs.test.ts`, `ai_service/assets/bundle.py`, `tests/test_asset_bundle.py`.
- **Evidence only:** this directory, including the owned/provider records, source verification, registration patch and disposable overlay replay.
- **Shared file deliberately not edited:** `new ui/src/offline/projectPersistence.ts`. The exact proposed registration is `registration.patch`.

## Baseline and user action

At the base, the four scoped implementation/test files were absent and there was no `assetRefs` project section or project archive planner. The nearest working path was the versioned offline project codec: it validated and persisted `partContract`, but had no asset-reference section. The missing behavior was therefore a send-project preview that distinguishes bytes which may travel from references which must remain visible.

The normal entry points added here are:

- TypeScript: `createAssetRefsProject`, `previewProjectTransfer`, `previewAssetTransfer`, `encodeAssetRefsProject`, `decodeAssetRefsProject`, and `assessSolveBindings` in `new ui/src/offline/assetRefs.ts`.
- Python: `preview_project_transfer` and `build_project_archive` in `ai_service/assets/bundle.py`, plus `create_solve_binding` and `assess_solve_bindings` for result invalidation.

The preview never puts payload bytes in the project JSON. Allowed resolver results are included only after their actual SHA-256 matches the approved record. Denied, unknown, unavailable, non-byte, or mismatched items stay as references. Each unresolved item receives a named placeholder with its occurrence ID, prototype, parent, `translation_m`, scalar-last unit `rotation_xyzw`, and `scale` when an occurrence exists.

## Before/after proof

The owned record uses real repository-owned bytes:

- `tests/fixtures/metrology/cube_10mm.step`
- `tests/fixtures/metrology/manifest.json`
- `tests/fixtures/asset_permissions/owned_texture.txt`

Its nested texture has `redistribute: denied` while the root and manifest allow redistribution. The naive model-only control would incorrectly include that texture. The archive test reads every ZIP member and verifies that neither the texture path nor its `OWNED-TEXTURE-v1` marker occurs. After changing only the nested right to allowed, the original bytes restore the member and both solve verdicts. Replacing the same path with different bytes excludes it, invalidates both solves, and leaves the occurrence transform unchanged. Restoring the original bytes restores the archive and verdicts.

The separate `provider_result.json` is synthetic, not a third-party payload. Its root is a real owned provider-fixture JSON file; `provider/unavailable_texture.txt` is intentionally absent. The preview retains that dependency and a pose at translation `[0.2, 0, 0]` m with scale `[2, 1, 1]`.

The combined root+dependency SHA-256 for the owned record is:

```text
8475173037b3231834eb0db3615a7a20eb09e87b6a5ce74567603ab6e5ec94fc
```

Both Python `hashlib` and independent Node `crypto` calculations produced this value. The TypeScript pure SHA-256 implementation was also checked against Node crypto for empty input, `abc`, 55/56/64-byte padding boundaries, Unicode, and a 1000-byte binary input.

## Reproduction commands

From the product root with the prepared environment:

```sh
.venv/bin/python -B -m pytest -q tests/test_asset_bundle.py
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/assetRefs.test.ts)
.venv/bin/python -B -m pytest -q tests/test_asset_bundle.py tests/test_asset_permissions.py tests/test_asset_qualification.py tests/test_asset_registry.py tests/test_supplier_index.py tests/test_usd_scene.py tests/test_sdf_scene.py tests/test_simready_manifest.py
(cd "new ui" && node_modules/.bin/vitest run --maxWorkers=1 --no-file-parallelism src/offline/assetRefs.test.ts src/offline/partContract.test.ts src/offline/projectPersistence.test.ts)
python3 -B docs/reports/13.003/overlay_replay.py
```

Measured results on the implementation head and from clean `git archive` replays of both the implementation head and the pre-stamp evidence head `20aee8c0747dad5737337d4cd55e91d91933c619`:

| Check | Result |
|---|---|
| Reserved Python | 6 passed |
| Reserved TypeScript | 8 passed |
| Surrounding Python asset/adapters | 122 passed, 13 skipped (existing optional-runtime skips) |
| Offline TypeScript contract/persistence | 46 passed |
| Disposable codec overlay | 29 storage/codec tests + 2 separate-process tests = 31 passed |
| TypeScript `tsc --noEmit` | exit 0 |
| Python pyflakes and `py_compile` | exit 0 |

The overlay applies `registration.patch` only in a temporary copy. It exercises normal `encodeProjectFile`/`decodeProjectFile`, `persistProject`/`loadPersistedProject`, and `restoreProjectFile`, including revision, variant, source digest, scale and occurrence identity. It then writes and reads the same project JSON in two separate Vitest processes. A future schema is rejected without replacing the last good snapshot.

## Source decision and skill action

`szm-feature-reconstruction` was used to trace the existing contract and codec and to construct independent comparisons. `review-changes` was applied manually because the optional graph tools were unavailable. The first SHA implementation failed the independent Node vectors; the incorrect initial words were fixed and regression vectors were retained. A zero-context registration patch also failed the real overlay despite passing syntax checking; it was rejected and replaced by the context-rich whitespace-safe patch recorded here.

Pinned blob and license verification is recorded in `source_verification.json`. The existing `ai_service.assets.permissions` APIs are reused. tools-python full SPDX document parsing and SQLite backup support were rejected as unnecessary; NVIDIA and Hugging Face pointers were not downloaded or copied. No third-party payload, network fetch, token handling, or unreviewed external instruction was used.

## Exact integration steps

1. Have the schema owner review `registration.patch` against the combined `new ui/src/offline/projectPersistence.ts` head. Apply it only outside this worker's shared-file scope.
2. Run `python3 -B docs/reports/13.003/overlay_replay.py` from the combined checkout, then the reserved and surrounding commands above.
3. Exercise the normal project save/reopen action with an `assetRefs` section and verify the occurrence pose and solve binding after reopening.
4. Request a different reviewer to repeat the proof on the exact combined head from clean state, including the invalid-input control. The owner has not supplied that independent [C2] acceptance.

## Remaining limits and rollback

Independent combined-SHA review, schema-owner approval, combined-product CI and integration remain pending. The shared codec change is not active in the worker branch. The 13 surrounding Python skips are existing optional-runtime skips, not skipped reserved tests. No known scoped functional failure remains.

To roll back, preserve the implementation and evidence commits. After owner authorization, remove only the four scoped product/test additions and `docs/reports/13.003`, or reverse the proposed patch in a disposable overlay. Do not reset or clean other work. Rejected writes preserve the previous complete project snapshot.
