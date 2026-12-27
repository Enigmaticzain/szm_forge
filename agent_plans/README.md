# SZM Forge · One execution plan

[**2027 control center**](annual/guide.md) · [52-week calendar](annual/calendar.md) · [Engineering cases](../docs/engineering/annual/DEMOS.md) · Annual cards are previews. Run `python3 -B scripts/plan.py --annual operate` to locate the current recovery set and `python3 -B scripts/plan.py --annual verify` to check the library.

**Legacy sequence · 105 sets · 300 assignments · Up to 24 parallel workers · One dependency-safe batch at a time**

**Start or resume work.** The [live dispatcher](https://github.com/Enigmaticzain/szm_forge/actions/workflows/forge-dispatch.yml) prepares one prompt per active assignment. Current main also works directly. For an existing Arena tab, replace `11.001` with its ID and give the following instruction to the agent.

> Preserve this branch and all local changes. Run `git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- 11.001`. Read the returned brief and execute it here. Continue the existing checkpoint, do every available check, update the same PR and return the evidence.

**Set 11 is issued for development.** All workers use `6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd`. The matching packaged application was built from `b820db30d80e690c9a2c93386ebfff835a00dc05`. Use the [per-worker recovery map](../docs/engineering/reviews/SET_11.md) and the [package and laptop evidence](../docs/reports/10B.001/progress.md). Finish outstanding 10B checks within 11 and 11B. Earlier stop messages about the missing review file are obsolete.

**Start here** · [Reports and recovery](../docs/reports/README.md) · [Research and decisions](../docs/engineering/PROJECT_MEMORY.md) · [Set 10 returns and blockers](../docs/engineering/reviews/SET_10.md) · [All sets](#dependency-safe-execution-batches) · [Final checks and builds](#final-checks-and-builds)

**Oldest outstanding owner review** · Set 3 · 1 pending review

[Engineering review through Set 7 and Set 8 checks](../docs/engineering/reviews/SET_7.md) · [Repair owners](../docs/engineering/DEFECTS.md#f23--mixed-unit-example-loses-its-coordinate-frame) · [Asset contract](#asset-contract) · [Study contract](#study-contract)

The review above identifies the oldest missing receipt. Use `--next` for current work. Preserve completed work.

**One link to share** · [Current plan on main](https://github.com/Enigmaticzain/szm_forge/tree/main/agent_plans) · [Demonstrations](#what-to-demonstrate) · [Skills](../.agents/skills/szm-feature-reconstruction/SKILL.md) · [Code and licenses](../docs/engineering/REUSE.md) · [How to work](#how-to-work) · [Owner decisions](#owner-decisions) · [Defects](../docs/engineering/DEFECTS.md) · [Acceptance criteria](../docs/engineering/QUALIFICATION.md)

Assignment IDs remain stable as historical task references. Use the generated execution batch number for dispatch. The ID prefix identifies the original source group. The scheduler puts only tasks whose prerequisites are already complete into a batch, caps each batch at 24, and advances after the reviewed integration reaches main.

The [Set 1 review](../docs/engineering/reviews/SET_1.md) links all 24 returns, proposed patches and unresolved findings. The starting record preserves 14 accepted outcomes from the original 150. This sequence contains the other 136 original jobs, 24 diagnostic jobs and 92 added jobs. The diagnostics do not count as shipped features. The original 75 days are a target.

## Get prompts for any set

**One command from any existing Forge worktree** uses current main for the plan while keeping unfinished files intact. Replace `next` with a job ID to resume that tab, `11` for every worker in that batch or `11B` for its integrator.

```sh
git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- next
```

From clean current main, `python3 -B scripts/plan.py --next --live` reads open PRs and local returns. `--next` alone is offline. Use `--resume 11.001` for one job, `--context 11.001` for the exact source and `--set 11` to inspect the full batch of 24. `--next --live --bundle EMPTY_DIRECTORY` exports the current prompts and status matrix. Refresh before acting on older packets.

**Assign once.** The same agent owns the result until its merge on main is verified. Follow [the finish procedure](../docs/reports/README.md#finish-on-main) on every current and future assignment. Preserve published IDs. A new packet updates instructions on an existing PR.

1. **Work.** One writer per ID on the same issued revision. Resume existing branches. Read the task’s tests, sources, skill actions and dependencies. Use the overlap matrix in the B card for shared files. Each PR starts with `[ID]` and carries [its return](../docs/reports/README.md#record-your-work). Continue unaffected checks when hardware or a provider is unavailable.
2. **Review.** Once all workers submit ready or blocked reports, the dispatcher routes to one B integrator. The same owner fixes failures on the existing PR. The lead takes over if that agent stops. Use `--set NB` with the actual batch number if an agent stops without a report. Inspect the exact PRs and branches, recover missing work, test the combined result and obtain independent review. Instructions and negative controls are in the B card itself.
3. **Continue.** Keep the reviewed worker reports and the integrator’s regular ready return in the integration PR. Its tested commit must be in main’s history. The next batch uses that revision automatically after merge. There is no separate file to create for development dispatch. Preserve the tested commit when merging.
4. **Qualify.** Collect measured evidence in parallel. A working revision never grants owner acceptance. The strict signed evidence chain, device trials, two clean builds and final release decision remain separate. Retain unresolved checks in the report and refuse unsupported claims.

## Final checks and builds

Source assignments **65.001**, **66.001** and **67.001** remain ordered, dedicated end-of-roadmap gates: independent regression; reproducible build and rollback; then frozen-artifact and release-owner review. Their execution batches are **{cycle.batch_for_task("65.001", batches)}**, **{cycle.batch_for_task("66.001", batches)}** and **{cycle.batch_for_task("67.001", batches)}**. No release or publication is automatic.

## Set 10 evidence to retain

| IDs | Deliverable on the combined build |
|---|---|
| [10.001](sets/10/10.001.md) and [10.002](sets/10/10.002.md) | Sole shared CAD route and packaging writers. Keep drawings, patterns, schema and CI intact. |
| 10.003–10.009 | Correct units, assistant mass, real mates, bounds, service inspector, thread section and recovery in one editor. |
| 10.010–10.014 | Connected starter, exact STEP round-trip, dependency rules, contact and BOM checks. |
| 10.015–10.022 | Eight independent provider, preview and permission components using the asset contract below. |
| 10.023–10.024 | Package identity and measured offline performance. |

**Integrator after all returns** · Retain the frozen base, compare every change to its declared parent and incorporate each fix once. Work through shared hooks in dependency order. Port helpers before registrations, then wire the store and UI, then run the tests. Keep the newest schema and retain both sides’ regression cases. Rebuild the delivered artifact from that merged SHA. Repeat the strict starter, real service, mesh fallback, package identity, offline budget, rollback and provider tests. Record each failed check and first affected ID. Hold the handoff for a broken mandatory path. Record a provider access block separately from an offline adapter result. Only the next set can consume the combined handoff.

## Asset contract

All asset workers use the current project authority. A normalized record contains provider, package ID, revision, asset path, SHA-256, dependency paths and hashes, attribution and per-use decisions. Store the source length unit, up axis, handedness, local-to-parent transform, occurrence path and prototype separately. Normalize translation and geometry to metres exactly once at the scene boundary. Display entered engineering units. Preserve native geometry for re-export.

Use the same exchange shape for independent adapter tests. Reuse existing equivalent fields via a mapper. Keep this exchange format outside the persistent project schema.

```json
{
  "provider": "owned", "package_id": "box", "revision": "r1",
  "path": "part.usda", "sha256": "REPLACE_WITH_64_LOWERCASE_HEX",
  "dependencies": [], "source": {"metres_per_unit": 0.001, "up": "Z", "hand": "right"},
  "occurrences": [{"path": "/box", "prototype": "p1", "parent": null,
    "translation_m": [0.1, 0, 0], "rotation_xyzw": [0, 0, 0, 1], "scale": [1, 1, 1]}],
  "properties": {}, "rights": {"view": "allowed", "redistribute": "unknown"},
  "eligible": {"preview": true, "collision": false, "dynamics": false, "manufacture": false},
  "diagnostics": []
}
```

The hash placeholder is deliberately invalid. Hash the actual fixture bytes before use. Reject conflicting IDs and missing units. Each dependency has its own path, digest and permission record. Use `allowed`, `denied` or `unknown` per action. Unknown actions cannot proceed. Quaternions are unit length with scalar last. Preserve non-rigid transforms or reject them explicitly.

Use separate fields for display mesh, collider, engineering solid, joint, mass in kg, center of mass in m and inertia in kg·m² with frame and origin. Every field needs a source and status. Missing properties remain unknown. Adapter inputs are read-only local files or manifest bytes with a bounded approved resolver. Return a record, diagnostics and capability flags for preview, collision, dynamics, manufacture and redistribution. Resolve nested terms before transferring payloads. Use [pinned sources](../docs/engineering/REUSE.md#asset-discovery-and-physical-models). Register the adapters together in 11.002, then demonstrate insertion in 12.004 and a real supplier pilot in 14.003.

## Study contract

Each study consumes the project and occurrence revisions, input hashes, units, coordinate frame, assumptions, stated validity domain, numerical method and immutable measurement references. The output names the actual solver and version, numeric result, tolerance and its rationale, residuals, uncertainty, evidence type and unavailable states. Expose the result in the normal study, inspection or assistant workflow. Save and reopen the same evidence. A changed input invalidates dependent results.

Use one integration path per batch. Expose validated Python studies through the existing solver and evidence registry and add their UI commands to the active workspace. The owner of a shared file handles that file. When a file is outside every brief, the release integrator owns registration after the parallel returns. Each proposed hook must identify its tested caller, input and result types, an example request and expected result, plus a minimal patch against the common base. Require a combined replay from the actual menu or assistant tool. Do not accept unused adapters.

Keep analytical verification, comparison with another implementation, synthetic data and physical validation distinct. Freeze measured validation cases and thresholds before fitting. Split by physical machine and time. Report rejected examples, failures and denominator. No data means the corresponding physical claim stays unverified. Use local CPU checks first. Optional model adaptation remains in 48.004 with its consent, data rights and budget conditions. A model must beat the deterministic baseline on sealed cases to justify promotion.

## Pending in the review record

- [3.002 · Open an editable mixed-unit example from File](sets/3/3.002.md) · Desktop onboarding engineer

## Replay a pending review

This example is for review only. Keep the current execution set separate. For new work use the selected set with its handoff SHA above.

```text
Work only on SZM Forge 3.002. Use the current main branch of https://github.com/Enigmaticzain/szm_forge for agent_plans/README.md and scripts/plan.py. Run git fetch origin main, then run python3 -B scripts/plan.py --prompt 3.002 from a clean control checkout. Fetch the working revision in the brief and verify it in an isolated worktree. Check each input and preserve prior work. If the command refuses, report the reason and stop. Preserve other agents' changes. Read and apply the linked skills from main. Show the upstream code you used, the actual Forge change, a comparison with the baseline and the exact tested revision. Do not begin another set.
```

## What to demonstrate

Each row describes a future acceptance test. See the signed evidence for what works today.

| Historical source-set milestone (not the execution-batch number) | Show the owner |
|---|---|
| 2 | A mixed-unit selection with measured export widths, plus verified exact and mesh mass properties on the combined product. |
| 3–4 | [Open an example](sets/3/3.002.md), [measure a part](sets/3/3.003.md), then [ask about its mass](sets/4/4.002.md) with no model installed. |
| 5–7 | [Compare gear speeds](sets/5/5.003.md), [inspect a thread section](sets/6/6.003.md) and [replay the whole starter workflow](sets/7/7.003.md). |
| 10–14 | Open the recovered starter and insert a permission-checked scene item. Verify the real NVIDIA result separately from an offline fixture. |
| 11, 15, 28 | Reopen a drilled assembly from the installer, measure an actual thread profile, then edit and drive a constrained gearbox. |
| 30–42 | Trace an alloy state, water properties, material loss and stress cycles to a part. Inspect uncertainty and a held-out life evaluation. |
| 43, 56 | Reproduce structural, electrical, thermal and flow results. Take a requirement through an approved AI edit, solve, evidence citation and undo. |
| 45–56 | Compare stage positioning and optical response, a civil ventilation branch and instrument cooling. Inspect a manufactured deviation, service history and an AI-proposed alternative. |
| 58–60 | [Lay out four corners](sets/58/58.006.md), [check wheel reactions](sets/59/59.005.md) and [compare two chassis configurations](sets/60/60.003.md). |
| 60–62 | Replay the vehicle duty cycle and the machine history after reinstall. Challenge the assistant with missing evidence and unseen serials. |
| 62–67 | Repeat on the packaged candidate, review every defect and publish only independently demonstrated claims after owner signoff. |

## Historical assignments before the batched schedule

### Historical Set 1 · Closed · replay only

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [1.001](sets/1/1.001.md) | Check the architecture CLI against the single plan | Architecture owner | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/5f61db6a2664c9415483dbd6c4c13ef092a02947/handoff/1.001/report.md) |
| [1.002](sets/1/1.002.md) | Verify release workflow identity and publication controls | Release tooling reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/6283cc2be774b172166bb4cd178732afeba65abc/handoff/1.002/report.md) |
| [1.003](sets/1/1.003.md) | Exercise agent handoffs in clean and dirty worktrees | Developer tooling tester | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/a687d10f2db0d6e8e5bead1409570e2c51826e57/handoff/1.003/report.md) |
| [1.004](sets/1/1.004.md) | Check navigation and prevent retired plans from returning | Repository navigation reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/6550d360107b5242b8878cc7a6315766f33dca9c/handoff/1.004/report.md) |
| [1.005](sets/1/1.005.md) | Repair ambiguous part selection in the browser test | Viewport owner | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/1a3183e267b432230c36aadb9fb8aaf4ebdba6dc/handoff/1.005/report.md) |
| [1.006](sets/1/1.006.md) | Measure camera scale and ray picking at two zoom levels | 3D picking tester | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/94d73ee97b9a3de8c96a8c2180851c33f31fce0f/handoff/1.006/report.md) |
| [1.007](sets/1/1.007.md) | Verify inspector edits and occurrence identity on reopen | Project persistence tester | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/966e12e574cb1a6027ba28b2d16ed4f39bc1db75/handoff/1.007/report.md) |
| [1.008](sets/1/1.008.md) | Measure exported world widths with OpenUSD | Exchange engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/0e19caa5f53c2bd1a6d780cd82471a3d302c707c/handoff/1.008/report.md) |
| [1.009](sets/1/1.009.md) | Check off-origin boolean placement and persistence | Geometry QA engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/a5e3bd2cceed8911c2f5e646d9cad3e522e8f51b/handoff/1.009/report.md) |
| [1.010](sets/1/1.010.md) | Map the seven viewport conflicts to regression checks | UI integration reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/7dc91a377c35bbf98c8e161a5ea993fdd77fffce/handoff/1.010/report.md) |
| [1.011](sets/1/1.011.md) | Design the datum hole adapter for the current extrusion model | Feature history engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/81a495caf5b62316f8300fb79c29810c64656578/handoff/1.011/report.md) |
| [1.012](sets/1/1.012.md) | Capture the original hole feature and suppression behavior | CAD fixture author | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/35f4bbe097f69c476fa97995617346e7f0bb78fb/handoff/1.012/report.md) |
| [1.013](sets/1/1.013.md) | Build an independent clearance hole reference | Independent metrology engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/9d5847571f795728a5bf888cb37d425398f7299c/handoff/1.013/report.md) |
| [1.014](sets/1/1.014.md) | Specify competing edits and invalidation after a failed cut | Revision contract tester | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/1c7946312cc8be3de4d2bc31aee3d29c1759e0af/handoff/1.014/report.md) |
| [1.015](sets/1/1.015.md) | Prepare the hole feature browser acceptance fixture | CAD workflow tester | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/c6edeffe2bfe1e3a8bdf66e904ad2f0c6da39674/handoff/1.015/report.md) |
| [1.016](sets/1/1.016.md) | Independently check open and closed mass measurements | Independent CAD reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/e41bad5acb42e6ddc0550b4bb7a1ee0ccfb8e974/handoff/1.016/report.md) |
| [1.017](sets/1/1.017.md) | Verify rejected measurement leaves stored bytes unchanged | Persistence reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/9d7d17c68df66720dd19e3a02568d0ca0d6f1b3f/handoff/1.017/report.md) |
| [1.018](sets/1/1.018.md) | Calculate mass and transformed inertia in SI units | Mechanical verification engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/9d8a7a1a60e17c12a0316a57f0a04f495eb28380/handoff/1.018/report.md) |
| [1.019](sets/1/1.019.md) | Check solid validation across exports and saves | CAD route tester | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/1f9d626492e9a4b03493fe49bb47af401bb0bb7f/handoff/1.019/report.md) |
| [1.020](sets/1/1.020.md) | Compare drilled shape precision on both CAD backends | Metrology reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/cb9b1d2dcc35f48fca86e22444553afccb790854/handoff/1.020/report.md) |
| [1.021](sets/1/1.021.md) | Build independent world bounds controls | Assembly geometry reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/f8a694aed1f47b10a6e0c3a9b30d33b3b16cdbbb/handoff/1.021/report.md) |
| [1.022](sets/1/1.022.md) | Prepare unrounded material and BOM controls | Materials engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/ca476a7a1113d036d4be3cad38eb82924b9c9d4e/handoff/1.022/report.md) |
| [1.023](sets/1/1.023.md) | Prepare valid and invalid bolted joint cases | Joint verification engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/954d4a5178f2fe27f9556e7262910a28e00ddabb/handoff/1.023/report.md) |
| [1.024](sets/1/1.024.md) | Prepare independent STEP exchange checks | CAD exchange reviewer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/189b0bd011547d079345be88d0bc0e7366515558/handoff/1.024/report.md) |

