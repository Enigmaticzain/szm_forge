# 5.002 candidate review — not accepted

This report records candidate and comparison evidence only. It is **not** an acceptance record, and no acceptance state has been changed.

## Revisions and state

- Active work branch: `arena/1d26c06b-szm-forge`
- Product baseline for the existing candidate: `2bb0fecd9decb22cb71b92cb85730fd5831b569f`
- Earlier implementation candidate: `a2c23509050f916f3a85850996aaecdc5d32c148` (pushed to `origin/arena/1d26c06b-szm-forge`)
- Follow-up evidence/layout commit exercised: `7de9de0956bf9d222923ca1d9a00532c4a0a603f`
- Approved product reference inspected: `86967f4b900bfefca1635a841a4810d6dd13e23f`
- Set 2 comparison product: `999b7a9db195b078de492828cf5419fbb72f895f`
- Current control review commit: `1210168c92e41c690a2d3568bb72335bcbf074e5`
- PR #39 head tested in a detached reference worktree: `45d3082f1464d7022eca22586be49a957657e97e`
- PR #19 head compared: `94dedc1a7d486eb9f59e5480f6d33af0b23b2753`
- PR #73 (3.001) head inspected: `cdae3ab3acc5b3222dca15a586f67d209bf77c14`

The current control review directs the 5.002 integrator to resolve F21 on the existing return and reconcile the four conflicting UI files without losing occurrence, unit, or sketch data. The associated report and test fixtures now live under the existing `docs/reports` and `new ui/tests/fixtures` trees; reproducible native probes are under `tests/assembly/5.002/probes`.

## Existing candidate behavior

- The browser preview accepts two simple, unbent, millimetre-valued plates with a unique 6 mm thickness axis. It uses a declared **0.05 mm** placement tolerance and assumes centered Ø9 mm clearance openings. The selected base remains at its authored position; the moving plate gets a preview pose. The UI reports face gap and hole-center offset before/after, five constraint rows / ideal rank five, and 6 → 1 relative DOF.
- The displayed stack uses a fixed right-hand M8×1.25×22 mm bolt, a 16/8.4/1.6 mm washer, and a 13 mm AF × 6.5 mm nut. At two 6 mm plates the bolt has 1.90 mm nominal projection past the nut; Ø9 versus Ø8 mm gives 1 mm diametral clearance. The candidate rejects wrong-handed nuts, short bolts, inconsistent directions, invalid/missing endpoints, edge-intersecting openings, unsupported units, and custom/bent plate geometry without a validated datum.
- The joint is recorded as one `bodyJoints` update with stable IDs for the two plate occurrences plus bolt, washer, and nut. Occurrence-local port frames are retained. Hardware viewport meshes and IDs are procedural/symbolic, not resolved catalog CAD parts. The dedicated undo removes only the latest supported two-plate joint.
- Project persistence validates dangling endpoints and committed candidate joint records before save/restore. Invalid saves do not replace the last good snapshot. The v1 codec preserves explicit `lengthUnit` values and normalizes omitted historical collections.
- The current branch's native path includes `TwoPlateBoltMate`, `AttachmentManager` validation, mate-port reference-axis checks, and atomic assembly-graph insertion. The solver and attachment probes remain separate from the React preview path; they do not prove UI-to-native solver integration.

## PR #39 compared with PR #19

PR #39's two-plate layer is built on the 03B port/joint APIs from PR #19: part-local `Ports`, compatibility checks, `Snap`, `PortMates`, `Joints`, and `PlacementHistory`. Its `TwoPlateJoint.cpp` calls those APIs to create face/hole ports, diagnose a five-row revolute mate, validate the bolt/clearance-hole pairing, and commit/save/reopen a `JointDoc`. The #39 03B regression test replaces the #19 catalogue lookup with an inline bearing fixture; #39 does not need the unrelated catalogue/BOM/kinematics/gearbox payload from #19 for this joint slice. I did not copy those unrelated #19 changes into the active branch.

The build interface is unresolved:

- At #39 head `45d3082`, `src/Mechanical/CMakeLists.txt` is **0 bytes**. `src/Assembly/CMakeLists.txt` links `SZM_Mechanical_Port`, and the top-level file registers that name for the tests/demo.
- At #19 head `94dedc1`, the CMake targets are `SZM_Mechanical_Library` and, when Eigen is present, `SZM_Mechanical_Assembly`; there is no `SZM_Mechanical_Port` target. The joint also needs the 03B implementations, not just the port declarations.
- The active branch's `AttachmentManager`/`Mates.hpp` implementation is a different path from #39's `Mechanical::PortMates`/`TwoPlateJoint`. Do not treat the former's focused probes as a linked #39 target or merge both implementations as interchangeable without the build owner choosing the canonical boundary.

