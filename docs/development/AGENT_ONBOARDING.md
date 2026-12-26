# SZM Forge — start here for a new agent

**Imagine Further. Build the Future.**

If you received only the repository URL and a task, you have enough to begin discovery. You do not need a previous chat, a particular AI subscription, an agent-specific plugin or the founder's computer. **Read [AGENTS.md](../../AGENTS.md) in full before changing anything.** This guide routes you to existing authority; it does not assign work, change the plan, approve a release or certify a result.

## 1. Understand what the founder is building

SZM Forge is an engineering platform, not just a CAD editor, simulation viewer, chatbot or collection of disconnected demos. The goal is to let a person design a real machine, understand it, test changes virtually, prepare to build it, and keep improving and maintaining the physical machine using the same engineering record.

The desired experience is accessible to a beginner on a modest computer, and sufficiently precise and inspectable for a specialist. A visual control should expose the real engineering parameter. A result should explain its source, units, assumptions, uncertainty, validity and dependencies. An advanced feature is valuable only if it works through the supported application.

| Product direction | What good implementation means |
|---|---|
| Design and component library | Editable, dimensioned geometry; sourced and parametric parts, materials, ports, fits, fasteners, tolerances, drawing and BOM; import/export without silently losing engineering intent. |
| Mechanical and multidisciplinary engineering | Assemblies, joints, motion, loads, electrical systems, thermal/fluid/structural models and relevant material/environment effects share explicit interfaces and units. Use the right solver and state the supported physical envelope. |
| Virtual experiments and optimization | Change requirements or parts; recompute affected results; compare alternatives with independent benchmarks, appropriate fidelity, costs, uncertainty and constraints. Do not confuse simulated predictions with physical measurements. |
| Engineering AI (SZM AI) | Understand the project and engineering intent; ask for missing data; reason with real geometry, materials, tools, calculations and references; propose and preview typed edits; validate permission, revision and constraints; support undo. Evaluate the actual engineering task, not only conversation quality. |
| Digital twin and immersive workshop | The same machine identity, geometry, state, axes, scale and results in desktop and eventual AR/VR workflows. Link as-built records and calibrated sensor data to models, discrepancies, maintenance and service-life estimates only within qualified limits. |
| Long-term industrial ecosystem | Move toward requirements, design, verification, manufacturing preparation, supply, installed assets and lifecycle maintenance; later interoperable extensions and marketplace where justified. These are directions, not features declared complete or immediate assignments. |

The ambitious endpoint is increasingly comprehensive, high-fidelity engineering across machines and industries. Physical realism means justified models and validation against reality, with explicit gaps, not a promise of perfect simulation. Simulating a fast or efficient machine does not grant that machine's physical speed or energy efficiency to the host computer. Qualify each domain, operating range and integration independently. Safety-critical control, manufacturing execution, certification and autonomous deployment require separate authorization and evidence.

Read the authoritative [Product vision](../engineering/PRODUCT_VISION.md), [Architecture contract](../engineering/ARCHITECTURE_CONTRACT.md), [Engineering memory](../engineering/PROJECT_MEMORY.md) and [Qualification](../engineering/QUALIFICATION.md) for the detail and examples. These describe destination, boundaries, decisions and evidence respectively.

## 2. Decide which kind of task you received

Check current main, open PRs, existing branches, their reports and review comments before claiming work. Repository access alone is not authorization to change it, create cloud resources, spend money, merge or approve anything.

| Input from the owner | Correct route |
|---|---|
| Explicit assignment ID, e.g. `11.001` or `11B.001` | Read its current context and brief in the [single execution plan](../../agent_plans/README.md). Confirm the issued product SHA, dependencies, scope and existing writer. Resume the matching branch and report rather than duplicating it. |
| Explicit custom task, but no ID | Search the plan, [defects](../engineering/DEFECTS.md), [feature registry](../engineering/FEATURE_REGISTRY.md) and active PRs for the same work. Reuse the matching ID when appropriate. For a genuinely independent, authorized maintenance task use a unique `ops-name` with a clearly agreed base, target and scope. A new feature outside the plan requires coordination with its owner; never use an ops ID to bypass dependencies, acceptance or file ownership. Do not substitute an unrelated next assignment for the user's task. |
| "Continue the project" with no specific task | Follow [recovery and dispatch](../reports/README.md). Find the active batch and next unclaimed eligible work; coordinate ownership, then implement the issued brief. No preview or missing product SHA grants implementation authority. |
| Review, explanation or research only | Stay read-only unless the owner expressly requests repository changes. Report revision, findings, sources, risks and next actions. Research to be persisted follows the authorized maintenance path. |
| Task conflicts with work already in progress, an unapproved contract, or missing requirements | Preserve existing work, propose a scoped resolution and ask only for the decision necessary to proceed. Continue independent safe discovery. |

