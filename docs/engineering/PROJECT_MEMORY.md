# SZM Forge engineering memory

**Imagine Further. Build the Future.**

[Resume work or leave a report](../reports/README.md) · [Single execution plan](../../agent_plans/README.md) · [Working agreement](../../AGENTS.md) · [Owner decisions](../../agent_plans/record.json)

This page preserves engineering decisions and the experiments behind them. Use the plan for assignment order and the reports for results on specific revisions. If a claim here disagrees with a reproducible observation, preserve the discrepancy, identify the affected revision and request a correction.

**Starting a task?** Use the [technology guide](TECHNOLOGIES.md#choose-by-task) to find the relevant existing code, first experiment and failure check. Read only the matching section. The [offline controls](research/EVIDENCE.md) separate measured results from proposals.

## The question the product must answer

**If I change a part, what else changes, how much, and how do I know?** An inventor should be able to explore that question on a modest computer before paying to fabricate anything. Follow a single machine from requirements through design, simulation, manufacture, inspection, operation, maintenance and retirement. Let the user inspect the assumptions at each step, compare options and undo a decision.

A racing car, a precision lithography machine, a jet and a launch vehicle illustrate the intended depth. A credible first result is narrower. For a suspension corner, for example, can we change a hard point, recompute camber over travel, compare it with a reference trace, and explain which predicted loads are outside the measured range? A successful corner experiment supports only that configuration and range. A whole vehicle requires independent evidence across its other systems and their interactions.

The [product vision](PRODUCT_VISION.md) describes the destination. The [qualification criteria](QUALIFICATION.md) define the proof. The catalogue goal of at least 1,000 buildable choices across eight families counts valid, traceable combinations. A menu entry that fails construction earns no credit. The 75-day target guides capacity planning. It cannot substitute for test time or physical measurements.

## Why the project has one engineering record

A user can edit a part on the desktop, ask an assistant about its mass, inspect it in VR and reopen it after a crash. All four views need the same part ID, occurrence, revision, units and frame. A duplicate project store makes a plausible answer to the wrong question possible.

Use the [repository map](../development/REPOSITORY_MAP.md) to find the running path. The [architecture contract](ARCHITECTURE_CONTRACT.md) describes the intended boundaries. Verify each on the issued product, especially where older modules coexist.

| Decision | Consequence for implementation |
| --- | --- |
| Trace the installed desktop first | Follow the native launch and UI selection into the Workshop in `new ui/`. The separate `webui/` dashboard may have similar controls. Demonstrate that the shipped entry point reaches the change. |
| Preserve editable design intent | Keep feature parameters and exact geometry distinct from display meshes. Use typed edits, stable occurrence IDs and versioned persistence. Reopen an older document and check migration, undo and recovery. |
| Bind results to inputs | Freeze geometry, material state, boundary conditions, solver settings and versions. Reject late responses after an edit. A changed material can invalidate mass and a dynamic run while leaving dimensions valid. |
| Make AI decisions inspectable | Ask for missing constraints. Read current project values through bounded tools. Preview edits, check permissions and revision, validate, confirm where required and retain undo. Cite the measurement behind each numerical answer. |
| Connect the digital twin to a real asset | Record serial number, as-built deviation, sensor frame, units, timestamp, calibration and data quality. Separate measured channels, model predictions and residuals. Flag missing or stale samples. Never infer safe equipment operation from a virtual replay. |

## Small experiments that catch expensive mistakes

These are reference checks. Reproduce them on the candidate before claiming a pass. Use the [validation framework](VALIDATION_FRAMEWORK.md) to choose tolerances, an independent reference and a failure case before running.

| Experiment | What to measure and what it cannot establish |
| --- | --- |
| [Thread section](../../tests/test_thread_section.py) | For the simplified M8 × 1.25 single-start fixture, compare crest positions on the actual section with 1.25 mm spacing and a 60° profile. Reverse hand and inspect direction. Record thread class, root geometry, engagement and material as unknown when unspecified. Fatigue and preload require additional evidence. |
| [Plate exchange](../../tests/test_step_two_pass.py) | For a 100 × 60 × 6 mm plate with one 9 mm through-hole, the analytical volume is `36,000 − π × 4.5² × 6 ≈ 35,618.2965 mm³`. Compare the bore, axis and volume after two transfers. Two readers sharing the same kernel can share a bug. Keep the analytical check and explicitly identify mesh fallback. |
| [Assembly mass](../../tests/test_bom_density_replay.py) | Each solid 10 mm cube occupies 10⁻⁶ m³. Two at 7,800 kg/m³ weigh 15.6 g in total. Change one to 2,700 kg/m³ and expect 10.5 g. Remove its density and require an incomplete total. Reorder and reopen the occurrences. |
| [Gearbox](../../new%20ui/tests/e2e/gearbox-study.spec.ts) | With 1,440 RPM, 10 N·m, reduction 6 and assumed efficiency 95%, expect 240 RPM and 57 N·m. Reduction 4 gives 360 RPM and 38 N·m. Cancel an edit, then save and reopen. This checks propagation. Contact stress, heat loss distribution and service life need separate models. |

For life estimates, retain the load history, alloy condition, heat treatment, environment, property source and validity range. Separate calibration specimens from evaluation specimens. Quantify uncertainty and refuse extrapolation beyond supported conditions. Keep equipment control and machine-code dispatch disabled unless a separate reviewed safety case authorizes them.

## Research worth carrying forward

Start with the [source comparisons](SOURCES.md), [pinned files and terms](REUSE.md) and [feature reconstruction skill](../../.agents/skills/szm-feature-reconstruction/SKILL.md). These sources are candidates. Verify upstream revisions and licenses for code, tables, datasets, models and nested assets separately. Prefer an existing Forge path, then a public API behind a small adapter. When compatible source reuse makes sense, retain the smallest useful implementation, tests, notices and modification history.

| Engineering question | Useful starting point and independent check |
| --- | --- |
| Does this component really fit? | Compare CadQuery and Open CASCADE geometry with a dimensioned drawing or measured part. Inspect FreeCAD Fasteners and cq_warehouse family rules separately from the rights to dimension tables. |
| Does a mechanism move as intended? | Compare Project Chrono with the same joint frames and travel. Check a known pose and a measured trace. For structural work, test a Gmsh and CalculiX path against an analytical beam, equilibrium and mesh refinement. |
| Can we trust the thermal or flow prediction? | Compare OpenFOAM pressure loss with a known regime. Check CoolProp state, units and range. Use the [heater records](REUSE.md#heating-data-checks) for their documented tasks. An import test alone cannot qualify a cooling duct. |
| Can the assistant make a useful change offline? | Evaluate a small llama.cpp and Qwen candidate on held-out Forge operations. Pin weights, tokenizer and quantization. Score correct edits, citations, units, refusals, stale revisions, undo, latency and peak memory. Keep a deterministic control. |
| Can this asset be used in an engineering project? | Examine the [NVIDIA SimReady dataset](https://huggingface.co/datasets/nvidia/simready-assets) one manifest at a time. Start with the [owned bearing fixture](../../tests/test_simready_manifest.py). Check dependency hashes, scale, permission to view, modify and redistribute, then verify collision, inertia and material independently. A texture supplies no density. Keep live provider results separate from offline tests. |

For closed features, observe permitted examples, change one input at a time and document an independent behavioral specification. The [Reverse Engineer Anything procedure](../../.agents/skills/szm-feature-reconstruction/SKILL.md#reverse-engineer-anything) covers read-only inventory of owned local artifacts. The [inspection record](REUSE.md#inspection-record) explains why a STEP file needed a geometry reader. Never recover private source, bypass access controls or run untrusted artifacts.

## Failures that changed how we work

- **A build can be green while a user sees yesterday’s UI.** [Combined product review #111](https://github.com/Enigmaticzain/szm_forge/pull/111) and [download replay #113](https://github.com/Enigmaticzain/szm_forge/pull/113) link source, native build ID, UI digest and package bytes. Check the actual executable from a clean profile. An old CAD service on port 8010 could also answer a probe. Verify service identity before trusting its results.
- **Correct numbers can describe the wrong physical size.** [Mixed-unit repair #109](https://github.com/Enigmaticzain/szm_forge/pull/109) and the [example replay](../../new%20ui/tests/e2e/open-example.spec.ts) show why coordinates need an explicit frame. A 50 mm displacement in a metre-based record must become 0.05 m. Verify stable IDs after reopening.
- **Parallel work can hide gaps.** [The return comparison](reviews/SET_10.md) records branches with different assumptions. [Scheduling review #115](https://github.com/Enigmaticzain/szm_forge/pull/115) explains why a stable assignment ID may differ from its execution batch. Use the generated schedule. Review overlapping proposals once and replay every mandatory check on the combined revision. Keep failed and stopped attempts visible in the [reports](../reports/README.md).
- **Evidence has a boundary.** An extracted AppImage launch does not prove that FUSE mounting works. A hosted benchmark cannot establish performance on a particular laptop. An emulator cannot qualify headset scale, tracking loss or AR recovery. Preserve the host, device, runtime, settings and limits with each result.

## Leave the next agent a decision they can use

Follow the [resource budget](RESOURCE_BUDGET.md) and [compute guidance](../agent-resource-sharing/README.md). Default to two local build jobs and existing CI. Get approval for expensive installs, downloads, model training, paid APIs and new cloud jobs including Colab or Kaggle. Never send private projects or credentials to a provider. Compute access and assistant quotas are separate.

In the assigned report, preserve **the question, options considered, pinned source and rights, fixture, expected and observed values, cost, decision, limits and what would change the decision**. Include the exact revision, test commands, negative case, unresolved issue, next owner and resume command. Preserve unsuccessful research so the next agent can avoid repeating it. Link any regression to the [defect register](DEFECTS.md) and proposed retest. Submit durable changes to this page or a shared contract for separate review. Keep raw private data out of Git.
