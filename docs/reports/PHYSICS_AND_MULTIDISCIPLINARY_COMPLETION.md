# Physics & Multidisciplinary Consolidation — Completion Report

**Date:** 2026-12-07
**Branch:** `arena/b542ccbc-szm-forge` (base `659683126e0a12a4bde361011c3b22a435fff926`)
**Commits in this increment:**

| Commit | Contents |
|---|---|
| `3b2c77f01` | Merge of `arena/9f419b37-szm-forge` — validated solver contracts, SI registry, 21 benchmarks, 118-check C++ suite, async jobs, containment of fabricated fallbacks |
| `e828b73f6` | Merge of `arena/c4164d50-szm-forge` — CalculiX deck builder/parser, async FEA dispatch, FEA fields on `SimulationComponent` |
| `9974fe74a` | `/simulation/fea/run` accepts explicit Tet4 meshes; solver absence is HTTP 503; legacy proxy requires explicit opt-in |
| `9f02fca0e` | Real Gmsh/OpenCASCADE CAD→Tet4 meshing, `POST /cad/mesh`, `SimulationEngine::SubmitTet4Mesh`, viewport deformation, honest labels |

---

## 1. Outcome in one paragraph

The two sibling branches were reconciled onto the Plan 06 line without losing any
Plan 04 validation, and the missing CAD→mesh→solve→viewport connection is now
real. Gmsh 4.15.2 (genuine `libgmsh` + OpenCASCADE from the PyPI wheel) meshes
STEP B-Reps and parametric solids into C3D4 tetrahedra with material/BC/load
mapping, and the resulting mesh is solved by the hardened in-house
`LinearStaticSolver` on a worker thread, with stress and displacement fields
published to the component and drawn by the viewport. Against Euler-Bernoulli
cantilever theory the tip deflection error falls monotonically **35.2 % → 23.8 %
→ 12.4 % → 5.9 %** as the mesh is refined (791 → 12 141 tets). CalculiX,
ngspice and OpenFOAM could **not** be executed in this environment; every path
that would need them now fails visibly (HTTP 503 / explicit "unavailable")
instead of returning a number that looks like a solver result. All Plan 04
validation still passes: 21/21 reference benchmarks, 4/4 CLI negative controls,
77 pytest, 118 C++ checks, 106 legacy integration checks, 2/2 mutants killed.
In addition, 12 new Python tests and two new CTest binaries cover the CAD mesh
path, including a test that builds a CalculiX deck from the real Gmsh mesh.

---

## 2. Environment and solver availability (measured, not assumed)

| Item | Value / status | Evidence |
|---|---|---|
| OS / CPU | Debian 12 container, 2 vCPU | `uname -a` |
| Compiler | `g++ (Debian 12.2.0-14+deb12u1) 12.2.0`, `-std=c++20` | `gcc --version` |
| Python | 3.11.2 (system), test venv at `/tmp/pyenv` | `python3 --version` |
| CMake | 4.5.1 (isolated venv; no system cmake) | `cmake --version` |
| Eigen | 3.4 vendored (`codes/code 4/examples/ThirdPartyLibs`) | configured via `Eigen3::Eigen` shim |
| Gmsh | **4.15.2** — real `libgmsh` + OpenCASCADE (`gmsh` PyPI wheel, 92 MB) | `gmsh.option.getString("General.Version")` |
| CalculiX `ccx` | **absent** | `command -v ccx ccx_2.20 ccx_2.17 calculix` → nothing |
| ngspice | **absent** (no binary, no `libngspice`) | `command -v ngspice`; `ldconfig -p \| grep ngspice` → empty |
| OpenFOAM | **absent** | `command -v simpleFoam` → nothing |
| Fortran toolchain | **absent** (`gfortran`, `lfortran` unusable 0.3.0 alpha) | `command -v gfortran` |
| Autotools / parser generators | **absent** (`autoconf`, `automake`, `libtool`, `bison`, `flex`) | `command -v` |
| Package manager | `apt-get update` fails: no write permission on `/var/lib/apt/lists/partial` | exit 13 |
| Network | `github.com`, `codeload.github.com`, `api.github.com`, `pypi.org` reachable; `deb.debian.org`, `conda.anaconda.org`, `objects.githubusercontent.com`, `sourceforge.net` unreachable | `curl -o /dev/null -w "%{http_code}"` |
| PyPI solver search | `gmsh` 4.15.2 present; **no** `calculix`, `pygccx`, `ngspice`, `PySpice`-bundled binary wheels | `pip index versions …` |

