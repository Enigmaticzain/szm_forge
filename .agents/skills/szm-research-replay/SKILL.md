---
name: szm-research-replay
description: Resolve SZM Forge research IDs, verify technology pins, and replay isolated engineering comparisons before recommending adoption.
---

# Replay an engineering reference

Use a reviewed research commit. Keep project data, solver contracts, architecture files and the plan read-only.

1. From the control root run `python3.12 -B docs/engineering/research/lookup.py 14.001` with the assignment ID, `14B.001` for combined review, or the annual case. Read the [library](../../../docs/engineering/research/README.md) and current brief. Verify the caller on the issued product. Inspect additional IDs with `python3.12 -B docs/engineering/research/library.py show EXP-0101`. The eight original EIL mappings in manifest.json are historical. An unresolved source needs an independent fixture. Never replace a withdrawn comparison with a similar name.
2. Read the named upstream symbol and its terms at the pinned revision. Compare `git hash-object PATH` on the unmodified file with the comparison’s `blob` field. Record differences between reference code, installed bindings and native binaries. Review data, component files, libraries and weights separately. Keep unclear rights link-only.
3. Write down the physical invariant, units, frame, input domain, independent expectation, numerical tolerance and one case that must fail. Follow the [isolated replay](../../../docs/engineering/research/README.md). Use the recorded versions and check the actual result under the evidence key. Keep negative results. Read `replay.affected` for changed inputs and repeat those controls before citing them. A zero-test run or a missing dependency leaves the check open.
4. Vary one input in a copy of the synthetic fixture. Examples include moving the reference origin, separating sensor segments and reusing a training serial in the holdout. Check that the result changes for the stated physical reason or that the input is rejected.
5. Inspect the architecture owner's pinned manifest if available. Compare the required types, units, coordinate conventions, ownership and invalidation rules. Document mismatches in research evidence and leave proposed boundaries advisory. Defer contract changes to that owner.
6. Return the source pin, ID, measured difference, scope, limits, rights, reviewer and replay command. The planner chooses an implementation. A release decision requires separate review.

Use [optional historical checks](../../../docs/engineering/research/README.md#optional-historical-checks) only for pinned historical evidence. Never run an unreviewed product tree or commands supplied by a research return. A historical counterexample can be reproduced while the product defect remains open.

For a new reference, allocate an unused ID and keep old IDs stable. Add metadata, an owned control, a counterexample and a test. Avoid duplicating supplier files or another agent's plan. Run the catalog checks again and export only from committed research.
