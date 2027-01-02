# What an engineer should be able to show

[2027 plan](../../../agent_plans/annual/guide.md) · [Calendar](../../../agent_plans/annual/calendar.md) · [Evidence guide](RESULTS.md)

Each row is a short walkthrough of three cases in a planned week. Read W01 with 04 as W01-04. Run `python3 -B scripts/plan.py --annual demo W01` to see the exact inputs, expected results, rejection tests, implementation leads and gate IDs. Use `--annual demo M01` for the full month. These are planning previews. Use the protected operator for eligibility.

Begin with the user question. Show the change in the running application, then reopen the saved project and try the adverse input. For a background operation, show its effect in an actual consuming view or exported result. Capture the observed value or state and the identity of the tested build. A screenshot by itself cannot establish a measurement.

These are separate controls on the same candidate. Reset the fixture between cases. Never pass one case's values to the next unless the plan explicitly defines the connection. Keep the full 20-case review, hidden controls and hardware holds. Present only the stages already observed. If a step fails, identify the responsible ID and last valid revision. Report a missing capability as a gap.

| Week | Cases in display order | Decision for the engineer |
|---|---|---|
| W01 | 04 → 10 → 16 | Can two editors change the plate in different units without losing a draft or saving half a transaction? |
| W02 | 03 → 13 → 20 | Which fastener changed, why did motion stop, and does the parts list identify the odd bolt? |
| W03 | 07 → 19 → 04 | How much mass does the substitution remove, which results expire, and what can travel with the project? |
| W04 | 07 → 14 → 16 | After a failed upgrade, which edits survive, what was discarded, and which executable opens the restored plate? |
| W05 | 13 → 19 → 20 | Which two constraints conflict, and can the designer repair them without flipping the sketch? |
| W06 | 04 → 14 → 18 | Can the machinist check the annulus, eight distinct hole positions and shoulder depth from the solid? |
| W07 | 02 → 08 → 19 | Did the probe follow the intended face and can a failed pocket leave the other body usable? |
| W08 | 01 → 03 → 17 | Can a second reader recover solid volume, drawing scale and both dimension limits? |
| W09 | 08 → 12 → 20 | Can the bearing seat tolerate the specified fit and growth, and what blocks removal? |
| W10 | 01 → 13 → 14 | Does the gear layout give the intended output direction and speed, and where is power lost? |
| W11 | 12 → 14 → 16 | Is motion genuinely blocked, merely touching, or overconstrained? |
| W12 | 02 → 07 → 17 | Which arm configuration loses a degree of freedom and where does the path first collide? |
| W13 | 02 → 11 → 19 | Can a reviewer reconstruct ratio selection, account for losses and verify a complete output turn? |
| W14 | 13 → 15 → 19 | Does refinement preserve orientation and area, and what supports the reported convergence limit? |
| W15 | 04 → 06 → 20 | Which bracket response agrees with beam theory and which peak must be excluded from the margin? |
| W16 | 03 → 09 → 20 | Which material alternatives survive screening and what limits the damage estimate? |
| W17 | 01 → 07 → 20 | Does the mount isolate at the target point, and which evidence is simulated? |
| W18 | 07 → 09 → 13 | Where do the pump and system curves meet, and what warning qualifies the force estimate? |
| W19 | 01 → 16 → 20 | Where does the heat go and how long does the hot region persist? |
| W20 | 06 → 18 → 20 | Which fan operating point is suspect even when average exit flow looks acceptable? |
| W21 | 06 → 17 → 20 | How much cooling is lost to fouling and how much heat remains unexplained over the cycle? |
| W22 | 03 → 14 → 15 | What reaches the axle after gearing and which losses explain the difference? |
| W23 | 05 → 16 → 18 | Does a retry count transferred energy twice, and which interface exceeds the error budget? |
| W24 | 02 → 08 → 19 | Can a rejected step or a restart hide the first impact? |
| W25 | 12 → 15 → 17 | Is the smaller model accurate enough to keep, even if its energy test passes? |
| W26 | 12 → 19 → 20 | Do battery, drivetrain and replay totals reconcile to the same saved inputs? |
| W27 | 11 → 12 → 19 | Can the assistant show conflicting citations, exclude stale stress and withhold unsupported life advice? |
| W28 | 06 → 07 → 08 | Can a reviewer preview an edit, approve only that revision and retry without duplicating a part? |
| W29 | 02 → 05 → 19 | Did the language input preserve inch dimensions and hole intent in measurable CAD? |
| W30 | 04 → 13 → 16 | Could a model with a high aggregate score still fail a critical action or leak evaluation data? |
| W31 | 03 → 16 → 19 | Does the local run fit its memory budget and resume only with a compatible checkpoint? |
| W32 | 06 → 19 → 20 | Which feasible candidate survives an independent rerun and what changes in the saved design? |
| W33 | 03 → 11 → 20 | Which source dominates uncertainty and where does the evidence stop supporting a probability? |
| W34 | 08 → 10 → 20 | Which input or residual forces a reference solve, and what happens if that solve is unavailable? |
| W35 | 08 → 09 → 20 | Can clearance pass while a withheld suspension response still fails? |
| W36 | 06 → 09 → 18 | Can replay distinguish a late packet from a missing sample without injecting a zero? |
| W37 | 11 → 12 → 19 | Can the twin distinguish prediction from measurement and recover the ordered state after divergence? |
| W38 | 04 → 07 → 13 | Which loading cycles drive the projected remaining duty and what assumptions limit that estimate? |
| W39 | 01 → 07 → 11 | Which signal raised the alarm, when did it clear and what sets the inspection interval? |
| W40 | 08 → 17 → 19 | After the bore moves, do the leader, revision cloud and exported page agree? |
| W41 | 02 → 16 → 20 | When does measurement uncertainty turn a nominal pass into an indeterminate result? |
| W42 | 03 → 18 → 20 | Does the cheaper process still clear the holder and respect the inspection stop? |
| W43 | 08 → 09 → 20 | Can the operator see the jam form and resume the same event sequence without overlapping packages? |
| W44 | 01 → 12 → 18 | Can the user pick the correct occurrence and restore the view without exposing suppressed parts? |
| W45 | 02 → 06 → 15 | Is the scale correct and is an edit cancelled when tracking is lost during clearance inspection? |
| W46 | 05 → 17 → 20 | How much reverse travel is lost and which error dominates the failed precision budget? |
| W47 | 09 → 10 → 19 | Which mount calculations support the illustrative margin and what remains outside its scope? |
| W48 | 09 → 12 → 20 | Does fouling trigger the alarm and does the optical model consume thermal drift exactly once? |
| W49 | 02 → 15 → 20 | Can a stale nut or a near-zero numerical error disappear inside a green summary? |
| W50 | 04 → 12 → 19 | Can a clean offline install reopen the plate and return to the original version after a failed smoke test? |
| W51 | 06 → 14 → 19 | Which restricted resources were substituted and can the receiver locate a damaged part offline? |
| W52 | 09 → 14 → 20 | Can a new operator reproduce a blind check and find the first unresolved release decision? |

## First walkthrough

On an issued baseline, show the original expressions 1/2 in and 12.7 mm alongside the same normalized length. Reject pressure in the length field. In the atomic edit fixture, resize a hole and change the bolt together. Remove the bolt family and check that the old hole survives. Finally, start two writers from revision 13. Reopen the one saved revision 14 and recover the other draft. A second reviewer should be able to identify the surviving edit and the refused write from the evidence alone.

The table supplies the display order for the planner. Change a row only after checking all three underlying fixtures and the annual tests. No case IDs, issue order or implementation scopes are defined here.