### Historical Set 2 · Closed · replay only

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [2.001](sets/2/2.001.md) | Normalize mixed-unit viewport operations | Desktop geometry engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |
| [2.002](sets/2/2.002.md) | Verify mass properties and units against analytic shapes | Geometry verification engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |

### Historical Set 3 · Historical assignment

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [3.001](sets/3/3.001.md) | Drill a datum-referenced clearance hole | Feature-history engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |
| [3.002](sets/3/3.002.md) | Open an editable mixed-unit example from File | Desktop onboarding engineer | Available |
| [3.003](sets/3/3.003.md) | Show live dimensions and measured mass on selection | CAD inspector engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |

### Historical Set 4 · Historical assignment

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [4.001](sets/4/4.001.md) | Compute assembly bounds in the world frame | Assembly geometry engineer | Available |
| [4.002](sets/4/4.002.md) | Ask the assistant about a real part without changing it | Assistant interface engineer | Available |

### Historical Set 5 · Historical assignment

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [5.001](sets/5/5.001.md) | Reconcile BOM masses by material and revision | BOM and materials engineer | Available |
| [5.002](sets/5/5.002.md) | Assemble the first two-plate joint | Mechanical assembly engineer | Available |
| [5.003](sets/5/5.003.md) | Compare two gear ratios in the live isometric viewer | Mechanical visualization engineer | Available |

