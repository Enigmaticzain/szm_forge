# Engineering review of the expanded work orders

This pass builds on the [earlier review](../QUALITY.md) at `534e4340d0a28c7eef06442cd15be605967133e0`. It qualifies planning instructions only. Annual dispatch remains disabled. No engineering result, access right, hardware capability, reviewer decision or completed assignment follows from this screening.

## What changed

The reviewed library pages retain the original work orders for comparison. Use the complete prompt for the operative case instructions. [The decision table](cases.csv) binds each case to a procedure and defines limits on comparison sources. It adds no assignments or dependency edges. [The compiler](../../../../scripts/annual_semantics.py) applies each decision to every stage and carries the corrected action into its B replay. The issued scope, title, role, proof target, negative control, inputs and ownership route stay intact.

A prior control refers to an earlier engineering question that the worker can replay on the receiving product. First inspect what already exists. Require evidence for the added behavior or qualification. Where a shared implementation is missing, stop the dependent claim and route the gap to its owner. Do not import an unreviewed branch. If even the new control is already covered, hold the ID for a reviewed replacement. Never count an unchanged rerun as implementation. The ten earlier explicit artifact dependencies remain separately enforced.

## Extent and limits

An AI review of the case inventory assigned 1,040 cases to 23 procedures using the intended operation and observable. It screened source matches, compared recurring engineering obligations across weeks and examined selected detailed premises, calculations and pairings. The older independent compact case and interaction reviews remain available. A deterministic pass checked all 10,980 expanded assignments and their rendered worker and integration instructions. The resulting counts describe planning coverage. Human engineering approval and individual specialist replay on actual incoming revisions remain open.

| Scope | Count | Evidence expected at execution |
|---|---:|---|
| Implementation and test stages | 9,360 | A demonstrated gap, shared product path and a stage-specific change or executable test |
| Independent phase-ten reviews | 1,040 | A withheld prediction or fresh counterexample from a reviewer outside the author group |
| Monthly roles | 48 | Identity, independent engineering replay, rights and installed acceptance against one candidate |
| Integration gates | 532 | Combined replay matrix, stage-specific failure challenge, receiving verification and closed repair path |
| Added comparisons outside the 14 lexical candidates | 73 | Earlier control and additional proof across all ten stages of the later case |
| Cases with a selected weekly pin | 258 | Inspect only the named operation and verify rights. The remaining 782 start with first principles, the product and its tests. |

The 73 distinctions cover repeated operations found by engineering review, including repetitions with unrelated wording. This does not establish that every possible equivalence has been found. The fixed stage structure can still overstate staffing needs. Treat the hours as estimates. Reuse common infrastructure and measure the remaining work on the issued revision before assigning credit. For example, W32-02 must change the stock constraint and recover both active and inactive optima after W14-09. W47-08 now shows the 7.24 N load left unsupported at the travel stop after W17-02. W38-09 must account for mixed-speed duty after W09-14. W49-02 keeps the mismatch check independent of W52-02, which repairs the nut and checks the installed drawing and BOM.

## Research and missing inputs

The [27 December update](../OPERATIONS.md) applies to issued prompts and integration checks. At `d5606278c` the current matrix has 405 partial proposals and 635 gaps. Ten comparisons still miss the required output. The repaired EXP-0273 reopens two advisory comparisons after the earlier failure on #224. This leaves 395 advisory selections, 645 cases without a usable selection and zero qualified cases. Use `current_research_workers` for current counts. The historical crosswalk remains visible in the static pages and audit for comparison.

The frozen [PR 158 crosswalk](../research/coverage.csv) reports 531 partial selections and 509 gaps. This pass sets aside **81 of the partial selections**, including the prior W37-11 exclusion. This leaves 450 advisory selections, 590 cases without a usable selection and zero automatic qualifications. The quarantine field gives the reason and replacement check. It concerns the mapped claim. It does not revoke a separately justified use of the same source for a narrower operation. Retain upstream identifiers as evidence of the mismatch. A library or experiment ID alone never satisfies a proof requirement.

For W37-11 the thermal analogy cannot establish rotational dynamics. Direct integration of 2 N·m on 0.5 kg·m² from rest gives 4 rad/s², 12 rad/s and 18 rad after 3 seconds. W37-12 has a separate linear-speed control. The joint example uses angular speeds throughout. For prior mean 12 and variance 3, increasing observation variance from 1 to 9 at observed speed 14 reduces the gain from 3/4 to 1/4 and the posterior from 13.5 to 12.5 rad/s. Combining metres per second with radians per second would need a radius and an explicit physical mapping.

A missing external comparison permits local work against independent synthetic controls. Missing rights, an unavailable required reference, absent candidate, unverified device, unresolved contract or missing predecessor blocks the corresponding claim. Record the smallest reproducer and resolve under the existing ID. Never convert an assumed reading, mock installation or cloud-only run into physical evidence. The 27 existing regression files are adjacent checks. Every task still needs its own application path, adverse replay and receiving revision evidence. Paths were checked locally. The product regression suites are future checks on the actual candidate.

## Independent reproduction

From the repository root run the following commands.

```sh
python3 -B scripts/plan.py --annual audit
python3 -B -m unittest scripts.test_annual_semantics
python3 -B scripts/plan.py --annual prompt 436.011
python3 -B scripts/plan.py --annual prompt 438B.001
python3 -B scripts/plan.py --annual prompt 599.004
python3 -B scripts/plan.py --annual verify
```

Audit reports source statuses in **worker assignments**. Divide those three counts by ten for case counts. The semantic tests check every issued and combined instruction, reviewed overrides, arithmetic examples, all comparison links and rejection of changed assumptions, missing prerequisites and a missing reuse distinction. Reevaluate the affected decisions before updating either review fingerprint if a premise, trial or applicability decision changes.
