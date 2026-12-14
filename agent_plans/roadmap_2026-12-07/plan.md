# SZM Forge — Master Execution Roadmap (2026-12-07)

**Status:** current execution roadmap; updated December 8 after G0 promotion via PR #16. Supersedes December 6 execution order/status, preserves product scope and history. This is a plan, not a capability certification. Goal: one engineering environment for editable CAD, machine assembly, validated physics, multidisciplinary engineering, grounded AI, manufacturing, digital twins, optional virtual workshop and ecosystem. Gearbox is a proving ground, not a separate app.

## Read first

- [Baseline evidence and dependency gates](BASELINE_AND_GATES.md)
- [Parallel execution and agent assignments](EXECUTION.md)
- [Agent task, branch, and review workflow](../../docs/development/AGENT_WORKFLOW.md)
- [Legacy technical plan crosswalk](TECHNICAL_PLAN_CROSSWALK.md)
- Prior supporting specs: [Product vision](../roadmap_2026-12-06/PRODUCT_VISION.md), [Architecture contract](../roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md), [Validation framework](../roadmap_2026-12-06/VALIDATION_FRAMEWORK.md), [Agent execution protocol](../roadmap_2026-12-06/AGENT_EXECUTION_PROTOCOL.md), [Resource budget](../roadmap_2026-12-06/RESOURCE_BUDGET.md), [Feature registry](../roadmap_2026-12-06/FEATURE_REGISTRY.md). The integrated registry is linked in baseline evidence; the older main registry predates integration. Architecture decisions remain proposed until reviewed.

## Plans

| ID | Plan | Priority | Recommended agent | First independent batch |
|---|---|---|---|---|
| 00 | [Release integration and repository quality](files/Plan_00_Release_Integration_and_Repository_Quality.md) | P0 | Copilot/local Codex; Arena audit | 00A promotion, 00B inventory |
| 01 | [Canonical project and application](files/Plan_01_Canonical_Project_and_Application.md) | P0 | Codex architecture, Arena adapters | 01A contracts |
| 02 | [Professional CAD and parametric geometry](files/Plan_02_Professional_CAD_and_Parametric_Geometry.md) | P1 | Arena CAD | 02A exact kernel |
| 03 | [Mechanical construction and assemblies](files/Plan_03_Mechanical_Construction_and_Assemblies.md) | P1 | Arena mechanical | 03A parts and ports |
| 04 | [Validated physics and external solvers](files/Plan_04_Validated_Physics_and_External_Solvers.md) | P1 | Arena physics | 04A actual solver runs |
| 05 | [Multidisciplinary engineering](files/Plan_05_Multidisciplinary_Engineering.md) | P1 | Arena domain sessions | 05A independent fixtures |
| 06 | [Grounded engineering AI](files/Plan_06_Grounded_Engineering_AI.md) | P0 safety/P2 expansion | Codex integration, Arena evaluation/tools | 06A safety review, independent evaluation |
| 07 | [Manufacturing and optimization](files/Plan_07_Manufacturing_and_Optimization.md) | P2 | Arena manufacturing | 07A machine profiles |
| 08 | [Digital twins, robotics and engineering assets](files/Plan_08_Digital_Twins_Robotics_and_Engineering_Assets.md) | P2 | Arena assets/twin | 08A replay/asset inspection |
| 09 | [Virtual workshop and platform expansion](files/Plan_09_Virtual_Workshop_and_Platform_Expansion.md) | P2 workshop/P3 platform | Arena XR; Codex security review | 09A desktop acceptance |
| 10 | [Functional gearbox and engineering acceptance](files/Plan_10_Functional_Gearbox_and_Engineering_Acceptance.md) | Continuous P1 | Arena acceptance; Codex review | 10A test fixtures |
| 11 | [Agent resources, open source and compute](files/Plan_11_Agent_Resources_Open_Source_and_Compute.md) | P1 infrastructure | Arena resources; local account review | 11A/C registry and runners |

## Delivery order

1. Promote one reviewed candidate (00A), freeze shared contracts (01A); independent CAD, mechanical, physics, AI safety/evaluation and resource work can proceed simultaneously.
2. Integrate 01B/02B/03B/04B in small slices; Plan10 continuously verifies actual application. Dependencies apply to batches, not whole plans.
3. Add independent domain workflows (05), grounded tools (06), manufacturing (07), twins/assets (08) and existing workshop (09) as required contracts pass.
4. Advanced physics, machining, robotics, public SDK/collaboration/marketplace only with own evidence. No production certification without independent qualification.

## Non-negotiable rules

Reuse first; one authority per domain; explicit unit/frame/revision; no fabricated results; source/license/hash/version records; optional heavyweight tools; user consent; actual UI→project→engine→result→persistence acceptance. Preserve history and previous work. Do not accidentally execute old technical Plan03 (FEA) as current roadmap Plan03 (mechanical). Test counts are not a percentage of product completion.
