# Controlled migration of the architect's implementation

[Original audit](../../reports/ops-planning-2027/architecture.md) · [Annual control center](../../../agent_plans/annual/guide.md) · [Owner manifest at reviewed revision](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/ARCHITECTURE_MANIFEST.json) · [Research responses](https://github.com/Enigmaticzain/szm_forge/blob/21107cdfdc828a4e18b827585cb2d56a4f19cf17/docs/engineering/research/manifest.json)

**Hold production migration.** The owner labels v1 an executable prototype. The Chief Systems Architect owns all shared contracts and their evolution. The planning team owns dates, assignments, scope reservations and dependency gates. No shared model, schema or persistence format is defined by this plan. The four paths below are an ownership projection from the manifest. A conditional reservation grants no current permission to edit them.

## Owner comparison on 28 December 2026

The [six new #158 comparisons](../../reports/ops-planning-2027/combined/SUPPLEMENT.md) at `801bf36b8` are advisory and preserve issued assignments. The [combined replay](../../reports/ops-planning-2027/combined/README.md) examines the owner resolution #234, main, #157, #158 and #160 together. The direct #160 merge still conflicts. Use the owner's integrated candidate once for review. EXP-0231 passed the updated selector, switched to unqualified with changed evidence and retained the prior failure control. No migration or merge is authorized.

## Intake before implementation

[Follow-up review](../../reports/ops-planning-2027/OPERATIONS.md) at `0b1521e7ce6740aeac45c9090207a5701f830957` records passing BOM publication, stale-read and restart controls. Keep the previous counterexample. Check two 36,000 mm³ plates at 7,800 kg/m³ for 72,000 mm³ and 0.5616 kg in 71B. Reject incorrect finite mass and volume independently. At `a32664bf323eac3d0cce969742111b00a366c751` the new repair manifest names product `19cd30637e7d2979ef071a75e4e3aeeaf98b75bf`. Recheck solver integrity and the sketch contract independently. The four reservations remain inactive. Research at `d5606278c452f451328a0df5cd17a0c2a23e83b8` retains the same assignment crosswalk and updates the assembly checks.

PR #157 was on branch `work`, so resolve the PR head rather than guessing the suggested branch. #158 supplies the eight research controls. Check from the repository root.

```sh
git fetch --no-tags origin refs/pull/157/head refs/pull/158/head refs/pull/160/head refs/pull/234/head refs/pull/235/head refs/pull/236/head
git fetch --no-tags origin d5606278c452f451328a0df5cd17a0c2a23e83b8 a32664bf323eac3d0cce969742111b00a366c751 a3ea301045a4481003437538c64ecf5142b87d3e 0b1521e7ce6740aeac45c9090207a5701f830957 a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8 8b9b891d0cfc65bdfb7793387b9e1ae8eb1d581e 21107cdfdc828a4e18b827585cb2d56a4f19cf17 0b025df5bba1f5231579585f610ba5debab4b39b 5b1077eeb10ca4385c1cf630a44eaeeea0795696 fb6b8b3a165a2a48c326599202d5428560fbf345
python3 -B scripts/plan.py --annual handoff
python3 -B scripts/plan.py --annual handoff-live
python3 -B -m unittest scripts.test_annual_handoff
```

The first check reads the pinned Git objects. The second also requires the current heads of #157, #158 and #160 to match. These checks verify provenance, ownership, dependency IDs and research mappings only. On drift, retain prior evidence and compare the changed owner manifests, affected tests, reader/writer compatibility and research responses. Have the architect review the new mapping, update the planner pins, rerun the controls and regenerate the affected sets. Continue independent planning in the meantime.

## Candidate repairs and expanded research

On 24 December the [repair supplement](https://github.com/Enigmaticzain/szm_forge/blob/a65c9ab12fd599aa3c3e505e8011b11e25c0b1e8/docs/engineering/core-architecture/repair-manifest.json) superseded the baseline-only view of #160. It targets #157 at `0b025df5b`. It retains the frozen architecture, research and planning files and maps the same four paths to 70B–73B. The planner checks every reserved owner and file, research alias, test path, tested ancestry, report-only delta and inactive status. These checks give no authority to roll out a new reader or writer.

The [independent replay](../../reports/ops-planning-2027/repair-replay.md) records which corrections are observable on the candidate. Keep the original tests below as controls. In particular, hold 71B for a 36,000 mm³ row with a 1 mm³ reported total. Verify refusal on publication and legacy read. For 70B require explicit adjacent material/shape revisions. For 72B recompute unverified jobs and preserve history. For 73B require two cold opens and rollback from original files. Missing legacy geometry requires a verified source. Rebuild native consumers together before any controlled transition. Check mixed versions, loss of power, material provenance and clock calibration with the responsible owners. Keep CORE-03 automated edits disabled and measure PERF-01 on representative large projects.

The [expanded research](../../reports/ops-planning-2027/QUALITY.md) uses PR #158 at `8b9b891d0` and the original planning head `38058b2ba`. The earlier references at `21107cdfd` remain inputs to the repair supplement. Keep earlier reports separate from results on the receiving revision.

## Previous intake on 24 December 2026

The live check detected a change from `5b1077eeb10ca4385c1cf630a44eaeeea0795696` to `0b025df5bba1f5231579585f610ba5debab4b39b`. The [architect’s adoption plan](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/migration.md) references PR #156 at 9edd4571e. The three frozen files are byte-identical across the two architecture revisions. The live check now verifies the prior and current bytes, the [14-capability catalog](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/capabilities.json), four existing boundaries and matching research responses. The original PR #158 assessment at fb6b8b3a1 used the earlier checkpoint. The [refreshed research mapping](../../reports/ops-planning-2027/research/README.md#research-handoff-on-24-december-2026) at 21107cdfd explicitly references 0b025df5b. It retains all eight records and the same digest. Independent review remains open. No additional writer or scope is created by a catalog entry.

Use the architect's A–C sequence for 68B and 69B. The later tickets reserve possible work during D–F. Each requires the actual prior phase to have passed and an approved owner PR. The first UI shadow in ProjectContext.tsx, native repairs and changes to legacy readers outside the four paths need separate approved work from those owners. Only one writer may operate. Stop at a blocked prerequisite even when a calendar target passes. Phase G retirement remains a separate owner decision after the compatibility window. No annual assignment authorizes it.

| Gate or first dependent use | Required counterexample | Owner evidence |
|---|---|---|
| 68B and 69B | Project a 150 mm edit as 0.15 m with revisions 2/1. Test a null volume separately. Neither candidate patch is an activation switch. | [UI-01 and UI-04–07](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/ui.md) cover placement, shape changes, round-trip precision, dimensions and inspector counts. |
| 70B and every AI or manufacturing consumer in weeks 27 and 40 | Preserve unknown material. Distinct boxes give 0.471 kg together. Reject 0.314 kg and implicit steel. | UI-02/03 and NAT-06. Compare kind, material trace and true component identity. |
| 71B and 72B | Fail a null volume, an empty or unconverged worker result and reuse across remeshing. Reject old fields as soon as a changed mesh is accepted. | [JOB-01/02](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/jobs.md) and NAT-05. Require independent HTTP and native replay. |
| 73B and all cold imports | Require two instances and one valid relationship after a cold start. A successful return with zero instances blocks save and migration. | [NAT-02 and native controls](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/engineering/core-architecture/native.md). Preserve originals under every failure. |
| 74B–77B | Refresh both meshes after shared shape edits, remove the joint from both views, compose nested rotations and prove rollback. | NAT-01, NAT-03 and NAT-07 on the combined candidate. |
| Week 36 telemetry | Select the latest event by time, retain both samples through exchange and refuse a foreign asset reusing a stream ID. | NAT-04a/b/c. A synthetic plot round trip alone leaves these checks open. |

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

From a clean export of PR #157 at the original 5b1077eeb checkpoint, use Python 3.12 in a separate exact-CAD virtual environment. Install `python -m pip install -r cad_service/requirements-test.txt pytest`. From `new ui` run `PUPPETEER_SKIP_DOWNLOAD=true npm ci --no-audit --no-fund`. The Node codec uses Vite without a browser. Return to the export root and run the following.

```sh
python -B -m pytest -q -p no:cacheprovider tests/core_engineering/test_geometry.py
node experimental/core_engineering/ui/cli.mjs gearbox
```

All 19 tests passed. Two controls reproduce existing defects. The fixture verifier accepts values re-labelled in metres without scaling. The production projection reports shape and material revisions (2, 1) after a density edit where the prototype reports (1, 2). The prototype refused a skipped revision. The exact STEP box reread was 20,000 mm³. Editing one placement preserved the second occurrence. The 72,000 mm³ job remained historical after resize. The gearbox case rejected old evidence at an 80 mm spacing requiring 100 mm. Its compound edit changed the second-stage distance from 128 to 160 mm and output from 200 to 150 rpm. These tests do not qualify general solids, physical gear behavior or a production migration.

From a separate export of PR #158, install its pinned binary requirements in another virtual environment. Its OCP version differs from the exact CAD stack. Use the [research replay instructions](https://github.com/Enigmaticzain/szm_forge/blob/fb6b8b3a165a2a48c326599202d5428560fbf345/docs/engineering/research/README.md). The eight comparisons ran and 65 tests passed including the SimReady suite. The bearing translated 0.1 m with unknown transfer denied. The mirrored boxes weighed 1.44 kg. The STEP reader measured a 4.5 mm cylinder radius, without establishing solid topology or identity. The graphite heat-capacity fit supplies no structural allowables. Synthetic wear MAE on six forecasts was 28.915 h for Ridge and 0 h for the rate control. Retain the rate comparison and withhold model promotion. Use the architecture owner's decisions for all production assumptions.

## Replaying the extended prototype

For 0b025df5b follow the [author's setup](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/reports/ops-core-architecture-2027/CONTINUE.md) on a disposable export. The planning replay used Python 3.12, the same isolated CAD environment with httpx 0.27.2, jsonschema 4.26.0 and CMake 3.31.10, and the existing Node dependencies after comparing the entire new ui tree.

```sh
bash tests/core_engineering/run.sh
PYTHONPATH=.:ai_service .venv-cad/bin/python -B tests/core_engineering/test_jobs.py --http
```

The catalog resolved 14 capabilities. Python passed 305 tests and 55 subtests with six deprecation warnings. TypeScript passed and all five Node tests ran successfully. Isolated repair candidates rejected a null volume at publication and read, and persisted 0.15 m with an unchanged sibling. The demo and gearbox commands exited successfully. These results overlap the first geometry run.

On untouched product code with deliberately modified disposable records, JOB-01 returned HTTP 200 and ok=true with unusable worker output. JOB-02 changed a 20,000 mm³ measurement to null while valid remained true and recompute false. The test command succeeds by reproducing those failures. No spontaneous corruption is inferred. PyTorch was absent and the optional DXF home cache could not be written.

For the headless diagnostic use the same export and keep its exit code separate.

```sh
bash scripts/bootstrap_ci_env.sh
PATH="$PWD/.venv-cad/bin:$PATH" bash tests/core_engineering/native/run.sh
```

The [architect's receipt](https://github.com/Enigmaticzain/szm_forge/blob/0b025df5bba1f5231579585f610ba5debab4b39b/docs/reports/ops-core-architecture-2027/return.json) records exit 1 with nine failed production expectations after three native regressions and a telemetry exchange passed. Exit 2 indicates fixture setup failure. Keep all nine holds until repaired and independently replayed. Never treat a green prototype run as removal of these holds.


The planning team independently repeated the native run on 24 December. The two CTest targets, directly linked scene test and telemetry exchange passed. The diagnostic returned 1 with all nine failures. NAT-01 kept both vertices at 0.01 m and NAT-02 restored zero instances with one constraint. NAT-03 left a local edge to the deleted endpoint. The three NAT-04 cases returned 290 for the latest sample, zero points on panel import and accepted a different asset. NAT-05 exposed an obsolete field at remesh submission. NAT-06 selected MAT-STEEL-STRUCT for unknown material. NAT-07 gave the nested tip near (0,0,−1) m instead of (0,1,0). These observations support the holds above.
