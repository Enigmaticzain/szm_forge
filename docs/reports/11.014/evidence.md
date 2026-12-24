# 11.014 evidence · provider state, manifest digest and permissions

**Assignment** `agent_plans/sets/11/11.014.md` — replay NVIDIA and SimReady access (report-only, scope `docs/reports/11.014/`).
**Date** 2026-12-24 · **Owner** Provider access reviewer (repository agent)
**Branch** `arena/90810c07-szm-forge` · **Base** `d460619d3b59452c34334a6e7846a3cb313b80fb`
**Issued Set 11 source** `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` · **Prior package build** `b820db30d80e690c9a2c93386ebfff835a00dc05`

This note records status, digests and permissions only. No provider payload, response
body, snapshot, token or credential is stored in this directory or anywhere in the
repository.

## Environment

Linux x86_64, Python 3.11.2, pytest 9.2.0 in a private `/tmp` virtualenv,
`huggingface_hub` 2.8.0 for the live probe. This is a supplemental adapter replay,
not the Python 3.12 packaged-product acceptance recorded in `10B.001`.

The replay paths below are byte-identical between the issued source
`6515c4fb…` and this branch base `d460619d3…`:

```sh
git diff --name-only 6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd d460619d3b59452c34334a6e7846a3cb313b80fb -- \
  tests/test_simready_manifest.py tests/test_asset_permissions.py \
  tests/fixtures/simready_manifest ai_service/assets/simready.py ai_service/assets/permissions.py
# (no output, 0 files)
```

## 1. Owned offline fixture replay — not live supplier access

```sh
/tmp/szm-venv/bin/python -B -m pytest -q tests/test_simready_manifest.py   # 33 passed
/tmp/szm-venv/bin/python -B -m pytest -q tests/test_asset_permissions.py   # 19 passed
# combined: 52 passed in 0.16-0.22 s across runs (0.22 s at the tested commit)
```

`replay_local_package` on the owned fixture returned
`status=resolved`, `manifest_status=verified`, `provider=owned`,
`package_id=simready.hf.owned.simready-fixtures.bearing_a01.r1`, `revision=r1`,
`rights={"view":"allowed","redistribute":"allowed"}`, and eligibility
`{preview:false, collision:false, dynamics:false, manufacture:false, redistribute:true}`.
Those rights are the fixture's own declared policy, not NVIDIA's rights.

### Digest manifest (SHA-256, owned synthetic package)

| Path | SHA-256 |
|---|---|
| `owned_bearing/com.nvidia.simready.packaging.json` | `0d3cd7f915b2ca50c36d2e790fa04ba20e9cf49d0d7db1a576e5e030a32782a3` |
| `policy.json` | `274dc2601a5262ccb8e398372efff2383c4f85ec8ba942a8da20a330c306ed84` |
| `owned_bearing/.metadata/com.nvidia.simready.root_usds.json` | `1cb2a14dbba13d300192af7ed43cdc4c6dfd606282a6d60627e4114e23e58df4` |
| `owned_bearing/.metadata/com.nvidia.simready.packaging.bom.json` | `4ad730324756e4ff01689bd6a36565aba30f0eaab07d4d6a81fd0ac86637b396` |
| `owned_bearing/simready_usd/owned_bearing.usda` | `2a9dcfa534d72bbbe39baade2b4559d20235a5dcd52f5b33426180a7d97fc4da` |
| `owned_bearing/simready_usd/payloads/bearing.usda` | `a531c4cf4e86f20ef90d21585afbabb4dbaa59b7b67de99628469ba118bc198b` |

The fixture declares `LicenseRef-SZM-Forge-Owned-Fixture` and
`"Owned synthetic test fixture; no third-party payload."` It is reproducible owned
evidence and must never be presented as NVIDIA's manifest.

### Negative controls (all rejected; last good state retained)

- unpinned/ambiguous URLs (`http`, `main`, foreign host, query, extra path,
  `..` segment, embedded credentials, bad port) → `SubmissionError`
- invalid `package_id` / `license` / `format_version`, conflicting package ID →
  `ManifestError`
- metadata path escape and wrong hash → rejected; a hash mismatch does **not**
  corrupt the prior good result (`test_hash_mismatch_is_rejected_without_corrupting_prior_result`)
- missing/unknown `view` right → `RightsError` with **zero payload reads**
- unknown `redistribute` right → transfer cannot be authorized
- missing payload / missing metadata / missing root → `status=locked` with all
  eligibility flags false
