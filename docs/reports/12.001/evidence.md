# [12.001] Evidence — isolated part/port library subset

Source: PR #19 head `94dedc1a7d486eb9f59e5480f6d33af0b23b2753` (pinned in the plan).

Ported unchanged from that revision:
- `src/Mechanical/{Ports,Compatibility,Library,Json}.{hpp,cpp}`
- `tests/test_mechanical_library.cpp`
- `docs/mechanical/PART_PORT_CONTRACT.md`

Added here: `src/Mechanical/CMakeLists.txt` (SZM_Mechanical_Library only), `add_subdirectory(src/Mechanical)` before both `src/Assembly` calls, and a `test_mechanical_library` CTest target.

Not ported (deliberately): Joints, PortMates, PlacementHistory, Snap, Bom, Kinematics, Persistence, the gearbox tests, the ai_service mechanical library, and PR #19's CMake deletions. PR #19 is based on an older main; a whole-branch merge would remove unrelated work (98 files, ~22.9k deleted lines).

Measurements:
- Standalone g++ -std=c++20 -Wall -Wextra on the four sources: 0 warnings.
- `test_mechanical_library`: 425 checks, 0 failures, exit 0.
- Wrapper CMake project mirroring the new stanzas (nlohmann_json supplied from vendored `codes/code 7`): configure OK, build OK with 0 warnings, ctest 1/1 passed.

Not verified:
- Full root `cmake` configure: blocked in this sandbox by missing X11 dev headers (needed by src/AI) and no root to install them. The root CMake edit is therefore only verified through the wrapper.
- `AssemblyGraph.cpp`, `MechanicalWorkspace.tsx`, `tests/test_cad_service_contract.py`: unchanged. The plan's catalogue-to-project path (day-15 project reopen, catalogue bearing insertion, port-incompatibility reason codes) is not implemented here.
- Old saved project format and undo round trip: not exercised (no persistence layer ported).