### Historical Set 6 · Historical assignment

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [6.001](sets/6/6.001.md) | Round-trip exact parts through STEP | CAD exchange engineer | Available |
| [6.002](sets/6/6.002.md) | Expose an assembly inspector in the desktop UI | Desktop workflow engineer | Available |
| [6.003](sets/6/6.003.md) | Inspect a bolt in an editable axial section | Fastener geometry engineer | Available |

### Historical Set 7 · Historical assignment

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [7.001](sets/7/7.001.md) | Invalidate and recompute dependent results | Project graph engineer | Available |
| [7.002](sets/7/7.002.md) | Measure the free offline desktop profile | Performance engineer | Available |
| [7.003](sets/7/7.003.md) | Replay the first visible engineering workflow from a clean profile | Desktop workflow tester | Available |

### Historical Set 8 · Historical assignment

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [8.001](sets/8/8.001.md) | Distinguish clearance, contact and interference | Geometry verification engineer | Available |
| [8.002](sets/8/8.002.md) | Test undo, interruption and project restoration | Reliability engineer | Available |

### Historical Set 9 · Historical assignment

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [9.001](sets/9/9.001.md) | Generate a dimensioned plate drawing | CAD drawing engineer | Available |

## Dependency-safe execution batches

The scheduler produces **48 worker batches** from Set 10 onward, with no more than 24 workers per batch. Dependencies must be complete before a task is eligible; workers use isolated worktrees, and any same-batch scope overlaps are enumerated in the integration handoff for deliberate reconciliation. Source assignment IDs stay unchanged.