## 3. Read the right context, not the whole repository

Use current `main` for rules/dispatch; use the assigned or agreed product revision for implementation. Never assume that the default branch, working source and accepted release are identical.

| Need | Read |
|---|---|
| Mandatory rules and workflow | [AGENTS.md](../../AGENTS.md), [contribution guide](../../CONTRIBUTING.md) |
| Current assignment and authority | [Plan](../../agent_plans/README.md), [owner record](../../agent_plans/record.json), [recovery guide](../reports/README.md) |
| Existing implementation | [Repository map](REPOSITORY_MAP.md), [architecture contract](../engineering/ARCHITECTURE_CONTRACT.md), then the scoped code, callers and closest tests |
| What really works and what fails | [Feature registry](../engineering/FEATURE_REGISTRY.md), [defects](../engineering/DEFECTS.md), [qualification](../engineering/QUALIFICATION.md), [reports](../reports/README.md) and exact candidate evidence |
| Reuse or research | [Engineering memory](../engineering/PROJECT_MEMORY.md), [source comparisons](../engineering/SOURCES.md), [pinned reuse](../engineering/REUSE.md), [feature reconstruction skill](../../.agents/skills/szm-feature-reconstruction/SKILL.md) |
| Setup, test and resource limits | [Quick start](QUICKSTART.md), [validation framework](../engineering/VALIDATION_FRAMEWORK.md), [resource budget](../engineering/RESOURCE_BUDGET.md), [handoff](VALIDATION_AND_HANDOFF.md), [portability](AGENT_PORTABILITY.md) |

### Active source at a glance

- `src/` and root `CMakeLists.txt`: C++20 native desktop and engineering subsystems.
- `new ui/`: current React desktop interface and workshop.
- `cad_service/`: CAD and geometry service; `ai_service/`: Python engineering solvers and engineering AI services.
- `webui/`: separate dashboard and backend. Prove the real entry point before adding features to any shell.
- `tests/`, `scripts/`, `.github/workflows/`: regression, developer tools, packaging and CI.
- `docs/`, `agent_plans/`: knowledge, decisions, one execution plan and durable returns.
- Archives, experimental projects, vendor trees, model weights and generated outputs are not the starting point. Read them only when a traced dependency or approved task needs them.

In an existing checkout, inspect rather than reset:

```sh
git status --short --branch
git worktree list
git fetch --no-tags origin main
git rev-parse HEAD origin/main
```

