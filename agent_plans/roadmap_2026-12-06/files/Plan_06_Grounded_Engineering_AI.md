# Plan 06 — Grounded Engineering AI

**Priority:** P2 · **Status:** Proposed · **Depends on:** Plans 00–05.

## Outcome

SZM AI can inspect project state, cite sources, call constrained engineering tools, explain validated outputs and request approval for consequential actions without inventing calculations or silently changing the project.

## Work packages

1. Audit actual AI endpoints, model/runtime configuration, retrieval sources, prompts, training sets, placeholder paths, provider behavior and data retention. Verify the assessment's reported random/hard-coded outputs rather than assuming them.
2. Define an AI tool contract over the canonical project API: typed arguments, permission scopes, dry-run preview, project revision, validation result, user confirmation and auditable execution.
3. Ground answers in versioned engineering sources and current project facts; return citations, units, assumptions, confidence/unknowns and clear unsupported-domain responses.
4. Integrate read-only project understanding first; then safe parameter edits and CAD generation; then simulation job requests. Require confirmation for destructive, external, costly or physical actions.
5. Replace any fabricated placeholder outputs with unavailable/not-implemented errors or clearly labeled demonstration-only results.
6. Build an evaluation suite from actual user tasks: intent → spec → tool plan → execution → independently checked result → correction/failure.
7. Collect consented, privacy-minimized training/evaluation traces only after validation; separate synthetic examples from measured engineering data.
8. Evaluate local inference as an optional resource mode, measuring latency/memory/quality on the actual hardware. Validate model-weight terms separately from inference-runtime licenses.
9. Sandbox generated code and capability proposals, run static/dynamic tests, and require human review before integration.

## Acceptance criteria

- AI can cite the exact selected project revision and relevant evidence or state that evidence is unavailable.
- A tool call validates parameters, shows a preview, executes through the canonical project API, and can be undone where supported.
- Regression evaluations catch fabricated numerical results and unsupported claims.
- Model/provider unavailability and tool failures are surfaced; no success-shaped fallback occurs.
- No model trains or stores user data without explicit consent and documented retention controls.

## Risks and controls

Hallucinated safety claims, prompt injection from untrusted project data, leakage of proprietary designs, model license restrictions and low-resource performance. Treat imported documents as untrusted; enforce tool allowlists, content boundaries, privacy controls and policy-based confirmation.

## References / evidence

- Local: `src/AI/`, `ai_service/`, `MACHINE_LEARNING_SYSTEM.md`, `LEGENDARY_AI_ARCHITECTURE.md`; documentation describes ambitions and is not proof of validated behavior.
- User assessment's specific placeholder findings are unverified inputs; add source-level tests in the audit before remediation.
- llama.cpp docs/license: https://github.com/ggml-org/llama.cpp ; https://raw.githubusercontent.com/ggml-org/llama.cpp/master/LICENSE (MIT observed for runtime only).
- Model card/data/model-weight licensing must be reviewed independently for each model.