**Consequences.** A genuine `ccx` cannot be produced here: the distro packages are
unreachable, the source build needs a Fortran compiler **and** autotools/bison/flex,
none of which can be installed, and CalculiX publishes no Linux wheel on PyPI.
ngspice cannot be built either (its git tree ships `configure.ac` only; the
release tarball path redirects to the unreachable object host). OpenFOAM is
excluded by both size and toolchain. These are reported as blocked, not faked.

### 2.1 Gmsh runtime note

The wheel's `libgmsh` links against GL/X11/Xft/Xcursor/Xrender/Xfixes/Xinerama
runtime libraries that this container does not provide. Loading it therefore
fails with `libGLU.so.1: cannot open shared object file`. Because the meshing
core never opens a GUI, the sandbox run supplies a stub shared object that
defines only the 137 GUI symbols the dynamic linker resolves eagerly. Gmsh then
reports `4.15.2` and performs real OpenCASCADE meshing. This is an environment
workaround, not a change to Gmsh; on a normal desktop Linux with the X11/GL
runtime installed, the same code runs unchanged.

---

## 3. Real execution evidence

### 3.1 CAD B-Rep → Tet4 (Gmsh 4.15.2 + OpenCASCADE)

Command: `LD_LIBRARY_PATH=<stubs> python scripts/verify_cad_fea_pipeline.py`

```
size=0.010  m ->  254 nodes,   791 Tet4, rel volume err 8.132e-16, 0.11 s
size=0.0075 m ->  540 nodes,  1844 Tet4, rel volume err 1.897e-15, 0.13 s
size=0.005  m -> 1200 nodes,  4502 Tet4, rel volume err 2.982e-15, 0.30 s
size=0.0035 m -> 2930 nodes, 12141 Tet4, rel volume err 2.033e-15, 0.91 s
STEP B-Rep round trip (cantilever.step): 1891 Tet4, rel volume err 1.355e-16
```

* Exact B-Rep volume of the 0.10 × 0.05 × 0.02 m prism = 1.0e-4 m³; the mesh
  volume matches to machine precision (≤ 2e-15 relative), which also proves the
  exported STEP round-trips through the OpenCASCADE importer.
* Every tetrahedron is checked for positive orientation; inverted or degenerate
  tets abort the mesh instead of producing negative stiffness.
* Fixed-face nodes lie on x = 0 (measured to 1e-12 m) and loaded-face nodes on
  x = 0.10 m; nodal forces are lumped with tributary surface-triangle areas and
  sum exactly to the requested total force.

### 3.2 CAD mesh → validated solver, convergence against theory

Command: same script; `tests/test_cad_mesh_fea.cpp` solves the mesh with
`SZM::FEA::LinearStaticSolver` (E = 200 GPa from the material database,
ν = 0.30, F = 1000 N tip load).

| Mesh size | Tet4 | Tip deflection | Error vs `FL³/3EI` | Peak σ error vs `FLc/I` | PCG iterations |
|---|---|---|---|---|---|
| 10.0 mm | 791 | 3.20e-5 m | 35.219 % | 31.091 % | 217 |
| 7.5 mm | 1 844 | 3.80e-5 m | 23.841 % | 19.876 % | 304 |
| 5.0 mm | 4 502 | 4.40e-5 m | 12.387 % | 11.635 % | 412 |
| 3.5 mm | 12 141 | 4.70e-5 m | **5.879 %** | **5.582 %** | 568 |

Reference deflection 5.00e-5 m, reference bending stress 3.00e7 Pa. The
monotone decrease is the expected first-order Tet4 stiffening (shear locking)
converging from below, not a tuning artefact. The solver reports relative
residual below 1e-8 and equilibrium residual 0 N at every refinement level; the
pipeline asserts both, plus monotone convergence and ≤ 10 % final error.

