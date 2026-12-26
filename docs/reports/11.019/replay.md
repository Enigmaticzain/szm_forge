# 11.019 replay — asset dependency permissions

**Status: blocked (replay complete; product defect D1 awaits the integrator).**
Report-only assignment: no product code, tests, fixtures, registries or shared
files were changed in this submission. All artifacts live in
`docs/reports/11.019/`.

## Prior checkpoint preserved

This report continues PR [#131](https://github.com/Enigmaticzain/szm_forge/pull/131)
(`arena/5308c14a-szm-forge`, head `dcd4a3962bba8483516ec492a2023f64d39ba74c`),
which recorded a partial replay blocked on two grounds: the dispatcher then
reported `PREVIEW ONLY` with no issued product SHA, and pytest was unavailable.
Both grounds are now resolved (issued product below; suite run below). PR #131's
findings are preserved here: unknown texture blocks bundling, replacement updates
notices, root hash mismatch invalidates cache, and the nested-dependency
cache-binding gap (defect D1) — now re-measured with real bytes and recomputed
digests. The maintainer should close #131 as superseded by the PR carrying this
report; its evidence remains in Git history at the SHA above.

## Revision identity (exact)

| Identity | Value |
|---|---|
| Issued batch-11 product | `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd` (`plan.py --context 11.019` now returns it as `product_sha`) |
| Linux package source (distinct, per brief) | `b820db30d80e690c9a2c93386ebfff835a00dc05` |
| Tested tree (this branch HEAD before report commit) | `d460619d3b59452c34334a6e7846a3cb313b80fb` (= current `origin/main`) |
| Product files compared | `ai_service/assets/permissions.py` blob `6838b49d841c86f3cb04bfab09c21fed298bc5d5`, `ai_service/assets/__init__.py`, `tests/test_asset_permissions.py` blob `71bb31a1f88fb086ce8c8ae995dcc6c81a54242c`, and all `tests/fixtures/asset_permissions/` blobs are **identical** between the issued product and the tested tree (`git ls-tree` diff is empty) |

So every measurement below is a measurement of the issued product's
asset-permissions code and fixtures, made on the tested tree. `6515c4fb…` is an
ancestor of the tested tree.

Environment for the pytest run: Python 3.11.2, pytest 9.2.0 in a disposable
venv (`/tmp/venv11019`, outside the repo; system `python3` has no pytest, which
was PR #131's blocker).

## Fixture manifest and rights (verified from real bytes)

| Record | Exact revision / SHA-256 (recomputed from fixture bytes) | Rights and outcome |
|---|---|---|
| `approved_owned_model.json` (`package_id=box`, owner `szm-forge`) | revision `r1`; model `3d2c6d310c8569e1e9c82794a95d486e4d9e3438cdad73e3eef614101dbe54bc` (= `owned_model.usda`); texture `owned_texture.txt` owner `szm-forge`, revision `r1`, `0b6f7013b1dcfafc1121aaa112e75ab93445ecbcf54872556291617eb6f76568` | Model, registry and texture rights `allowed` for view/modify/export/redistribute/train. Bundleable for every action. |
| `blocked_unknown_texture_model.json` (`package_id=box`, owner `szm-forge`) | revision `r1`; same model digest; `unknown_texture.txt` owner/revision `unknown`, `527ddbfb536fbe486b217e0a58f955162c37d029dde8d6fe3d2a638cc6f8b136`, evidence `tests/fixtures/asset_permissions/unknown_texture.txt` | Model/registry `allowed`; texture rights all `unknown`. Export and redistribution refused (`effective=unknown`, `bundleable=False`); reference retained; reason source is `dependency` at `unknown_texture.txt`. |
| `registry_divergent_model.json` | revision `r1`; same model digest; no dependencies | Registry denies redistribute, leaves train `unknown`; model allows all. Effective: view `allowed`, redistribute `denied`, train `unknown` — registry vs model kept distinct, per action. Custom terms preserved alongside SPDX `Apache-2.0`. |
| `provider_packaging.json` (synthetic) | package `consumable_bearing_ball_a01`, revision `653d91e182011f357cf1644013cc94ddf194d349`; dependency `mesh.usd` digest is 64 zeroes (placeholder) | Offline parser fixture only: view `allowed`, modify `denied`, export `unknown`, redistribute `denied`, train `unknown`. No provider payload was fetched; this proves nothing about actual provider rights. |

## Replay protocol results

Command: `python3 -B docs/reports/11.019/replay.py`
(output: `replay-output-unpatched.txt`; 38 recorded cases)

1. **Replay denied and approved fixtures** — PASS (sections B–D). Denied fixture:
   all five actions `effective=unknown`, `bundleable=False`, unknown reference
   retained. Approved fixture: all actions `allowed`/`True`. Replacing denied
   with approved flips export and redistribution decisions, changes the notice
   bundle, and changes references to `['owned_texture.txt']`. Notice bundles
   are deterministic (repeat run byte-identical JSON).
2. **Change each nested dependency and recompute digest** — PASS for decisions
   (section I). Dependency inventory: approved `['owned_texture.txt']`, blocked
   `['unknown_texture.txt']` (one depth-1 dependency each; no depth-2 in the
   shipped fixtures, so I2 adds a synthetic depth-2 dependency using the real
   `unknown_texture.txt` bytes). Mutations were made in a temp directory with
   digests recomputed from the mutated bytes:
   - I1: owned texture bytes `+b"v2\n"` → digest
     `48b447495d067d2aae7b5e5294d775fd549c699db8f42d4a79ac236d67360984`.
     With rights still `allowed`, export/redistribute remain bundleable and the
     reference carries the new digest.
   - I2: unknown-rights nested dependency added under the texture → export and
     redistribution `unknown`/`False`; nested reference retained.
   - I3: approved texture replaced by the unknown texture (real bytes,
     recomputed digest) → export/redistribution blocked.
3. **Confirm export and redistribution decisions** — PASS in every case above;
   decisions follow the most restrictive rights across model, registry and
   (nested) dependencies, per action.

Suite: `python3 -B -m pytest -q tests/test_asset_permissions.py` →
**19 passed** (unpatched product). PR #131 could not run this; it now runs.

Unpatched summary: **35 pass, 0 fail, 3 DEFECT** (all defect D1), exit 1.

## Defect D1 — cached approval is not bound to the dependency tree (blocks ready)

`check_cached_approval` validates only the root package
id/revision/SHA-256 and optional root `actual_bytes`. A cached approval issued
for the approved fixture therefore remains `valid=True` after any
dependency-only change, even when the replacement dependency makes the bundle
non-bundleable. Root mismatches do invalidate (section H: tampered root bytes
and changed root SHA both `valid=False`), so the gap is specifically the
dependency tree.

Minimal reproducer (any reviewer can run it; exit/output shown):

```python
import copy, json
from pathlib import Path
from ai_service.assets.permissions import check_cached_approval
fx = Path("tests/fixtures/asset_permissions")
asset = json.loads((fx / "approved_owned_model.json").read_text())
cache = {"package_id": asset["package_id"], "revision": asset["revision"],
         "sha256": asset["sha256"], "decision": "allowed"}
changed = copy.deepcopy(asset)
changed["dependencies"][0]["sha256"] = "0" * 64   # dependency-only change
print(check_cached_approval(cache, changed)["valid"])  # observed: True (expected: False)
```

Expected per this assignment ("invalidate cached approval on hash mismatch";
Set-11 recovery row: "invalidate cache on changed bytes"): `valid=False` for
I1 (digest change), I2 (nested addition) and I3 (unknown replacement). Observed
on the unpatched product: `valid=True` with reason "cached approval matches
asset identity and content hash" in all three (replay sections I1–I3, DEFECT).

Severity: blocks acceptance of 11.019/[C1]. It does not affect fresh
evaluations (`evaluate_bundle` blocks correctly); it affects any caller that
trusts a persisted approval keyed as in the test-suite cache shape.

### Proposed repair (tested in a disposable overlay; NOT applied here)

`proposed-fix.patch` — SHA-256
`42a65299ad3e0cec0d274a714804a41f62c19c54006ff77d5bc2e7a213f70193`
(281 lines; applies cleanly to the tested tree, verified with
`git apply --check`):

- `ai_service/assets/permissions.py`: add `dependency_tree_digest(asset)`
  (canonical SHA-256 over the sorted `compute_effective_permissions`
  references: path, sha256, kind, owner, revision, evidence, rights, prefix)
  and bind `check_cached_approval` to it via `dependencies_sha256`.
  Fail-closed for legacy caches: a cache without `dependencies_sha256` is
  invalid when the asset has dependencies (dependency-free assets unaffected).
  Result dicts gain `dependencies_sha256` / `cached_dependencies_sha256`
  (additive).
- `ai_service/assets/__init__.py`: export `dependency_tree_digest`.
- `tests/test_asset_permissions.py`: bind the existing cache fixture to the
  tree digest; add regression tests for digest tracking (sha/rights/nested
  change), nested-change invalidation, and legacy-cache fail-closed behaviour.

Overlay evidence (disposable worktree at the tested tree, patch applied there
only, then removed; output in `replay-output-patched-overlay.txt`):

- `python3 -B docs/reports/11.019/replay.py --root <overlay>` →
  **38 pass, 0 fail, 0 defect, exit 0** (I1–I3 now `valid=False`, reason
  "dependency hash mismatch: cached approval does not match dependency tree";
  fresh-process reopen in section J agrees).
- `pytest -q tests/test_asset_permissions.py` → **22 passed** (19 + 3 new).
- Surrounding suites (`test_simready_manifest`, `test_usd_scene`,
  `test_sdf_scene`, `test_mjcf_scene`, `test_supplier_index`):
  identical before/after — 7 pre-existing `MuJoCoUnavailableError` failures
  (MuJoCo engine absent in this environment) and 5 skipped on both trees;
  patched tree passes 3 more (the new tests). No regression attributable to
  the patch.

Integrator steps: apply `proposed-fix.patch` on the combined product, rerun
`python3 -B docs/reports/11.019/replay.py` (expect exit 0) and
`python3 -B -m pytest -q tests/test_asset_permissions.py` (expect 22 passed),
then obtain the independent [C2] replay on that exact head. Rollback: revert
the integrator's patch commit; this report's files need no product rollback.

## Observations (recorded for the integrator; not part of the proposed patch)

- **I4 stale manifest digest:** if dependency bytes change but the manifest
  digest is *not* recomputed, `verify_content_hash(manifest_sha, new_bytes)`
  is `False` (detectable), but `evaluate_bundle` alone — which receives no
  bytes — still reports bundleable from the stale manifest. Byte-level
  checking exists (`verify_content_hash`, `check_cached_approval(actual_bytes)`)
  but is the caller's responsibility. No caller in this repo wires it into
  `evaluate_bundle` today (grep: only tests call these APIs).
- **K2 malformed dependency digest:** a dependency with
  `sha256="REPLACE_WITH_64_LOWERCASE_HEX"` produces a diagnostic but its
  (allowed) rights still make export bundleable. Fail-closed handling of
  malformed digests is a separate integrator decision; it is not required by
  the 10.020 prove line and was left out of the proposed patch to keep it
  minimal.

## Negative controls (deliberately invalid inputs)

- Naive model-only check on the blocked fixture reports `allowed` — the exact
  wrong result the dependency-aware evaluation catches (section E).
- `evaluate_bundle(asset, "delete")` → `ValueError`; malformed packaging bytes
  → `ValueError`; after both rejections the approved fixture still bundles
  (last good state intact, section L).
- Missing dependency rights and bogus rights values (`"yes"`) both yield
  `effective=unknown`, never `allowed` (section K) — [C3].
- Cache record written to a temp file and re-checked in a fresh child process
  gives the same verdict as the parent (section J).

## Sources, skills and limitations

- Skill `szm-feature-reconstruction` applied read-only: traced
  command/API → `evaluate_bundle` / `build_notice_bundle` /
  `compute_effective_permissions` / `check_cached_approval`, checked all
  in-repo callers (only `ai_service/assets/__init__.py` re-exports and
  `tests/test_asset_permissions.py` call them), and used the shipped fixtures
  as the working path. Skill `review-changes` applied manually (its graph
  tools are unavailable); findings are grouped above by severity (D1 high,
  I4/K2 low).
- The pinned Playwright `locator`/`tracing` references in the brief were not
  used: this replay exercises the offline Python manifest evaluator, which has
  no browser/UI surface, and no Playwright behaviour is relevant to permission
  computation. No external code or assets were copied; the module's existing
  reuse notes (SPDX subset inspired by tools-python, packaging reader inspired
  by NVIDIA SimReady, both independent reimplementations) were left as-is.
- [C2] independent reviewer replay has **not** run — this session is the
  worker and cannot self-approve. Browser/device replay: none in scope.
  The 7 MuJoCo surrounding failures above are pre-existing environment gaps,
  unrelated to asset permissions.

## Files in this report

- `replay.py` — standalone replay (stdlib + product module; `--root` selects
  the tree under test; never writes to the repo).
- `replay-output-unpatched.txt` — run against the issued product: exit 1.
- `replay-output-patched-overlay.txt` — same script against the disposable
  patched overlay: exit 0.
- `proposed-fix.patch` — integrator-ready repair for D1 (see digest above).
- `return.json` — machine-readable return for this assignment.

## Next safe action

11B integrator: apply `proposed-fix.patch` on the combined product, rerun the
two commands above, and route the exact head to an independent reviewer for
[C2]. Until then this PR stays draft with status `blocked`.