### Execution batch 10 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [10.001](sets/10/10.001.md) · Pattern holes and fasteners from one definition | 10 | Mechanical feature engineer | Pending |
| [10.002](sets/10/10.002.md) · Build and replay the Linux release candidate | 10 | Release engineer | Perform with AI on your laptop |
| [10.003](sets/10/10.003.md) · Repair the editable example at the unit boundary | 10 | Desktop import engineer | Pending |
| [10.004](sets/10/10.004.md) · Make the assistant cite the live part measurement | 10 | Assistant integration engineer | Pending |
| [10.005](sets/10/10.005.md) · Constrain the fastener to the actual drilled hole | 10 | Joint solver engineer | Pending |
| [10.006](sets/10/10.006.md) · Reject nonfinite placements and verify installed world bounds | 10 | Geometry API reviewer | Pending |
| [10.007](sets/10/10.007.md) · Connect tree selection to live assembly results | 10 | Desktop state engineer | Pending |
| [10.008](sets/10/10.008.md) · Keep thread section and mass inspection in one editor | 10 | Fastener UI engineer | Pending |
| [10.009](sets/10/10.009.md) · Reconcile recovery with unit and dependency history | 10 | Persistence engineer | Pending |
| [10.010](sets/10/10.010.md) · Expose the first failing step of the installed starter | 10 | Independent desktop tester | Pending |
| [10.011](sets/10/10.011.md) · Recover the independent STEP transfer and negative cases | 10 | Exchange engineer | Pending |
| [10.012](sets/10/10.012.md) · Migrate old documents without reviving stale results | 10 | CAD history engineer | Pending |
| [10.013](sets/10/10.013.md) · Qualify contact classification under transformed geometry | 10 | Contact mechanics engineer | Pending |
| [10.014](sets/10/10.014.md) · Replay the edited BOM and gear train after reopening | 10 | Assembly acceptance tester | Pending |
| [10.015](sets/10/10.015.md) · Resolve a pinned NVIDIA SimReady package on demand | 10 | Hugging Face ingestion engineer | Pending |
| [10.016](sets/10/10.016.md) · Import an OpenUSD hierarchy at engineering scale | 10 | Scene exchange engineer | Pending |
| [10.017](sets/10/10.017.md) · Read a jointed MuJoCo reference assembly | 10 | Robot library engineer | Pending |
| [10.018](sets/10/10.018.md) · Separate Gazebo visual, inertial and collision geometry | 10 | Industrial model importer | Pending |
| [10.019](sets/10/10.019.md) · Render attributed glTF previews without inventing mechanics | 10 | Viewer engineer | Pending |
| [10.020](sets/10/10.020.md) · Enforce asset and dependency permissions offline | 10 | Provenance engineer | Pending |
| [10.021](sets/10/10.021.md) · Keep NVIDIA appearance separate from engineering properties | 10 | Material library engineer | Pending |
| [10.022](sets/10/10.022.md) · Normalize two independent gripper package indexes | 10 | Supplier catalogue engineer | Pending |
| [10.023](sets/10/10.023.md) · Prove which frontend the installed executable contains | 10 | Artifact investigator | Perform with AI on your laptop |
| [10.024](sets/10/10.024.md) · Recover the resource benchmark and detect skipped workloads | 10 | Performance engineer | Perform with AI on your laptop |
| [10B.001](sets/10B/10B.001.md) · Finish the combined Workshop build and prove the installer | — | Integration lead | One combined handoff |

### Execution batch 11 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [11.001](sets/11/11.001.md) · Accept the bolted plate from a fresh installation | 11 | Independent product acceptance lead | Perform with AI on your laptop |
| [11.002](sets/11/11.002.md) · Unify scene adapters behind one local catalogue query | 11 | Import integration engineer | Pending |
| [11.003](sets/11/11.003.md) · Retest the seven-set workflow on the downloaded build | 11 | Independent package verifier | Perform with AI on your laptop |
| [11.004](sets/11/11.004.md) · Replay pattern positions and fastener quantities | 11 | Mechanical pattern reviewer | Pending |
| [11.005](sets/11/11.005.md) · Replay mixed units and USD export | 11 | Unit exchange reviewer | Pending |
| [11.006](sets/11/11.006.md) · Replay mate edits and cancellation | 11 | Assembly mate reviewer | Pending |
| [11.007](sets/11/11.007.md) · Replay finite placements and world bounds | 11 | Assembly bounds reviewer | Pending |
| [11.008](sets/11/11.008.md) · Replay live CAD inspector and service-off behavior | 11 | Desktop inspector reviewer | Pending |
| [11.009](sets/11/11.009.md) · Replay persistence recovery and stale jobs | 11 | Persistence recovery reviewer | Pending |
| [11.010](sets/11/11.010.md) · Replay exact STEP readback | 11 | STEP exchange reviewer | Pending |
| [11.011](sets/11/11.011.md) · Replay mesh fallback and exact reader selection | 11 | CAD fallback reviewer | Pending |
| [11.012](sets/11/11.012.md) · Replay BOM and missing-density behavior | 11 | Assembly accounting reviewer | Pending |
| [11.013](sets/11/11.013.md) · Replay gearbox cancellation and save/reopen | 11 | Gearbox acceptance reviewer | Pending |
| [11.014](sets/11/11.014.md) · Replay NVIDIA and SimReady access | 11 | Provider access reviewer | Pending |
| [11.015](sets/11/11.015.md) · Replay OpenUSD scale and hierarchy | 11 | OpenUSD exchange reviewer | Pending |
| [11.016](sets/11/11.016.md) · Replay MuJoCo joints and mass | 11 | MuJoCo exchange reviewer | Pending |
| [11.017](sets/11/11.017.md) · Replay Gazebo visual, collider and inertial geometry | 11 | SDF exchange reviewer | Pending |
| [11.018](sets/11/11.018.md) · Replay attributed glTF previews | 11 | glTF preview reviewer | Pending |
| [11.019](sets/11/11.019.md) · Replay asset dependency permissions | 11 | Asset rights reviewer | Pending |
| [11.020](sets/11/11.020.md) · Replay appearance and engineering material separation | 11 | Material appearance reviewer | Pending |
| [11.021](sets/11/11.021.md) · Replay two gripper supplier catalogues | 11 | Supplier catalogue reviewer | Pending |
| [11.022](sets/11/11.022.md) · Replay package identity and UI digest | 11 | Artifact identity reviewer | Perform with AI on your laptop |
| [11.023](sets/11/11.023.md) · Replay offline resource and cancellation budgets | 11 | Performance acceptance reviewer | Perform with AI on your laptop |
| [11.024](sets/11/11.024.md) · Replay recovery and offline-budget defect controls | 11 | Independent defect acceptance reviewer | Perform with AI on your laptop |
| [11B.001](sets/11B/11B.001.md) · Integrate execution batch 11, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 12 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [12.001](sets/12/12.001.md) · Reconcile the mechanical branches | 12 | Integration engineer | Pending |
| [12.002](sets/12/12.002.md) · Record redistribution rights for each part source | 12 | Library data engineer | Pending |
| [12.003](sets/12/12.003.md) · Recover and lock the real solver fixtures | 12 | Solver infrastructure agent | Pending |
| [12.004](sets/12/12.004.md) · Search, preview and insert an asset from the normal desktop | 12 | Library UI engineer | Perform with AI on your laptop |
| [12.005](sets/12/12.005.md) · Independently audit a package before allowing physics | 12 | Asset metrology engineer | Pending |
| [12B.001](sets/12B/12B.001.md) · Integrate execution batch 12, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 13 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [13.001](sets/13/13.001.md) · Version family definitions and individual occurrences | 13 | Project model engineer | Pending |
| [13.002](sets/13/13.002.md) · Add provenance-aware materials to parts | 13 | Materials engineer | Pending |
| [13.003](sets/13/13.003.md) · Preserve source and eligibility when exchanging projects | 13 | Asset persistence engineer | Pending |
| [13B.001](sets/13B/13B.001.md) · Integrate execution batch 13, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 14 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [14.001](sets/14/14.001.md) · Build a versioned family generator | 14 | Parametric CAD engineer | Pending |
| [14.002](sets/14/14.002.md) · Classify shaft fits from signed tolerance limits | 14 | Mechanical metrology engineer | Pending |
| [14.003](sets/14/14.003.md) · Demonstrate one real supplier asset in a working scene | 14 | Supplier integration reviewer | Perform with AI on your laptop |
| [15.001](sets/15/15.001.md) · Specify and inspect a full thread profile | 15 | Fastener specialist | Pending |
| [14B.001](sets/14B/14B.001.md) · Integrate execution batch 14, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 15 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [15.002](sets/15/15.002.md) · Install and roll back verified library packs | 15 | Library release engineer | Perform with AI on your laptop |
| [15.003](sets/15/15.003.md) · Snap actual part ports in the assembly editor | 15 | Assembly interaction engineer | Pending |
| [16.001](sets/16/16.001.md) · Switch between lightweight and detailed geometry | 16 | CAD rendering engineer | Pending |
| [17.001](sets/17/17.001.md) · Preserve mating references through parametric edits | 17 | CAD kernel engineer | Pending |
| [21.001](sets/21/21.001.md) · Provide a searchable offline part catalogue | 21 | Library UI engineer | Pending |
| [15B.001](sets/15B/15B.001.md) · Integrate execution batch 15, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 16 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [16.002](sets/16/16.002.md) · Expose fixed, revolute and prismatic joints | 16 | Mechanical constraints engineer | Pending |
| [18.001](sets/18/18.001.md) · Validate keys, keyways and bearing seats | 18 | Mechanical interfaces engineer | Pending |
| [18.002](sets/18/18.002.md) · Detect interference after moving and patterning parts | 18 | Geometry verification engineer | Pending |
| [19.001](sets/19/19.001.md) · Parametrize the bearing housing and its mounting datums | 19 | Mechanical CAD engineer | Pending |
| [24.001](sets/24/24.001.md) · Diagnose underconstrained and contradictory assemblies | 24 | Constraint diagnostics engineer | Pending |
| [16B.001](sets/16B/16B.001.md) · Integrate execution batch 16, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 17 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [19.002](sets/19/19.002.md) · Compute and label mass, center of mass and inertia | 19 | Mechanical properties engineer | Pending |
| [19.003](sets/19/19.003.md) · Resolve the two gearbox definitions | 19 | Mechanical integration engineer | Pending |
| [20.001](sets/20/20.001.md) · Measure and constrain spur gear geometry | 20 | Gear geometry engineer | Pending |
| [17B.001](sets/17B/17B.001.md) · Integrate execution batch 17, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 18 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [21.002](sets/21/21.002.md) · Construct the physical gearbox in the normal editor | 21 | Mechanical assembly engineer | Pending |
| [21.003](sets/21/21.003.md) · Replace a display bearing with a measured parametric part | 21 | Mechanical catalogue engineer | Pending |
| [22.001](sets/22/22.001.md) · Drive the gearbox by an input shaft | 22 | Mechanism simulation engineer | Pending |
| [18B.001](sets/18B/18B.001.md) · Integrate execution batch 18, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 19 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [22.002](sets/22/22.002.md) · Publish a revisioned engineering BOM | 22 | Manufacturing data engineer | Pending |
| [23.001](sets/23/23.001.md) · Make a tooth change rebuild the housing layout | 23 | Design-history engineer | Pending |
| [24.003](sets/24/24.003.md) · Generate the first solver input from the physical assembly | 24 | Simulation interface engineer | Pending |
| [25.001](sets/25/25.001.md) · Report a dimensional tolerance stack | 25 | Dimensional analysis engineer | Pending |
| [26.001](sets/26/26.001.md) · Measure collision clearance throughout a cycle | 26 | Mechanical validation engineer | Pending |
| [26.003](sets/26/26.003.md) · Test a rights-filtered library under real search load | 26 | Catalogue performance engineer | Perform with AI on your laptop |
| [19B.001](sets/19B/19B.001.md) · Integrate execution batch 19, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 20 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [24.002](sets/24/24.002.md) · Connect operating-point and power-balance results | 24 | Transmission engineer | Pending |
| [26.002](sets/26/26.002.md) · Ship a scalable rights-cleared catalogue pack | 26 | Parts library engineer | Pending |
| [27.001](sets/27/27.001.md) · Round-trip the gearbox across independent readers | 27 | Interoperability QA engineer | Pending |
| [20B.001](sets/20B/20B.001.md) · Integrate execution batch 20, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 21 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [28.001](sets/28/28.001.md) · Accept the editable functional gearbox | 28 | Independent product acceptance lead | Perform with AI on your laptop |
| [21B.001](sets/21B/21B.001.md) · Reopen and drive the integrated gearbox | — | Integration lead | One combined handoff |

