# 5.002 implementation handoff — unreviewed

This is implementation evidence for a **candidate**, not an acceptance record. The acceptance status must remain with the release owner/reviewer.

## Source revisions

- Working branch: `arena/1d26c06b-szm-forge`
- Checked-out baseline: `2bb0fecd9decb22cb71b92cb85730fd5831b569f`
- Approved product reference named by the task: `86967f4b900bfefca1635a841a4810d6dd13e23f`
- CadQuery comparison source inspected: `037c089c891b346ef7522dafad7cbea5d933f960`
- FreeCAD fixed-joint source inspected in the approved product tree: `codes/code 7/src/Mod/Assembly/CommandCreateJoint.py` at `86967f4b900bfefca1635a841a4810d6dd13e23f`

The work is an uncommitted patch on the active branch; no unrelated PR #19 changes were copied into it.

## Candidate behavior

- UI preview accepts two simple, unbent, millimetre-valued plates with a unique 6 mm thickness axis. It declares a placement tolerance of **0.05 mm**, assumes centered Ø9 mm clearance ports, and computes the moving plate pose while leaving the selected base at its authored pose.
- The preview reports signed face gap and hole-center offset before/after, 5 constraint rows / ideal rank 5, and 6 → 1 relative DOF (one spin about the bolt axis remains). The supported stack is a right-hand M8×1.25, 22 mm bolt, a 16/8.4/1.6 mm washer, and a 13 mm AF × 6.5 mm nut; at nominal 6 mm plates the bolt leaves 1.90 mm past the nut, and Ø9 mm holes give 1 mm diametral clearance. It rejects a wrong-handed nut, a too-short bolt, inconsistent directed axes, invalid/missing endpoints, edge-intersecting holes, unsupported units, and unverified custom/bent plate datums before commit.
- A committed joint is written as one `bodyJoints` update and records stable IDs for the two plate occurrences plus bolt, washer, and nut. The hardware has symbolic built-in part IDs and procedural viewport meshes (not loaded catalog CAD documents). Its occurrence-local port frames reference the owning occurrence IDs. Undo removes only the latest supported two-plate mate; removing it also removes the derived preview pose so the moving plate returns to its authored position.
- The project codec validates dangling endpoints and committed two-plate records before save/encode and restore/decode. Failed invalid saves/restores leave the previous valid storage snapshot untouched. Historical v1 files that omit empty collections are normalized, and the optional `lengthUnit` part tag round-trips.
- Native code supplies a reusable `TwoPlateBoltMate` with five independent rows. The command builder checks directed local port axes, rejects non-orthogonal reference frames, and retains the complete input port frames in the returned command. `AttachmentManager` rejects invalid bolt placements before mutation, normalizes the surface normal, and applies the signed offset once. `AssemblyGraph` now attaches an instance to the caller-visible graph only after the subtree and references validate.

## Fixtures

Portable v1 fixtures are in `handoff/5.002/fixtures/`:

- `two_plate_valid.v1.json`
- `two_plate_incompatible_wrong_hand.v1.json`
- `two_plate_incompatible_direction.v1.json`
- `two_plate_incompatible_missing_part.v1.json`

The UI test opens each fixture; the three incompatible fixtures must fail with a recoverable diagnostic. The missing-part diagnostic names both the joint and `plate-B`.

## Verification performed

From `new ui/`:

```sh
npx tsc --noEmit
npm test
npm run build
```

Results: type-check passed; **24 Vitest files / 154 tests passed**; production build passed. Non-fatal existing toolchain warnings remain for `/grid-pattern.svg`, externalized `path`/`crypto` from `occt-import-js`, multiple Three.js copies in Vitest, and jsdom canvas `getContext()` stubs.

From the repository root:

```sh
g++ -std=c++20 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  -I codes/entt-main/single_include -fsyntax-only tests/main_test.cpp

g++ -std=c++20 -Wall -Wextra -Werror -I src \
  -I 'codes/code 4/examples/ThirdPartyLibs' -x c++ -fsyntax-only - <<'CPP'
#include "Assembly/Mates.hpp"
int main() { return 0; }
CPP

g++ -std=c++20 -Wall -Wextra -Werror -Wno-unused-parameter -I src \
  -I 'codes/code 4/examples/ThirdPartyLibs' -fsyntax-only src/Assembly/AttachmentManager.cpp
```

