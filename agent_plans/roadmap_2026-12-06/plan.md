# SZM Forge Roadmap Plans — Master Index

## Purpose and boundary

This planning package turns the 6 December 2026 assessment and subsequent review into staged product, architecture, validation, and delivery plans. It does not claim that every feature already works or that every engineering result is validated.

The user selected:
- One detailed document per roadmap phase.
- A distinct plan for the Functional Gearbox Engineering Demonstrator.
- Verification of official upstream references and license sources where possible.
- Keep detailed phase plans separate, while adding shared specifications for product intent, project contracts, validation, agent behavior, feature status, and resource limits.

## Evidence discipline

- **Repository-observed:** README describes a C++20 core and React UI; root CMake exposes desktop/web/UI and optional external integrations; `new ui/package.json` has React, Three.js and `occt-import-js`; `webui/package.json` has Three.js and Rapier; `config/szm_forge.json` records module status; `src/` contains CAD, geometry, assembly, physics, FEA, materials, electrical, fluids, chemistry, thermal, AI, digital-twin and other directories. These are presence/configuration observations, not proof of end-to-end functionality.
- **Verified baseline findings and current changes:** source inspection found random material-property output, a fixed failure probability, fixed optimization results and masked test failures. Plan 00 replaces the three legacy API results with explicit 503 unavailable responses, marks those capabilities unavailable in the web overview, and removes CI suppression from required test paths. Final hosted verification passed in [Full App Build & Release run 47693284309](https://github.com/Enigmaticzain/szm_forge/actions/runs/47693284309): C++ build and CTest (3/3), UI unit tests (82/82 across 15 files), Playwright E2E (3/3), backend (7/7), Python (70 passed/5 explicitly skipped), desktop-binary and packaged-AppImage clean-profile smokes (3/3 each), and `.tar.gz`/AppImage packaging. [Integration Checks run 47693257498](https://github.com/Enigmaticzain/szm_forge/actions/runs/47693257498) also passed. The local mounted host's WebKit/Snap `GLIBC_PRIVATE` failure is documented separately; it is not counted as a pass. These results validate the Linux x86_64 CI configuration, not solver accuracy or every product feature.
- **User-supplied assessment:** branch counts, build failures, feature maturity, hardware specifications and end-to-end behavior remain claims until checked against current Git state, logs and a launched application.
- **Tool limitation:** Code Review Graph could not initialize because its Python module was unavailable. Broad `git status` calls did not complete in this environment. The plans therefore require a bounded baseline inspection before implementation and assume neither a clean worktree nor a particular current branch.
- **Proposal:** every architecture, dependency, milestone and acceptance criterion below is a recommendation, not a claim that the project already supports it.

- **CAD kernel status (2026-12-07):** Plan 02 work packages 1–7 and 9 are implemented on one authoritative kernel — OpenCascade Technology 7.7.2.1 via the `OCP` bindings in `cad_kernel/`, exposed by `cad_service` (port 8010). The analytic CAD-01 benchmark passes 9/9 ([evidence](evidence/cad_benchmark_results.json)), the kernel selection spike is recorded ([evidence](evidence/cad_kernel_spike.json)), and the previous placeholder `/cad/import|export` endpoints, mock STEP/IGES bodies and mesh-fallback mass properties are removed. UI acceptance, surface/sheet metal and drawings remain open — see [PLAN_02_STATUS.md](evidence/PLAN_02_STATUS.md). This is not a claim that editable CAD is complete — see the [completion report](evidence/PLAN_02_COMPLETION_REPORT.md) for the delivered scope and the explicitly open items.

## Plan documents

| Document | Scope | Prerequisite |
|---|---|---|
| [Plan 00 — Stabilize and Reconcile](files/Plan_00_Stabilize_and_Reconcile.md) | Worktree safety, branch/build baseline, immediate false-result containment, truthful CI and launch smoke | None |
| [Plan 01 — Unified Project and Application](files/Plan_01_Unified_Project_and_Application.md) | Project schema, workspace/service ownership, commands, persistence and interaction standards | Minimal Plan 00 safety baseline |
| [Plan 02 — CAD and Parametric Geometry](files/Plan_02_CAD_and_Parametric_Geometry.md) | Sketch-to-solid, direct edits, feature history, exchange, drawings and testable CAD workflows | Project identity/units contract; kernel audit |
| [Plan 03 — Mechanical Construction](files/Plan_03_Mechanical_Construction.md) | LEGO-like parts, ports, attachments, joints, transmissions and machine calculations | Project/geometry contracts; individual work can start incrementally |
| [Plan 04 — Validated Physics and Simulation](files/Plan_04_Validated_Physics_and_Simulation.md) | Benchmark fixtures, solver contracts, validation tiers and progressively coupled behavior | Project/unit/result contracts; each solver has its own entry gate |
| [Plan 05 — Multidisciplinary Engineering](files/Plan_05_Multidisciplinary_Engineering.md) | Independent feature subplans for electrical, thermal, fluids, chemistry, materials, optics, acoustics and controls | Project/port contracts plus only the domain's relevant solver |
| [Plan 06 — Grounded Engineering AI](files/Plan_06_Grounded_Engineering_AI.md) | Specialized modules, routing, visual/causal understanding, verified tools and learning | Project read/query contract; domain capabilities are optional dependencies |
| [Plan 07 — Manufacturing and Optimization](files/Plan_07_Manufacturing_and_Optimization.md) | Process selection, tolerances, CAM, additive, assembly planning, sourcing and constrained optimization | CAD/assembly/result contracts; does not depend on AI |
| [Plan 08 — Digital Twins and Robotics](files/Plan_08_Digital_Twins_and_Robotics.md) | Virtual sensors/actuators, interoperability, calibration, state estimation and safe commissioning | Project identity, time/units, validated models; physical control has a separate safety gate |
| [Plan 09 — Platform Expansion](files/Plan_09_Platform_Expansion.md) | Plugin/SDK compatibility, collaboration, cloud/distributed work, AR/VR and marketplace | Design interfaces early; implement extensions only when core contracts are stable |
| [Plan 10 — Functional Gearbox Demonstrator](files/Plan_10_Functional_Gearbox_Demonstrator.md) | Continuous cross-plan proving ground with independently testable engineering fixtures | Starts with project fixture and Plan 00 safety gate; unlocks capabilities as each foundation is ready |

### Supporting specifications

- [PRODUCT_VISION.md](PRODUCT_VISION.md) — product promise, target users, signature experience and non-goals.
- [FEATURE_REGISTRY.md](FEATURE_REGISTRY.md) — evidence-backed inventory with explicit unknown and verification states.
- [AGENT_EXECUTION_PROTOCOL.md](AGENT_EXECUTION_PROTOCOL.md) — end-to-end agent workflow, fallback rules and evidence requirements.
- [ARCHITECTURE_CONTRACT.md](ARCHITECTURE_CONTRACT.md) — ownership and interfaces between project, UI, geometry, solvers, AI and persistence.
- [VALIDATION_FRAMEWORK.md](VALIDATION_FRAMEWORK.md) — acceptance tiers, benchmark fixtures, tolerance policy and reporting.
- [RESOURCE_BUDGET.md](RESOURCE_BUDGET.md) — measured operating profiles, CPU/RAM/GPU/storage budgets and dependency policy.

## Cross-cutting decisions and guardrails

1. **Start with a verified inventory.** Preserve tracked, untracked and ignored user work; capture branch/remote/commit state and current build/test output before any integration work. Never blindly merge a branch based on a summary or file count.
2. **Reuse by adapter, not by duplication.** Keep SZM's project model, user workflows, domain links and verification rules under SZM control; integrate mature kernels/solvers behind small explicit interfaces. Do not select or install every candidate at once.
3. **Choose one authoritative representation.** Define ownership for parametric B-rep, mesh/tessellation, assembly graph, materials, units, simulation inputs/results and saved project state. Frontends and solver adapters must not create parallel “truths.”
4. **License and provenance gate.** At implementation time, pin an exact release/commit, inspect its complete license, dependencies, bundled assets and distribution obligations, and record the result in a software bill of materials. This is especially important for copyleft tools, Open CASCADE's exception terms, and OpenUSD's changed license text. A license label alone is not legal advice.
5. **No fabricated engineering results.** Every output needs units, assumptions, source, solver/version, convergence/quality status and uncertainty/limitations. Unsupported models must fail visibly or be labeled educational/approximate.
6. **Benchmark before claiming fidelity.** Use analytical solutions, published examples, mesh/time-step refinement and conservation checks. Solver integration is not validation or certification.
7. **Protect resource-constrained use.** Keep heavy solvers, model inference, large assets and cloud execution optional/on-demand; provide progress, cancellation, bounded memory and clear capability detection.
8. **Feature-complete means an end-to-end user workflow.** UI → authoritative project → engine/solver → result visualization → save/reopen → tests and regression evidence. A new endpoint, button, module, or passing isolated build is not completion.

## Dependency model: parallel tracks, gated increments

Do not treat the plans as a single waterfall. The required shared contracts and safety gates are prerequisites; domains that do not depend on one another can proceed as independent tracks once those contracts exist.

| Track | Can begin when | Depends on |
|---|---|---|
| P0 truthful health and safety | Immediately after baseline capture | Plan 00 |
| Project model and workspace decisions | Baseline is protected | Plan 01 |
| CAD and geometry experiments | Units/identity contract is drafted | Plan 02 |
| Assembly/part library | Port/geometry contracts are drafted | Plan 03 |
| Solver benchmarks | Units/result schema is drafted | Plan 04; does not need every CAD feature |
| Domain workspaces | Relevant input/output contracts exist | Plan 05; each discipline is gated independently |
| AI project read/understanding | Read-only project query contract exists | Plan 06; no dependency on unfinished chemistry/optics |
| Manufacturing workflows | Geometry, assembly and validation interfaces exist | Plan 07; no dependency on AI |
| Digital-twin playback/read-only telemetry | Project identity and timestamps are defined | Plan 08; physical write/control remains blocked by safety review |
| Plugin/SDK design | Core API and compatibility policy are defined | Plan 09; implementation can follow stable contracts |
| Gearbox slice | Minimal project fixture and honest-result gate exist | Plan 10; grows continuously as CAD, assembly and solver increments become ready |

Plan 10 is the shared integration test and usability proving ground from the start. It is not a parallel gearbox-only application and must not delay independent foundations. Each increment should exercise the current UI → project → engineering engine → result → persistence loop.

## P0 defects to contain before feature expansion

Baseline inspection found placeholders in `ai_service/main.py`: random material-property output, fixed failure probability and fixed optimization values; model loading was unfinished. It also found suppressed test failures in `.github/workflows/verify-stack.yml`, `szm_forge_pipeline.yml`, `integration.yml` and `full-build-release.yml`. Plan 00 replaces unsupported numerical success with explicit 503 responses, adds focused regression tests and removes masking from required test paths. Final hosted verification passed in [Full App Build & Release run 47693284309](https://github.com/Enigmaticzain/szm_forge/actions/runs/47693284309) with Python 70 passed/5 skipped, backend 7/7, UI 82/82, Playwright 3/3, and CTest 3/3; binary and packaged-AppImage clean-profile smokes also passed. [Integration Checks run 47693257498](https://github.com/Enigmaticzain/szm_forge/actions/runs/47693257498) passed. Optional skips remain explicit; required gates were enabled. The local host-specific WebKit/Snap launch failure is documented in Plan 00 and is not hidden or counted as a pass.

## Execution and trust specifications

Apply the workflow and contracts in the six supporting documents before large implementation batches. The code-review graph is preferred when available; if unavailable, record the exact failure and use bounded source/tests/build inspection instead. Do not equate imported libraries, endpoint existence or test presence with usable product capability.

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

## Next actions

1. Plan 00 is complete for the verified Linux x86_64 CI configuration; preserve its CI evidence and documented local WebKit limitation.
2. Begin Plan 01 project identity/persistence contracts and Plan 10 fixture/UI workflow work in small, independently verifiable increments alongside Plans 02–04.
3. Keep unverified hardware, cross-platform, solver-accuracy and end-to-end capability claims provisional until reproduced against their own acceptance criteria.
