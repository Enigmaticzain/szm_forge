# Plan 06 — Grounded Engineering AI

**Priority:** P2 · **Status:** Proposed · **Depends on:** Plan 01's read-only project query contract for basic AI; specialized skills depend only on their relevant validated domain interfaces.

## Outcome

SZM AI can inspect project state, cite sources, call constrained engineering tools, explain validated outputs and request approval for consequential actions without inventing calculations or silently changing the project.

## Work packages

1. Audit actual AI endpoints, model/runtime configuration, retrieval sources, prompts, training sets, provider behavior and data retention. Plan 00 immediately disables verified false-output paths; this phase builds validated replacements.
2. Define on-demand specialized modules with typed capability manifests: project understanding, engineering knowledge, visual perception, causal reasoning, design generation, simulation/verification and learning.
3. Implement intent/task routing from user request + project state + available tools to a reviewable plan; reject missing inputs, unsupported domains and out-of-range values before tool execution.
4. Add visual understanding over the actual engineering viewport/documents, grounded to project entity IDs with uncertainty. Never infer unobserved loads or material values from appearance.
5. Ground explanations in versioned sources and project facts; cite equations, assumptions, units, provenance, solver version and unknowns.
6. Define tool permissions, preview, project revision check, validation, user confirmation and audit for every mutation. Read-only understanding precedes CAD edits, simulation requests and physical actions.
7. Add causal reasoning and engineering design iteration only where underlying models are validated; compare options using actual solver evaluations.
8. Learn from demonstrations and results via consented, privacy-minimized, provenance-tagged traces; distinguish validated outcomes, failed attempts, synthetic data and user corrections.
9. Evaluate on real app tasks; sandbox generated code/capabilities and require tests, review and manual approval before integration.
10. Measure local/hosted models as optional resource profiles. Review model-weight, dataset, embedding and runtime terms independently.

## Acceptance criteria

- AI can cite the exact selected project revision and relevant evidence or state that evidence is unavailable.
- A tool call validates parameters, shows a preview, executes through the canonical project API, and can be undone where supported.
- Regression evaluations catch fabricated numerical results and unsupported claims.
- Model/provider unavailability and tool failures are surfaced; no success-shaped fallback occurs.
- No model trains or stores user data without explicit consent and documented retention controls.
- Project-understanding tests run on a small canonical fixture without requiring any domain solver and cite the exact project revision.
- Router tests cover multi-step planning, tool availability, out-of-domain requests, permission refusal, stale project state and provider failure.
- Visual, causal, design-generation and learning abilities have distinct registry entries and cannot inherit verification status from text retrieval.

## Risks and controls

Hallucinated safety claims, prompt injection from untrusted project data, leakage of proprietary designs, model license restrictions and low-resource performance. Treat imported documents as untrusted; enforce tool allowlists, content boundaries, privacy controls and policy-based confirmation.

## References / evidence

- Local: `src/AI/`, `ai_service/`, `MACHINE_LEARNING_SYSTEM.md`, `LEGENDARY_AI_ARCHITECTURE.md`; documentation describes ambitions and is not proof of validated behavior.
- User assessment's specific placeholder findings are unverified inputs; add source-level tests in the audit before remediation.
- llama.cpp docs/license: https://github.com/ggml-org/llama.cpp ; https://raw.githubusercontent.com/ggml-org/llama.cpp/master/LICENSE (MIT observed for runtime only).
- Model card/data/model-weight licensing must be reviewed independently for each model.
- Agent evidence, permission and fallback rules: [AGENT_EXECUTION_PROTOCOL.md](../AGENT_EXECUTION_PROTOCOL.md); validation gates: [VALIDATION_FRAMEWORK.md](../VALIDATION_FRAMEWORK.md).