### Execution batch 22 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [29.001](sets/29/29.001.md) · Freeze the input snapshot for each experiment | 29 | Simulation API agent | Pending |
| [29.002](sets/29/29.002.md) · Define the machine history consumed by engineering studies | 29 | Digital thread engineer | Pending |
| [22B.001](sets/22B/22B.001.md) · Integrate execution batch 22, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 23 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [30.001](sets/30/30.001.md) · Conserve the applied load in the structural estimator | 30 | Structural implementation agent | Pending |
| [30.002](sets/30/30.002.md) · Bind material properties and units to solve validity | 30 | Materials and physics agent | Pending |
| [30.003](sets/30/30.003.md) · Carry real CAD faces into mesh groups | 30 | CAD-to-mesh agent | Pending |
| [30.004](sets/30/30.004.md) · Run and cancel optional analysis jobs | 30 | Solver lifecycle agent | Pending |
| [30.005](sets/30/30.005.md) · Calculate an alloy equilibrium with explicit data rights | 30 | Computational metallurgy engineer | Pending |
| [30.006](sets/30/30.006.md) · Validate water properties and phase boundaries | 30 | Thermophysical engineer | Pending |
| [30.007](sets/30/30.007.md) · Extract fatigue cycles from signed stress histories | 30 | Durability engineer | Pending |
| [30.008](sets/30/30.008.md) · Track measured corrosion and remaining wall thickness | 30 | Materials reliability engineer | Pending |
| [23B.001](sets/23B/23B.001.md) · Integrate execution batch 23, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 24 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [31.001](sets/31/31.001.md) · Generate and qualify volumetric meshes | 31 | Meshing agent | Pending |
| [31.002](sets/31/31.002.md) · Solve a real DC circuit through the engineering UI | 31 | Circuit agent | Pending |
| [31.003](sets/31/31.003.md) · Validate steady heat transfer and heat balance | 31 | Thermal agent | Pending |
| [31.004](sets/31/31.004.md) · Validate duct pressure loss and flow regimes | 31 | Fluid systems agent | Pending |
| [31.005](sets/31/31.005.md) · Expose phase, fluid and degradation evidence in the material card | 31 | Material workbench engineer | Pending |
| [24B.001](sets/24B/24B.001.md) · Integrate execution batch 24, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 25 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [32.001](sets/32/32.001.md) · Map loads and supports into a CalculiX deck | 32 | FEA interface agent | Pending |
| [32.002](sets/32/32.002.md) · Verify a steady brushed-DC motor model | 32 | Electromechanical agent | Pending |
| [32.003](sets/32/32.003.md) · Assemble the motor, impeller and duct reference machine | 32 | Mechanical workflow agent | Pending |
| [33.001](sets/33/33.001.md) · Capture electrical transient time and energy | 33 | Electrical dynamics agent | Pending |
| [25B.001](sets/25B/25B.001.md) · Integrate execution batch 25, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 26 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [33.002](sets/33/33.002.md) · Return CalculiX displacement, stress and reactions | 33 | Structural solver agent | Pending |
| [33.003](sets/33/33.003.md) · Turn gearbox operation into bearing loads | 33 | Mechanics agent | Pending |
| [34.002](sets/34/34.002.md) · Build a versioned fan performance curve | 34 | Fluid machinery agent | Pending |
| [26B.001](sets/26B/26B.001.md) · Integrate execution batch 26, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 27 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [34.001](sets/34/34.001.md) · Establish mesh convergence for bending | 34 | Numerical verification agent | Pending |
| [34.003](sets/34/34.003.md) · Couple gearbox losses to a thermal boundary | 34 | Thermal coupling agent | Pending |
| [34.004](sets/34/34.004.md) · Calculate cumulative damage with an auditable material curve | 34 | Fatigue specialist | Pending |
| [35.001](sets/35/35.001.md) · Display fields on the geometry that generated them | 35 | Scientific visualization agent | Pending |
| [37.001](sets/37/37.001.md) · Solve the fan and duct operating point | 37 | Fluid systems agent | Pending |
| [27B.001](sets/27B/27B.001.md) · Integrate execution batch 27, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 28 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [36.001](sets/36/36.001.md) · Solve a gearbox mounting load case | 36 | Structural application agent | Pending |
| [38.002](sets/38/38.002.md) · Close the motor–shaft–fan power balance | 38 | Multiphysics integration agent | Pending |
| [39.002](sets/39/39.002.md) · Compare a bounded CFD reference to a closed form | 39 | CFD validation agent | Pending |
| [45.007](sets/45/45.007.md) · Build an editable precision-positioning stage for an optics bench | 45 | Precision machinery engineer | Pending |
| [45.008](sets/45/45.008.md) · Create a civil aircraft ventilation branch with replaceable filters | 45 | Environmental systems engineer | Pending |
| [28B.001](sets/28B/28B.001.md) · Integrate execution batch 28, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 29 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [38.001](sets/38/38.001.md) · Inspect governed results across workspaces | 38 | Scientific UX agent | Pending |
| [39.001](sets/39/39.001.md) · Expose uncertainty and local design sensitivity | 39 | Numerical methods agent | Pending |
| [40.002](sets/40/40.002.md) · Align sensor streams with simulated operating points | 40 | Telemetry engineer | Pending |
| [46.004](sets/46/46.004.md) · Convert thermal and vibration response into positioning error | 46 | Controls and metrology engineer | Pending |
| [46.005](sets/46/46.005.md) · Show how stage motion changes an optical measurement | 46 | Optical simulation engineer | Pending |
| [29B.001](sets/29B/29B.001.md) · Integrate execution batch 29, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 30 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [39.003](sets/39/39.003.md) · Propagate duty and material uncertainty into damage intervals | 39 | Reliability analyst | Pending |
| [40.001](sets/40/40.001.md) · Replay measured or openly sourced response data | 40 | Test and instrumentation agent | Pending |
| [45.009](sets/45/45.009.md) · Model a spacecraft instrument enclosure and thermal interfaces | 45 | Space hardware thermal engineer | Pending |
| [47.004](sets/47/47.004.md) · Propagate stage motion into optical inspection results | 47 | System integration engineer | Pending |
| [30B.001](sets/30B/30B.001.md) · Integrate execution batch 30, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 31 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [41.001](sets/41/41.001.md) · Publish reusable engineering result evidence for the AI | 41 | AI data-contract agent | Pending |
| [41.002](sets/41/41.002.md) · Inspect service history and remaining-life assumptions on the machine | 41 | Twin dashboard engineer | Pending |
| [46.007](sets/46/46.007.md) · Correlate a thermal cycle with a separate bench trace | 46 | Thermal verification engineer | Pending |
| [31B.001](sets/31B/31B.001.md) · Integrate execution batch 31, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 32 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [42.001](sets/42/42.001.md) · Exercise revisions, invalid jobs and replay on both machines | 42 | Cross-domain QA agent | Pending |
| [42.002](sets/42/42.002.md) · Define and exercise a portable extension contract | 42 | Platform engineer | Pending |
| [42.003](sets/42/42.003.md) · Backtest a remaining-life estimate on held-out equipment | 42 | Independent reliability reviewer | Pending |
| [32B.001](sets/32B/32B.001.md) · Integrate execution batch 32, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 33 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [43.001](sets/43/43.001.md) · Accept the gearbox and fan reference experiments | 43 | Independent engineering reviewer | Perform with AI on your laptop |
| [33B.001](sets/33B/33B.001.md) · Replay the two reference experiments independently | — | Integration lead | One combined handoff |