### 3.3 Simulation dispatch and viewport

* `SimulationEngine::SubmitTet4Mesh(componentId, payload)` validates topology,
  finiteness and boundary conditions on the caller thread, claims the component
  input signature (so the bridge job loop cannot double-solve), solves on a
  worker thread with the validated solver, and marshals nodal stress,
  displacement, element connectivity and boundary triangles into the component.
  A finish guard guarantees the thread is always reaped, including the failure
  path (regression-tested).
* Provenance is explicit: `feaSolver = "SZM.Tet4.LinearStatic"` and
  `feaMeshSource ∈ {cad_gmsh, client_mesh, rectangular_beam_proxy}`.
  The scalar force/area baseline is only used while no current field exists.
* The viewport now applies the nodal displacement field (true scale by default,
  `ComponentRenderer::SetFeaDeformationScale` for labelled exaggeration), gates
  on element indices, and colors by von Mises / yield with unclamped utilization
  in the legend.
* `POST /cad/mesh` returns the exact contract consumed by `/simulation/fea/run`
  and by the C++ payload, so the same mesh can be solved locally or remotely.

### 3.4 CalculiX static path (deck + parser ready, execution blocked)

* `ai_service/calculix_fea.py` validates an explicit zero-based Tet4 model,
  writes a deterministic `*NODE/*ELEMENT/*BOUNDARY/*CLOAD` deck, runs `ccx`
  under a time limit, and parses displacement/stress from the `.dat` file.
* 13 unit tests cover deck generation, validation, parsing and HTTP behaviour,
  plus 2 tests that build a deck from the **real Gmsh mesh** and check node
  coordinates (12 significant digits), element count, E in Pa, the 3-DOF
  boundary lines and the summed `*CLOAD` value against the mesh payload.
  The executable used by the parsing tests is a **deterministic fake**; those
  tests are labelled as parser/contract tests and no result from them is called
  a CalculiX result.
* The live endpoint path is honest: with no `ccx`, `/simulation/fea/run` returns
  HTTP 503 with `"CalculiX (ccx) is not installed; no analytical result is
  reported as a solver result"`. The `test_mesh_feeds_the_fea_endpoint` test
  accepts either 200 (if a real solver is installed) or the 503 branch.
* **Not verified:** a real `ccx` execution, real `.dat` output, and CalculiX
  thermal/modal runs. These remain blocked by §2.

### 3.5 ngspice and OpenFOAM evaluation

* **ngspice (Plan 19):** the DC/AC/transient adapter, netlist validation, MNA
  solver and `SOLVER_UNAVAILABLE` behaviour from the Plan 04 branch are merged
  and tested. Live ngspice execution is impossible here (no binary, no shared
  library, no autotools to build one). AC/transient correctly return 501 until a
  verified engine is present.
* **OpenFOAM (Plan 05/CFD):** not installed and deliberately not vendored (the
  task forbids permanently adding heavyweight dependencies). Fluid capabilities
  remain the validated 1-D correlations (Colebrook–White to 1.9e-16 relative,
  Blasius range, Darcy–Weisbach) plus property models; no result is labelled
  CFD. The CFD adapter boundary is documented rather than simulated.

---

## 4. Consolidated Plan 04 baseline (unchanged by the merges)

`scripts/verify_plan04_physics.py` (full run, 114 s wall, 2 jobs):

| Stage | Result |
|---|---|
| Python reference benchmarks | **21/21 passed** (Tier 2: 10, Tier 3: 5, Tier 4: 6), 0.39 s |
| CLI negative controls | **4/4 rejected** with structured errors |
| pytest (`test_plan04_*`, group04 FEA, group05 CFD) | **77 passed** |
| C++ Plan 04 validation (`plan04_cpp_tests.cpp`) | **118 passed, 0 failed** |
| Legacy integration (`tests/main_test.cpp`) | **106 passed, 0 failed** |
| Mutation kill checks | **2/2 mutants killed** |
| **Overall** | **PASS** (`build-plan04/verification_summary.json`) |

Worst-case numerical errors unchanged, e.g. cantilever tip stress 1.99e-16
relative, FE static refinement order 2.0000, MNA KCL residual 6.9e-18 A.

