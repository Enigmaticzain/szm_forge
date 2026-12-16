> **Historical reference.** The old planning files named below have been retired. Use the [single SZM Forge plan](../../agent_plans/README.md) for every current assignment.

# SZM Forge — agent working agreement

Read this file before changing code. The roadmap and evidence, not old marketing claims or file names, define scope.

- Start by recording branch, HEAD, `git status --short`, worktrees and relevant remote refs. Do not assume a clean worktree. Use an isolated branch/worktree per task and coordinate ownership of shared files. Never reset, clean, stash, delete branches, remove index locks, force push, or stage all files to resolve another agent's changes.
- Do not execute historical `force_push.sh` or `push.sh`: they can remove Git locks, stage unrelated work or change global Git identity. Stage explicit paths only. Preserve all work, commit with a scoped message, and report exact SHA.
- Read [execution protocol](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/AGENT_EXECUTION_PROTOCOL.md), [architecture contract](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/ARCHITECTURE_CONTRACT.md), [validation framework](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/VALIDATION_FRAMEWORK.md), [resource budget](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/RESOURCE_BUDGET.md) and [feature registry](https://github.com/Enigmaticzain/szm_forge/blob/01ec4673050d1b47bb5f8c9ba3a04b2523cbda41/agent_plans/roadmap_2026-12-06/FEATURE_REGISTRY.md). If a branch lacks these files, report that and consult the current main/roadmap rather than inventing requirements.
- Prefer Code Review Graph when installed and current; verify its findings against source. If unavailable, use targeted source inspection, symbol search and Git history. Never block solely on missing optional tools or absolute paths from another machine.
- Active surfaces: root CMake and `src/` native application; `new ui/` React desktop frontend; `webui/` separate dashboard and backend; `ai_service/` and `cad_service/` Python services. Verify actual entrypoints and ownership before edits. Do not assume reference projects, old snapshots or generated files are dead code.
- Run narrowly scoped tests during editing; before promotion run the relevant CI matrix, actual UI workflow, persistence round trip and numerical benchmarks for changed capabilities. See [validation and handoff guide](docs/development/VALIDATION_AND_HANDOFF.md). Keep unavailable capabilities explicit, never present estimates as validated engineering output.
- Keep heavy downloads, model training and paid compute opt-in. Never commit credentials, machine-local paths, generated bundles, personal logs or unreviewed third-party assets. Preserve licenses and attribution.
- End with changed paths, commands and exit results, expected vs observed behavior, missing dependencies/skips, known gaps, exact commit and PR, and next owner. A pushed commit is not a passed gate. Only the integration owner promotes a tested candidate into main.

## Historical AI reference (not a capability guarantee)

The following existing notes describe intended interfaces and examples. They do not certify the implementation, autonomy, safety, or training results. Verify source and tests before use. Do not enable observation, learning from private user data or automatic code integration without explicit authorization.

<!-- code-review-graph MCP tools -->
## MCP Tools: code-review-graph

Use Code Review Graph MCP first when available and current. If unavailable or stale, record the limitation and use targeted source reads and search.

### When to use graph tools FIRST

- **Exploring code**: `semantic_search_nodes` or `query_graph` instead of Grep
- **Understanding impact**: `get_impact_radius` instead of manually tracing imports
- **Code review**: `detect_changes` + `get_review_context` instead of reading entire files
- **Finding relationships**: `query_graph` with callers_of/callees_of/imports_of/tests_for
- **Architecture questions**: `get_architecture_overview` + `list_communities`

Fall back to Grep/Glob/Read **only** when the graph doesn't cover what you need.

### Key Tools

| Tool | Use when |
| ------ | ---------- |
| `detect_changes` | Reviewing code changes — gives risk-scored analysis |
| `get_review_context` | Need source snippets for review — token-efficient |
| `get_impact_radius` | Understanding blast radius of a change |
| `get_affected_flows` | Finding which execution paths are impacted |
| `query_graph` | Tracing callers, callees, imports, tests, dependencies |
| `semantic_search_nodes` | Finding functions/classes by name or keyword |
| `get_architecture_overview` | Understanding high-level codebase structure |
| `refactor_tool` | Planning renames, finding dead code |

### Workflow

1. Verify the graph index and hooks are active before relying on it.
2. Use `detect_changes` for code review.
3. Use `get_affected_flows` to understand impact.
4. Use `query_graph` pattern="tests_for" to check coverage.

---

<!-- AI System -->
## AI System (Vision & Learning)

This project includes a comprehensive AI system for screen understanding, action learning, and **machine learning from data**.

### Quick Reference

| Component | Location | Purpose |
| --------- | -------- | ------- |
| Vision System | `src/AI/VisionSystem/` | Screen capture & element detection |
| Observation System | `src/AI/ObservationSystem/` | User action capture & pattern learning |
| Learning Integration | `src/AI/LearningIntegration/` | Wires all systems together |
| **Machine Learning** | `src/AI/MachineLearningSystem/` | **Learn from machines, generate new capabilities** |
| Assistant Interface | `src/AI/AssistantInterface/` | User-facing AI panel |
| Python Training | `ai_service/custom_ai_training.py` | Train your custom AI model |
| Machine ML Training | `ai_service/machine_learning_training.py` | **Train machine learning from data** |

### Key Headers

- `src/AI/SZM_AI.hpp` - Main unified header (include this)
- `src/AI/VisionSystem/VisionSystem.hpp` - Screen capture API
- `src/AI/ObservationSystem/ObservationSystem.hpp` - Action recording
- `src/AI/LearningIntegration/LearningIntegration.hpp` - Main AI interface
- **`src/AI/MachineLearningSystem/MachineLearningSystem.hpp`** - **Machine learning & code generation**

### Learning Modes

```
PASSIVE    - Watch and learn without interfering
ACTIVE     - Suggest actions based on learned patterns
SUPERVISED - Learn from explicit user guidance
AUTONOMOUS - Take actions and learn from outcomes
TEACHING   - User demonstrates, AI learns
```

### Machine Learning System (NEW!)

Your AI **CAN** learn from machine data and generate new app capabilities!

```cpp
#include <AI/SZM_AI.hpp>

// Initialize machine learning
auto& ml = SZM::AI::Machines::MachineLearningSystem::GetInstance();
ml.Initialize();

// Ingest machine data
ml.IngestMachineDataset({"./machine_data/cnc_mill.json"});

// Learn patterns
ml.LearnFromMachines();

// Generate new machine
auto generated = ml.GenerateMachine(
    SZM::AI::Machines::MachineType::CNC_MILL,
    {{"power", 7.5f}, {"max_speed", 6000.0f}},
    {"kinematics"}
);

// Generate C++ code
auto code = ml.GenerateMachineCode(generated);

// Integrate into app
ml.IntegrateMachineIntoApp(generated);
```

### Python Machine Training

```bash
# Ingest machine data and learn patterns
python ai_service/machine_learning_training.py --data_dir ./machine_data --learn

# Generate new machines
python ai_service/machine_learning_training.py --generate --type cnc_mill --count 5

# With custom parameters
python ai_service/machine_learning_training.py --generate --type robot_arm \
    --params '{"payload": 15.0, "reach": 1800}'
```

### Basic Usage (Screen Learning)

```cpp
#include <AI/SZM_AI.hpp>

// Initialize
auto& assistant = SZM::AI::UI::AssistantInterface::GetInstance();
assistant.Initialize();

// Set mode
auto& learning = SZM::AI::Learning::LearningIntegration::GetInstance();
learning.SetLearningMode(SZM::AI::Learning::LearningMode::TEACHING);

// Main loop
while (running) {
    assistant.Update();
    assistant.Render();
}

// Shutdown
assistant.Shutdown();
```

### Documentation

- `AI_INTEGRATION_GUIDE.md` - Complete integration guide
- `AI_OPERATING_SYSTEM.md` - System architecture documentation
- **`MACHINE_LEARNING_SYSTEM.md`** - **Machine learning from data guide**
- `machine_data/` - Sample machine data for training

---

## Agent resource sharing and quota-aware handoffs

For development-agent quota management, free/included cloud compute and cross-agent continuation, follow [the resource-sharing guide](docs/agent-resource-sharing/README.md) and the `forge-agent-resource-sharing` skill. Keep tasks in disjoint worktrees, use existing CI for verification, and hand off via `python3 scripts/agent_handoff.py --task TASK-ID` before switching agents. Never buy credits, bypass provider limits, upload credentials or silently use paid APIs. Treat external compute access as unverified until the owner confirms entitlement and executes a smoke test. Preserve Plan 00 changes and do not merge infrastructure without review.
