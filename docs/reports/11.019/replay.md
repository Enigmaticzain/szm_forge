# 11.019 replay — asset dependency permissions

**Status: blocked; partial replay on available checkout only.** This is report-only; no product code, tests, fixtures, registries, or shared files were changed.

## Revision and issuance

- Available checkout / tested tree: `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (the task branch base).
- `python3 -B scripts/plan.py --context 11.019` reports `product_sha: null`, `approved_product_sha: 999b7a9db195b078de492828cf5419fbb72f895f`, and says **PREVIEW ONLY**: finish 10B or supply the owner's working SHA before editing.
- The approved SHA is not present in this checkout (`git cat-file -e ...^{commit}` exits 128); there is no local `docs/reports/10.020/return.json`. The local board reports zero published handoffs and says the next owner step is 10B.
- Therefore the checks below characterize the available tree only; they do not establish results on the issued batch-11 product. Do not promote this replay to ready without the tested product SHA and an independent replay.

## Fixture manifest and rights

All records below are local, synthetic fixtures. No provider payload was fetched.

| Record | Exact revision / digest | Rights and outcome |
|---|---|---|
| `approved_owned_model.json` (`package_id=box`, owner `szm-forge`) | revision `r1`; model SHA-256 `3d2c6d310c8569e1e9c82794a95d486e4d9e3438cdad73e3eef614101dbe54bc`; evidence `owned_model.usda` | Model and registry rights are `allowed` for view, modify, export, redistribute, train. Its referenced `owned_texture.txt` is owner `szm-forge`, revision `r1`, SHA-256 `0b6f7013b1dcfafc1121aaa112e75ab93445ecbcf54872556291617eb6f76568`, all five rights `allowed`. |
| `blocked_unknown_texture_model.json` (`package_id=box`, owner `szm-forge`) | revision `r1`; same model digest as above; evidence `owned_model.usda` | Model and registry rights are all `allowed`; `unknown_texture.txt` has owner and revision `unknown`, SHA-256 `527ddbfb536fbe486b217e0a58f955162c37d029dde8d6fe3d2a638cc6f8b136`, all five dependency rights `unknown`. Export and redistribution are refused with effective right `unknown`; the dependency reference is retained. |
| `provider_packaging.json` | package `consumable_bearing_ball_a01`; exact revision `653d91e182011f357cf1644013cc94ddf194d349`; dependency `mesh.usd` has the same revision and placeholder SHA-256 of 64 zeroes | Synthetic provider `nvidia/simready-assets`: view `allowed`, modify `denied`, export `unknown`, redistribute `denied`, train `unknown`. This record is only an offline parser fixture, not evidence of actual provider rights or bytes. |

## Replay observations

Command: `python3 -B -m pytest -q tests/test_asset_permissions.py`

- Expected: the full asset-permissions suite runs.
- Observed: exit 1 before collection: `/usr/bin/python3: No module named pytest` (pytest is absent in this environment). No test count is available.

A stdlib-only in-memory replay against `evaluate_bundle`, `build_notice_bundle`, `compute_effective_permissions`, and `check_cached_approval` gave:

- **Pass:** unknown-texture fixture is not bundleable for export or redistribution (`unknown`); the owned fixture is bundleable for both (`allowed`). The unknown reference remains in output.
- **Pass:** replacing the unknown fixture with the owned fixture changes the deterministic notice bundle.
- **Pass:** a changed root payload passed as `actual_bytes` invalidates its cached approval.
- **Pass:** an in-memory nested dependency with unknown rights propagates `unknown` to export and remains in `references`.
- **Fail / material gap:** changing only a dependency SHA while keeping the root package SHA, package ID, and revision unchanged leaves `check_cached_approval(cache, changed_asset)["valid"] == True` (`cached approval matches asset identity and content hash`). Adding a new nested dependency likewise leaves the root approval valid. The checker compares the cache to the root `asset["sha256"]` and optional root `actual_bytes`; it does not bind the cached approval to dependency hashes/tree. This is a minimal reproducer for the plan's nested-dependency/hash acceptance check. The normal evaluator sees a changed dependency rights record, but that does not invalidate the separate cached approval.

The replay was run as an inline Python script and made no workspace files. The dependency mutation was synthetic/in-memory; no actual dependency payload or bytes were present to hash. Thus the requested “change each nested dependency and recompute digest” sequence is only partially testable here.

## Source/skill use and limitations

- Used `szm-feature-reconstruction` for a read-only trace from the asset fixture into `evaluate_bundle`/`compute_effective_permissions` and the cached-approval function. The local implementation itself is the comparison target; no code was imported or reused.
- Applied the `review-changes` checklist manually to the relevant call chain and tests. The graph tools described by that skill are not available in this session.
- The pinned Playwright references in the plan were not used: this replay exercises offline Python manifests and has no browser/UI interaction. No external code or assets were copied. A clean-state, independent replay on the issued product remains outstanding.

## Next safe action

The batch owner/integrator must publish the tested 10B product or provide its exact working SHA for a one-task dispatch. Then run `python3 -B scripts/plan.py --context 11.019` (or, for an owner-authorized working SHA, `python3 -B scripts/plan.py --context 11.019 --base "$OWNER_WORKING_SHA"`), verify the resulting product SHA, and repeat the suite plus nested dependency mutation/hash tests on that exact revision. Keep the task blocked until that occurs and until the dependency-hash invalidation gap has an owner-reviewed resolution.