### 4.1 Merge reconciliation decisions

| File | Decision |
|---|---|
| `src/FEA/LinearSolver.{hpp,cpp}` | Kept the Plan 04 hardened solver (strict Tet4, `MATERIAL_NOT_FOUND`, `SINGULAR_SYSTEM`, Jacobi-PCG with SimplicialLDLT gate, support-reaction equilibrium). Added `IsMeshValid()`/`GetValidationError()` shims so the CalculiX branch's benchmark compiles against it. |
| `src/Simulation/SimulationEngine.*` | Kept the EnTT sync path and the CalculiX async machinery; unified the entity maps; added signature claiming, finish guard, unclamped utilization, and `SubmitTet4Mesh`. |
| `ai_service/external_engine_bridge.py` | Kept the Plan 04 containment (no silent analytical fallbacks), re-added the explicit mesh contract and proxy opt-in; endpoint is synchronous so contract tests and the threadpool agree. |
| `CMakeLists.txt` | Union of ECS suites and FEA benchmarks; new CTest targets for CAD mesh and engine dispatch. |
| `tests/ecs/test_ecs_core.cpp` | Expectation updated from saturating `stressRatio == 1.0` to unclamped `1.2`, per the fail-visibly contract. |
| `scripts/verify_plan04_physics.py` | Legacy `main_test` build now includes `SceneSystems.cpp` and `ComponentCatalog.cpp`, required by the EnTT pipeline. |

---

## 5. Verification matrix (all reproduced today)

| Command | Result |
|---|---|
| `python scripts/verify_plan04_physics.py --jobs 2` | **PASS** — 21 benchmarks, 4/4 negatives, 77 pytest, 118 C++, 106 main_test, 2/2 mutants |
| `python scripts/verify_cad_fea_pipeline.py` | **PASS** — Gmsh 4.15.2 mesh + STEP + solver convergence, final error 5.879 % |
| `pytest ai_service/tests/test_plan04_*.py test_group04_fea.py test_group05_cfd.py test_calculix_fea*.py test_cad_mesher.py test_cad_mesh_endpoint.py test_cad_mesh_calculix_deck.py` | **102 passed** |
| `ctest` in the Release CMake build (Eigen shim, EnTT, nlohmann, httplib) | **8/8 passed** (`ecs_core`, `ecs_bridge`, `ecs_api`, `test_fea_static_benchmark`, `test_cad_mesh_fea`, `test_simulation_tet4_job`, `simulation_test`, `test_kinematic_solver_phase02`) |
| `./scripts/test_ecs.sh` | core 131/0, bridge 45/0, REST 29/0 — **PASS** |
| Syntax/warning checks on touched C++ (`-Wall -Wextra -Wpedantic`, `-fsyntax-only`) | clean |
| Full default CMake build (`cmake --build`) | **blocked**: `src/Fluids/FluidStaticsEngine.cpp` needs GLM headers and the desktop stack needs X11/GL/ImGui/GLFW/OpenCV dev packages that are not installable here. Pre-existing, unrelated to these changes; CI with system packages is the path to a full desktop build. |

---

## 6. Plan 05 multidomain status (validated contracts, honest gaps)

| Plan 05 area | Status after this work |
|---|---|
| Electrical DC operating point | **Validated** (MNA with floating-node detection, KCL and Tellegen power checks; Wheatstone/divider fixtures). Used by `/simulation/circuit/run` and the Plan 19 adapter. |
| Electrical AC / transient, semiconductors | **Unavailable** — explicit 501 / `SOLVER_UNAVAILABLE`; no ngspice engine present. |
| Thermal steady 1-D conduction | **Validated** analytically (Fourier + optional Newton convection); CalculiX thermal deck exists but live execution blocked. Danger evaluation only when `maxServiceTemperatureC` is supplied (`dangerEvaluated`). |
| Thermal transient | Analytical 1-D only; labelled, no 3-D field claim. |
| Fluid systems | **Validated** 1-D correlations and property ranges; **no CFD**. OpenFOAM evaluated and rejected for this environment. |
| Materials | Material database with units and provenance; solver rejects missing materials (`MATERIAL_NOT_FOUND`) instead of defaulting to 200 GPa. |
| Cross-domain coupling | **Gated**: coupling remains unavailable until standalone models pass; no implied motor→shaft→thermal links. Plan 04 conservation checks (power/energy/dimensional) run on the validated standalone models only. |

