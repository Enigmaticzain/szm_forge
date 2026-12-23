# Controlled migration of the architect's implementation

[Original audit](../../reports/ops-planning-2027/architecture.md) · [Annual control center](../../../agent_plans/annual/guide.md) · [Owner manifest at reviewed revision](https://github.com/Enigmaticzain/szm_forge/blob/5b1077eeb10ca4385c1cf630a44eaeeea0795696/docs/engineering/core-architecture/ARCHITECTURE_MANIFEST.json) · [Research responses](https://github.com/Enigmaticzain/szm_forge/blob/fb6b8b3a165a2a48c326599202d5428560fbf345/docs/engineering/research/manifest.json)

**Hold production migration.** The owner labels v1 an executable prototype. The Chief Systems Architect owns all shared contracts and their evolution. The planning team owns dates, assignments, scope reservations and dependency gates. No shared model, schema or persistence format is defined by this plan. The four paths below are an ownership projection from the manifest. A conditional reservation grants no current permission to edit them.

## Intake before implementation

PR #157 was on branch `work`, so resolve the PR head rather than guessing the suggested branch. #158 supplies the eight research controls. Check from the repository root.

```sh
git fetch --no-tags origin 5b1077eeb10ca4385c1cf630a44eaeeea0795696 fb6b8b3a165a2a48c326599202d5428560fbf345
python3 -B scripts/plan.py --annual handoff
python3 -B scripts/plan.py --annual handoff-live
python3 -B -m unittest scripts.test_annual_handoff
```

The first check reads the pinned Git objects. The second also requires both current PR heads to match. These checks verify provenance, ownership, dependency IDs and research mappings only. On drift, retain prior evidence and compare the changed owner manifests, affected tests, reader/writer compatibility and research responses. Have the architect review the new mapping, update the planner pins, rerun the controls and regenerate the affected sets. Continue independent planning in the meantime.

## Exclusive windows

| Gate | Reserved path from v1 | Stop condition |
|---|---|---|
| [68B](../../../agent_plans/annual/library/68.md) and [69B](../../../agent_plans/annual/library/69.md) | No production owner file | Missing accepted predecessor, manifest drift, unreproduced prototype, unsupported conversion or no independent migration review |
| [70B](../../../agent_plans/annual/library/70.md) | ARC-COMPONENT-001 · cad_service/part_contract.py | Density changes geometry revision, a sibling occurrence changes, or units are assumed |
| [71B](../../../agent_plans/annual/library/71.md) | ARC-RESULTS-001 · cad_service/result_validity.py | Pose-only change reuses a world tensor or loses unaffected local mass |
| [72B](../../../agent_plans/annual/library/72.md) | ARC-SOLVER-001 · ai_service/solvers/jobs.py | Old results can become current, a cancelled job publishes or restart loses its provenance |
| [73B](../../../agent_plans/annual/library/73.md) | ARC-PERSISTENCE-001 · new ui/src/offline/projectPersistence.ts | Reopen changes an untouched occurrence, an old project cannot be restored, or rollback loses user data |
| 74B–77B | Independent combined verification with no new owner scope | Disagreement between project, solver, saved file and app, unresolved physical claims or missing rollback evidence |

Keep the original route active while comparing both implementations on disposable copies. Require reviewed architecture coverage for compound edits, transaction safety, recovery, native failures and unsupported inputs before production migration. Run a read-only comparison, shadow replay, explicit opt-in trial, restore from preserved bytes and independent replay before any wider activation. Require owner approval at the exact receiving revision for each production change. Keep later dependent sets closed after any failed gate. A missing capability stays with its architecture owner. Do not work around it in a parallel feature directory.

## Independent planner replay on 23 December 2026

From a clean export of PR #157 at the pinned SHA, use Python 3.12 in a separate exact-CAD virtual environment. Install `python -m pip install -r cad_service/requirements-test.txt pytest`. From `new ui` run `PUPPETEER_SKIP_DOWNLOAD=true npm ci --no-audit --no-fund`. The Node codec uses Vite without a browser. Return to the export root and run the following.

```sh
python -B -m pytest -q -p no:cacheprovider tests/core_engineering/test_geometry.py
node experimental/core_engineering/ui/cli.mjs gearbox
```

All 19 tests passed. Two controls reproduce existing defects. The fixture verifier accepts values re-labelled in metres without scaling. The production projection reports shape and material revisions (2, 1) after a density edit where the prototype reports (1, 2). The prototype refused a skipped revision. The exact STEP box reread was 20,000 mm³. Editing one placement preserved the second occurrence. The 72,000 mm³ job remained historical after resize. The gearbox case rejected old evidence at an 80 mm spacing requiring 100 mm. Its compound edit changed the second-stage distance from 128 to 160 mm and output from 200 to 150 rpm. These tests do not qualify general solids, physical gear behavior or a production migration.

From a separate export of PR #158, install its pinned binary requirements in another virtual environment. Its OCP version differs from the exact CAD stack. Use the [research replay instructions](https://github.com/Enigmaticzain/szm_forge/blob/fb6b8b3a165a2a48c326599202d5428560fbf345/docs/engineering/research/README.md). The eight comparisons ran and 65 tests passed including the SimReady suite. The bearing translated 0.1 m with unknown transfer denied. The mirrored boxes weighed 1.44 kg. The STEP reader measured a 4.5 mm cylinder radius, without establishing solid topology or identity. The graphite heat-capacity fit supplies no structural allowables. Synthetic wear MAE on six forecasts was 28.915 h for Ridge and 0 h for the rate control. Retain the rate comparison and withhold model promotion. Use the architecture owner's decisions for all production assumptions.
