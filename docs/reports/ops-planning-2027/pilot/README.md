# Offline drive rehearsal

**Three numerical exercises passed, one interrupted branch was recovered and zero annual assignments were accepted.** The sample connects mechanical interfaces, electrical conversion and transport speed. All three are first-stage cloud previews. They share an analytical reference and a useful interface test. This sample cannot estimate throughput for the full program.

[Evidence](evidence.json) records the frozen briefs, blocked and final returns, full local commit identities, measurements and environment. The original disposable Git repository used base `a94e9d870c76bdb2961a8abe8998721cd13d6fdf`, three branches and no remotes. The feature reconstruction workflow isolated each brief's proof and adverse control. Resource sharing kept writes in separate branches with a single integrator. All inputs are synthetic.

## Results

| Preview and implementation | Reference and observation | Adverse check |
| --- | --- | --- |
| Week 10 · [160.013](../../../../agent_plans/annual/library/160.md) · [gear train](gears.py) | External reductions of 3 and 4 at 1,200 rpm gave −400 and +100 rpm. Both errors were zero within 0.01 rpm. | Reversing the intermediate axis gave +400 locally and unchanged output. A disconnected shaft or unknown axis raised an error. |
| Week 22 · [283.003](../../../../agent_plans/annual/library/283.md) · [motor](motor.py) | At 50 rad/s, 10 V back EMF leaves 14 V across 1 Ω. Observed 14 A and 2.8 N·m, within 0.001 of each target. | Rejected rpm and 121 rad/s, drew 0 A at 120 rad/s. At stall with 2 Ω, observed 12 A and 2.4 N·m. |
| Week 43 · [497.002](../../../../agent_plans/annual/library/497.md) · [belt](belt.py) | Interpreted 0.2 m as pitch diameter. One turn per second gave 0.628318531 m/s, about 0.000000469 m/s below the rounded target, within 0.00001 m/s. | Readings of 0.60 and 0.65 m/s triggered the 0.01 m/s limit and cleared at 0.03 m/s. Equality cleared and the next float above the threshold triggered at rest. |

The integrator merged the three actual local branches into `e0c056fc1e218a5a5f667ffb57f684ffd0347ebf` and checked ancestry and unchanged files. Seven unit tests passed. The [combined test](combined.py) converted motor speed to rpm and applied a 12-fold reduction. At 50 rad/s and a 0.1 m output radius, the expected speed was 5/12 m/s. Observed output was 39.788735773 rpm and 0.416666667 m/s. Belt power agreed with 336 W electrical input less 196 W copper loss within 1e-9 W. Speed tolerance was 1e-9 m/s. These tight bounds check floating-point arithmetic under ideal assumptions. A simulated reading of 0.410 m/s tripped the 0.001 m/s limit.

## Measured effort

Each duration is one local elapsed observation. Times below exclude queueing and approval. The original author left gear and motor code without implementation timers. Their durations remain unknown. The fixture commits added 35 lines for gears, 32 for the interrupted motor and 40 for the belt, including tests. The replacement added nine motor lines. These counts describe the scale of work.

| Activity | Seconds | Measurement boundary |
| --- | ---: | --- |
| New belt implementation | 15.594 | Before branch creation and missing-module baseline through committed proof and challenge. Excludes prior orientation, report and integration. |
| Motor recovery by a separate agent | 34.618 | Replacement's reported elapsed time from reading through final verification, including repair, additional test and report. Excludes the interruption gap. |
| Local integration | 1.389 | Clean-tree and remote checks, three branch report and source checks, merges, unit and combined tests, ancestry and final clean-tree check. Excludes test authoring and report preparation. |
| Git merges within integration | 0.087 | Three explicit merge commits, already included above. No conflicts. |

The belt author also integrated the fixtures and replayed the inherited gear code. The replacement worked independently of the first motor author. The fixtures use canonical numeric inputs, parallel shaft axes represented by signs and an ideal rigid drive. They omit uncertainty, losses beyond winding resistance and physical measurements. The full application, prerequisites, actual device, packaging, independent approval and parallel production execution were outside this rehearsal. The nominal hours on the previews remain uncalibrated.

## Recovery and report quality

The initial author deliberately omitted the motor speed-unit guard. A fresh replacement agent received the disposable repository and [handoff](handoff.md) without earlier chat. It reproduced the passing proof and the failed rpm challenge (`ValueError not raised`, exit 1), restored the guard and added the independent stall calculation. The same branch retained the blocked return at `40658f3`, the instructions at `daa1baf`, tested code at `2d72863` and the updated report at `0de4610`. Only the return changed after the tested commit. One of one no-history recoveries succeeded.

All three final reports passed the repository's [return checker](../../../../scripts/returns.py) on their own heads. All eight listed commands passed on replay, including the motor suite that repeats its three tests. All six proof and challenge observations matched recorded output exactly. Each report included limitations, a next owner, resume command and rollback. The blocked report preserved its failed check. Reusing the motor report as proof of the merged revision was rejected. The checker validates the structure and revision of these local `ops-` reports. Their `ready` state carries no engineering sign-off. A separate reviewer still needs an issued product, relevant devices and normal application tests.

## Repeat offline

From the Forge root with Git and Python 3.12, run

```sh
python3 -B docs/reports/ops-planning-2027/pilot/rehearse.py
```

[Replay](rehearse.py) checks the preview proof and challenge against the current library. It recreates all 13 original commits in temporary storage, using recorded Git timestamps solely for identity. It requires identical SHA values, replays the expected failure and recorded fixes, then tests the combined revision and rejects stale evidence. The printed replay time measures a new local run. It cannot recreate the agent's effort. If the checker changes, retain the source revision in local Git history so the historical bytes can be verified.

A clean file export passed the replay. Changing the motor EMF equation by 1% in a second run stopped replay at the first mismatched commit. To run a new blind recovery, use

```sh
python3 -B docs/reports/ops-planning-2027/pilot/rehearse.py --interrupt
```

Give only the final printed directory to a fresh agent and ask it to read `HANDOFF.md`. This leaves a local repository at the original interruption with no solution branch. Keep the new result separate from this recorded run. Discard the disposable copy after review.
