---
name: fork-and-reorder
description: Check that a project fork keeps its frozen parent and that plate edits preserve feature identity across reordering.
---

# SKL-0019 · Trace a plate through a fork

Use the reviewed isolated interpreter P from the research guide, with a disposable DocumentStore. Keep the parent's bytes outside the live store. Record project keys, revision, feature IDs, authored pitch in mm and ordered feature IDs. Inspect the R2 candidate sources SRC-1231 through SRC-1233 before considering a dependency.

```sh
for id in EXP-0311 EXP-0312 EXP-0313; do
  "$P" -B -m docs.engineering.research.trials.revalidate "$id" || exit 1
done
```

1. Fork a 6 mm plate at R7. Change only the live parent to 12 mm at R8. Require a new child key, a durable link in the temporary fixture and 6 mm when resolving the archived parent. A self link or missing R7 must fail before any write.
2. Move hole-7 from first to last. Independently decrease tap-2 pitch from 1.25 to 1 mm. Expect one move, one signed change of −0.25 mm and identical ID sets. Stop if two moves explain the same permutation. Ask for the ordered operation record instead of pairing names.
3. After undoing B then A, append C under root. Expect four retained nodes and two root branches. Reject redo of B from C. Reach B again through A and reselect C.

Save the input order, immutable snapshot, comparison output and denied transition. The in-memory branch check gives no crash recovery assurance. Before product use repeat after process restart and a failed publication. Never rewrite an older archive to obtain parity.