Read current-main instructions in a separate clean control checkout if your product is pinned or your worktree is dirty. For scheduled assignments, run the actual `--context` and `--prompt` commands in [AGENTS.md](../../AGENTS.md#start-in-this-order). For custom work record the owner-agreed base; there is no invented assignment packet. Read nested instructions within the files being changed. Use scoped search, code review graph if available and current, and targeted dependency tracing. No graph/tool is required to understand or edit Forge.

If working via GitHub only, open the linked files at current main, inspect exact commit-specific code and checks, and use the dispatch artifact for scheduled work. Do not report local or device tests you cannot run. Leave a reproducible checkpoint for an agent with the necessary environment.

## 4. How to approach work

1. **Define success before editing.** Restate the requested user outcome, affected module, safe write paths, expected observation, failure/negative control, independent reference and resource budget. Separate confirmed requirements from reversible assumptions. Do not expand scope just because you notice other problems.
2. **Inspect and reproduce.** Trace the real user action through commands, project state, service/solver, display and saved record. Find the first wrong behavior with a small reproducible fixture. Check active PRs before starting. Preserve existing work.
3. **Choose the best compatible technology.** Extend existing Forge modules first; compare maintained open-source implementations and current upstream evidence; use a focused adapter or independently reproduce permitted behavior only when justified. Verify licenses for code, models, datasets, assets and dependencies individually. Avoid proprietary copying, unsupported shortcuts and unnecessary dependence on paid providers. Record actual options, limitations, pinned revisions, proof and rollback. For promising research (including learned/world models, physics surrogates, efficient training and code-agent tools), run bounded comparisons against trusted baselines before proposing adoption. A paper, demo or popularity alone does not qualify a technology.
4. **Be persistent and scientific.** A model saying "impossible" is not proof. On a failure, write down the observation, test a specific alternative hypothesis, change diagnostic method if it repeats, try a smaller reproducer or validated alternate route. Fix small in-scope blockers; report larger blockers with evidence and the next owner. Never bypass tests, hide errors, silently degrade precision, fake simulation, claim unverified success or retry indefinitely without new evidence.
5. **Implement the smallest complete workflow.** Keep one project authority, stable IDs, explicit units/frames, typed validated commands, versioned persistence, dependency invalidation and undo/recovery. Prefer maintainable integration over new parallel implementations. Preserve backward compatibility and document migration. Keep the user informed of unsupported operations.
6. **Verify with real evidence.** Run focused regression and failure controls, the actual UI/service route where relevant, independent calculations or measured/reference data, and save/reopen. Match the exact source, artifacts and environment. Record commands, exit codes, observed versus expected values and justified tolerances. Report checks that failed, were skipped, or could not run. An installed build and a source-only check are different claims.
7. **Leave durable work in GitHub.** Use an isolated branch, only authorized paths, a unique bracketed task ID, a draft PR and the existing structured return. Check complete scope/diff, rights and secrets; follow [handoff](../../AGENTS.md#handoff). Update the same report and PR after significant progress and before agent limits. A different AI should be able to resume from the exact SHA, evidence and next command. Never self-approve or merge as a worker.

## 5. Owner's operating preferences

- Aim for lasting engineering quality and practical user workflows, not isolated proofs of concept, impressive screenshots, lines of code or arbitrary completion percentages. Prefer clear explanations with meaningful visuals when the task is user-facing.
- Minimize cost, context, memory, disk and compute without compromising correctness: reuse maintained open tools, small reproducible experiments, scoped reads, relevant tests and existing CI. Default local workflow should work without a paid account. Heavy downloads, cloud jobs, paid APIs and training require authorization.
- Research promising techniques when they materially improve cost, accuracy, performance or development speed. Compare against deterministic/reference methods, evaluate held-out cases and negative controls, pin sources and rights, and preserve reusable findings for other agents. Do not treat every new technique as a requirement.
- Maintain modular, clearly named, navigable code and a compact root. No competing roadmap, duplicate subsystem, unreviewed architecture migration, or large autogenerated tree. Use the existing modules, plans, defect registry and reports.
- Protect privacy, user data, ownership and independence. Keep secrets, private files and personal account details out of public GitHub; use approved resources only. Do not presume commercial licensing terms, funding commitments, data-sharing approval or purchasing authority.
- Work across different agents and providers without losing context. The repository, tracked decisions, exact revision and independently reproducible evidence are authoritative, not an individual model's memory or confidence.

## 6. Make the next agent's handoff complete

The required [return procedure](../reports/README.md#record-your-work) is the durable record. Include:

- **Task**: user outcome, task ID, authorized scope, owner, base, tested/head revisions and PR.
- **Understanding**: relevant product need, dependencies, contracts and assumptions; alternatives researched, sources & rights, adopted/rejected choices and why.
- **Changes**: files touched, behavior, migration/rollback and any deliberately deferred work.
- **Proof**: actual environment, commands, expected/observed results, negative checks, artifacts and limitations.
- **Next action**: unresolved failures, current status, who needs to continue, exact safe resume command and prerequisites.

Use the [project memory](../engineering/PROJECT_MEMORY.md) and maintained technical references for durable engineering decisions; use your task return for task-specific findings. Propose shared-document changes separately as needed. Do not overwrite prior reports or invent an owner approval. Keep current capabilities and delivery status grounded in evidence rather than copying a dated snapshot into this guide.

## Copy-paste instruction for any AI

> Work on https://github.com/Enigmaticzain/szm_forge for this task: TASK. Read current main's AGENTS.md and docs/development/AGENT_ONBOARDING.md, then follow the relevant linked documents, current plan, reports and scoped code. Confirm the correct revision and existing owner before editing. Do the requested work, not an unrelated next plan task. Use real engineering evidence, open-source reuse when justified, and the repository's resource and validation rules. Preserve the branch/report handoff, report exact tests and limitations, and leave a clear next action. Do not merge or self-approve.

No model-specific knowledge, private conversations or local machine paths are required for this entry point.