### Execution batch 34 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [44.001](sets/44/44.001.md) · Repair the numeric answer scorer | 44 | AI evaluation engineer | Pending |
| [44.002](sets/44/44.002.md) · Expose immutable engineering evidence to the assistant | 44 | Project data engineer | Pending |
| [44.003](sets/44/44.003.md) · Integrate an optional local model runtime | 44 | Inference engineer | Perform with AI on your laptop |
| [44.004](sets/44/44.004.md) · Build the civil instrument-mount fixture | 44 | Civil aerospace CAD agent | Pending |
| [45.005](sets/45/45.005.md) · Build a parametric brake cooling duct | 45 | CAD and fluid integration agent | Pending |
| [46.002](sets/46/46.002.md) · Define measured manufacturing profiles | 46 | Manufacturing engineer | Pending |
| [34B.001](sets/34B/34B.001.md) · Integrate execution batch 34, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 35 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [45.001](sets/45/45.001.md) · Build a blind engineering evaluation set | 45 | Evaluation data steward | Pending |
| [45.002](sets/45/45.002.md) · Translate requests into reviewable design requirements | 45 | AI workflow engineer | Pending |
| [45.003](sets/45/45.003.md) · Replay recorded machine telemetry against model predictions | 45 | Digital twin engineer | Pending |
| [45.004](sets/45/45.004.md) · Present the virtual workshop at true scale on desktop and WebXR | 45 | XR integration engineer | Perform with AI on your laptop |
| [45.006](sets/45/45.006.md) · Run and refine the bracket modal analysis | 45 | Structural dynamics agent | Pending |
| [47.003](sets/47/47.003.md) · Evaluate geometric design-for-manufacture rules | 47 | Manufacturing geometry engineer | Pending |
| [47.005](sets/47/47.005.md) · Create an as-built record from the manufacturing route | 47 | Manufacturing systems engineer | Pending |
| [48.002](sets/48/48.002.md) · Export a dimensioned manufacturing drawing | 48 | Drawing and exchange engineer | Pending |
| [57.004](sets/57/57.004.md) · Model a closed-course wheel brake thermal transient | 57 | Vehicle thermodynamics engineer | Pending |
| [35B.001](sets/35B/35B.001.md) · Integrate execution batch 35, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 36 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [46.001](sets/46/46.001.md) · Retrieve evidence with source and revision filters | 46 | Retrieval engineer | Pending |
| [46.003](sets/46/46.003.md) · Calibrate a twin against a separate trace | 46 | Digital twin validation engineer | Pending |
| [46.006](sets/46/46.006.md) · Detect filter fouling using pressure and flow residuals | 46 | Aircraft subsystem twin engineer | Pending |
| [48.003](sets/48/48.003.md) · Simulate a plate toolpath against stock and fixtures | 48 | CAM verification engineer | Pending |
| [48.005](sets/48/48.005.md) · Compare uncertain measurements with drawing limits | 48 | Quality engineer | Pending |
| [36B.001](sets/36B/36B.001.md) · Integrate execution batch 36, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 37 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [47.001](sets/47/47.001.md) · Expose read-only engineering tools with typed results | 47 | Tool integration engineer | Pending |
| [47.002](sets/47/47.002.md) · Choose the initial inference and retrieval configuration | 47 | Model evaluation lead | Perform with AI on your laptop |
| [49.002](sets/49/49.002.md) · Reconcile simulated stock, measured part and the released BOM | 49 | Manufacturing verification engineer | Pending |
| [37B.001](sets/37B/37B.001.md) · Integrate execution batch 37, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 38 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [48.001](sets/48/48.001.md) · Create revision-bound edit proposals | 48 | Project command engineer | Pending |
| [48.004](sets/48/48.004.md) · Create an optional free-compute adaptation run | 48 | ML systems engineer | Pending |
| [50.004](sets/50/50.004.md) · Connect maintenance evidence to the physical serial | 50 | Service engineering lead | Pending |
| [38B.001](sets/38B/38B.001.md) · Integrate execution batch 38, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 39 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [49.001](sets/49/49.001.md) · Commit and undo confirmed assistant edits | 49 | Project transaction engineer | Pending |
| [39B.001](sets/39B/39B.001.md) · Integrate execution batch 39, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 40 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [50.001](sets/50/50.001.md) · Let the AI launch a real solver job | 50 | Simulation integration engineer | Pending |
| [50.002](sets/50/50.002.md) · Connect DFM findings to revisioned engineering changes | 50 | Manufacturing workflow engineer | Pending |
| [50.003](sets/50/50.003.md) · Handoff a machine project between two engineers | 50 | Project interchange engineer | Perform with AI on your laptop |
| [40B.001](sets/40B/40B.001.md) · Integrate execution batch 40, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 41 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [51.001](sets/51/51.001.md) · Optimize a small gearbox design space with the real solver | 51 | Optimization engineer | Pending |
| [51.002](sets/51/51.002.md) · Let the assistant compare engineering alternatives with traceable tools | 51 | AI tool engineer | Pending |
| [52.001](sets/52/52.001.md) · Recover incomplete assistant actions without stale results | 52 | Reliability engineer | Pending |
| [41B.001](sets/41B/41B.001.md) · Integrate execution batch 41, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 42 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [52.002](sets/52/52.002.md) · Compare Pareto alternatives under physical constraints | 52 | Optimization engineer | Pending |
| [52.003](sets/52/52.003.md) · Generate and compare candidate machines from a brief | 52 | Engineering AI lead | Pending |
| [52.004](sets/52/52.004.md) · Compare manufacturable designs across cost, life and performance | 52 | Systems optimization engineer | Pending |
| [42B.001](sets/42B/42B.001.md) · Integrate execution batch 42, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 43 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [53.001](sets/53/53.001.md) · Promote a tuned adapter only when it beats the baseline | 53 | Model release engineer | Pending |
| [53.002](sets/53/53.002.md) · Inspect a machine and its evidence in the workshop | 53 | Spatial interaction engineer | Perform with AI on your laptop |
| [53.003](sets/53/53.003.md) · Inspect an as-built deviation in desktop and immersive views | 53 | XR evidence engineer | Perform with AI on your laptop |
| [55.001](sets/55/55.001.md) · Profile the complete free local engineering loop | 55 | Performance engineer | Perform with AI on your laptop |
| [43B.001](sets/43B/43B.001.md) · Integrate execution batch 43, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 44 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [54.001](sets/54/54.001.md) · Evaluate project-to-machine synthesis on unfamiliar briefs | 54 | Independent AI reviewer | Pending |
| [54.002](sets/54/54.002.md) · Verify true-scale inspection on a VR headset | 54 | XR engineer and headset operator | Perform with AI on your laptop with VR headset and tracked controllers |
| [55.003](sets/55/55.003.md) · Measure anchored AR placement and recovery | 55 | Mobile AR engineer and device operator | Perform with AI on your laptop with AR device, scale reference and recovery target |
| [56.002](sets/56/56.002.md) · Measure interactive performance on a large project | 56 | Performance engineer | Perform with AI on your laptop |
| [44B.001](sets/44B/44B.001.md) · Integrate execution batch 44, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 45 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [55.002](sets/55/55.002.md) · Rebuild two AI-generated alternatives from independent evidence | 55 | Engineering acceptance reviewer | Pending |
| [57.003](sets/57/57.003.md) · Prove the free offline install and optional packs | 57 | Release engineer | Perform with AI on your laptop |
| [58.004](sets/58/58.004.md) · Run a supervised first-use workshop | 58 | Product QA and engineering pilot | Perform with AI on your laptop |
| [45B.001](sets/45B/45B.001.md) · Integrate execution batch 45, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 46 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [56.001](sets/56/56.001.md) · Accept the requirement-to-verified-design workflow | 56 | Release integrator and independent domain reviewer | Perform with AI on your laptop |
| [46B.001](sets/46B/46B.001.md) · Integrate execution batch 46, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 47 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [57.001](sets/57/57.001.md) · Build an editable suspension corner | 57 | Vehicle mechanisms agent | Pending |
| [57.002](sets/57/57.002.md) · Lock reference measurements before tuning | 57 | Validation data steward | Pending |
| [47B.001](sets/47B/47B.001.md) · Integrate execution batch 47, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 48 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [58.001](sets/58/58.001.md) · Measure suspension motion against a second solver | 58 | Kinematics reviewer | Pending |
| [58.002](sets/58/58.002.md) · Qualify the duct flow solver against measurements | 58 | CFD validation agent | Pending |
| [58.003](sets/58/58.003.md) · Import a measured heating transient | 58 | Thermal data agent | Pending |
| [58.005](sets/58/58.005.md) · Freeze the release notices and provenance manifest | 58 | Distribution engineer | Pending |
| [58.006](sets/58/58.006.md) · Assemble four editable suspension corners on one chassis | 58 | Vehicle assembly engineer | Pending |
| [58.007](sets/58/58.007.md) · Bind tyre measurements to a four-corner model | 58 | Vehicle dynamics engineer | Pending |
| [48B.001](sets/48B/48B.001.md) · Integrate execution batch 48, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 49 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [59.001](sets/59/59.001.md) · Expose a suspension load-transfer experiment | 59 | Vehicle dynamics agent | Pending |
| [59.002](sets/59/59.002.md) · Replay the motor-fan digital twin | 59 | Digital twin agent | Pending |
| [59.003](sets/59/59.003.md) · Solve a thermal transient for the civil instrument bracket | 59 | Thermal analyst | Pending |
| [59.004](sets/59/59.004.md) · Rehearse recovery and release rollback | 59 | Reliability engineer | Perform with AI on your laptop |
| [59.005](sets/59/59.005.md) · Compute four static wheel reactions and a longitudinal sweep | 59 | Vehicle dynamics engineer | Pending |
| [59.006](sets/59/59.006.md) · Connect braking, tyres and suspension to one measured cycle | 59 | Vehicle systems engineer | Pending |
| [49B.001](sets/49B/49B.001.md) · Integrate execution batch 49, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 50 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [60.001](sets/60/60.001.md) · Compare suspension and duct design alternatives | 60 | Vehicle dynamics engineer | Pending |
| [60.002](sets/60/60.002.md) · Correlate bracket modes with a physical reference | 60 | Structural validation engineer | Pending |
| [60.003](sets/60/60.003.md) · Compare two chassis configurations and inspect the wheel loads | 60 | Vehicle study interface engineer | Pending |
| [60.004](sets/60/60.004.md) · Turn repeated duty into a traceable component comparison | 60 | Vehicle durability engineer | Pending |
| [50B.001](sets/50B/50B.001.md) · Integrate execution batch 50, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 51 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [61.001](sets/61/61.001.md) · Score the AI on sealed cross-domain requests | 61 | Independent AI evaluator | Pending |
| [61.002](sets/61/61.002.md) · Challenge the assistant on unfamiliar engineering failures | 61 | Independent evaluation lead | Pending |
| [62.001](sets/62/62.001.md) · Replay domain evidence on the packaged application | 62 | Independent engineering reviewer | Perform with AI on your laptop |
| [51B.001](sets/51B/51B.001.md) · Integrate execution batch 51, test the combined changes and prepare the next batch | — | Integration lead | One combined handoff |

