# Round index for the 150 assignments

Use [the current board](ASSIGNMENT_BOARD.md) and [the 24 job briefs](PARALLEL.md) to assign work. This is a dependency forecast. A new implementation requires a valid prompt from the current dispatcher. 007 and 015 are blocked, 016 is in review and 018 awaits 007.

**Approved base for every assignment:** `86967f4b900bfefca1635a841a4810d6dd13e23f`
**Tree:** `a47ff477d175814a097c3e418a10571e999038ce`

✔ = already accepted, skip it. Generated from `schedule.csv` on 14 Dec 2026.


---

## SET 1

*9 assignments in this set, 0 still to do.*

**Round 01** — all done (001, 002). Skip.

**Round 02** — all done (003, 004, 006). Skip.

**Round 03** — all done (005, 009, 011, 013). Skip.


---

## SET 2

*9 assignments in this set, 4 still to do.*

**Round 04** — One remaining assignment, check its status first

- **007** — Normalize mixed-unit viewport operations
  - owner: Desktop geometry engineer

  *already accepted: 008, 012*

**Round 05** — all done (010, 017). Skip.

**Round 06** — One remaining assignment, check its status first

- **018** — Compute assembly bounds in the world frame
  - owner: Assembly geometry engineer · **defects: F05**

  *already accepted: 014*

**Round 07** — 2 assignments at this level, subject to individual checks

- **015** — Drill a datum-referenced clearance hole
  - owner: Feature-history engineer
- **016** — Verify mass properties and units against analytic shapes
  - owner: Geometry verification engineer · **defects: F15**


---

## SET 3

*9 assignments in this set, 9 still to do.*

**Round 08** — 3 assignments at this level, subject to individual checks

- **019** — Reconcile BOM masses by material and revision
  - owner: BOM and materials engineer · **defects: F06**
- **020** — Assemble the first two-plate joint
  - owner: Mechanical assembly engineer · **defects: F03**
- **023** — Round-trip exact parts through STEP
  - owner: CAD exchange engineer

**Round 09** — 4 assignments at this level, subject to individual checks

- **021** — Pattern holes and fasteners from one definition
  - owner: Mechanical feature engineer
- **022** — Distinguish clearance, contact and interference
  - owner: Geometry verification engineer
- **024** — Expose an assembly inspector in the desktop UI
  - owner: Desktop workflow engineer
- **026** — Generate a dimensioned plate drawing
  - owner: CAD drawing engineer

**Round 10** — 2 assignments at this level, subject to individual checks

- **025** — Invalidate and recompute dependent results
  - owner: Project graph engineer
- **027** — Measure the free offline desktop profile
  - owner: Performance engineer


---

## SET 4

*8 assignments in this set, 8 still to do.*

**Round 11** — One remaining assignment, check its status first

- **028** — Test undo, interruption and project restoration
  - owner: Reliability engineer · **defects: F03, F10**

**Round 12** — One remaining assignment, check its status first

- **029** — Build and replay the Linux release candidate
  - owner: Release engineer · **defects: F02, F04, F10, F13**

**Round 13** — One remaining assignment, check its status first

- **030** — Accept the bolted plate from a fresh installation
  - owner: Independent product acceptance lead · **defects: F01, F02, F03, F04, F05, F06, F08, F10, F11, F12, F13, F14**

**Round 14** — 3 assignments at this level, subject to individual checks

- **031** — Reconcile the mechanical branches
  - owner: Integration engineer
- **032** — Record redistribution rights for each part source
  - owner: Library data engineer
- **062** — Recover and lock the real solver fixtures
  - owner: Solver infrastructure agent

**Round 15** — 2 assignments at this level, subject to individual checks

- **033** — Version family definitions and individual occurrences
  - owner: Project model engineer
- **034** — Add provenance-aware materials to parts
  - owner: Materials engineer


---

## SET 5

*8 assignments in this set, 8 still to do.*

**Round 16** — 3 assignments at this level, subject to individual checks

- **035** — Build a versioned family generator
  - owner: Parametric CAD engineer · **defects: F08**
- **036** — Specify and inspect a full thread profile
  - owner: Fastener specialist
- **038** — Classify shaft fits from signed tolerance limits
  - owner: Mechanical metrology engineer

**Round 17** — 5 assignments at this level, subject to individual checks

- **037** — Switch between lightweight and detailed geometry
  - owner: CAD rendering engineer · **defects: F04**
- **039** — Provide a searchable offline part catalogue
  - owner: Library UI engineer · **defects: F08**
