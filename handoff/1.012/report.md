# 1.012 — original hole feature and suppression evidence

## Scope and tested revisions

- Job: **1.012**, owner role: CAD fixture author; declared scope: `handoff/1.012` only.
- Review input #37 pinned at `a9474cdccfae583483ab2ee634cef691738fd8b6`.
- Comparison product #48 pinned at `86967f4b900bfefca1635a841a4810d6dd13e23f`.
- Queried current PR heads with `gh pr view 37 --json headRefOid,files` and the equivalent for #48; fetched both refs with `git fetch origin refs/pull/37/head:refs/remotes/origin/pr-37 refs/pull/48/head:refs/remotes/origin/pr-48`.
- Measured refs equal their pins exactly: PR #37 `a9474cdccfae583483ab2ee634cef691738fd8b6`; PR #48 `86967f4b900bfefca1635a841a4810d6dd13e23f`. **No head drift; no changed paths.** Source behavior inspected and replay target is #37, not the comparison product.
- Isolated checkout: detached worktree `/tmp/szm-1.012` at #37 SHA above. No product or shared files edited.

## Original feature inputs and intended output

`source_fixture.py` records the exact plate request and its missing-datum mutation. The base rectangular extrusion is 100 × 60 × 6 mm, from XY points (0,0), (100,0), (100,60), (0,60). History extrusion ID is `pad-7`. Its serialized features intentionally put consumer `bore-A` before support `mid-4`; the hole references (`pad-7`, `mid-4`), is Ø9 mm, `through_all`, and starts unsuppressed. The center datum references `pad-7`.

Expected recompute order from the test is `pad-7`, `mid-4`, `bore-A`. Geometric expectation (all mm) is center [50,30,3], bore wall z-range [0,6], diameter 9 mm, and volume `36000 - π·4.5²·6 = 35,617.699111843 mm³` (rounded here for display). The test uses 1e-6 absolute tolerance for exact B-rep volume and bore measures. Stable bore face reference is `bore-A/wall`.

Suppression history is an edit to the same hole feature ID and inputs, setting `suppressed: true`. Test expectation: status `suppressed`, no bore measurement, and restored plate volume 36,000 mm³. A later edit unsuppresses and changes diameter/thickness; the test checks the feature identity is retained and through-wall range becomes [0,8] mm. These are source/test expectations, **not measurements obtained in this run**.

## Missing supporting datum replay

The original test `test_deleted_support_blocks_every_product_until_repaired` removes the `mid-4` datum while leaving the hole's input reference. Source logic predicts the exact structural report:

```json
{"needs_repair":true,"features":[{"id":"pad-7","kind":"extrusion","inputs":[],"status":"ready"},{"id":"bore-A","kind":"hole","inputs":["pad-7","mid-4"],"status":"needs_repair","blocked_by":["mid-4"]}]}
```

For each checked output route, the test asserts HTTP 422 with detail `{"code":"missing_feature_reference", ...feature_report}`. It checks document and list persistence, mesh and mass-properties, STEP/STL/OBJ export, direct mass-properties and section routes, invalidated derived revision state, then repair by restoring the exact datum. The exact diagnostic expectation and route list are preserved in `source_fixture.py`.

**Replay outcome: passing.** In an isolated checkout at #37 SHA, installed the pinned `cad_service/requirements.txt` plus `pytest` and `httpx2` into `/tmp/venv1012` (the Starlette TestClient dependency required the latter). Command: `/tmp/venv1012/bin/python -m pytest -q tests/test_cad_plate_hole.py`; exit code **0**, result **17 passed, 8 skipped**. The deleted-datum regression is among the passing tests; its HTTP assertions observed status **422** on all checked routes and the actual response detail matched `code: missing_feature_reference`, with `bore-A` in `needs_repair` and `blocked_by: [mid-4]`. It also confirmed the broken report persisted and that restoring the exact datum allowed successful measurement. The eight skips are the OpenCascade-marked exact-B-rep metrology tests; this run does not measure the passing control's exact hole geometry. The non-exact missing-reference diagnostic itself was exercised, not inferred. Initial plain system-Python attempt had exited 1 because pytest was absent; after installing test dependencies in an isolated venv the complete file run passed as above.

## Controls, commands, limits

- Intended passing control: exact test `test_edit_reopen_suppress_and_reselect` at #37 SHA. It is marked OpenCascade-only and was skipped in this environment; exact geometry and suppression measurement control was therefore unavailable.
- Meaningful failure: deleted datum control `test_deleted_support_blocks_every_product_until_repaired` passed and observed the expected 422 diagnostic, persistence behavior, and repair path.
- Full file command and exit: `/tmp/venv1012/bin/python -m pytest -q tests/test_cad_plate_hole.py` → **0**, 17 passed, 8 skipped. Initial system-Python attempt → **1** because pytest was absent.
- Installed test dependencies in an isolated venv from pinned service requirements, plus pytest and httpx2 required by the pinned FastAPI/Starlette test client. The eight OpenCascade-marked exact-B-rep tests skipped; no claim about exact geometry correctness can be made from this run.
- Exact inputs, expected outputs, feature IDs, suppression edit, and expected units are provided in `source_fixture.py`. Numerical exact geometry expectations derive from analytic cylinder subtraction and assertions present in the pinned #37 source; they were not measured in this environment.

## Conclusion

This handoff captures the original source fixture and tests, with no PR-head drift. The meaningful missing-datum replay and diagnostic passed, but the exact OpenCascade geometry/suppression control was skipped. It does **not** certify the feature. Rerun the exact tests in the pinned #37 checkout on a supported host with the project CAD runtime (including native libraries) before acceptance.