- simulated live 403 → `status=locked`, `diagnostics[0].code=access_denied`,
  sanitized message, token text absent from the result

## 2. Live supplier state (explicit, separate from the offline pass)

### 2a. Pinned-package resolution — attempted, not established here

One logical pinned-manifest resolution through the product path, no token,
fresh cache directory:

```sh
python -B -c 'from ai_service.assets.simready import resolve_pinned_manifest, NVIDIA_BEARING_URL; ...'
# HEAD https://huggingface.co/datasets/nvidia/simready-assets/resolve/653d91e1…/consumable_bearing_ball_a01/com.nvidia.simready.packaging.json
```

Observed 2026-12-24: `TLS/SSL connection has been closed (EOF)` on every retry
(5 retries, ~23 s). Result:

```json
{"status":"locked","manifest_status":"unavailable","manifest_sha256":null,
 "eligible":{"preview":false,"collision":false,"dynamics":false,"manufacture":false,"redistribute":false},
 "diagnostics":[{"code":"provider_unavailable",
   "message":"The pinned manifest was unavailable; payload transfer remains locked.","severity":"warning"}]}
```

**Live HF access is NOT established from this environment.** The block is reported
as a locked/unavailable provider result; it is not folded into the offline pass and
no digest or permission was inferred from it.

### 2b. Public NVIDIA source metadata (reuse reference only)

`NVIDIA-Omniverse/simready-central` at `51f2dcfe905d62aa8a0e33fc4570df139e2e9de4`,
`docs/examples/index_to_library.py`: HTTP 200, git blob
`6a78b04482d3f14b3df1a3b2fa2536f3e10223b1`, 38,898 bytes,
`read_submission_urls` at L80 and `read_packaging` at L313. Repository license
endpoint: SPDX `Apache-2.0`, blob `267c71a190527887fd32a870c010738670f80005`.
Metadata and symbol locations only; content stayed in memory and no file was kept.

### 2c. Pinned reuse references in the brief

`microsoft/playwright` at `bc164873ac80976fdef1f27fa9ca05a376ab712b`:
`packages/playwright-core/src/client/page.ts` blob
`a3f9fc399cfc7baae5a94d1ce05dbea02ed78c01` — `locator(...)` at L770;
`packages/playwright-core/src/client/tracing.ts` blob
`f4152f85eacf68f6f983959e10ed1553f24a55e0` — `start(...)` at L48.
License endpoint: SPDX `Apache-2.0`. Metadata only; neither workflow was executed.

## 3. Pinned manifest digest comparison with #141

The pinned NVIDIA bearing manifest's live digest is recorded by the `10B.001`
continuation in [PR #141](https://github.com/Enigmaticzain/szm_forge/pull/141)
(`docs/reports/10B.001/draft.json`): 572 bytes, SHA-256
`6aed0e20835b00224abee149ed629ed1ff318e72a51416d8a5f4addb3cc72e09`,
package `simready.hf.nvidia.simready-assets.consumable_bearing_ball_a01.2026.10.08_234656699329`,
declared `CC-BY-4.0`, resolver result `locked` with rights unknown and no payload fetched.

| Item | Digest | Rights / state | Attribution |
|---|---|---|---|
| Live pinned NVIDIA manifest (reported by #141, **not re-fetched here**) | `6aed0e20835b00224abee149ed629ed1ff318e72a51416d8a5f4addb3cc72e09` | declared CC-BY-4.0; view/redistribute unknown; `locked` | #141 `draft.json`, revision `653d91e1…` |
| Owned synthetic fixture manifest (this replay) | `0d3cd7f915b2ca50c36d2e790fa04ba20e9cf49d0d7db1a576e5e030a32782a3` | owned; view/redistribute allowed | `LicenseRef-SZM-Forge-Owned-Fixture` |

The two digests are different and are not interchangeable. #141's live digest is
quoted as another agent's recorded observation; this environment could not re-fetch
the manifest to confirm it, so the comparison is textual against that record, not a
fresh live measurement.

## 4. Scope and rights summary

- Files added: this evidence note and `return.json`; no code, test, fixture, registry
  or provider file changed.
- No credentials or tokens were used, read or captured; the 403 control uses a
  simulated exception whose message must not leak, and it does not.
- No provider payload or response body was committed; temporary files were deleted.
- Offline rights (owned fixture) are recorded separately from live rights (unknown,
  locked) — the offline pass is not supplier access.