- **040** — Install and roll back verified library packs
  - owner: Library release engineer
- **041** — Snap actual part ports in the assembly editor
  - owner: Assembly interaction engineer
- **042** — Preserve mating references through parametric edits
  - owner: CAD kernel engineer


---

## SET 6

*8 assignments in this set, 8 still to do.*

**Round 18** — 5 assignments at this level, subject to individual checks

- **043** — Expose fixed, revolute and prismatic joints
  - owner: Mechanical constraints engineer · **defects: F03**
- **044** — Diagnose underconstrained and contradictory assemblies
  - owner: Constraint diagnostics engineer
- **045** — Validate keys, keyways and bearing seats
  - owner: Mechanical interfaces engineer
- **046** — Detect interference after moving and patterning parts
  - owner: Geometry verification engineer · **defects: F05**
- **047** — Parametrize the bearing housing and its mounting datums
  - owner: Mechanical CAD engineer

**Round 19** — 3 assignments at this level, subject to individual checks

- **048** — Compute and label mass, center of mass and inertia
  - owner: Mechanical properties engineer · **defects: F06**
- **049** — Resolve the two gearbox definitions
  - owner: Mechanical integration engineer
- **050** — Measure and constrain spur gear geometry
  - owner: Gear geometry engineer


---

## SET 7

*10 assignments in this set, 10 still to do.*

**Round 20** — 2 assignments at this level, subject to individual checks

- **051** — Construct the physical gearbox in the normal editor
  - owner: Mechanical assembly engineer
- **052** — Drive the gearbox by an input shaft
  - owner: Mechanism simulation engineer

**Round 21** — 5 assignments at this level, subject to individual checks

- **053** — Make a tooth change rebuild the housing layout
  - owner: Design-history engineer
- **054** — Report a dimensional tolerance stack
  - owner: Dimensional analysis engineer
- **055** — Publish a revisioned engineering BOM
  - owner: Manufacturing data engineer · **defects: F06**
- **056** — Measure collision clearance throughout a cycle
  - owner: Mechanical validation engineer · **defects: F05**
- **058** — Generate the first solver input from the physical assembly
  - owner: Simulation interface engineer

**Round 22** — 3 assignments at this level, subject to individual checks

- **057** — Connect operating-point and power-balance results
  - owner: Transmission engineer
- **059** — Round-trip the gearbox across independent readers
  - owner: Interoperability QA engineer · **defects: F02, F04**
- **134** — Ship a scalable rights-cleared catalogue pack
  - owner: Parts library engineer


---

## SET 8

*10 assignments in this set, 10 still to do.*

**Round 23** — One remaining assignment, check its status first

- **060** — Accept the editable functional gearbox
  - owner: Independent product acceptance lead · **defects: F02, F03, F04, F05, F06, F08**

**Round 24** — One remaining assignment, check its status first

- **061** — Freeze the input snapshot for each experiment
  - owner: Simulation API agent

**Round 25** — 4 assignments at this level, subject to individual checks

- **063** — Conserve the applied load in the structural estimator
  - owner: Structural implementation agent · **defects: F07**
- **064** — Bind material properties and units to solve validity
  - owner: Materials and physics agent
- **065** — Carry real CAD faces into mesh groups
  - owner: CAD-to-mesh agent
- **066** — Run and cancel optional analysis jobs
  - owner: Solver lifecycle agent

**Round 26** — 4 assignments at this level, subject to individual checks

- **067** — Generate and qualify volumetric meshes
  - owner: Meshing agent
- **068** — Solve a real DC circuit through the engineering UI
  - owner: Circuit agent
- **072** — Validate steady heat transfer and heat balance
  - owner: Thermal agent
- **074** — Validate duct pressure loss and flow regimes
  - owner: Fluid systems agent


---

## SET 9

*11 assignments in this set, 11 still to do.*

**Round 27** — 4 assignments at this level, subject to individual checks

- **069** — Map loads and supports into a CalculiX deck
  - owner: FEA interface agent
- **070** — Capture electrical transient time and energy
  - owner: Electrical dynamics agent
- **076** — Verify a steady brushed-DC motor model
  - owner: Electromechanical agent
- **078** — Assemble the motor, impeller and duct reference machine
  - owner: Mechanical workflow agent

**Round 28** — 3 assignments at this level, subject to individual checks

- **071** — Return CalculiX displacement, stress and reactions
  - owner: Structural solver agent
- **077** — Turn gearbox operation into bearing loads
  - owner: Mechanics agent
