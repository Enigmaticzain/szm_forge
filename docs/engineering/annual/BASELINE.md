# Engineering baseline and skill coverage

Supplement to the [architecture audit](../../reports/ops-planning-2027/architecture.md) for weeks 18–52. Baseline d460619d3b59452c34334a6e7846a3cb313b80fb. Compared at dfcb62a5746d6cb80b03b8b851aa289d07672190 with no tracked changes in ai_service, cad_service, src, tests or the runtime manifest script. Repeat against the issued product revision. Paths in tables are repository relative. Maturity follows the architecture audit. Targets require fresh independent replay. No installed, device or physical qualification inferred.

## Direct checks

From the checkout with the cloud mesh environment and SciPy 1.18.1, these two files returned **13 passed**. Python registry fixtures and runtime file selection were exercised. Native parity, UI dispatch and shipped binaries remain open.

```sh
../forge-mesh/bin/python -B -m pytest -q -p no:cacheprovider ai_service/tests/test_plan04_solvers.py tests/test_package_runtime_manifest.py --tb=short
```

In the solver test file, lines 229, 301 and 336 cover modified nodal analysis, thermal conduction and Darcy losses. Preserve the transitional-flow rejection and explicit approximation warning. Line 375 deliberately expects 3D Navier–Stokes unavailable and fatigue S–N, material plasticity, frictional contact, large deflection, transient 3D radiation and loss-to-heat coupling unsupported. **Passing these checks means refusal works.** Add positive controls for any newly enabled capability and retain refusal outside its supported envelope.

A second local probe reproduced a false assurance risk. The CNC validator returns invalid at 10 mm thickness and valid at 50 mm even with the additional undercut flag. Both say no undercuts detected. This synthetic flag is ignored and the implementation supplies a fixed pass without a geometric test. Preserve the failure as an acceptance blocker for tool access.

```sh
python3 -B - <<'PY'
from ai_service.manufacturing_pipeline import ManufacturabilityValidator as V
for params in [dict(thickness=.01), dict(thickness=.05, undercut=True)]:
    print(V.validate_design("Bracket", params))
PY
```

## Implementation boundary and qualification queue

| Weeks and target | Evidence and missing proof |
|---|---|
| 18–21 M3 → M5 | Native src/Fluids/FluidDynamicsEngine.cpp:175 calculates area times speed and density times flow. src/Thermal/ThermalSolver.cpp:231,413 exposes steady and transient paths. Cross-check against the Python registry on identical fluids, BCs, units and mesh. Run ai_service/tests/test_group05_cfd.py separately. Require a measured or independently tabulated fan curve, pressure residual and grid study before duct claims. |
| 22–24 M3 → M5 | src/Electrical/MNASolver.cpp:38,83 stamps and solves. src/Simulation/Scheduler.cpp:117 advances jobs. In src/Simulation/CouplingManager.cpp:117 the fluid transfer relaxes toward 293.15 K using fixed h=10 and Cp=500, clamped at ambient. Exercise a 12 V, 2+4 Ω divider and verify 2 A, then test time refinement and a thermal interface ledger. This relaxation cannot establish conservative CFD transfer. |
| 25–26 M2 → M5 | ai_service/batch_simulator.py:12 samples thickness and load with global randomness and an empty geometry path. Require saved seed, exact geometry, load units and identical reference inputs. Repeat the 38 kW pack fixture at 100 A with 2 kW losses and a changed cooling boundary. |
| 27–31 M2 → M5 | ai_service/knowledge_graph.py:495 exposes search. ai_service/tool_registry.py:198 verifies tools. Test access before ranking, stale approvals and rollback separately. Use ai_service/tests/test_group13_kg.py and test_llm_provider.py in that directory. See [adapter discrepancy](../../reports/ops-planning-2027/research/README.md). |
| 32–34 M2 → M5 | In ai_service/physics_ml_engine.py:61 the standalone engine saves JSON examples, assigns constant losses and predicts 4x with a stored model or 3x otherwise. Treat as a placeholder. Test two incompatible target slopes on disjoint families and require fitted outputs, learned artifact identity and out-of-range refusal. Examine ai_service/tests/test_plan05_machine_learning.py independently. |
| 35,46 M3 → M5 | src/Assembly/KinematicSolver.cpp:56 iterates mate residuals. Missing bodies skip rows and an empty constraint set returns success. Extend tests/test_kinematic_solver_phase02.cpp with an unresolved mate. Require explicit unknown state, measured travel and a separate dynamic reference for quarter-car modes. |
| 36–39 M2 → M5 | src/DigitalTwin/DigitalTwinManager.cpp:20,47 registers and updates assets. Exercise ai_service/tests/test_group09_iot.py before joining telemetry. Require replacement serial lineage, missing intervals and independent withheld residuals. A registry entry supplies no lifetime evidence. |
| 40–41 M3 → M5 | cad_service/main.py:3489 rejects stale drawing revisions. Replay tests/test_cad_drawing_9001.py with ezdxf for 100×60×6 mm plate, 9→10 mm bore and lost reference. Test STEP via tests/test_exact_primitive_exports.py separately. The mesh environment lacked ezdxf and CadQuery. src/DigitalTwin/ToleranceAnalysis.cpp:8 randomly perturbs vertices. Keep nominal model immutable during inspection and compare against traceable probes. |
| 42–43 M2 → M5 | ai_service/main.py:1001 calls the probed validator. ai_service/manufacturing_pipeline.py:117 provides fallback paths and assumes metres for unrecognized units. Reject ambiguous units and verify swept volume. Run ai_service/tests/test_group11_manufacturing.py. Require independent queue conservation on a blocked conveyor. No machine actuation. |
| 44–45 M3 → M5 | new ui/src/components/VirtualWorkshopViewport.tsx:192 constructs XRSessionManager. new ui/src/workshop/virtualWorkshop/xr.ts:92 requests a session. Test denial, loss of tracking and a 100 mm block on actual supported devices. Compare occurrence IDs with tests/test_workshop_mesh_render.cpp in the separate native path. |
| 47–48 M2 → M5 | src/Materials/MaterialDatabase.cpp:15 reads optional source metadata. tests/test_traceable_materials.py distinguishes assumed density and unknown material. Reconcile each property with temperature, revision and distribution rights before mount analysis. Require measured isolation transfer and coupled energy closure. Civil certification and complete cell performance remain open. |
| 49–52 M3 → M5 | Runtime selection passed. Replay tests/fixtures/workshop_identity with fresh and stale UI against scripts/verify_workshop_identity.py. Follow [release gates](RELEASE.md) on real installations. The policy in [qualification](../QUALIFICATION.md) specifies targets including 1,000 choices in eight families. Independently count valid configurations and inspect samples before claiming coverage. |

