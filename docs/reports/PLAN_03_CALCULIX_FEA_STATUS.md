# Plan 03 — CalculiX FEA status report

**Report date:** 2026-12-07 (UTC)  
**Branch:** `arena/c4164d50-szm-forge`  
**Implementation commit:** `c989f630c` — `feat(fea): add CalculiX mesh solve and stress visualization`

## Status

**Partially implemented; not yet validated end-to-end with CalculiX.** This report distinguishes implemented code from solver-dependent behavior and remaining integration work. The plan's title/objective also mentions OpenFOAM/CFD; that work is not included in this implementation.

## Implemented

- `/simulation/fea/run` accepts a Tet4 mesh, material properties, fixed DOFs and nodal loads; validates inputs; writes a CalculiX C3D4 input deck; runs `ccx` in a temporary directory with a bounded timeout; and parses nodal displacement and element stress output.
- Invalid meshes, unavailable CalculiX, solver failures, and incomplete result fields return errors rather than fabricated success values.
- The existing scalar beam form is explicitly labeled as a rectangular-beam proxy and is converted to a bounded Tet4 mesh. This is not a substitute for CAD geometry.
- C++ async simulation handling transfers solver stress/displacement fields and mesh topology to simulation state, ignores stale results, and avoids repeatedly solving unchanged input values.
- The viewport can render the Tet4 boundary surface with per-node stress heatmap colors.
- The FEA panel reports solver/proxy status without claiming an analytical estimate is a CalculiX result.
- The built-in Tet4 static solver now validates its input mesh and rejects unsupported Tet10 elements rather than inserting artificial stiffness terms.

## Verification performed

- **13 Python `unittest` cases passed** for mesh validation, orientation, deck generation, proxy mesh generation, synthetic `.dat` parsing, subprocess handling via a deterministic fake executable, endpoint response mapping, and honest solver-unavailable behavior.
- Python modules and tests passed `py_compile`.
- C++ syntax checks passed with `-Wall -Wextra -Wpedantic` for `SimulationEngine.cpp` and `ComponentRenderer.cpp`.
- The analytical Tet4 static benchmark compiled and passed.
- `git diff --check` passed before commit.

## Incomplete, blocked, or unverified

- No `ccx` executable is installed in the environment. Therefore, **actual CalculiX execution, its real `.dat` output format, and numerical agreement against a CalculiX reference case remain unverified**. The parser tests use representative synthetic text, not solver-produced output.
- Plan 02 CAD-to-FEA integration is not present on this checkout. The endpoint can accept a real Tet4 mesh, but the current simulation engine's legacy dispatch uses the beam proxy; the imported CAD mesh is not yet wired into that dispatch.
- OpenFOAM/CFD dispatch and results are not implemented or verified here. No `blockMesh` executable is available either.
- A full CMake build was not run because CMake is unavailable in this environment. The FEA UI panel's compile was also not checked because the repository's ImGui headers are unavailable in the checkout.
- The prescribed visual verification—load a real CAD cantilever in the UI, run CalculiX, and confirm the root stress pattern in the rendered mesh—has not been performed.

## Completion criteria still outstanding

1. Run the endpoint against an installed, supported CalculiX version and validate the generated deck plus real `.dat` parser against solver output.
2. Connect the actual CAD/mesh result from Plan 02 to C++ simulation dispatch; remove reliance on the proxy for CAD-backed parts.
3. Implement or explicitly scope out the OpenFOAM/CFD portion of Plan 03 and verify it with the solver installed.
4. Run the full project build and UI-level stress-heatmap test in an environment with the required CMake, ImGui/OpenGL, CalculiX, and (if CFD remains in scope) OpenFOAM dependencies.