- **080** — Build a versioned fan performance curve
  - owner: Fluid machinery agent

**Round 29** — 4 assignments at this level, subject to individual checks

- **073** — Establish mesh convergence for bending
  - owner: Numerical verification agent
- **075** — Display fields on the geometry that generated them
  - owner: Scientific visualization agent
- **081** — Couple gearbox losses to a thermal boundary
  - owner: Thermal coupling agent
- **082** — Solve the fan and duct operating point
  - owner: Fluid systems agent


---

## SET 10

*9 assignments in this set, 9 still to do.*

**Round 30** — 3 assignments at this level, subject to individual checks

- **079** — Solve a gearbox mounting load case
  - owner: Structural application agent
- **084** — Close the motor–shaft–fan power balance
  - owner: Multiphysics integration agent
- **086** — Compare a bounded CFD reference to a closed form
  - owner: CFD validation agent

**Round 31** — 2 assignments at this level, subject to individual checks

- **083** — Inspect governed results across workspaces
  - owner: Scientific UX agent
- **085** — Expose uncertainty and local design sensitivity
  - owner: Numerical methods agent

**Round 32** — One remaining assignment, check its status first

- **087** — Replay measured or openly sourced response data
  - owner: Test and instrumentation agent

**Round 33** — One remaining assignment, check its status first

- **088** — Publish reusable engineering result evidence for the AI
  - owner: AI data-contract agent

**Round 34** — 2 assignments at this level, subject to individual checks

- **089** — Exercise revisions, invalid jobs and replay on both machines
  - owner: Cross-domain QA agent
- **137** — Define and exercise a portable extension contract
  - owner: Platform engineer


---

## SET 11

*14 assignments in this set, 14 still to do.*

**Round 35** — One remaining assignment, check its status first

- **090** — Accept the gearbox and fan reference experiments
  - owner: Independent engineering reviewer

**Round 36** — 6 assignments at this level, subject to individual checks

- **091** — Repair the numeric answer scorer
  - owner: AI evaluation engineer · **defects: F09**
- **092** — Expose immutable engineering evidence to the assistant
  - owner: Project data engineer
- **094** — Integrate an optional local model runtime
  - owner: Inference engineer
- **100** — Define measured manufacturing profiles
  - owner: Manufacturing engineer
- **124** — Build a parametric brake cooling duct
  - owner: CAD and fluid integration agent
- **127** — Build the civil instrument-mount fixture
  - owner: Civil aerospace CAD agent

**Round 37** — 7 assignments at this level, subject to individual checks

- **093** — Build a blind engineering evaluation set
  - owner: Evaluation data steward
- **096** — Translate requests into reviewable design requirements
  - owner: AI workflow engineer
- **102** — Evaluate geometric design-for-manufacture rules
  - owner: Manufacturing geometry engineer
- **104** — Export a dimensioned manufacturing drawing
  - owner: Drawing and exchange engineer
- **108** — Replay recorded machine telemetry against model predictions
  - owner: Digital twin engineer
- **110** — Present the virtual workshop at true scale on desktop and WebXR
  - owner: XR integration engineer
- **129** — Run and refine the bracket modal analysis
  - owner: Structural dynamics agent


---

## SET 12

*8 assignments in this set, 8 still to do.*

**Round 38** — 3 assignments at this level, subject to individual checks

- **095** — Retrieve evidence with source and revision filters
  - owner: Retrieval engineer
- **106** — Simulate a plate toolpath against stock and fixtures
  - owner: CAM verification engineer
- **114** — Calibrate a twin against a separate trace
  - owner: Digital twin validation engineer

**Round 39** — 2 assignments at this level, subject to individual checks

- **097** — Expose read-only engineering tools with typed results
  - owner: Tool integration engineer
- **098** — Choose the initial inference and retrieval configuration
  - owner: Model evaluation lead

**Round 40** — 2 assignments at this level, subject to individual checks

- **099** — Create revision-bound edit proposals
  - owner: Project command engineer
- **113** — Create an optional free-compute adaptation run
  - owner: ML systems engineer

**Round 41** — One remaining assignment, check its status first

- **101** — Commit and undo confirmed assistant edits
  - owner: Project transaction engineer


---

## SET 13

*10 assignments in this set, 10 still to do.*

**Round 42** — 3 assignments at this level, subject to individual checks

- **103** — Let the AI launch a real solver job
  - owner: Simulation integration engineer
