# SZM Forge · Assignment 095 · Retrieve evidence with source and revision filters

Day 48 · 27 Jan 2027 · Wave 4 · Grounded engineering AI and manufacturing

**Implementation owner**  Retrieval engineer

**Reviewer**  A second agent assigned by the release owner verifies the candidate independently.

**Repository**  https://github.com/Enigmaticzain/szm_forge

**Before starting**  Check the current schedule with `python3 agent_plans/75-day-plan/dispatch.py --card 095`. Use only an owner-approved receiving SHA for implementation. If already submitted, review the existing work. If waiting or blocked, report the missing inputs and preserve your work.

**Review focus**  Separate proposed edits from committed changes. Use licensed, non-private fixtures and record provider, cost, evidence and failure behavior.

## Required inputs

- 092 · Expose immutable engineering evidence to the assistant
- 093 · Build a blind engineering evaluation set

## User outcome

Find the correct part record or solver evidence behind a user question.

## Start in these repository paths

- ai_service/knowledge_graph.py
- ai_service/evidence/evidence_store.py
- new ui/src/ai/knowledgeBase.ts

## Implementation

1. Index only approved files and project evidence with project ID, revision, units, source and license fields. Start with SQLite FTS5 for deterministic offline search.
2. Retrieve by entity/revision first, then rank short passages. Add a local embedding reranker only if it wins a held-out comparison at an acceptable memory cost.
3. Display source excerpt and provenance next to the answer. Invalidate or reindex the affected records when a project revision changes.

## Sources to reuse

- SQLite FTS5 — Use full-text ranking, match queries and deterministic test queries. https://sqlite.org/fts5.html
- Sentence Transformers — Benchmark optional local retrieval embeddings against lexical ranking on the same corpus. https://www.sbert.net/

## Return to the release owner

- A bounded local index and citation-capable retrieval tool.
- A retrieval comparison with per-family errors and index size.

## Independent acceptance checks

1. On 20 labeled development queries, record top-3 recall and require at least 18 correct source IDs as an initial product threshold.
2. An identical part name in a different project never supplies evidence; deletion and revision change invalidate stale entries.

## Working agreement

1. Read AGENTS.md and the current roadmap ownership file at agent_plans/roadmap_2026-12-07/EXECUTION.md or its successor. These 001–150 IDs belong to this kit. Run `python3 scripts/forge_dev.py doctor` and record the current base and accepted prerequisite SHAs. Use an isolated branch or worktree. Locate the current path of renamed modules before editing.
2. Exercise the existing user path or closest existing fixture first. Capture the baseline. For a new capability, capture the current unsupported behavior and the proposed reference case.
3. Prefer the existing SZM implementation, a tested branch or a small adapter around a compatible library. Pin reused code, datasets and model weights separately. Record upstream URL, version or hash, license and attribution. Use documented behavior and original implementation for closed-source references.
4. Implement the specified slice through the normal entry point. Run the acceptance checks above on valid and failing inputs. Record units, tolerances, runtime, hardware, dependencies and unavailable capabilities where relevant.
5. Use `python3 scripts/agent_handoff.py --task 095` for the repository handoff. Return the base and head SHA, scoped changes, exact commands and exit status, observed versus expected values, artifacts and any remaining limits. An independent reviewer reruns the acceptance checks on that SHA before dependent work is integrated.
6. Use one isolated branch for 095. Before editing, check for another open PR and agree on shared paths. Save a checkpoint with the current SHA, changed paths, failing command and next action. Submit one scoped draft against the assigned integration target. Never overwrite other work, merge to main or mark yourself Accepted.
