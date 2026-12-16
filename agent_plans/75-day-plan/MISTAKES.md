# SZM Forge mistakes register — branch update

**Updated 16 December 2026 · Verification pending.** This checkout is `arena/8e5ff406-szm-forge` at base `19afa0564689abed928e5dd05f7df0e4afc4fc86`. The referenced historical register and its reviewed PR #45 runtime are not in this branch; the source findings are at [the referenced MISTAKES.md revision](https://github.com/Enigmaticzain/szm_forge/blob/6cc26c449ba58fa3313b8d367e790d21e7272c4b/agent_plans/75-day-plan/MISTAKES.md). This update records work against the code actually present here and does not claim release acceptance.

## F11 · Sketch coordinates silently change scale

**Implementation updated · release verification open.** The editor authors coordinates in millimetres and extrusion depth in metres. `SketchEditor` now declares the sketch unit as `mm`; the native `/api/sketch/extrude` handler normalizes the sketch coordinates and plane origin to metres once, accepts explicit `mm` and `m`, and rejects unsupported units, non-numeric/non-finite coordinates and invalid depths with a structured 422 response. Native geometry validation uses a tighter SI-scale endpoint tolerance. The offline extrusion retains its millimetre geometry/depth calculation and has an independent 100 × 60 × 6 mm reference check for 0.000036 m³.

**Still required to close:** build and exercise the native API on this revision, including the 0.1 × 0.06 m tagged sketch and invalid-unit/type payloads; verify the actual editor request and volume; run the reviewed exact-kernel and mesh CAD environments. This checkout does not contain the reviewed `/cad/sketch/extrude` and `/api/sketch/extrude` Python alias implementation or the independent `check_sketch.py` probe, so parity across those aliases is not established here.

## F12 · Incomplete or ambiguous profiles produce solids

**Implementation updated · release verification open.** The offline editor path now excludes construction geometry, requires exactly one fully consumed contour, rejects open/disconnected extra edges, multiple contours, degenerate edges and self-intersections, while retaining reordered/reversed single loops and a single circle. Native profile generation now records open/degenerate and unsupported entities; `SketchProfile::IsValid` requires one complete contour, so native extrusion refuses open chains and extra contours instead of implicitly closing or discarding them. Native endpoint validation returns a structured 422 for an invalid profile. Regression coverage was added for the reference plate, reversed/reordered loops, missing edges, disconnected edges, second contours, construction geometry and self-intersections.

**Still required to close:** compile and run the native tests and HTTP route, replay both reviewed CAD environments, test constrained sketches and the live editor/last-valid-project behavior. The Python CAD service APIs and their exact/mesh test environments are not available in this branch; do not infer parity from the offline tests.

## Evidence recorded in this branch

- `cd "new ui" && npm test -- --reporter=dot` — passed: 23 test files, 146 tests. The jsdom environment printed expected canvas `getContext()` not-implemented notices; test exit status was 0.
- `cd "new ui" && npx tsc --noEmit` — passed.
- `git diff --check` — passed.
- `g++ -std=c++17 -fsyntax-only -I src -I 'codes/code 7/src/3rdParty/json/single_include' src/Geometry/Sketch/Sketch2D.cpp` — passed.
- Native C++/HTTP integration tests were not run: CMake is not installed in this environment. The FastAPIBridge route and added integration test remain unbuilt. No release or browser acceptance is claimed.
