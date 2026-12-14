# SZM Forge · One execution plan

**Set 1 is open · 24 jobs available**

Give each agent one different ID from the open set. All jobs in that set may run together. Finish the entire set, independently review every return and verify the combined result before starting any job in the next set. A failed or missing result keeps every later set locked.

**One link to share** · [Current plan on main](https://github.com/Enigmaticzain/szm_forge/tree/main/agent_plans) · [How to work](#how-to-work) · [Owner decisions](#owner-decisions) · [Defects](../docs/engineering/DEFECTS.md) · [Acceptance criteria](../docs/engineering/QUALIFICATION.md)

Use the part before the dot for the set and the three digits after it for one agent. Treat IDs as text. For example, `1.001` and `1.002` can run together. `2.001` must wait for all of Set 1. A single-job set runs alone.

The starting record preserves 14 accepted outcomes from the original 150. The remaining 136 product jobs and 24 verification jobs share this sequence. The verification jobs do not add to the product count. The original 75 days are a target. Dates cannot unlock a set.

## Give an agent this prompt

Replace `1.001` with one available ID. Keep an existing owner on work already underway.

```text
Work only on SZM Forge 1.001. Use the current main branch of https://github.com/Enigmaticzain/szm_forge for agent_plans/README.md and scripts/plan.py. Fetch origin/main, then run python3 -B scripts/plan.py --prompt 1.001 from a clean control checkout. Follow that brief on its specified product revision in an isolated worktree. If the command refuses, report the reason and stop. Preserve other agents' changes. Return tests, evidence, limitations and the exact revision. Do not begin another set.
```

## Sets

### Set 1 · Open

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [1.001](sets/1/1.001.md) | Check the architecture CLI against the single plan | Architecture owner | Available |
| [1.002](sets/1/1.002.md) | Verify release workflow identity and publication controls | Release tooling reviewer | Available |
| [1.003](sets/1/1.003.md) | Exercise agent handoffs in clean and dirty worktrees | Developer tooling tester | Available |
| [1.004](sets/1/1.004.md) | Check navigation and prevent retired plans from returning | Repository navigation reviewer | Available |
| [1.005](sets/1/1.005.md) | Repair ambiguous part selection in the browser test | Viewport owner | Available |
| [1.006](sets/1/1.006.md) | Measure camera scale and ray picking at two zoom levels | 3D picking tester | Available |
| [1.007](sets/1/1.007.md) | Verify inspector edits and occurrence identity on reopen | Project persistence tester | Available |
| [1.008](sets/1/1.008.md) | Measure exported world widths with OpenUSD | Exchange engineer | Available |
| [1.009](sets/1/1.009.md) | Check off-origin boolean placement and persistence | Geometry QA engineer | Available |
| [1.010](sets/1/1.010.md) | Map the seven viewport conflicts to regression checks | UI integration reviewer | Available |
| [1.011](sets/1/1.011.md) | Design the datum hole adapter for the current extrusion model | Feature history engineer | Available |
| [1.012](sets/1/1.012.md) | Capture the original hole feature and suppression behavior | CAD fixture author | Available |
| [1.013](sets/1/1.013.md) | Build an independent clearance hole reference | Independent metrology engineer | Available |
| [1.014](sets/1/1.014.md) | Specify competing edits and invalidation after a failed cut | Revision contract tester | Available |
| [1.015](sets/1/1.015.md) | Prepare the hole feature browser acceptance fixture | CAD workflow tester | Available |
| [1.016](sets/1/1.016.md) | Independently check open and closed mass measurements | Independent CAD reviewer | Available |
| [1.017](sets/1/1.017.md) | Verify rejected measurement leaves stored bytes unchanged | Persistence reviewer | Available |
| [1.018](sets/1/1.018.md) | Calculate mass and transformed inertia in SI units | Mechanical verification engineer | Available |
| [1.019](sets/1/1.019.md) | Check solid validation across exports and saves | CAD route tester | Available |
| [1.020](sets/1/1.020.md) | Compare drilled shape precision on both CAD backends | Metrology reviewer | Available |
| [1.021](sets/1/1.021.md) | Build independent world bounds controls | Assembly geometry reviewer | Available |
| [1.022](sets/1/1.022.md) | Prepare unrounded material and BOM controls | Materials engineer | Available |
| [1.023](sets/1/1.023.md) | Prepare valid and invalid bolted joint cases | Joint verification engineer | Available |
| [1.024](sets/1/1.024.md) | Prepare independent STEP exchange checks | CAD exchange reviewer | Available |

### Set 2 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [2.001](sets/2/2.001.md) | Normalize mixed-unit viewport operations | Desktop geometry engineer | Locked |
| [2.002](sets/2/2.002.md) | Verify mass properties and units against analytic shapes | Geometry verification engineer | Locked |

### Set 3 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [3.001](sets/3/3.001.md) | Drill a datum-referenced clearance hole | Feature-history engineer | Locked |

### Set 4 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [4.001](sets/4/4.001.md) | Compute assembly bounds in the world frame | Assembly geometry engineer | Locked |

### Set 5 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [5.001](sets/5/5.001.md) | Reconcile BOM masses by material and revision | BOM and materials engineer | Locked |
| [5.002](sets/5/5.002.md) | Assemble the first two-plate joint | Mechanical assembly engineer | Locked |

### Set 6 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [6.001](sets/6/6.001.md) | Round-trip exact parts through STEP | CAD exchange engineer | Locked |
| [6.002](sets/6/6.002.md) | Expose an assembly inspector in the desktop UI | Desktop workflow engineer | Locked |

### Set 7 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [7.001](sets/7/7.001.md) | Invalidate and recompute dependent results | Project graph engineer | Locked |
| [7.002](sets/7/7.002.md) | Measure the free offline desktop profile | Performance engineer | Locked |

### Set 8 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [8.001](sets/8/8.001.md) | Distinguish clearance, contact and interference | Geometry verification engineer | Locked |
| [8.002](sets/8/8.002.md) | Test undo, interruption and project restoration | Reliability engineer | Locked |

### Set 9 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [9.001](sets/9/9.001.md) | Generate a dimensioned plate drawing | CAD drawing engineer | Locked |

### Set 10 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [10.001](sets/10/10.001.md) | Pattern holes and fasteners from one definition | Mechanical feature engineer | Locked |
| [10.002](sets/10/10.002.md) | Build and replay the Linux release candidate | Release engineer | Locked |

### Set 11 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [11.001](sets/11/11.001.md) | Accept the bolted plate from a fresh installation | Independent product acceptance lead | Locked |

### Set 12 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [12.001](sets/12/12.001.md) | Reconcile the mechanical branches | Integration engineer | Locked |
| [12.002](sets/12/12.002.md) | Record redistribution rights for each part source | Library data engineer | Locked |
| [12.003](sets/12/12.003.md) | Recover and lock the real solver fixtures | Solver infrastructure agent | Locked |

### Set 13 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [13.001](sets/13/13.001.md) | Version family definitions and individual occurrences | Project model engineer | Locked |
| [13.002](sets/13/13.002.md) | Add provenance-aware materials to parts | Materials engineer | Locked |

### Set 14 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [14.001](sets/14/14.001.md) | Build a versioned family generator | Parametric CAD engineer | Locked |
| [14.002](sets/14/14.002.md) | Classify shaft fits from signed tolerance limits | Mechanical metrology engineer | Locked |

### Set 15 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [15.001](sets/15/15.001.md) | Specify and inspect a full thread profile | Fastener specialist | Locked |
| [15.002](sets/15/15.002.md) | Install and roll back verified library packs | Library release engineer | Locked |
| [15.003](sets/15/15.003.md) | Snap actual part ports in the assembly editor | Assembly interaction engineer | Locked |

### Set 16 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [16.001](sets/16/16.001.md) | Switch between lightweight and detailed geometry | CAD rendering engineer | Locked |
| [16.002](sets/16/16.002.md) | Expose fixed, revolute and prismatic joints | Mechanical constraints engineer | Locked |

### Set 17 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [17.001](sets/17/17.001.md) | Preserve mating references through parametric edits | CAD kernel engineer | Locked |

### Set 18 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [18.001](sets/18/18.001.md) | Validate keys, keyways and bearing seats | Mechanical interfaces engineer | Locked |
| [18.002](sets/18/18.002.md) | Detect interference after moving and patterning parts | Geometry verification engineer | Locked |

### Set 19 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [19.001](sets/19/19.001.md) | Parametrize the bearing housing and its mounting datums | Mechanical CAD engineer | Locked |
| [19.002](sets/19/19.002.md) | Compute and label mass, center of mass and inertia | Mechanical properties engineer | Locked |
| [19.003](sets/19/19.003.md) | Resolve the two gearbox definitions | Mechanical integration engineer | Locked |

### Set 20 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [20.001](sets/20/20.001.md) | Measure and constrain spur gear geometry | Gear geometry engineer | Locked |

### Set 21 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [21.001](sets/21/21.001.md) | Provide a searchable offline part catalogue | Library UI engineer | Locked |
| [21.002](sets/21/21.002.md) | Construct the physical gearbox in the normal editor | Mechanical assembly engineer | Locked |

### Set 22 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [22.001](sets/22/22.001.md) | Drive the gearbox by an input shaft | Mechanism simulation engineer | Locked |
| [22.002](sets/22/22.002.md) | Publish a revisioned engineering BOM | Manufacturing data engineer | Locked |

### Set 23 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [23.001](sets/23/23.001.md) | Make a tooth change rebuild the housing layout | Design-history engineer | Locked |

### Set 24 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [24.001](sets/24/24.001.md) | Diagnose underconstrained and contradictory assemblies | Constraint diagnostics engineer | Locked |
| [24.002](sets/24/24.002.md) | Connect operating-point and power-balance results | Transmission engineer | Locked |
| [24.003](sets/24/24.003.md) | Generate the first solver input from the physical assembly | Simulation interface engineer | Locked |

### Set 25 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [25.001](sets/25/25.001.md) | Report a dimensional tolerance stack | Dimensional analysis engineer | Locked |

### Set 26 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [26.001](sets/26/26.001.md) | Measure collision clearance throughout a cycle | Mechanical validation engineer | Locked |
| [26.002](sets/26/26.002.md) | Ship a scalable rights-cleared catalogue pack | Parts library engineer | Locked |

### Set 27 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [27.001](sets/27/27.001.md) | Round-trip the gearbox across independent readers | Interoperability QA engineer | Locked |

### Set 28 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [28.001](sets/28/28.001.md) | Accept the editable functional gearbox | Independent product acceptance lead | Locked |

### Set 29 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [29.001](sets/29/29.001.md) | Freeze the input snapshot for each experiment | Simulation API agent | Locked |

### Set 30 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [30.001](sets/30/30.001.md) | Conserve the applied load in the structural estimator | Structural implementation agent | Locked |
| [30.002](sets/30/30.002.md) | Bind material properties and units to solve validity | Materials and physics agent | Locked |
| [30.003](sets/30/30.003.md) | Carry real CAD faces into mesh groups | CAD-to-mesh agent | Locked |
| [30.004](sets/30/30.004.md) | Run and cancel optional analysis jobs | Solver lifecycle agent | Locked |

### Set 31 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [31.001](sets/31/31.001.md) | Generate and qualify volumetric meshes | Meshing agent | Locked |
| [31.002](sets/31/31.002.md) | Solve a real DC circuit through the engineering UI | Circuit agent | Locked |
| [31.003](sets/31/31.003.md) | Validate steady heat transfer and heat balance | Thermal agent | Locked |
| [31.004](sets/31/31.004.md) | Validate duct pressure loss and flow regimes | Fluid systems agent | Locked |

### Set 32 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [32.001](sets/32/32.001.md) | Map loads and supports into a CalculiX deck | FEA interface agent | Locked |
| [32.002](sets/32/32.002.md) | Verify a steady brushed-DC motor model | Electromechanical agent | Locked |
| [32.003](sets/32/32.003.md) | Assemble the motor, impeller and duct reference machine | Mechanical workflow agent | Locked |

### Set 33 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [33.001](sets/33/33.001.md) | Capture electrical transient time and energy | Electrical dynamics agent | Locked |
| [33.002](sets/33/33.002.md) | Return CalculiX displacement, stress and reactions | Structural solver agent | Locked |
| [33.003](sets/33/33.003.md) | Turn gearbox operation into bearing loads | Mechanics agent | Locked |

### Set 34 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [34.001](sets/34/34.001.md) | Establish mesh convergence for bending | Numerical verification agent | Locked |
| [34.002](sets/34/34.002.md) | Build a versioned fan performance curve | Fluid machinery agent | Locked |
| [34.003](sets/34/34.003.md) | Couple gearbox losses to a thermal boundary | Thermal coupling agent | Locked |

### Set 35 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [35.001](sets/35/35.001.md) | Display fields on the geometry that generated them | Scientific visualization agent | Locked |

### Set 36 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [36.001](sets/36/36.001.md) | Solve a gearbox mounting load case | Structural application agent | Locked |

### Set 37 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [37.001](sets/37/37.001.md) | Solve the fan and duct operating point | Fluid systems agent | Locked |

### Set 38 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [38.001](sets/38/38.001.md) | Inspect governed results across workspaces | Scientific UX agent | Locked |
| [38.002](sets/38/38.002.md) | Close the motor–shaft–fan power balance | Multiphysics integration agent | Locked |

### Set 39 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [39.001](sets/39/39.001.md) | Expose uncertainty and local design sensitivity | Numerical methods agent | Locked |
| [39.002](sets/39/39.002.md) | Compare a bounded CFD reference to a closed form | CFD validation agent | Locked |

### Set 40 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [40.001](sets/40/40.001.md) | Replay measured or openly sourced response data | Test and instrumentation agent | Locked |

### Set 41 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [41.001](sets/41/41.001.md) | Publish reusable engineering result evidence for the AI | AI data-contract agent | Locked |

### Set 42 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [42.001](sets/42/42.001.md) | Exercise revisions, invalid jobs and replay on both machines | Cross-domain QA agent | Locked |
| [42.002](sets/42/42.002.md) | Define and exercise a portable extension contract | Platform engineer | Locked |

### Set 43 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [43.001](sets/43/43.001.md) | Accept the gearbox and fan reference experiments | Independent engineering reviewer | Locked |

### Set 44 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [44.001](sets/44/44.001.md) | Repair the numeric answer scorer | AI evaluation engineer | Locked |
| [44.002](sets/44/44.002.md) | Expose immutable engineering evidence to the assistant | Project data engineer | Locked |
| [44.003](sets/44/44.003.md) | Integrate an optional local model runtime | Inference engineer | Locked |
| [44.004](sets/44/44.004.md) | Build the civil instrument-mount fixture | Civil aerospace CAD agent | Locked |

### Set 45 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [45.001](sets/45/45.001.md) | Build a blind engineering evaluation set | Evaluation data steward | Locked |
| [45.002](sets/45/45.002.md) | Translate requests into reviewable design requirements | AI workflow engineer | Locked |
| [45.003](sets/45/45.003.md) | Replay recorded machine telemetry against model predictions | Digital twin engineer | Locked |
| [45.004](sets/45/45.004.md) | Present the virtual workshop at true scale on desktop and WebXR | XR integration engineer | Locked |
| [45.005](sets/45/45.005.md) | Build a parametric brake cooling duct | CAD and fluid integration agent | Locked |
| [45.006](sets/45/45.006.md) | Run and refine the bracket modal analysis | Structural dynamics agent | Locked |

### Set 46 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [46.001](sets/46/46.001.md) | Retrieve evidence with source and revision filters | Retrieval engineer | Locked |
| [46.002](sets/46/46.002.md) | Define measured manufacturing profiles | Manufacturing engineer | Locked |
| [46.003](sets/46/46.003.md) | Calibrate a twin against a separate trace | Digital twin validation engineer | Locked |

### Set 47 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [47.001](sets/47/47.001.md) | Expose read-only engineering tools with typed results | Tool integration engineer | Locked |
| [47.002](sets/47/47.002.md) | Choose the initial inference and retrieval configuration | Model evaluation lead | Locked |
| [47.003](sets/47/47.003.md) | Evaluate geometric design-for-manufacture rules | Manufacturing geometry engineer | Locked |

### Set 48 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [48.001](sets/48/48.001.md) | Create revision-bound edit proposals | Project command engineer | Locked |
| [48.002](sets/48/48.002.md) | Export a dimensioned manufacturing drawing | Drawing and exchange engineer | Locked |
| [48.003](sets/48/48.003.md) | Simulate a plate toolpath against stock and fixtures | CAM verification engineer | Locked |
| [48.004](sets/48/48.004.md) | Create an optional free-compute adaptation run | ML systems engineer | Locked |

### Set 49 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [49.001](sets/49/49.001.md) | Commit and undo confirmed assistant edits | Project transaction engineer | Locked |

### Set 50 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [50.001](sets/50/50.001.md) | Let the AI launch a real solver job | Simulation integration engineer | Locked |
| [50.002](sets/50/50.002.md) | Connect DFM findings to revisioned engineering changes | Manufacturing workflow engineer | Locked |
| [50.003](sets/50/50.003.md) | Handoff a machine project between two engineers | Project interchange engineer | Locked |

### Set 51 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [51.001](sets/51/51.001.md) | Optimize a small gearbox design space with the real solver | Optimization engineer | Locked |

### Set 52 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [52.001](sets/52/52.001.md) | Recover incomplete assistant actions without stale results | Reliability engineer | Locked |
| [52.002](sets/52/52.002.md) | Compare Pareto alternatives under physical constraints | Optimization engineer | Locked |
| [52.003](sets/52/52.003.md) | Generate and compare candidate machines from a brief | Engineering AI lead | Locked |

### Set 53 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [53.001](sets/53/53.001.md) | Promote a tuned adapter only when it beats the baseline | Model release engineer | Locked |
| [53.002](sets/53/53.002.md) | Inspect a machine and its evidence in the workshop | Spatial interaction engineer | Locked |

### Set 54 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [54.001](sets/54/54.001.md) | Evaluate project-to-machine synthesis on unfamiliar briefs | Independent AI reviewer | Locked |
| [54.002](sets/54/54.002.md) | Verify true-scale inspection on a VR headset | XR engineer and headset operator | Locked |

### Set 55 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [55.001](sets/55/55.001.md) | Profile the complete free local engineering loop | Performance engineer | Locked |
| [55.002](sets/55/55.002.md) | Rebuild two AI-generated alternatives from independent evidence | Engineering acceptance reviewer | Locked |
| [55.003](sets/55/55.003.md) | Measure anchored AR placement and recovery | Mobile AR engineer and device operator | Locked |

### Set 56 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [56.001](sets/56/56.001.md) | Accept the requirement-to-verified-design workflow | Release integrator and independent domain reviewer | Locked |
| [56.002](sets/56/56.002.md) | Measure interactive performance on a large project | Performance engineer | Locked |

### Set 57 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [57.001](sets/57/57.001.md) | Build an editable suspension corner | Vehicle mechanisms agent | Locked |
| [57.002](sets/57/57.002.md) | Lock reference measurements before tuning | Validation data steward | Locked |
| [57.003](sets/57/57.003.md) | Prove the free offline install and optional packs | Release engineer | Locked |

### Set 58 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [58.001](sets/58/58.001.md) | Measure suspension motion against a second solver | Kinematics reviewer | Locked |
| [58.002](sets/58/58.002.md) | Qualify the duct flow solver against measurements | CFD validation agent | Locked |
| [58.003](sets/58/58.003.md) | Import a measured heating transient | Thermal data agent | Locked |
| [58.004](sets/58/58.004.md) | Run a supervised first-use workshop | Product QA and engineering pilot | Locked |
| [58.005](sets/58/58.005.md) | Freeze the release notices and provenance manifest | Distribution engineer | Locked |

### Set 59 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [59.001](sets/59/59.001.md) | Expose a suspension load-transfer experiment | Vehicle dynamics agent | Locked |
| [59.002](sets/59/59.002.md) | Replay the motor-fan digital twin | Digital twin agent | Locked |
| [59.003](sets/59/59.003.md) | Solve a thermal transient for the civil instrument bracket | Thermal analyst | Locked |
| [59.004](sets/59/59.004.md) | Rehearse recovery and release rollback | Reliability engineer | Locked |

### Set 60 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [60.001](sets/60/60.001.md) | Compare suspension and duct design alternatives | Vehicle dynamics engineer | Locked |
| [60.002](sets/60/60.002.md) | Correlate bracket modes with a physical reference | Structural validation engineer | Locked |

### Set 61 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [61.001](sets/61/61.001.md) | Score the AI on sealed cross-domain requests | Independent AI evaluator | Locked |

### Set 62 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [62.001](sets/62/62.001.md) | Replay domain evidence on the packaged application | Independent engineering reviewer | Locked |

### Set 63 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [63.001](sets/63/63.001.md) | Close the mistakes register on the candidate | Quality lead | Locked |

### Set 64 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [64.001](sets/64/64.001.md) | Run the unannounced machine design challenge | Independent product acceptance lead | Locked |

### Set 65 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [65.001](sets/65/65.001.md) | Publish reproducible examples and the engineering coverage matrix | Documentation engineer | Locked |

### Set 66 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [66.001](sets/66/66.001.md) | Freeze and independently reproduce the release candidate | Integration and release lead | Locked |

### Set 67 · Locked

| Job | Assignment | Owner | State |
| --- | --- | --- | --- |
| [67.001](sets/67/67.001.md) | Decide release and hand over the engineering workbench | Release owner and independent engineering reviewer | Locked |

## How to work

1. Use a fresh checkout of `origin/main` for this plan. Run `git fetch origin main`, then `python3 -B scripts/plan.py`. Use `--prompt N.XXX` for one current job or `--all` to print the remaining briefs in this set. A historical checkout, branch description or ZIP cannot authorize work.
2. Product for this set is `86967f4b900bfefca1635a841a4810d6dd13e23f`. Use a separate worktree for product checks. For the original Linux base, fetch `refs/pull/48/head` from origin and compare the full SHA before checkout. Check the current brief for any additional review head. Do not treat the default branch's product files as the verified Linux build.
3. Record the ID, owner, base SHA, output paths and reviewer before dispatch. One agent owns each ID. Within the same set, only read shared inputs. Never depend on a peer's unreviewed output. The `Scope` line reserves exclusive paths. Submit proposed edits to other paths as diffs under `handoff/N.XXX/`. An integrator combines them after all returns.
4. In Set 1 each agent returns an isolated evidence package or proposed fix. The architecture and viewport owners keep their existing work. A reproduced defect can satisfy a diagnostic brief. It remains a product defect until its repair is independently verified. For later sets, reuse the existing submission where one exists. Do not rebuild accepted work.
5. Follow [AGENTS.md](../AGENTS.md), [architecture](../docs/engineering/ARCHITECTURE_CONTRACT.md), [validation](../docs/engineering/VALIDATION_FRAMEWORK.md), [source reuse](../docs/engineering/SOURCES.md) and [compute limits](../docs/engineering/RESOURCE_BUDGET.md). Check the actual entry point, unit conventions, provenance and licensing. Return the smallest reproducible fixture, commands and exit codes, measured versus expected results, one failure case, proof of persistence when relevant, and unsupported cases. Checkpoint after the first reproduction.
6. A separate reviewer checks the returned revision. Resolve conflicts, run combined tests, and retain a single source of truth on integration. Do not restore legacy instructions, schedules or generators when incorporating older branches. The approved scope covers tested Linux software. Physical reference data, engineering signoff, AR and VR trials require their own evidence.

## Owner decisions

The release owner alone records decisions. Use an isolated branch of current main. Fetch the reviewed commits first. Replace the placeholders below. These commands update the local [evidence record](record.json) and this index, without committing or merging.

```sh
python3 -B scripts/plan.py --accept N.XXX --sha REVIEWED_SHA --author BUILDER --reviewer INDEPENDENT_REVIEWER --evidence HTTPS_REVIEW_URL
python3 -B scripts/plan.py --close N --sha COMBINED_PRODUCT_SHA --evidence HTTPS_INTEGRATION_URL
python3 -B scripts/plan.py --check
```

The first command records one passing job. Rerun it for each approved job using the matching ID. Return failures to the same owner and ID. Close the set only after checking **all** accepted revisions together. On a review-only set the product SHA can stay unchanged. On an implementation set check the receiving product includes every accepted change. Publish both updated files together through the normal GitHub review process before distributing the next set.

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
