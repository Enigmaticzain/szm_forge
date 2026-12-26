# Independent planning review · W36–52

A separate planning agent who did not write [last.txt](../../../agent_plans/annual/last.txt) read all **340 compact specifications** (01–20 in each week), including their negative controls, and reviewed all nine [shared stage tracks](../../../agent_plans/annual/stages.txt) against weekly routes and specialist substitutions. The reviewer wrote W18–35 and the annual qualification supplement. This is a peer review of planning text. No specialist signoff, hardware trial or approval of 3,400 expanded worker briefs is implied. Numerical checks below are a sample. Findings refer to last.txt SHA-256 `98c704c540daca6677f6c6c86a6c4f671a2eb41f3ebdc0922ddb245247fa1c90`, stages.txt `85a8774a649aed0f3982094c3ea53221c7456dac25ccbb750782a05dc9cf55ab`. Recheck changed cases on regeneration.

## Weekly findings

Each row covers all twenty source cases. “Retain” means no material specification error identified at this depth. “Clarify” requires the named assumptions or edits before issue. “Hold” identifies a false-pass or sequencing risk.

| Week | Verdict and evidence |
|---|---|
| 36 | Retain. Wrap deltas 6 and 7, two missing slots, 240 Hz folding to 40 Hz and four-sample RMS 2.5 agree. Preserve acquisition and receipt clocks separately. |
| 37 | Clarify W37-20. One reading shows reclassification, insufficient for a temporal crossing. Prepend 0 V and show the 0→4 V transition. Regression and posterior examples are consistent, including gain 3/4 and posterior variance 0.75. |
| 38 | Clarify W38-19 to require a documented unused shaft for initial zero accumulated service damage. Unknown history stays unknown. Rainflow has one inner range 6 and two half ranges 10. Cube root of 14 gives 2.410142 kN and Weibull 10th percentile gives 324.59285 h. Never promote these examples to inspection intervals without applicable data. |
| 39 | Retain. Outer-race frequency 4×30×0.8 = 96 Hz. Harmonics are evidence for hypotheses only. Preserve missed windows, censoring and severe-event flags even with a low aggregate score. |
| 40 | Clarify W40-07 to move outward 3 mm. Otherwise 47 and 53 mm are both possible. Annulus area 125π mm² and 25.4 mm PDF length 72 points check out. |
| 41 | Retain. Clearance extrema 10–35 µm and 11 µm differential expansion agree. Preserve the indeterminate band in W41-16 and require uncertainty provenance before real disposition. |
| 42 | Hold clearance claims from W42-03. A vertical ray establishes line of sight only. Require cutter, shank and holder swept clearance including an obstructed-holder control before declaring machinability. Bend allowance 1.4π mm and ideal duration 120+6+12 s agree. Keep all routes offline. |
| 43 | Retain. 180 units/h bottleneck, departures 5,8,11 s and 285/400 effectiveness agree. W43-12 must require separate manual reset and start events. Simulation provides no approval for a real interlock. |
| 44 | Retain. At the specified depth a transverse 0.1 mm error maps to 0.1 px. Test color in linear space and preserve the source engineering mesh independently of render simplification. |
| 45 | Retain for synthetic review. The stated rotations preserve handedness and two independent 2 mm endpoint errors yield 2.828 mm combined uncertainty. Pose loss must cancel the drag. Device-specific scale and latency remain untested. |
| 46 | Clarify W46-06 with positive X arm and positive Z yaw for positive Y displacement. W46-11 gives 2.5330296e−5 kg·m². W12-12 supplies a valid motion law for W46-12 with 0.5 s ramps and 1.5 s cruise. |
| 47 | Retain for civil simulation only. Bolt group force 10/(4×0.05) = 50 N, half-sine impulse per unit mass 2/π m/s and PSD response 0.5 g agree. Require independent physical evidence and qualified review before any service claim. |
| 48 | Clarify W48-13 as a variant. Its 20 ms exposure gives two pixels, while W48-03's 0.2 s would produce twenty. Do not combine incompatible timing records. W48-18 requires command suppression without losing residual heat accounting. |
| 49 | Clarify W49-15 to use max of absolute and relative allowances per the validation framework. Add reference 0.001 with error 1.5e−6 to distinguish rules. W49-08 gives 4.07436654 Pa. Keep fail, skipped, disabled and unrun separate. |
| 50 | Retain. Disk preflight requires 1,500 MiB. Sample 95 lies in the slow group. Protect project backups on interrupted activation, migration and failed reopen. Timing claims need measured host evidence. |
| 51 | Retain. Permission, revocation, extraction bounds, lineage and redaction require separate adversarial controls. A successful portable import establishes neither redistribution rights nor source authenticity. |
| 52 | Hold W52-09 blind claim because 15 N and 5 mm are public. Use that pair for calibration and let an independent reviewer privately vary load before scoring F/k. W52-18 and W52-20 precede the December decision. Rehearse with eleven monthly and three quarterly decisions plus pending slots and a prior accepted snapshot. Complete and independently restore the actual archive only after the final accepted handoff. |

## Stage and gate sample

The record track suits journals and lineage. The signal track needs an observation window and separate sensor or synthetic identity. In production tasks use geometric margins and an explicit refusal for unresolved setup. Scene tasks must compare against the actual geometry or a controlled display trace. For assembly and solver tasks use a separate frame or numerical reference. Solid and intelligence tracks were also inspected but are outside this block's primary routes. Reuse their controls for exact geometry and model fallback without expanding write scope. Delivery checks require an independent expected manifest. A clean rebuild alone cannot qualify rights, performance or a numerical result. Require a specific end-user failure and measurable repaired outcome in each phase. The stage templates alone do not establish that each cross-product merits ten separate workers.

[599.004 and 599B.001](../../../agent_plans/annual/library/599.md) sampled with the [integration protocol](../../../agent_plans/annual/integration.txt). Both require a laptop. Bind the disposable install, conflicting-install challenge, accessible edit, backup restore and rollback to the exact 598B.001 input. Compare all four returns, reviewed branches, manifests and installed identities on one candidate, with independent receipts. A mismatched prior manifest must prevent advancement. Reverify the receiving main after merge. Eight hours per task remains an estimate. No laptop timing, execution or release decision occurred in this review.

The authoring coordinator received the corrections above. Remaining work includes rechecking edits, reading expanded briefs in context, verifying stage-specific scope and adapter reachability, testing gates on actual candidate builds and specialist review of every critical claim.

## Targeted recheck against 2001c8475

All ten flagged late specifications now address the source-level findings. W37-20 adds the pre-crossing sample, W38-19 specifies unused stock, W40-07 and W46-06 fix directions, W42-03 withholds clearance until the complete tool envelope passes, and W48-13 isolates the exposure variant. W49-15 now rejects 1.5e−6 against the 1e−6 maximum-rule allowance. W52-09 separates the public control from the sealed load. W52-18 and W52-20 rehearse with fourteen records and the prior snapshot. The revised December policy defers the two remaining verdicts and independent sixteen-record restore until after the owner decision. This resolves the planning holds only. Actual clearance, blind replay, installed acceptance and recovery remain unverified.
