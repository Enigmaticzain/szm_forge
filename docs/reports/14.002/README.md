# 14.002 · Classify shaft fits from signed tolerance limits

**State** `working` at tested commit `5921fbe1d` (base `4b12002ca`) — implementation and
every acceptance measurement are done; independent replay and the ownership claim are
the open steps. The author does not self-approve.

## What was built

| Path | Change |
|---|---|
| `src/Assembly/Definitions.hpp` | Replaced an unused 6-line fragment (no `#pragma once`, an `#include` inside a namespace, no includer on main) with the bearing-seat layer: revisioned `SeatPartDefinition` records, `SeatOccurrence` records that pin a revision, one integer limit grid (1 nm), `ClassifySeatFit`, `SeatFitReport` (SI in, micrometres out), `SeatSnapPolicy`/`EvaluateSeatSnap`, `SeatDefinitionStore`, `EvaluateSeatPair`, `SeatFitIsStale`. |
| `src/Assembly/Mates.hpp` | `BearingSeatMateCommand` and `CreateBearingSeatMate`: the existing `ConcentricMate` is built only when the seat's snap decision is `Allowed`; every refusal returns the reason code and leaves the caller's previous command untouched. |
| `src/Assembly/AttachmentManager.cpp` | Per-occurrence verdict registry plus the gate: `PlaceBolt` throws `E_SEAT_FIT_BLOCKED` before creating an ID, `UpdatePlacementPreview` offers no preview, so `ConfirmPlacement` returns a null UUID. Unregistered occurrences report `Unchecked` and behave exactly as before. |
| `tests/test_assembly_bearing_seat_fit.cpp` | 145 checks, header-only, no Eigen. Synthetic eight-row limit table with hand-computed integer intervals, acceptance pair, snap policy, undeclared-versus-exact, rejections, definitions/occurrences and revision staleness. |
| `tests/test_assembly_bearing_seat_mate.cpp` | 55 checks, needs Eigen. Mate command against the four seat classes, refusals keeping the last good command, and the manager gate. |
| `CMakeLists.txt` | Registers both targets (the fit test outside the Eigen guard). |

## Numbers

| Case | Bore limits | Shaft limits | min / max clearance |
|---|---|---|---|
| Acceptance pair | 20.000–20.020 mm | 19.970–19.990 mm | **10.000 / 50.000 µm** (10000 / 50000 nm) |
| Guaranteed clearance | 20.000–20.020 | 19.990–19.995 | 5.000 / 30.000 µm |
| Guaranteed interference | 20.000–20.010 | 20.015–20.025 | −25.000 / −5.000 µm |
| Transition | 20.000–20.020 | 20.008–20.022 | −22.000 / +12.000 µm |
| Zero endpoint (clearance) | 20.020–20.030 | 20.000–20.020 | 0 / 30.000 µm |
| Zero endpoint (press) | 20.000–20.010 | 20.010–20.020 | −20.000 / 0 µm |

Limits are authored and returned in SI metres; the subtraction runs on integer
nanometres; micrometres are display only.

## Commands and evidence

```sh
g++ -std=c++20 -Wall -Wextra -I src tests/test_assembly_bearing_seat_fit.cpp \
    -o /tmp/test_assembly_bearing_seat_fit && /tmp/test_assembly_bearing_seat_fit
g++ -std=c++20 -Wall -Wextra -I src -I "codes/code 4/examples/ThirdPartyLibs" \
    src/Assembly/AttachmentManager.cpp src/Assembly/KinematicSolver.cpp \
    tests/test_assembly_bearing_seat_mate.cpp -o /tmp/test_assembly_bearing_seat_mate \
    && /tmp/test_assembly_bearing_seat_mate
```

* `evidence/fit-tests.txt` — 145 checks, 0 failures.
* `evidence/mate-manager-tests.txt` — 55 checks, 0 failures.
* `evidence/negative-control.txt` — reversed-limit guard disabled: 7 of 145 fail; restored: 145/145.
* `evidence/regressions.txt` — world bounds, 425 mechanical-library checks, 41 family/occurrence checks, kinematic solver phase 02, and the five `tests/assembly/5.002` probes that include `Mates.hpp`/`AttachmentManager.hpp`.

Resource cost: the fit test builds in ~1 s on one core with no third-party headers; the
mate test needs the assembly module and Eigen and builds in ~30 s in this sandbox
(`codes/code 4/examples/ThirdPartyLibs/Eigen`, because `find_package(Eigen3)` is absent
here).

## Reuse, rights and what was bypassed

`SZM::Mechanical::ClassifyCylindricalFit` (same repository, MIT) is the adapted
classifier: same subtraction order, same class boundaries, same "undeclared is
undetermined, never a silent press fit" rule. It is extended with an exact-versus-undeclared
declaration state, the integer grid and a rejection state; the mechanical port path is
untouched. `PART_PORT_CONTRACT.md` supplies the verdict vocabulary and the `E_`/`W_` code
convention.

`FreeCAD_FastenersWB · FindClosest` (LGPL-2.1) and `pint · UnitRegistry` (BSD-3-Clause)
were inspected only, for their *separation of concerns*: a nearest-size suggestion stays
apart from a fit decision, and one canonical unit resolution belongs at the boundary. No
code, table or text was copied; no new dependency was added; no ISO 286 or vendor
catalogue data is committed. Test limits are synthetic.

## Limits

1. `working`, not `ready`: `scripts/plan.py --prompt 14.002` refuses on this snapshot
   ("Fetch full main history with `scripts/resume.sh`") and a ready numbered return needs a
   live claim in the ownership ledger, so `returns.py check_ownership` would reject it as
   `unowned`. The claim has to be made on a full-history checkout.
2. No UI replay. `SeatInspectorLineForInstance` is the text surface; the panel hunk below is
   a proposal for the integrator and has not been compiled here (no ImGui/GL stack).
3. The verdict registry is process-level (`AttachmentManager.cpp`), not per manager
   instance; moving it into the class needs `AttachmentManager.hpp`, outside the issued
   scope.
4. A transition or zero-minimum seat is `NeedsConfirmation`: the mate command can accept it
   through `SeatSnapPolicy`, but `AttachmentManager` has no confirmation channel, so
   `PlaceBolt` refuses only `Blocked`.
5. Limits finer than 1 nm are refused, not rounded. No standard fit class (H7/k6, …) is
   named or implied.

## Proposed out-of-scope hunk

`proposed/attachment-panel-inspector.diff` shows the bearing-seat line in
`src/Workshop3D/AttachmentPanel.cpp`. Keep it in this folder; the integrator applies it
after review.