All three syntax checks passed. The small, reproducible probe sources live in `handoff/5.002/probes/`; run them from the repository root:

```sh
g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  handoff/5.002/probes/two_plate_mate_probe.cpp src/Assembly/KinematicSolver.cpp \
  -o /tmp/two_plate_mate_probe && /tmp/two_plate_mate_probe

g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  handoff/5.002/probes/attachment_manager_probe.cpp src/Assembly/AttachmentManager.cpp \
  -o /tmp/attachment_manager_probe && /tmp/attachment_manager_probe

g++ -std=c++20 -O0 -I src handoff/5.002/probes/assembly_graph_atomicity_probe.cpp \
  src/Assembly/AssemblyGraph.cpp src/Data/SceneGraph.cpp \
  -o /tmp/assembly_graph_atomicity_probe && /tmp/assembly_graph_atomicity_probe

g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  handoff/5.002/probes/concentric_rank_probe.cpp -o /tmp/concentric_rank_probe \
  && /tmp/concentric_rank_probe

g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  handoff/5.002/probes/two_plate_port_frame_probe.cpp -o /tmp/two_plate_port_frame_probe \
  && /tmp/two_plate_port_frame_probe
```

Outputs: `TwoPlateBoltMate` + `KinematicSolver` reports `solved=1 dof=1 residual=0 translation=0 0 0.006` (metres; B settles to 6 mm separation). `AttachmentManager` reports `bolts=1 worldZ=5` from a sampled surface at z=3 with a +2 mm offset; invalid pattern did not partially place bolts. `AssemblyGraph` reports a missing-part exception and `root_children=0` (the pre-fix reproduction reported `root_children=1`). The aligned legacy `ConcentricMate` Jacobian has rank 4 and singular values `1 1 1 1`. Port-frame validation accepts the default orthogonal Z/X frame, then rejects a parallel reference with `E_MATE_PORT_REFERENCE`.

The UI placement test starts B at `(12, 20, -8) mm` relative to grounded A, with `(100, 6, 60) mm` plates. It reports a 14 mm face gap and `sqrt(12² + 8²) = 14.422205 mm` in-plane offset before preview, then 0 mm / 0 mm after; reverse-axis and save/reopen identity checks pass.

## Comparison mapping and limits

The pinned CadQuery `Assembly.solve` and FreeCAD fixed-joint implementations were inspected as references. The Forge mapping keeps the base occurrence fixed at its authored transform and expresses the mating faces and clearance-hole axes as occurrence-local ports; the moving occurrence receives the candidate transform. The native solver has a five-row revolute-like constraint set. **No independent numerical differential run against CadQuery or end-to-end FreeCAD execution was performed.**

Important limits for review:

1. The UI currently synthesizes centered Ø9 mm holes in the viewport for simple plates; it does not verify authored CAD hole geometry or consume accepted 3.001 datum references. Do not treat this as a measured/feature-history hole.
2. It does not support bent/custom plates, rotated occurrences, or metre-valued plate records; those are rejected rather than guessed.
3. The browser preview computes the pose with the supported simple-plate formula. The C++ solver probe is separate; no built bridge currently runs `TwoPlateBoltMate` from the React commit path.
4. The dedicated undo removes the latest two-plate mate but is not a general editor undo/redo history.
5. The active branch baseline does not contain the approved reference tree's optional `partContract` and persisted constrained-sketch model. This patch preserves the collection migration and `lengthUnit` behavior relevant here, but does not port those other data models; review branch/product-baseline alignment before claiming cross-workspace preservation.
6. CMake/CTest were unavailable in this environment, so the full C++ integration executable was not built or run. `tests/main_test.cpp` passed syntax checking, and the focused compiled probes above passed.
7. Accepted evidence for 3.001 and 4.001 was not found, and no independent reviewer has accepted this patch. Those remain release-owner/reviewer actions.

## Resource notes

The `new ui` dependencies were installed with `npm ci --no-audit --no-fund` while skipping browser downloads (264 packages). The production single-file bundle is approximately 12.43 MB before gzip. No large generated datasets or build outputs are included in this handoff; it contains four small JSON fixtures, five small probe sources and this report.
