# 2027 engineering plan review · 2 January 2027

[Guide](../../../agent_plans/annual/guide.md) · [Walkthroughs](../../engineering/annual/SHOWCASES.md) · [Technology trials and measured results](../../engineering/annual/RESULTS.md) · [Return](return.json)

**Deliver the editable plate first.** Show a conversion that keeps the original expression, an atomic hole and bolt change and a recoverable conflict. Help the designer decide whether to keep or undo the change. Retain the exact project, revision, displayed quantity or refusal and evidence after reopening. Keep an independent comparison. If the path already works, reproduce it and isolate the remaining gap before writing code.

## What changed

| Previous weakness | Change | Check |
|---|---|---|
| The guide still treated merged #216 as open. | Point to verified Set 14 recovery, keep December results historical and require a live check. | [Recovery](../ops-verified-set-delivery/RECOVERY.md) |
| First-stage objectives were generic. | Every worker now starts with the specific fixture. The third acceptance row identifies an observable result for its engineering procedure. | Compare `prompt 68.004` with `prompt 77.004`. |
| Weekly captions gave no short demonstration order. | Each week has a decision and three featured cases. All 20 still require evidence in every gate. | `demo W01` through `demo W52` |
| The monthly assignment highlighted the final week's workflow. | Bind each review role to all four or five weeks on the same candidate. | `demo M01` through `demo M12` |
| A successful API example could hide version drift or missing work. | Group comparable operations, expose unresolved decisions and add eight isolated reference tests with explicit runtime checks. | `reuse W01-05` and the pilot below |
| A target count could be mistaken for working features. | Count only complete sets, track monthly work and show which demonstrations finish all ten stages. | `scope 1360` |

Use these subcommands after `python3 -B scripts/plan.py --annual`. Prompts and prospective acceptance criteria change here. Static pages and the registry retain the original case definitions and IDs. A future migration must review the new criteria before issue. No activation, qualification or product edits are included.

## What the numbers mean

The audit reconstructed the 532 published pages, registry and calendar from main `fd7b0af6e0d18a51817e7f49275c2eb738b3c6b3`. All generated files matched their Git blob IDs. The automated graph and prompt checks cover 38,586 direct dependencies and 10,980 records. The core consists of 1,040 cases, each with nine implementation or test stages and an independent replay. The other records are 48 monthly checks and 532 integration gates. This verifies coverage and internal structure. It does not establish the scientific validity of every fixture.

The [30-agent scenario](../ops-planning-2027/scaling/COSTS.md) assumes a qualified bridge, 20 writer slots, ten reviewers, at most 24 active participants, 42 staffed hours per week, eight runners and 4,000 requests per week. It reaches 1,360 core stages through 136B. That is 120 complete cases and 160 stages of W07. The other 9,040 stages remain. Review actual accepted throughput and retries after four active weeks. Keep 108B as the first installed milestone. Do not schedule a public release from these estimates.

## Open-source reuse

The current research decisions give 395 partial matches, 12 proposals, 623 gaps and ten held comparisons. The first six weeks contain 60 partial, 12 proposed and 48 missing comparisons. Of 111 API operations, 100 appear in multiple cases covering 1,029 cases, including 619 gaps. These counts indicate where to look for reusable code. A common API does not establish a common engineering model. A held or quarantined source stays excluded.

For each case, reproduce the gap through the named Forge caller. Compare a maintained library on the exact supported step, verify rights and versions, and measure runtime, memory and installation cost. Reuse the accepted implementation through its existing adapter. If a probe solves only a smaller problem, identify the remainder and a separate oracle. For example, a convex hull cannot measure a nested island's filled area. The pilot builds an annulus plus an island and checks its area independently. Do not count an API trial as a new feature.

### Local experiments

```sh
python3 -B scripts/plan.py --annual probe all
python3 -B -m scripts.annual_pilot
```

All 111 library examples and eight additional synthetic checks passed on this host. The pilot returned **exit 2** because the local environment differs from the CAD service requirements. Exit 1 signals an experiment failure. Exit 0 means local checks passed with no detected version mismatch among the checked pins. No code is installed by these commands.

| Package | Local | CAD service pin |
|---|---|---|
| CadQuery | 2.7.0 | 2.8.0 |
| cadquery-ocp | 7.8.1.1.post1 | 7.9.3.1.1 |
| NumPy | 2.3.5 | 2.4.6 |

SciPy 1.17.0 and SQLite 3.55.0 supplied the other checks. Repeat against the issued product and its reviewed environment. No supplier data or weights were used.

| Case | Observation | Limit or adverse control |
|---|---|---|
| W01-05 | World point (0, 10, 0) mm with inverse recovery | Rank detected a singular frame |
| W02-14 | 7.13–7.17 mm crossed the 7.16 mm upper bound | Indeterminate verdict, inverted limits rejected |
| W03-16 | 800 g with 18.8680 g standard uncertainty | Withheld when correlation was unknown |
| W04-04 | Three unique operations from four deliveries | Missing predecessor held in an in-memory trial |
| W05-02 | 0.1 mm nearest point in a 100-point fixture | Ties left unresolved across three simulated zoom factors |
| W05-15 | 213.62830 mm² of filled area | Tangent circles held, general contours unverified |
| W06-09 | 17.16815 mm³ removed from the cube | Rejected excessive radius before construction |
| W06-11 | 3,392 mm³ shell with a 2 mm floor | Rejected a collapsed cavity before construction |

The two existing service examples also ran locally. A plate reopened at 72,000 mm³ after a change from 36,000 mm³ and a stale edit was refused. STEP reimport preserved a 1,000 mm³ cube and flagged the 900 mm³ control. These are service measurements only. No desktop, installed build, target laptop or independent qualification was exercised.

## Verification

```sh
python3 -B scripts/plan.py --check-plan
python3 -B scripts/plan.py --check
python3 -B scripts/plan.py --annual audit
python3 -B scripts/plan.py --annual verify
python3 -B -m unittest scripts.test_annual scripts.test_annual_semantics scripts.test_annual_runtime scripts.test_annual_schedule
```

The local planning subset passed 68 tests including invalid cases, duplicate steps, invalid capacity, missing groups, stale inputs, hold visibility, all 52 walkthroughs and all 12 monthly portfolios. An independent review of the first head found that sample counts, unrelated nodes or solver residuals could be undefined. The revised criteria distinguish supplied uncertainty, graph and mesh controls, numerical results and repeated sweeps. The original targets and challenges remain mandatory. The generated output comparison reported zero changed files. The local security scan covers only retrieved paths. Use the repository CI for full-tree checks and independent review on the submitted head. To withdraw the change, revert the planning update as a unit. No stored projects or eligibility records require migration.
