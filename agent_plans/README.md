# SZM Forge · One execution plan

**All 67 sets unlocked · Run one set at a time**

You control the order. Finish one set, hand off its combined work and move to the next number. Assign different IDs within the same set in parallel. You can issue any brief without waiting for a GitHub signoff. Review and release decisions are recorded separately.

**Next review** · Set 3 · 1 pending reviews

[Sets 2–5 integration review](../docs/engineering/reviews/SETS_2_5.md) · The 17 December audit found separate submissions, nine conflicting files and three open defects. Use the actual combined handoff SHA for Set 6. Keep one working revision across all three agents.

**One link to share** · [Current plan on main](https://github.com/Enigmaticzain/szm_forge/tree/main/agent_plans) · [Demonstrations](#what-to-demonstrate) · [Skills](../.agents/skills/szm-feature-reconstruction/SKILL.md) · [Code and licenses](../docs/engineering/REUSE.md) · [How to work](#how-to-work) · [Owner decisions](#owner-decisions) · [Defects](../docs/engineering/DEFECTS.md) · [Acceptance criteria](../docs/engineering/QUALIFICATION.md)

Use the part before the dot for the set and the three digits after it for one agent. Treat IDs as text. For example, `3.001`, `3.002` and `3.003` can run together. Finish that batch before starting Set 4.

The [Set 1 review](../docs/engineering/reviews/SET_1.md) links all 24 returns, proposed patches and unresolved findings. The starting record preserves 14 accepted outcomes from the original 150. This sequence contains the other 136 original jobs, 24 diagnostic jobs and 9 added jobs. The diagnostics do not count as shipped features. The original 75 days are a target.

## Get prompts for any set

From a current main checkout, replace `3` with your set number. The first command prints the entire set. The next two read one assignment.

```sh
python3 -B scripts/plan.py --set 3
python3 -B scripts/plan.py --prompt 3.001
python3 -B scripts/plan.py --context 3.001
```

Use the same working commit for every agent in a batch. If the previous set is complete but its approval is pending, append `--base FULL_HANDOFF_SHA` to use its combined commit. Otherwise prompts default to the last recorded product. Confirm the actual inputs in the working tree. Reviewed jobs are available for replay.

## Pending in the review record

- [3.002 · Open an editable mixed-unit example from File](sets/3/3.002.md) · Desktop onboarding engineer

## Give an agent this prompt

Replace `3.002` with any ID in the set you selected. Add the handoff SHA as described above when needed. Keep an existing owner on work already underway.

```text
Work only on SZM Forge 3.002. Use the current main branch of https://github.com/Enigmaticzain/szm_forge for agent_plans/README.md and scripts/plan.py. Run git fetch origin main, then run python3 -B scripts/plan.py --prompt 3.002 from a clean control checkout. Fetch the working revision in the brief and verify it in an isolated worktree. Check each input and preserve prior work. If the command refuses, report the reason and stop. Preserve other agents' changes. Read and apply the linked skills from main. Show the upstream code you used, the actual Forge change, a comparison with the baseline and the exact tested revision. Do not begin another set.
```

## What to demonstrate

Each row describes a future acceptance test. See the signed evidence for what works today.

| After set | Show the owner |
|---|---|
| 2 | A mixed-unit selection with measured export widths, plus verified exact and mesh mass properties on the combined product. |
| 3–4 | [Open an example](sets/3/3.002.md), [measure a part](sets/3/3.003.md), then [ask about its mass](sets/4/4.002.md) with no model installed. |
| 5–7 | [Compare gear speeds](sets/5/5.003.md), [inspect a thread section](sets/6/6.003.md) and [replay the whole starter workflow](sets/7/7.003.md). |
| 11, 15, 28 | Reopen a drilled assembly from the installer, measure an actual thread profile, then edit and drive a constrained gearbox. |
| 43, 56 | Reproduce structural, electrical, thermal and flow results. Take a requirement through an approved AI edit, solve, evidence citation and undo. |
| 58–60 | [Lay out four corners](sets/58/58.006.md), [check wheel reactions](sets/59/59.005.md) and [compare two chassis configurations](sets/60/60.003.md). |
| 62–67 | Repeat on the packaged candidate, review every defect and publish only independently demonstrated claims after owner signoff. |

## Sets

### Set 1 · Signed off · Replay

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

### Set 2 · Signed off · Replay

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [2.001](sets/2/2.001.md) | Normalize mixed-unit viewport operations | Desktop geometry engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |
| [2.002](sets/2/2.002.md) | Verify mass properties and units against analytic shapes | Geometry verification engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |

### Set 3 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [3.001](sets/3/3.001.md) | Drill a datum-referenced clearance hole | Feature-history engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |
| [3.002](sets/3/3.002.md) | Open an editable mixed-unit example from File | Desktop onboarding engineer | Available |
| [3.003](sets/3/3.003.md) | Show live dimensions and measured mass on selection | CAD inspector engineer | [Reviewed](https://github.com/Enigmaticzain/szm_forge/blob/8aaa55bb73a2af175d66d8fab29121433a69fb16/docs/engineering/reviews/SET_7.md) |

### Set 4 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [4.001](sets/4/4.001.md) | Compute assembly bounds in the world frame | Assembly geometry engineer | Available |
| [4.002](sets/4/4.002.md) | Ask the assistant about a real part without changing it | Assistant interface engineer | Available |

### Set 5 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [5.001](sets/5/5.001.md) | Reconcile BOM masses by material and revision | BOM and materials engineer | Available |
| [5.002](sets/5/5.002.md) | Assemble the first two-plate joint | Mechanical assembly engineer | Available |
| [5.003](sets/5/5.003.md) | Compare two gear ratios in the live isometric viewer | Mechanical visualization engineer | Available |

### Set 6 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [6.001](sets/6/6.001.md) | Round-trip exact parts through STEP | CAD exchange engineer | Available |
| [6.002](sets/6/6.002.md) | Expose an assembly inspector in the desktop UI | Desktop workflow engineer | Available |
| [6.003](sets/6/6.003.md) | Inspect a bolt in an editable axial section | Fastener geometry engineer | Available |

### Set 7 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [7.001](sets/7/7.001.md) | Invalidate and recompute dependent results | Project graph engineer | Available |
| [7.002](sets/7/7.002.md) | Measure the free offline desktop profile | Performance engineer | Available |
| [7.003](sets/7/7.003.md) | Replay the first visible engineering workflow from a clean profile | Desktop workflow tester | Available |

### Set 8 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [8.001](sets/8/8.001.md) | Distinguish clearance, contact and interference | Geometry verification engineer | Available |
| [8.002](sets/8/8.002.md) | Test undo, interruption and project restoration | Reliability engineer | Available |

### Set 9 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [9.001](sets/9/9.001.md) | Generate a dimensioned plate drawing | CAD drawing engineer | Available |

### Set 10 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [10.001](sets/10/10.001.md) | Pattern holes and fasteners from one definition | Mechanical feature engineer | Available |
| [10.002](sets/10/10.002.md) | Build and replay the Linux release candidate | Release engineer | Available |

### Set 11 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [11.001](sets/11/11.001.md) | Accept the bolted plate from a fresh installation | Independent product acceptance lead | Available |

### Set 12 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [12.001](sets/12/12.001.md) | Reconcile the mechanical branches | Integration engineer | Available |
| [12.002](sets/12/12.002.md) | Record redistribution rights for each part source | Library data engineer | Available |
| [12.003](sets/12/12.003.md) | Recover and lock the real solver fixtures | Solver infrastructure agent | Available |

### Set 13 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [13.001](sets/13/13.001.md) | Version family definitions and individual occurrences | Project model engineer | Available |
| [13.002](sets/13/13.002.md) | Add provenance-aware materials to parts | Materials engineer | Available |

### Set 14 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [14.001](sets/14/14.001.md) | Build a versioned family generator | Parametric CAD engineer | Available |
| [14.002](sets/14/14.002.md) | Classify shaft fits from signed tolerance limits | Mechanical metrology engineer | Available |

### Set 15 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [15.001](sets/15/15.001.md) | Specify and inspect a full thread profile | Fastener specialist | Available |
| [15.002](sets/15/15.002.md) | Install and roll back verified library packs | Library release engineer | Available |
| [15.003](sets/15/15.003.md) | Snap actual part ports in the assembly editor | Assembly interaction engineer | Available |

### Set 16 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [16.001](sets/16/16.001.md) | Switch between lightweight and detailed geometry | CAD rendering engineer | Available |
| [16.002](sets/16/16.002.md) | Expose fixed, revolute and prismatic joints | Mechanical constraints engineer | Available |

### Set 17 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [17.001](sets/17/17.001.md) | Preserve mating references through parametric edits | CAD kernel engineer | Available |

### Set 18 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [18.001](sets/18/18.001.md) | Validate keys, keyways and bearing seats | Mechanical interfaces engineer | Available |
| [18.002](sets/18/18.002.md) | Detect interference after moving and patterning parts | Geometry verification engineer | Available |

### Set 19 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [19.001](sets/19/19.001.md) | Parametrize the bearing housing and its mounting datums | Mechanical CAD engineer | Available |
| [19.002](sets/19/19.002.md) | Compute and label mass, center of mass and inertia | Mechanical properties engineer | Available |
| [19.003](sets/19/19.003.md) | Resolve the two gearbox definitions | Mechanical integration engineer | Available |

### Set 20 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [20.001](sets/20/20.001.md) | Measure and constrain spur gear geometry | Gear geometry engineer | Available |

### Set 21 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [21.001](sets/21/21.001.md) | Provide a searchable offline part catalogue | Library UI engineer | Available |
| [21.002](sets/21/21.002.md) | Construct the physical gearbox in the normal editor | Mechanical assembly engineer | Available |

### Set 22 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [22.001](sets/22/22.001.md) | Drive the gearbox by an input shaft | Mechanism simulation engineer | Available |
| [22.002](sets/22/22.002.md) | Publish a revisioned engineering BOM | Manufacturing data engineer | Available |

### Set 23 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [23.001](sets/23/23.001.md) | Make a tooth change rebuild the housing layout | Design-history engineer | Available |

### Set 24 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [24.001](sets/24/24.001.md) | Diagnose underconstrained and contradictory assemblies | Constraint diagnostics engineer | Available |
| [24.002](sets/24/24.002.md) | Connect operating-point and power-balance results | Transmission engineer | Available |
| [24.003](sets/24/24.003.md) | Generate the first solver input from the physical assembly | Simulation interface engineer | Available |

### Set 25 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [25.001](sets/25/25.001.md) | Report a dimensional tolerance stack | Dimensional analysis engineer | Available |

### Set 26 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [26.001](sets/26/26.001.md) | Measure collision clearance throughout a cycle | Mechanical validation engineer | Available |
| [26.002](sets/26/26.002.md) | Ship a scalable rights-cleared catalogue pack | Parts library engineer | Available |

### Set 27 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [27.001](sets/27/27.001.md) | Round-trip the gearbox across independent readers | Interoperability QA engineer | Available |

### Set 28 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [28.001](sets/28/28.001.md) | Accept the editable functional gearbox | Independent product acceptance lead | Available |

### Set 29 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [29.001](sets/29/29.001.md) | Freeze the input snapshot for each experiment | Simulation API agent | Available |

### Set 30 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [30.001](sets/30/30.001.md) | Conserve the applied load in the structural estimator | Structural implementation agent | Available |
| [30.002](sets/30/30.002.md) | Bind material properties and units to solve validity | Materials and physics agent | Available |
| [30.003](sets/30/30.003.md) | Carry real CAD faces into mesh groups | CAD-to-mesh agent | Available |
| [30.004](sets/30/30.004.md) | Run and cancel optional analysis jobs | Solver lifecycle agent | Available |

### Set 31 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [31.001](sets/31/31.001.md) | Generate and qualify volumetric meshes | Meshing agent | Available |
| [31.002](sets/31/31.002.md) | Solve a real DC circuit through the engineering UI | Circuit agent | Available |
| [31.003](sets/31/31.003.md) | Validate steady heat transfer and heat balance | Thermal agent | Available |
| [31.004](sets/31/31.004.md) | Validate duct pressure loss and flow regimes | Fluid systems agent | Available |

### Set 32 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [32.001](sets/32/32.001.md) | Map loads and supports into a CalculiX deck | FEA interface agent | Available |
| [32.002](sets/32/32.002.md) | Verify a steady brushed-DC motor model | Electromechanical agent | Available |
| [32.003](sets/32/32.003.md) | Assemble the motor, impeller and duct reference machine | Mechanical workflow agent | Available |

### Set 33 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [33.001](sets/33/33.001.md) | Capture electrical transient time and energy | Electrical dynamics agent | Available |
| [33.002](sets/33/33.002.md) | Return CalculiX displacement, stress and reactions | Structural solver agent | Available |
| [33.003](sets/33/33.003.md) | Turn gearbox operation into bearing loads | Mechanics agent | Available |

### Set 34 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [34.001](sets/34/34.001.md) | Establish mesh convergence for bending | Numerical verification agent | Available |
| [34.002](sets/34/34.002.md) | Build a versioned fan performance curve | Fluid machinery agent | Available |
| [34.003](sets/34/34.003.md) | Couple gearbox losses to a thermal boundary | Thermal coupling agent | Available |

### Set 35 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [35.001](sets/35/35.001.md) | Display fields on the geometry that generated them | Scientific visualization agent | Available |

### Set 36 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [36.001](sets/36/36.001.md) | Solve a gearbox mounting load case | Structural application agent | Available |

### Set 37 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [37.001](sets/37/37.001.md) | Solve the fan and duct operating point | Fluid systems agent | Available |

### Set 38 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [38.001](sets/38/38.001.md) | Inspect governed results across workspaces | Scientific UX agent | Available |
| [38.002](sets/38/38.002.md) | Close the motor–shaft–fan power balance | Multiphysics integration agent | Available |

### Set 39 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [39.001](sets/39/39.001.md) | Expose uncertainty and local design sensitivity | Numerical methods agent | Available |
| [39.002](sets/39/39.002.md) | Compare a bounded CFD reference to a closed form | CFD validation agent | Available |

### Set 40 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [40.001](sets/40/40.001.md) | Replay measured or openly sourced response data | Test and instrumentation agent | Available |

### Set 41 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [41.001](sets/41/41.001.md) | Publish reusable engineering result evidence for the AI | AI data-contract agent | Available |

### Set 42 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [42.001](sets/42/42.001.md) | Exercise revisions, invalid jobs and replay on both machines | Cross-domain QA agent | Available |
| [42.002](sets/42/42.002.md) | Define and exercise a portable extension contract | Platform engineer | Available |

### Set 43 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [43.001](sets/43/43.001.md) | Accept the gearbox and fan reference experiments | Independent engineering reviewer | Available |

### Set 44 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [44.001](sets/44/44.001.md) | Repair the numeric answer scorer | AI evaluation engineer | Available |
| [44.002](sets/44/44.002.md) | Expose immutable engineering evidence to the assistant | Project data engineer | Available |
| [44.003](sets/44/44.003.md) | Integrate an optional local model runtime | Inference engineer | Available |
| [44.004](sets/44/44.004.md) | Build the civil instrument-mount fixture | Civil aerospace CAD agent | Available |

### Set 45 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [45.001](sets/45/45.001.md) | Build a blind engineering evaluation set | Evaluation data steward | Available |
| [45.002](sets/45/45.002.md) | Translate requests into reviewable design requirements | AI workflow engineer | Available |
| [45.003](sets/45/45.003.md) | Replay recorded machine telemetry against model predictions | Digital twin engineer | Available |
| [45.004](sets/45/45.004.md) | Present the virtual workshop at true scale on desktop and WebXR | XR integration engineer | Available |
| [45.005](sets/45/45.005.md) | Build a parametric brake cooling duct | CAD and fluid integration agent | Available |
| [45.006](sets/45/45.006.md) | Run and refine the bracket modal analysis | Structural dynamics agent | Available |

### Set 46 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [46.001](sets/46/46.001.md) | Retrieve evidence with source and revision filters | Retrieval engineer | Available |
| [46.002](sets/46/46.002.md) | Define measured manufacturing profiles | Manufacturing engineer | Available |
| [46.003](sets/46/46.003.md) | Calibrate a twin against a separate trace | Digital twin validation engineer | Available |

### Set 47 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [47.001](sets/47/47.001.md) | Expose read-only engineering tools with typed results | Tool integration engineer | Available |
| [47.002](sets/47/47.002.md) | Choose the initial inference and retrieval configuration | Model evaluation lead | Available |
| [47.003](sets/47/47.003.md) | Evaluate geometric design-for-manufacture rules | Manufacturing geometry engineer | Available |

### Set 48 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [48.001](sets/48/48.001.md) | Create revision-bound edit proposals | Project command engineer | Available |
| [48.002](sets/48/48.002.md) | Export a dimensioned manufacturing drawing | Drawing and exchange engineer | Available |
| [48.003](sets/48/48.003.md) | Simulate a plate toolpath against stock and fixtures | CAM verification engineer | Available |
| [48.004](sets/48/48.004.md) | Create an optional free-compute adaptation run | ML systems engineer | Available |

### Set 49 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [49.001](sets/49/49.001.md) | Commit and undo confirmed assistant edits | Project transaction engineer | Available |

### Set 50 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [50.001](sets/50/50.001.md) | Let the AI launch a real solver job | Simulation integration engineer | Available |
| [50.002](sets/50/50.002.md) | Connect DFM findings to revisioned engineering changes | Manufacturing workflow engineer | Available |
| [50.003](sets/50/50.003.md) | Handoff a machine project between two engineers | Project interchange engineer | Available |

### Set 51 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [51.001](sets/51/51.001.md) | Optimize a small gearbox design space with the real solver | Optimization engineer | Available |

### Set 52 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [52.001](sets/52/52.001.md) | Recover incomplete assistant actions without stale results | Reliability engineer | Available |
| [52.002](sets/52/52.002.md) | Compare Pareto alternatives under physical constraints | Optimization engineer | Available |
| [52.003](sets/52/52.003.md) | Generate and compare candidate machines from a brief | Engineering AI lead | Available |

### Set 53 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [53.001](sets/53/53.001.md) | Promote a tuned adapter only when it beats the baseline | Model release engineer | Available |
| [53.002](sets/53/53.002.md) | Inspect a machine and its evidence in the workshop | Spatial interaction engineer | Available |

### Set 54 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [54.001](sets/54/54.001.md) | Evaluate project-to-machine synthesis on unfamiliar briefs | Independent AI reviewer | Available |
| [54.002](sets/54/54.002.md) | Verify true-scale inspection on a VR headset | XR engineer and headset operator | Available |

### Set 55 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [55.001](sets/55/55.001.md) | Profile the complete free local engineering loop | Performance engineer | Available |
| [55.002](sets/55/55.002.md) | Rebuild two AI-generated alternatives from independent evidence | Engineering acceptance reviewer | Available |
| [55.003](sets/55/55.003.md) | Measure anchored AR placement and recovery | Mobile AR engineer and device operator | Available |

### Set 56 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [56.001](sets/56/56.001.md) | Accept the requirement-to-verified-design workflow | Release integrator and independent domain reviewer | Available |
| [56.002](sets/56/56.002.md) | Measure interactive performance on a large project | Performance engineer | Available |

### Set 57 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [57.001](sets/57/57.001.md) | Build an editable suspension corner | Vehicle mechanisms agent | Available |
| [57.002](sets/57/57.002.md) | Lock reference measurements before tuning | Validation data steward | Available |
| [57.003](sets/57/57.003.md) | Prove the free offline install and optional packs | Release engineer | Available |

### Set 58 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [58.001](sets/58/58.001.md) | Measure suspension motion against a second solver | Kinematics reviewer | Available |
| [58.002](sets/58/58.002.md) | Qualify the duct flow solver against measurements | CFD validation agent | Available |
| [58.003](sets/58/58.003.md) | Import a measured heating transient | Thermal data agent | Available |
| [58.004](sets/58/58.004.md) | Run a supervised first-use workshop | Product QA and engineering pilot | Available |
| [58.005](sets/58/58.005.md) | Freeze the release notices and provenance manifest | Distribution engineer | Available |
| [58.006](sets/58/58.006.md) | Assemble four editable suspension corners on one chassis | Vehicle assembly engineer | Available |

### Set 59 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [59.001](sets/59/59.001.md) | Expose a suspension load-transfer experiment | Vehicle dynamics agent | Available |
| [59.002](sets/59/59.002.md) | Replay the motor-fan digital twin | Digital twin agent | Available |
| [59.003](sets/59/59.003.md) | Solve a thermal transient for the civil instrument bracket | Thermal analyst | Available |
| [59.004](sets/59/59.004.md) | Rehearse recovery and release rollback | Reliability engineer | Available |
| [59.005](sets/59/59.005.md) | Compute four static wheel reactions and a longitudinal sweep | Vehicle dynamics engineer | Available |

### Set 60 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [60.001](sets/60/60.001.md) | Compare suspension and duct design alternatives | Vehicle dynamics engineer | Available |
| [60.002](sets/60/60.002.md) | Correlate bracket modes with a physical reference | Structural validation engineer | Available |
| [60.003](sets/60/60.003.md) | Compare two chassis configurations and inspect the wheel loads | Vehicle study interface engineer | Available |

### Set 61 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [61.001](sets/61/61.001.md) | Score the AI on sealed cross-domain requests | Independent AI evaluator | Available |

### Set 62 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [62.001](sets/62/62.001.md) | Replay domain evidence on the packaged application | Independent engineering reviewer | Available |

### Set 63 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [63.001](sets/63/63.001.md) | Close the mistakes register on the candidate | Quality lead | Available |

### Set 64 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [64.001](sets/64/64.001.md) | Run the unannounced machine design challenge | Independent product acceptance lead | Available |

### Set 65 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [65.001](sets/65/65.001.md) | Publish reproducible examples and the engineering coverage matrix | Documentation engineer | Available |

### Set 66 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [66.001](sets/66/66.001.md) | Freeze and independently reproduce the release candidate | Integration and release lead | Available |

### Set 67 · Available

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [67.001](sets/67/67.001.md) | Decide release and hand over the engineering workbench | Release owner and independent engineering reviewer | Available |

## How to work

1. Use a fresh checkout of `origin/main` for this plan. Run `git fetch origin main`, then `python3 -B scripts/plan.py`. Use `--set N` for your selected set, `--prompt N.XXX` for one job or `--all` for pending jobs in the first unsigned set. Explicit selection does not change the review record. A historical checkout, branch description or ZIP cannot authorize work.
2. The latest approved product is `999b7a9db195b078de492828cf5419fbb72f895f`. Use a separate worktree for product checks. For the original Linux base, fetch `refs/pull/48/head` from origin and compare the full SHA before checkout. Check the current brief for any additional review head. Do not treat the default branch's product files as the verified Linux build.
3. Record the ID, owner, base SHA, output paths and reviewer before dispatch. One agent owns each ID. Within the same set, only read shared inputs. Never depend on a peer's unreviewed output. The `Scope` line reserves exclusive paths. For Sets 2 onward use `docs/reports/N.XXX/` for review evidence or proposed diffs outside the product scope. Declare this specific directory as an additional `--scope` only when writing evidence. Keep test fixtures beside the approved tests and include the exact fixture path in the agreed scope. The historical Set 1 receipts remain unchanged. An integrator combines them after all returns.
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

**The last acceptance in Sets 2–66 records the combined tests and updates the default product for subsequent work.** Either job in Set 2 may finish first. If the final reviewed commit already includes every accepted change and the approved base, use the same command with its combined test report. For separate branches, use this form for the last job after testing the merge.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer REVIEWER --evidence HTTPS_REVIEW_URL --combined-sha TESTED_MERGE_SHA --combined-evidence HTTPS_COMBINED_TEST_URL
python3 -B scripts/plan.py --check
```

The dispatcher verifies ancestry against every reviewed commit and the previous product. For squashed changes, review the actual receiving commits. The reviewer must verify the evidence and combined behavior. A missing input or a rejected review leaves the last job open. Publish the [record](record.json) and this index together through the normal review process. The default review advances without a second close command. All prompts remain available throughout. No application merge, agent launch or release happens automatically.

The diagnostic Set 1 retained its product revision. Set 67 still requires the release owner's separate `--close 67 --sha FINAL_PRODUCT_SHA --evidence HTTPS_DECISION_URL` after final review. Only the release owner can authorize publication.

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