### Execution batch 52 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [62.002](sets/62/62.002.md) · Prove the full machine record survives export and reinstall | 62 | Clean-machine verification engineer | Perform with AI on your laptop |
| [52B.001](sets/52B/52B.001.md) · Recover the full machine record from the package | — | Integration lead | One combined handoff |

### Execution batch 53 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [63.001](sets/63/63.001.md) · Close the mistakes register on the candidate | 63 | Quality lead | Perform with AI on your laptop |
| [53B.001](sets/53B/53B.001.md) · Retest every defect closure against the candidate | — | Integration lead | One combined handoff |

### Execution batch 54 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [64.001](sets/64/64.001.md) · Run the unannounced machine design challenge | 64 | Independent product acceptance lead | Perform with AI on your laptop |
| [54B.001](sets/54B/54B.001.md) · Audit the blind challenge without changing the inputs | — | Integration lead | One combined handoff |

### Execution batch 55 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [65.001](sets/65/65.001.md) · Publish reproducible examples and the engineering coverage matrix | 65 | Documentation engineer | Perform with AI on your laptop |
| [55B.001](sets/55B/55B.001.md) · Run the independent final regression before freeze | — | Integration lead | One combined handoff |

### Execution batch 56 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [66.001](sets/66/66.001.md) · Freeze and independently reproduce the release candidate | 66 | Integration and release lead | Perform with AI on your laptop |
| [56B.001](sets/56B/56B.001.md) · Check both builds, reinstall and demonstrate rollback | — | Integration lead | One combined handoff |

