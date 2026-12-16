# 1.022 · Decimal BOM control handoff

## Scope and tested revision

- **Task:** 1.022, materials engineer; evidence-only control for downstream 5.001.
- **Product tested:** PR #48, `fix/sketch-profile-closure-2026-12-13`, exact SHA `86967f4b900bfefca1635a841a4810d6dd13e23f` (detached worktree `/tmp/szm-forge-1.022`).
- **Review-head drift:** the pinned SHA and latest PR head both resolved to `86967f4b900bfefca1635a841a4810d6dd13e23f` on the final check; PR #48 remained open. **No changed paths; no head-drift rerun was needed.** The tested worktree was clean. Control files are the only changes in this handoff.
- **Control:** `handoff/1.022/bom.py`; uses `Decimal` for independent analytic expectations and posts test requests through the actual `/cad/assembly-report` in-process API. It does not modify product files or write artifacts.

## Exact controls and results

Mass reference uses `mass_kg = volume_mm3 × density_kg_m3 × 0.000000001`, with decimal inputs, and compares API numbers to the reference within `1e-12 kg`.

1. **Mixed-density 10 mm cubes, both orders.** Input geometry for each: box, `length=10`, `width=10`, `height=10` mm; volume `1000 mm³`. Per-item densities: `1000` and `9000 kg/m³`, with override values assigned by occurrence index. Expected per-item masses are `0.001 kg` and `0.009 kg`; expected total and BOM line sum are `0.010 kg`, independent of order. Measured total in each order was `0.010000000000000002 kg`; measured BOM line sum was `0.0100000000000000012 kg`. Both occurrences resolved to their own rows and individual masses were within tolerance. **PASS.**
2. **Like-material grouping control.** Two identical 10 mm cubes with `material_id=MAT-CONTROL-ALLOY`, `material_grade=control-grade`, density `1000 kg/m³`. Expected one row, quantity 2, total `0.002 kg`; measured row/system mass `0.0020000000000000005 kg`. **PASS.**
3. **1,000 small occurrences before rounding.** Sixteen linear patterns of 1 mm cubes at `1000 kg/m³`: fifteen patterns of 64 and one of 40 (`15×64+40=1000`); each pattern is spaced by `2 mm`, and the pattern bases are separated by `200 mm`. Expected unit mass `0.000001 kg`; unrounded aggregate `0.001 kg`. Measured unit mass `0.0000010000000000000002 kg`; measured BOM and system totals each `0.0010000000000000002 kg`, one grouped row with quantity 1,000. **PASS.**
4. **Explicit unknown material.** A 10 mm cube with `material_id=MAT-UNKNOWN-CONTROL`, grade `unresolved-grade`, and no density. Measured density status is `unknown`; item mass and complete system mass are null, `mass_complete=false`, and unknown item index `[0]` is reported. **PASS; no density or mass was fabricated.** The report does not resolve or validate material IDs against a catalog.
5. **Meaningful negative controls / F06.** The deliberately bad legacy geometry-only/first-unit-mass arithmetic gives `0.002 kg` in forward order and `0.018 kg` reversed, versus `0.010 kg` expected. This matches F06's documented failure mode. The decimal round-before-sum negative control rounds each `0.000001 kg` occurrence to a `0.001 kg` display increment first and obtains `0.000 kg`, versus `0.001 kg` when summed before rounding. The script labels both as **EXPECTED FAILURE** while still exiting zero if the real API controls pass. These are arithmetic sensitivity controls, not executions of the old implementation.

**F06 reading:** the prior `docs/reports/ASSIGNMENT_019_BOM_HANDOFF.md` in the tested product checkout documents the old API's observed `0.002 kg` / `0.018 kg` order-dependent lines and the `0.010 kg` expected total. On the current tested SHA, the current API passed the mixed-density/order and aggregation controls below. This is limited to the current mesh-backed API path and is not a product certification.

## Exact environment and commands

Linux x86_64, CPython `3.11.2`, isolated temporary environment `/tmp/szm-bom-venv`. Product checkout at `/tmp/szm-forge-1.022`, detached at the tested SHA above. CAD health returned HTTP 200 and selected `manifold` / `triangulated_solid`; `exact_brep_available=false`, `step_capable=false`, `mass_properties_exact=false`, and mesh fallback is true. API measurements below are therefore mesh integration results, not exact B-Rep results.

Commands and exit codes:

```bash
# In /tmp/szm-forge-1.022
python3 -m venv /tmp/szm-bom-venv
# exit 0

/tmp/szm-bom-venv/bin/python -m pip install --disable-pip-version-check \
  -r cad_service/requirements-mesh.txt pytest httpx
# exit 0; mesh fallback/test dependencies only, no CadQuery/OCP

/tmp/szm-bom-venv/bin/python -B \
  /home/user/szm_forge/handoff/1.022/bom.py
# exit 0; all Decimal/API controls passed; two expected-failure controls printed

/tmp/szm-bom-venv/bin/python -B -m pytest \
  tests/test_cad_service_contract.py -q --tb=short
# exit 0; 26 passed, 1 skipped, 4 subtests passed

/tmp/szm-bom-venv/bin/python -B -m pytest \
  tests/test_traceable_materials.py -q --tb=short
# exit 0; 6 passed
```

The script's own stdout reported the expected and measured masses listed above. Both pytest commands emitted one Starlette deprecation warning: `httpx` with `starlette.testclient` is deprecated; this did not fail the tests. The control script's TestClient emitted the same warning. No product code was changed to address it.

## Unavailable / not claimed

- Exact OpenCascade/CadQuery B-Rep mass, STEP export/round-trip, native desktop and packaged release checks were not run; this environment explicitly selected manifold/trimesh mesh fallback.
- Browser UI material selection, save/reopen through the UI, and full end-to-end workflow were not run.
- Physical reference measurement and independent engineering signoff are outside this control. The API's mesh integration, even when it matches the analytic cubes here, is not an exact geometry certification.
- This package prepares reproducible inputs and a regression control. It does not implement downstream work or certify feature 5.001.
