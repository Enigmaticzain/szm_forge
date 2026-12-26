---
name: szm-research-replay
description: Resolve SZM Forge research IDs, verify technology pins, and replay isolated engineering comparisons before recommending adoption.
---

# Replay an engineering reference

Use a reviewed research commit. Keep project data, solver contracts, architecture files and the plan read-only.

1. From the repository root, run `python3 -B docs/engineering/research/catalog.py`. Find the ID in `records` in [the manifest](../../../docs/engineering/research/manifest.json). Resolve the assignment through `assignments`. Record the research commit, stable ID, evidence key and dataset. A missing reference is pending.
2. Read the named upstream symbol and its terms at the pinned revision. Compare `git hash-object PATH` on the unmodified file with `source.git_blob`. Record differences between reference code, installed bindings and native binaries. Review data, component files, libraries and weights separately. Keep unclear rights link-only.
3. Write down the physical invariant, units, frame, input domain, independent expectation, numerical tolerance and one case that must fail. Follow the [isolated replay](../../../docs/engineering/research/README.md). Use the recorded versions and check the actual result under the evidence key. Keep negative results. A zero-test run or a missing dependency leaves the check open.
4. Vary one input in a copy of the synthetic fixture. Examples include moving the reference origin, separating sensor segments and reusing a training serial in the holdout. Check that the result changes for the stated physical reason or that the input is rejected.
5. Inspect the architecture owner's pinned manifest if available. Compare the required types, units, coordinate conventions, ownership and invalidation rules. Document mismatches in research evidence and leave proposed boundaries advisory. Defer contract changes to that owner.
6. Return the source pin, ID, measured difference, scope, limits, rights, reviewer and replay command. The planner chooses an implementation. A release decision requires separate review.

For a new reference, allocate an unused ID and keep old IDs stable. Add metadata, an owned control, a counterexample and a test. Avoid duplicating supplier files or another agent's plan. Run the catalog checks again and export only from committed research.
