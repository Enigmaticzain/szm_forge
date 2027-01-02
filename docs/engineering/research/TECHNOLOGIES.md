# SZM Forge technology guide

Recovered from [#120](https://github.com/Enigmaticzain/szm_forge/pull/120) at `1b3172c70232afc8b42d8c09eb96dd4f125a2ad9`. Historical trials and reported terms only. Check [current lookup](README.md) for holds and newer revisions.

**20 December 2026** · [Source and license register](REGISTER.md) · [Reproducible results](EVIDENCE.md) · [Existing implementations](../REUSE.md) · [Resource limits](../RESOURCE_BUDGET.md)

**For any task**, identify the part of the workflow that is slow, unreliable or missing. Use one matching row below. Check the issued revision and current implementation first. If the task needs no new tool, continue with the existing path. This guide supplies experiments. The [single plan](../../../agent_plans/README.md) controls assignment, ownership and order.

## Choose by task

| If the task involves… | First move | Read next |
|---|---|---|
| Slow C++ builds or repetitive agent work | Time one edit. Compare Ninja, then ccache. Use scoped syntax search. | [Build trials](DELIVERY.md#find-the-shortest-trustworthy-loop) |
| API breakage and UI regressions | Compare the local OpenAPI contract, generate typed checks and replay the mixed-unit edit. | [Delivery checks](DELIVERY.md) |
| Natural language to CAD or machining dimensions | Turn the request into typed parameters and test the exact part against independent geometric requirements. | [Plate trial](DELIVERY.md#from-a-request-to-a-checked-part) |
| Large assemblies, scans and XR | Instance display meshes, accelerate picking and verify scale and occurrence identity. | [Viewport trial](DELIVERY.md#keep-complex-assemblies-usable) |
| Assistant accuracy, tool calls and grounding | Retrieve current evidence by ID and revision. Try a constrained local model only on unresolved cases. | [45.001 to 47.002](ASSISTANT.md#make-a-matched-comparison) |
| Training time, memory and evaluation | Match adapter to base, inspect labels, remove padding and group related designs before tuning. | [48.004 and 53.001](ASSISTANT.md#optimize-a-justified-training-run) |
| Video, robotics and JEPA | Compare marker tracking with a frozen image encoder and a frozen video encoder on unseen mechanisms. | [JEPA comparison](PREDICTION.md#which-jepa-fits) |
| Simulation, optimization or learned fields | Exploit problem structure and reuse validated calculations before paying to train a surrogate. | [Solver choices](PREDICTION.md#reduce-solver-calls-before-training-a-surrogate) |
| Telemetry, maintenance and digital twins | Align recorded channels, then test residuals against held-out operating runs. | [Twin trial](PREDICTION.md#make-twin-data-reusable) |
| Choosing any dependency or model | Check pinned code terms, actual weight files and inputs separately. Respect restricted entries. | [67 repositories and 8 model cards](REGISTER.md) |

## Highest-value findings

1. **Protect the next training run.** The trainer defaults to SmolLM2. The adapter provider defaults to Qwen. [Verify the configured pair, label construction and split](ASSISTANT.md#read-the-current-code-before-a-run) before allocating hardware. On synthetic lengths, dynamic padding avoided 43.75% of positions. Wall-time savings remain unmeasured.
2. **Use the cheapest valid calculation.** On the checked one-dimensional fin, nine solver calls and a 257-point sweep selected the same threshold. The known monotonic response makes this possible. [Reproduce the comparison](EVIDENCE.md#thermal-threshold).
3. **Use JEPA where visual context matters.** Two gearbox cases had equal speed and different calculated losses. A video model could help locate a motion event. Require load evidence to explain the loss. [See the control](EVIDENCE.md#gearbox-ambiguity).
4. **Make optimization report real results.** The current Optuna path can show formula-derived stress and mass from the last trial. [Bind every displayed quantity to its solver result and replay the winner](PREDICTION.md#gearbox-optimization-with-evidence).

## How to use the research

This is a targeted review of public source, model cards, methods and Forge code at [6515c4fb](https://github.com/Enigmaticzain/szm_forge/commit/6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd). It favors free local paths, credible upstream evidence and a reversible trial against existing code. It covers selected recent research and mature controls. Treat the shortlist as research. Approve dependencies separately. A free license does not supply free hardware, storage or hosted inference.

Record the comparison in the [existing task return](../../reports/README.md). Include the bottleneck, tested revision, fixture, control, single change, licenses, hardware, measured result, rejection case and rollback. Compare at equal quality. Keep failed attempts and say what remains untested. Follow [validation levels](../VALIDATION_FRAMEWORK.md) and the [working agreement](../../../AGENTS.md). Keep heavy installs, training and cloud execution within the approved scope. No task needs to read the whole register.