Unless listed under direct checks, tests above are replay targets. These planning rows do not establish caller reachability beyond the paths specifically traced.

## Skill inventory against directive §16

For A read `.agents/skills/NAME/SKILL.md`. For C and G read `.claude/skills/NAME/skill.md` and `.gemini/skills/NAME/SKILL.md` respectively. The anatomy copies compare identical. The four graph workflow pairs use different name metadata. Read the Markdown directly if native loading fails.

| Original name | Location and observed procedure | Additional evidence needed |
|---|---|---|
| szm-feature-reconstruction | A, trace a user action and inspect permitted reuse | Pin exact module, dependency rights and independent behavior test. |
| forge-agent-resource-sharing | A, sanctioned compute and agent_handoff.py | Prove sanitized recovery by a second operator. |
| anatomy-mechanical-visualization | A C G, isometric projection and gear rendering | Verify physical scale and picking independently. |
| hf-cli | A, Hub and cache operations | Pin artifact revisions and obtain explicit permission before transfer. |
| huggingface-datasets | A, subset and split inspection via Viewer | Check lineage leakage, rights and local replay. |
| huggingface-llm-trainer | A, TRL and Unsloth job guidance | Require approved budget, offline control and adapter compatibility. |
| debug-issue | C G, search nodes and trace callers | Supply failing fixture and fixed replay. |
| explore-codebase | C G, graph stats and navigation | Confirm actual runtime entry and branch. |
| refactor-safely | C G, suggested changes and dependency analysis | Verify public contracts and recovery after failed migration. |
| review-changes | C G, risk-scored diff and impact | Require independent reviewer, changed-case test and evidence. |

The nine new A skills use step 2 for domain work. Apply forge-record for revision and custody, forge-solid for topology and exchange, forge-assembly for frames and motion, forge-solver for dimensional balances, material limits and numerical verification, forge-intelligence for rights and blind evaluation, forge-signal for calibration and censoring, forge-production for datums and inspection, forge-scene for interaction and XR, and forge-delivery for package identity and notices. Carry outputs through their control and failure sections. Verify the step, output and receiving code decision in each generated brief.

Graph unavailable? Use `git grep -n 'RegisterAsset' -- src tests`, follow both definitions and callers, capture the exact SHA and reproduce the behavior. For scientific literature and upstream discovery the source register still needs primary evidence, alternative comparisons and reproducible module selection. A generic worked example cannot qualify every specialized physics regime. Outstanding checks include offline replay of all skills, independent domain review and explicit resource and recovery controls in older procedures.
