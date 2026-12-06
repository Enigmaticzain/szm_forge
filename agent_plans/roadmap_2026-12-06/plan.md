# SZM Forge Roadmap Plans — Master Index

## Purpose and boundary

This session deliverable converts the user-provided 6 December 2026 assessment into separate, executable planning documents. It is a planning package only: it does not change the SZM Forge repository, install dependencies, merge branches, or assert that the assessment's CI and feature-status claims have been independently reproduced.

The user selected:
- One detailed document per roadmap phase.
- A distinct plan for the Functional Gearbox Engineering Demonstrator.
- Verification of official upstream references and license sources where possible.
- Deliver plans in the session workspace, keeping the repository untouched.

## Evidence discipline

- **Repository-observed:** README describes a C++20 core and React UI; root CMake exposes desktop/web/UI and optional external integrations; `new ui/package.json` has React, Three.js and `occt-import-js`; `webui/package.json` has Three.js and Rapier; `config/szm_forge.json` records module status; `src/` contains CAD, geometry, assembly, physics, FEA, materials, electrical, fluids, chemistry, thermal, AI, digital-twin and other directories. These are presence/configuration observations, not proof of end-to-end functionality.
- **User-supplied assessment:** all reported branch counts, workflow failures, feature maturity, placeholder behavior, laptop specifications and claims about recent integrations remain input claims until rechecked against current source, build logs and runtime.
- **Tool limitation:** Code Review Graph could not initialize because its Python module was unavailable. Broad `git status` calls did not complete in this environment. The plans therefore require a bounded baseline inspection before implementation and assume neither a clean worktree nor a particular current branch.
- **Proposal:** every architecture, dependency, milestone and acceptance criterion below is a recommendation, not a claim that the project already supports it.

## Plan documents

| Document | Scope | Prerequisite |
|---|---|---|
| [Plan 00 — Stabilize and Reconcile](files/Plan_00_Stabilize_and_Reconcile.md) | Worktree protection, branch/code audit, reproducible build and CI truthfulness | None |
| [Plan 01 — Unified Project and Application](files/Plan_01_Unified_Project_and_Application.md) | Canonical project model, commands, persistence, coordinated workspaces | Plan 00 baseline |
| [Plan 02 — CAD and Parametric Geometry](files/Plan_02_CAD_and_Parametric_Geometry.md) | B-rep authority, sketch constraints, feature history and exchange | Plans 00–01 |
| [Plan 03 — Mechanical Construction](files/Plan_03_Mechanical_Construction.md) | Reusable parts, attachments, joints, assembly and motion | Plans 00–02 |
| [Plan 04 — Validated Physics and Simulation](files/Plan_04_Validated_Physics_and_Simulation.md) | Solver contracts, adapters, benchmarks and trustworthy results | Plans 00–03 |
| [Plan 05 — Multidisciplinary Engineering](files/Plan_05_Multidisciplinary_Engineering.md) | Electrical, thermal, fluids, materials, chemistry, optics, robotics and controls | Plans 00–04 |
| [Plan 06 — Grounded Engineering AI](files/Plan_06_Grounded_Engineering_AI.md) | Project-aware retrieval, tool execution, validation and learning | Plans 00–05 |
| [Plan 07 — Manufacturing and Optimization](files/Plan_07_Manufacturing_and_Optimization.md) | DFM, drawings, CAM, verified post-processors and constrained optimization | Plans 00–06 |
| [Plan 08 — Digital Twins and Robotics](files/Plan_08_Digital_Twins_and_Robotics.md) | Telemetry, synchronization, calibration and safety-gated control | Plans 00–07 |
| [Plan 09 — Platform Expansion](files/Plan_09_Platform_Expansion.md) | Collaboration, AR/VR, marketplace, cloud/distributed work and ecosystem | Stable core; Plans 00–08 |
| [Plan 10 — Functional Gearbox Demonstrator](files/Plan_10_Functional_Gearbox_Demonstrator.md) | Integrated, testable user workflow spanning CAD, assemblies, physics and BOM | Plans 00–04; AI/manufacturing are optional increments |

## Cross-cutting decisions and guardrails

1. **Start with a verified inventory.** Preserve tracked, untracked and ignored user work; capture branch/remote/commit state and current build/test output before any integration work. Never blindly merge a branch based on a summary or file count.
2. **Reuse by adapter, not by duplication.** Keep SZM's project model, user workflows, domain links and verification rules under SZM control; integrate mature kernels/solvers behind small explicit interfaces. Do not select or install every candidate at once.
3. **Choose one authoritative representation.** Define ownership for parametric B-rep, mesh/tessellation, assembly graph, materials, units, simulation inputs/results and saved project state. Frontends and solver adapters must not create parallel “truths.”
4. **License and provenance gate.** At implementation time, pin an exact release/commit, inspect its complete license, dependencies, bundled assets and distribution obligations, and record the result in a software bill of materials. This is especially important for copyleft tools, Open CASCADE's exception terms, and OpenUSD's changed license text. A license label alone is not legal advice.
5. **No fabricated engineering results.** Every output needs units, assumptions, source, solver/version, convergence/quality status and uncertainty/limitations. Unsupported models must fail visibly or be labeled educational/approximate.
6. **Benchmark before claiming fidelity.** Use analytical solutions, published examples, mesh/time-step refinement and conservation checks. Solver integration is not validation or certification.
7. **Protect resource-constrained use.** Keep heavy solvers, model inference, large assets and cloud execution optional/on-demand; provide progress, cancellation, bounded memory and clear capability detection.
8. **Feature-complete means an end-to-end user workflow.** UI → authoritative project → engine/solver → result visualization → save/reopen → tests and regression evidence. A new endpoint, button, module, or passing isolated build is not completion.