I posted this target-boundary question on [PR #39](https://github.com/Enigmaticzain/szm_forge/pull/39#issuecomment-7794639050), proposing that the build owner select a minimal 03B-compatible target/alias and wire the consumers explicitly. No build-owner response is recorded here.

### #39 standalone regression replay

In a detached worktree at `45d3082`, the following direct compile-and-link runs passed:

```sh
g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  -I 'codes/code 7/src/3rdParty/json/single_include' \
  tests/test_two_plate_joint.cpp src/Mechanical/*.cpp \
  src/Assembly/TwoPlateJoint.cpp src/Assembly/KinematicSolver.cpp \
  -o /tmp/test_two_plate_joint_pr39 && /tmp/test_two_plate_joint_pr39
# 68 checks, 0 failures

g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  tests/test_mechanical_snap_joints.cpp src/Mechanical/*.cpp \
  src/Assembly/KinematicSolver.cpp \
  -o /tmp/test_mechanical_snap_joints_pr39 && /tmp/test_mechanical_snap_joints_pr39
# 91 checks, 0 failures

python3 tools/verify_two_plate_fixtures.py
# valid fixture: PASS; incompatible fixture: PASS
```

These runs prove that the selected source files compile and link together when passed directly to `g++`; they do **not** prove the broken/missing CMake target arrangement configures. CMake and CTest are unavailable in this environment, so configure through the repository's CMake entry point remains unverified.

## Reviewed 1.023 diagnostic input and identity/unit gap

The Set 1 review index marks [1.023](https://github.com/Enigmaticzain/szm_forge/blob/954d4a5178f2fe27f9556e7262910a28e00ddabb/handoff/1.023/report.md) reviewed; its source is PR #63 at `954d4a5178f2fe27f9556e7262910a28e00ddabb`, tested against approved product `86967f4`. It replays persistence and nominal thread-compatibility controls derived from 005/008/017. It is fixture evidence only—not a 5.002 implementation.

The aligned case stores two 100×60×6 mm plate **descriptors** in metres (`size=(0.1,0.06,0.006)`, centers at `z=±0.003`). It maps legacy scene IDs `plate-lower/upper` to canonical occurrence IDs `occ-plate-lower/upper` and preserves definition shape revision 2, occurrence revisions 3 and 7, and metre-valued placements. Its proposed Ø9 mm hole axes are datums only: no hole is cut or measured. A matching thread pair is compatible nominally but remains unverified as a physical fit. The wrong-hand pair yields `E_THREAD_HAND_MISMATCH`; the missing canonical occurrence is rejected without mutation. The inverted-direction check, actual hardware installation, mate solver, and undo remain unverified in 1.023.

This exposes concrete adapter gaps in the current 5.002 candidate: it addresses `SceneObject.id` directly rather than the canonical `PartOccurrence.instanceId`, creates its own `occ:<joint>:role` identities, and rejects the accepted fixture's metre-tagged coordinates instead of mapping the authored units into the mm port boundary. It tests wrong hand, direction, and missing scene parts, but those tests do not establish preservation of the 1.023 canonical IDs/revisions or its recovery bytes. Keep these distinctions when integrating; do not relabel a descriptor datum as a measured hole or a nominal thread result as a physical fit.

## Part-contract, units, and constrained-sketch comparison

The approved tree `86967f4` contains `new ui/src/offline/partContract.ts` and `sketchModel.ts`. The Set 2 candidate `999b7a9` wires these concepts further: `projectPersistence.ts` carries optional `PartContract` and `PersistedSketchModel` sections with validation; `ProjectContext.tsx` hydrates, autosaves, exports, restores, and reconciles occurrence transforms; and the sketch editor uses the persisted constrained model. The contract distinguishes definition identity/revisions from occurrence identity/revisions and carries units and placements. The sketch model retains stable point/entity/constraint IDs, dimensions, parameters, and anchors.

The current 5.002 candidate's `SceneObject` has an optional length-unit tag, but its persistence/context do not carry the `partContract` or constrained-sketch sections. Its joint validation uses `bodyParts` IDs, not definition/occurrence revisions. **This is in scope for the combined integration** because the current control review explicitly requires preserving occurrence, unit, and sketch data while reconciling the conflicting UI files. Restore those data paths while applying 5.002 validation; do not replace the 5.002 checks by copying a whole older UI file. These models help preserve identity and authorship, but do not themselves provide the real CAD bore reference required to close F21.

## F21 and the real 3.001 bore remain open

The current UI still calls `createPerforatedPlateGeometry` to make a centered Ø9 mm visual opening and computes placement from plate dimensions/positions. It does not consume a persistent CAD hole feature or a measured face reference. The new UI has no caller for the 3.001 CAD document/feature API, and the current branch baseline does not contain PR #73's feature-history implementation. Thus the browser's hole drawing, its transform formula, and the native solver probes remain separate evidence.

PR #73's 3.001 model identifies the extrusion, center datum (`mid-4`), and through-hole (`bore-A`) by stable feature IDs; the CAD response reports a `bore-A/wall` reference and measured center/diameter. Its default 100×60×6 mm case reports `[50, 30, 3]` mm, and resizing width to 120 mm reports `[60, 30, 3]` mm. That is measured CAD feature evidence on the PR #73 branch, not yet accepted 3.001 evidence and not a reference currently used by this React editor.

F21 can close only when the same persisted CAD feature/face and hole-axis references drive (1) the preview, (2) the actual port-mate result, and (3) save/reopen verification. The integration must test a bore whose world coordinate is not the origin, verify world-space axis/center alignment, reject a suppressed/missing reference or wrong-hand nut atomically, then measure pose and DOF after undo and reopen. Do not substitute a new assumed center or a generated hole mesh for that test.

## Verification of the existing candidate

The earlier candidate revision passed, from `new ui/`:

```sh
npx tsc --noEmit
npm test
npm run build
```

Results after moving the fixtures: typecheck passed; **24 Vitest files / 154 tests passed**; production build passed (12,430.55 kB, 4,722.52 kB gzip). Build warnings included the unresolved `/grid-pattern.svg` and browser-externalized `path`/`crypto`; tests emitted existing jsdom canvas/Three.js warnings. All four fixture JSON files parsed successfully, and `git diff --check` passed.

Three native syntax checks passed (exit 0):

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

The moved standalone probes were recompiled and rerun from the repository root:

```sh
g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  tests/assembly/5.002/probes/two_plate_mate_probe.cpp src/Assembly/KinematicSolver.cpp \
  -o /tmp/two_plate_mate_probe_5002 && /tmp/two_plate_mate_probe_5002

g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  tests/assembly/5.002/probes/attachment_manager_probe.cpp src/Assembly/AttachmentManager.cpp \
  -o /tmp/attachment_manager_probe_5002 && /tmp/attachment_manager_probe_5002

g++ -std=c++20 -O0 -I src tests/assembly/5.002/probes/assembly_graph_atomicity_probe.cpp \
  src/Assembly/AssemblyGraph.cpp src/Data/SceneGraph.cpp \
  -o /tmp/assembly_graph_atomicity_probe_5002 && /tmp/assembly_graph_atomicity_probe_5002

g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  tests/assembly/5.002/probes/concentric_rank_probe.cpp \
  -o /tmp/concentric_rank_probe_5002 && /tmp/concentric_rank_probe_5002

g++ -std=c++20 -O0 -I src -I 'codes/code 4/examples/ThirdPartyLibs' \
  tests/assembly/5.002/probes/two_plate_port_frame_probe.cpp \
  -o /tmp/two_plate_port_frame_probe_5002 && /tmp/two_plate_port_frame_probe_5002
```

Observed outputs: solver `solved=1 dof=1 residual=0 translation=0 0 0.006` (metres); attachment `bolts=1 worldZ=5`; graph rejection threw and left `root_children=0`; concentric Jacobian `rank=4 sv=1 1 1 1`; invalid port reference returned `E_MATE_PORT_REFERENCE`. The invalid attachment pattern did not partially place bolts. These are isolated native tests, not proof of a full target or browser-to-native integration.

The four UI fixtures are under `new ui/tests/fixtures/assembly/5.002/`; reproducible native sources are under `tests/assembly/5.002/probes/`.

The read-only repository guard passed with **0 findings** on the follow-up commit using `--scope-only` (the 2bb0 product baseline predates current control-branch policy adapters). All pre-existing 5.002 implementation paths plus the report, moved fixtures, and probes were included in the declared scope. This is local scope/hygiene qualification, not integrated CI or semantic acceptance.

## Remaining gates and next owner

1. Resolve the `SZM_Mechanical_Port` / empty `src/Mechanical/CMakeLists.txt` interface with the build owner, then configure and link the actual intended CMake targets.
2. Integrate on the approved combined product without dropping the part contract, occurrence units/revisions, or constrained sketch data. Do not bring in unrelated #19 03A/03C/03D changes.
3. Connect the real 3.001 feature/face reference and its off-origin measured geometry to the UI port preview and the chosen mate solver/commit path. Reopen the same assembly without pose or identity drift.
4. Run the complete configure, link, assemble, undo, save, and reopen path on that combined build; rerun accepted 3.001/4.001 checks against the exact combined SHA.
5. Obtain an independent reviewer on an isolated checkout. No reviewer has accepted this candidate; accepted 3.001/4.001 evidence was not confirmed. Leave the acceptance record to the release owner.