### Execution batch 57 · Available by explicit selection

| Assignment | Original source set | Owner | State |
| --- | ---: | --- | --- |
| [67.001](sets/67/67.001.md) · Decide release and hand over the engineering workbench | 67 | Release owner and independent engineering reviewer | Perform with AI on your laptop |
| [57B.001](sets/57B/57B.001.md) · Verify the delivered build and finish the evidence archive | — | Integration lead | One combined handoff |

## How to work

1. Use a fresh checkout of `origin/main` for this plan. Run `git fetch origin main`, then `python3 -B scripts/plan.py`. Use `--set N` for your selected set, `--prompt N.XXX` for one job or `--all` for pending jobs in the first unsigned set. Explicit selection does not change the review record. A historical checkout, branch description or ZIP cannot authorize work.
2. The latest approved product is `999b7a9db195b078de492828cf5419fbb72f895f`. Use a separate worktree for product checks. For the original Linux base fetch `refs/pull/48/head`. For the reviewed Set 2 build fetch `refs/pull/49/head`. Always compare the full SHA before checkout. Check the current brief for any additional review head. Do not treat the default branch's product files as the verified Linux build.
3. Record the ID, owner, base SHA, output paths and reviewer before dispatch. One agent owns each ID. Within the same set, only read shared inputs. Never depend on a peer's unreviewed output. Use only assigned paths. Overlaps in the batch card are proposal-only. Only the integrator applies shared edits. For Sets 2 onward use `docs/reports/N.XXX/` for review evidence or proposed diffs outside the product scope. Declare this specific directory as an additional `--scope` only when writing evidence. Keep test fixtures beside the approved tests and include the exact fixture path in the agreed scope. The historical Set 1 receipts remain unchanged. An integrator combines them after all returns.
4. In Set 1 each agent returns an isolated evidence package or proposed fix. The architecture and viewport owners keep their existing work. A reproduced defect can satisfy a diagnostic brief. It remains a product defect until its repair is independently verified. For later sets, reuse the existing submission where one exists. Do not rebuild accepted work.
5. For every job after Set 1 apply [szm-feature-reconstruction](../.agents/skills/szm-feature-reconstruction/SKILL.md) and the specialist skill linked in the brief. Read the [reviewed implementation files](../docs/engineering/REUSE.md) from main. Trace the running code, reproduce one failure or missing behavior and reuse an existing implementation where compatible. For an owned packaged artifact use the linked Reverse Engineer Anything procedure. For geometry use kernel or mesh readers.
6. In the same PR include the actual skill action, upstream file and revision, licensing decision, changed Forge path and a runnable baseline versus result comparison. A second agent should replay the negative case and check that saved state and measurements survive reopening. No research-only completion for an implementation job. When a tool is missing, use the documented local fallback and mark any outstanding qualification.
7. Follow [AGENTS.md](../AGENTS.md), [architecture](../docs/engineering/ARCHITECTURE_CONTRACT.md), [validation](../docs/engineering/VALIDATION_FRAMEWORK.md), [source reuse](../docs/engineering/SOURCES.md) and [compute limits](../docs/engineering/RESOURCE_BUDGET.md). Check the actual entry point, unit conventions, provenance and licensing. Return the smallest reproducible fixture, commands and exit codes, measured versus expected results, one failure case, proof of persistence when relevant, and unsupported cases. Checkpoint after the first reproduction.
8. A separate reviewer checks the returned revision. Resolve conflicts, run combined tests, and retain a single source of truth on integration. Do not restore legacy instructions, schedules or generators when incorporating older branches. The approved scope covers tested Linux software. Physical reference data, engineering signoff, AR and VR trials require their own evidence.

## Owner decisions

The release owner records each independent review from an isolated branch of current main. Fetch the full history of the reviewed commits. Use the ID, author, reviewer, full commit SHA and HTTPS evidence link for each passing job. Return failures to the same owner and ID. Record acceptance in order. A PR, a report or a successful isolated CI run alone cannot establish acceptance.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer REVIEWER --evidence HTTPS_REVIEW_URL
```

**The last acceptance in execution batches 2–56 records the combined tests and updates the approved product in the review ledger.** Either job in Set 2 may finish first. If the final reviewed commit already includes every accepted change and the approved base, use the same command with its combined test report. For separate branches, use this form for the last job after testing the merge.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer REVIEWER --evidence HTTPS_REVIEW_URL --combined-sha TESTED_MERGE_SHA --combined-evidence HTTPS_COMBINED_TEST_URL
python3 -B scripts/plan.py --check
```

The dispatcher verifies ancestry against every reviewed commit and the previous product. For squashed changes, review the actual receiving commits. The reviewer must verify the evidence and combined behavior. A missing input or a rejected review leaves the last job open. Publish the [record](record.json) and this index together through the normal review process. The default review advances without a second close command. The dispatcher selects working revisions from the merged integration returns. All prompts remain available throughout. No application merge, agent launch or release happens automatically.

The diagnostic Set 1 retained its product revision. Batch 57 still requires the release owner's separate `--close 57 --sha FINAL_PRODUCT_SHA --evidence HTTPS_DECISION_URL` after final review. Only the release owner can authorize publication.

## Completed before Set 1

These outcomes are already accepted within their documented scope. They are inputs, never assignments. Historical numbers and commit links in the evidence record are for traceability only.

- Freeze the working integration base
- Build a metrology fixture other agents can run
- Integrate the reviewed USD and thread repairs
- Qualify the exact CAD kernel runtime
- Define the canonical part and revision contract
- Repair physical dimensions on DXF import
- Reject dangling project references and recover valid saves
- Route standard-part exports to their real geometry representation
- Persist CAD documents and expose revision conflicts
- Expose only buildable catalogue combinations
- Attach traceable dimensions and material properties
- Constrain the plate sketch in real units
- Create an editable plate extrusion on the exact kernel
- Represent thread geometry and mating limits