- **112** — Connect DFM findings to revisioned engineering changes
  - owner: Manufacturing workflow engineer
- **138** — Handoff a machine project between two engineers
  - owner: Project interchange engineer

**Round 43** — 2 assignments at this level, subject to individual checks

- **105** — Recover incomplete assistant actions without stale results
  - owner: Reliability engineer
- **107** — Optimize a small gearbox design space with the real solver
  - owner: Optimization engineer

**Round 44** — 2 assignments at this level, subject to individual checks

- **109** — Compare Pareto alternatives under physical constraints
  - owner: Optimization engineer
- **111** — Generate and compare candidate machines from a brief
  - owner: Engineering AI lead

**Round 45** — 3 assignments at this level, subject to individual checks

- **115** — Promote a tuned adapter only when it beats the baseline
  - owner: Model release engineer
- **117** — Inspect a machine and its evidence in the workshop
  - owner: Spatial interaction engineer
- **118** — Profile the complete free local engineering loop
  - owner: Performance engineer


---

## SET 14

*8 assignments in this set, 8 still to do.*

**Round 46** — 4 assignments at this level, subject to individual checks

- **116** — Evaluate project-to-machine synthesis on unfamiliar briefs
  - owner: Independent AI reviewer · **defects: F09**
- **135** — Verify true-scale inspection on a VR headset
  - owner: XR engineer and headset operator
- **136** — Measure anchored AR placement and recovery
  - owner: Mobile AR engineer and device operator
- **139** — Measure interactive performance on a large project
  - owner: Performance engineer

**Round 47** — 3 assignments at this level, subject to individual checks

- **119** — Rebuild two AI-generated alternatives from independent evidence
  - owner: Engineering acceptance reviewer
- **141** — Prove the free offline install and optional packs
  - owner: Release engineer
- **142** — Run a supervised first-use workshop
  - owner: Product QA and engineering pilot

**Round 48** — One remaining assignment, check its status first

- **120** — Accept the requirement-to-verified-design workflow
  - owner: Release integrator and independent domain reviewer


---

## SET 15

*10 assignments in this set, 10 still to do.*

**Round 49** — 2 assignments at this level, subject to individual checks

- **121** — Build an editable suspension corner
  - owner: Vehicle mechanisms agent
- **122** — Lock reference measurements before tuning
  - owner: Validation data steward

**Round 50** — 4 assignments at this level, subject to individual checks

- **123** — Measure suspension motion against a second solver
  - owner: Kinematics reviewer
- **126** — Qualify the duct flow solver against measurements
  - owner: CFD validation agent
- **128** — Import a measured heating transient
  - owner: Thermal data agent
- **143** — Freeze the release notices and provenance manifest
  - owner: Distribution engineer

**Round 51** — 4 assignments at this level, subject to individual checks

- **125** — Expose a suspension load-transfer experiment
  - owner: Vehicle dynamics agent
- **130** — Replay the motor-fan digital twin
  - owner: Digital twin agent
- **131** — Solve a thermal transient for the civil instrument bracket
  - owner: Thermal analyst
- **146** — Rehearse recovery and release rollback
  - owner: Reliability engineer


---

## SET 16

*8 assignments in this set, 8 still to do.*

**Round 52** — 2 assignments at this level, subject to individual checks

- **132** — Compare suspension and duct design alternatives
  - owner: Vehicle dynamics engineer
- **133** — Correlate bracket modes with a physical reference
  - owner: Structural validation engineer

**Round 53** — 2 assignments at this level, subject to individual checks

- **140** — Score the AI on sealed cross-domain requests
  - owner: Independent AI evaluator
- **144** — Replay domain evidence on the packaged application
  - owner: Independent engineering reviewer

**Round 54** — 2 assignments at this level, subject to individual checks

- **145** — Close the mistakes register on the candidate
  - owner: Quality lead · **defects: F01, F02, F03, F04, F05, F06, F07, F08, F09, F10**
- **148** — Publish reproducible examples and the engineering coverage matrix
  - owner: Documentation engineer

**Round 55** — One remaining assignment, check its status first

- **147** — Run the unannounced machine design challenge
  - owner: Independent product acceptance lead

**Round 56** — One remaining assignment, check its status first

- **149** — Freeze and independently reproduce the release candidate
  - owner: Integration and release lead


---

## SET 17

*1 assignments in this set, 1 still to do.*

**Round 57** — One remaining assignment, check its status first

- **150** — Decide release and hand over the engineering workbench
  - owner: Release owner and independent engineering reviewer