## Suggested execution order

Stabilize and reconcile → unify project state → CAD → mechanical assemblies → validated physics → multidisciplinary integrations → grounded AI → manufacturing → digital twins → expansion. The gearbox is a vertical-slice proof point after the core foundations; do not block foundation work on advanced AI or real-machine control.

## Open-source reference and license notes

These are official upstream pages inspected for this planning package; they establish candidate capabilities and the visible license text at the fetched upstream paths, not compatibility of an unpinned future version.

| Candidate | Official capability reference | License evidence observed | Planning use |
|---|---|---|---|
| Open CASCADE Technology (OCCT) | https://dev.opencascade.org/doc/overview/html/ | https://github.com/Open-Cascade-SAS/OCCT/blob/master/LICENSE_LGPL_21.txt and https://github.com/Open-Cascade-SAS/OCCT/blob/master/OCCT_LGPL_EXCEPTION.txt (LGPL 2.1 text and a separate exception file; inspect both plus third-party notices for pinned release) | B-rep, modeling algorithms, exchange; current CMake/UI indicate integration options but runtime use is unverified |
| FreeCAD | https://wiki.freecad.org/ | https://raw.githubusercontent.com/FreeCAD/FreeCAD/main/LICENSE (LGPL 2.1) | Behavior/workflow reference and optional headless adapter; do not copy source or assume ABI/runtime compatibility |
| CadQuery | https://cadquery.readthedocs.io/ | https://raw.githubusercontent.com/CadQuery/cadquery/master/LICENSE (Apache 2.0) | Scriptable parametric CAD adapter candidate |
| build123d | https://build123d.readthedocs.io/ | https://raw.githubusercontent.com/gumyr/build123d/dev/LICENSE (Apache 2.0) | Python parametric CAD candidate; compare with existing pipeline before selection |
| Gmsh | https://gmsh.info/doc/texinfo/gmsh.html | Official documentation has a “Copying conditions” section; exact distribution/license and linked components must be checked for the selected release | Meshing candidate, not an FEA solver |
| CalculiX | https://www.calculix.de/ | Official site describes the structural FEM package; exact package license/source bundle must be checked before distribution | Optional structural-solver adapter candidate |
| CoolProp | https://coolprop.org/ | https://raw.githubusercontent.com/CoolProp/CoolProp/master/LICENSE (MIT) | Thermophysical property adapter candidate |
| Rapier | https://rapier.rs/docs/ | https://raw.githubusercontent.com/dimforge/rapier/master/LICENSE (Apache 2.0) | Existing web rigid-body dependency in `webui`; use only for its intended real-time dynamics scope |
| MuJoCo | https://mujoco.org/ | https://raw.githubusercontent.com/google-deepmind/mujoco/main/LICENSE (Apache 2.0) | Optional robotics/multibody comparison candidate |
| ngspice | https://ngspice.sourceforge.io/ | License not independently verified in this fetch; verify exact source release and linked device-model licenses | Electrical circuit solver candidate; it consumes netlists and does not provide schematic entry |
| RDKit | https://www.rdkit.org/docs/ | https://raw.githubusercontent.com/rdkit/rdkit/master/license.txt (BSD 3-Clause) | Chemistry informatics candidate; not a molecular dynamics solver |
| OpenUSD | https://openusd.org/release/ | Current upstream `dev/LICENSE.txt` identifies the Tomorrow Open Source Technology License 1.0, not the older Apache 2.0 text: https://raw.githubusercontent.com/PixarAnimationStudios/OpenUSD/dev/LICENSE.txt | Optional scene interchange; perform a version-specific license review before adoption |
| llama.cpp | https://github.com/ggml-org/llama.cpp | https://raw.githubusercontent.com/ggml-org/llama.cpp/master/LICENSE (MIT) | Optional local inference runtime; model weights retain their own licenses/terms |

Other technologies in the supplied assessment (OpenFOAM, KiCad, FMI/OpenModelica, Bullet, OpenXR/WebXR and others) remain candidates only. Their exact upstream source and license must be verified before an integration decision. In particular, never infer that an output format or a permissively licensed wrapper makes the underlying model, data, solver or firmware permissively licensed.

## Immediate next action

Review these plans and correct scope/priorities. On explicit implementation approval, begin only with the bounded Plan 00 baseline; do not start a broad merge or install dependencies until the current worktree and actual build failures are understood.
