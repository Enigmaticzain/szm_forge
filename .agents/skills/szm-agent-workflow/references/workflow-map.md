# SZM Agent Workflow — reference map

Use this map when no selector is available. Existing Forge authority comes
first: [AGENTS.md](../../../../AGENTS.md), [project knowledge](../../../../docs/engineering/PROJECT_MEMORY.md),
[validation](../../../../docs/engineering/VALIDATION_FRAMEWORK.md) and the
existing task report. Examples here are research references, not Forge policy.

| Task | Read only the relevant reference |
|---|---|
| Reduce repeated context and token waste | [Context budget](upstream/skills/context-budget/REFERENCE.md), [iterative retrieval](upstream/skills/iterative-retrieval/REFERENCE.md), [strategic compaction](upstream/skills/strategic-compact/REFERENCE.md) |
| Choose open-source components | [Research before code](upstream/skills/search-first/REFERENCE.md); existing Forge reconstruction and reuse skill overrides installation guidance |
| Limit change blast radius and contract drift | [Change impact](upstream/skills/change-impact/REFERENCE.md), [contract first](upstream/skills/contract-first/REFERENCE.md) |
| Optimize measured cost and performance | [Content hash cache](upstream/skills/content-hash-cache-pattern/REFERENCE.md), [prompt caching](upstream/skills/prompt-caching-strategy/REFERENCE.md), [cost-aware pipeline](upstream/skills/cost-aware-llm-pipeline/REFERENCE.md), [benchmark loop](upstream/skills/benchmark-optimization-loop/REFERENCE.md), [baseline](upstream/skills/benchmark/REFERENCE.md), [latency](upstream/skills/latency-critical-systems/REFERENCE.md), [performance review](upstream/agents/performance-optimizer.md) |
| Design and measure SZM AI's agent runtime | [Harness construction](upstream/skills/agent-harness-construction/REFERENCE.md), [agent engineering](upstream/skills/agentic-engineering/REFERENCE.md), [agent evaluation](upstream/skills/agent-eval/REFERENCE.md), [agent failure diagnosis](upstream/skills/agent-introspection-debugging/REFERENCE.md) |
| Agent and MCP trust boundaries | [Agent security hardening](upstream/skills/agent-security-hardening/REFERENCE.md), [MCP dependency review](upstream/skills/mcp-dependency-review/REFERENCE.md) |
| Testing and reliable errors | [AI regression testing](upstream/skills/ai-regression-testing/REFERENCE.md), [TDD](upstream/skills/tdd-workflow/REFERENCE.md), [verification](upstream/skills/verification-loop/REFERENCE.md), [error handling](upstream/skills/error-handling/REFERENCE.md), [silent failures](upstream/agents/silent-failure-hunter.md) |
| Independent lanes and scoped work | [Parallel execution](upstream/skills/parallel-execution-optimizer/REFERENCE.md), existing Forge resource-sharing skill and single plan |
| CAD/FEA C++ code and tests | [Modern C++ standards](upstream/skills/cpp-coding-standards/REFERENCE.md), [C++ tests](upstream/skills/cpp-testing/REFERENCE.md), [C++ reviewer](upstream/agents/cpp-reviewer.md) |
| Backend Python / FastAPI | [FastAPI](upstream/skills/fastapi-patterns/REFERENCE.md), [Python testing](upstream/skills/python-testing/REFERENCE.md), [FastAPI reviewer](upstream/agents/fastapi-reviewer.md) |
| React / TypeScript UI | [TypeScript](upstream/skills/typescript-patterns/REFERENCE.md), [React tests](upstream/skills/react-testing/REFERENCE.md), existing Forge UI contracts |
| ML training and inference | [PyTorch](upstream/skills/pytorch-patterns/REFERENCE.md), [ML engineering](upstream/skills/mle-workflow/REFERENCE.md), [ML reviewer](upstream/agents/mle-reviewer.md), existing Forge HF skills |

## Decisions on imported capabilities

- **Use directly:** The dependency-free retrieval algorithm is vendored as a
  code module and invoked by the local selector against a curated Forge
  metadata catalog. It performs lexical and character n-gram matching; it
  does not download embeddings, read source trees, call models or execute skills.
- **Adapt on demand:** The selected 31 workflow/stack guides, 5 review
  checklists and 3 supporting documents are preserved verbatim as reference
  material. Cross-links to non-vendored upstream components are source leads;
  consult the [pinned source manifest](upstream/PROVENANCE.json), not a second
  install process. No reference file is an automatically loaded SKILL.md.
- **Do not duplicate:** Upstream queue/orchestration, repo planning, handoff
  state, agent installer, MCP registry, autonomous learning hooks and generic
  Git commands would overlap or violate Forge's plan, task ownership and
  approval contract. Reuse existing Forge tools instead.
- **Defer:** Provider-specific cost claims, imported dependencies, runtime
  agents, cloud compute, automatic memory and hooks need independent review
  and explicit authorization. Do not infer actual savings without measuring.
- **Research only:** External/third-party derived or unrelated domain skills
  were not vendored. If needed, review the original source and licensing
  before adoption.

## Outcome metrics for future trials

Compare one controlled agent run without the selector and one with it, using
the same task definition, base commit, models and acceptance checks. Record
observed context tokens (native meter, if available), input/output/cached
tokens where provided, total elapsed time, relevant references read, retries,
cost (if applicable), and pass/fail. Include a task with irrelevant input and
one with missing required context. The selector should abstain or suggest a
reviewable file, never silently claim it proved engineering correctness.