---

## 7. Correctness fixes to misleading indicators

1. **Utilization no longer clamped.** `stressRatio` is now `stress / yield` with
   no `min(1.0, …)` in `SimulationEngine::Tick`, `StructuralThermalSystem`, or
   the FEA overlay; a component at 1.2× yield reports 1.2 and is flagged
   dangerous. The ECS test expectation was updated accordingly.
2. **Thermal "SAFE" removed without a limit.** `ThermalAnalysisPanel` prints
   "service-temperature limit not evaluated" unless a material limit was
   supplied, and otherwise quotes the actual limit.
3. **Modal wavelength removed.** The panel now shows period `T = 1/f` in
   seconds; 1/f was previously labelled metres. Damping is labelled as not
   predicted by an undamped eigenvalue solve.
4. **Viewport legend** states the field source (validated Tet4 solver vs scalar
   baseline), that utilization > 1 exceeds nominal yield, and that the thermal
   heatmap is the lumped ECS state (20–100 °C), not a solved field.
5. **Bridge rejection is not a transport failure.** HTTP 422/503 from the FEA
   endpoint is logged with the reason and does not trigger the 10 s "bridge
   unreachable" cooldown.

---

## 8. Limitations and outstanding dependencies

1. **CalculiX execution is still unverified.** Deck generation, validation and
   `.dat` parsing are covered, but a real `ccx` run has never been observed.
   Required to close: any environment with `ccx_2.2x` (or a build with
   `gfortran` + SPOOLES/ARPACK), then re-run the deck tests against real output.
2. **ngspice execution is still unverified.** Needs `ngspice`/`libngspice`
   (package manager or prebuilt). Until then AC/transient stay 501.
3. **OpenFOAM is not installed.** A small verified CFD benchmark needs a
   container image with OpenFOAM; it must remain an optional adapter.
4. **First-order Tet4 bending is stiff.** The CAD pipeline quantifies and
   converges it (5.9 % at 12 k tets); production bending accuracy needs quadratic
   elements (C3D10) or a mixed formulation, which the solver intentionally
   rejects today rather than approximating.
5. **Full desktop build not performed.** Missing system dev packages (X11, GL,
   ImGui, GLFW, OpenCV, GLM) in this sandbox. The headless libraries and every
   physics test build and pass; a CI image with those packages is required for
   the desktop binary.
6. **Gmsh needs its GUI runtime libs.** On lean containers, either install
   `libglu1-mesa`, X11 libs, or run the mesher in a service container; the
   sandbox stub is not a repo change.
7. **Tier 6 (UI acceptance) and Tier 7 (certification) remain out of scope**, as
   in the Plan 04 report.

---

## 9. Reproduce

```bash
# Python environment used for the evidence (PyPI access only)
python3 -m venv /tmp/pyenv
/tmp/pyenv/bin/pip install pytest numpy scipy fastapi httpx pydantic uvicorn gmsh

# Plan 04 validation (benchmarks, negatives, pytest, C++, main_test, mutants)
LD_LIBRARY_PATH=<gmsh-gui-stubs> /tmp/pyenv/bin/python scripts/verify_plan04_physics.py --jobs 2

# CAD -> Gmsh -> validated solver, with convergence table
LD_LIBRARY_PATH=<gmsh-gui-stubs> /tmp/pyenv/bin/python scripts/verify_cad_fea_pipeline.py

# CMake/CTest (Release; Eigen vendored; EnTT/nlohmann/httplib from local sources)
cmake -S . -B build-release -DSZM_BUILD_WEBUI=OFF -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build-release -j2
ctest --test-dir build-release --output-on-failure
```

Artifacts from the evidence runs: `build-plan04/verification_summary.json`,
`build-plan04/{pytest,plan04_cpp_tests,main_test}.log`, `build-cad/`
(`mesh.json`, `step_mesh.json`, `cantilever.msh`, `cantilever.step`,
`compile.log`, `solve_*.log`).
