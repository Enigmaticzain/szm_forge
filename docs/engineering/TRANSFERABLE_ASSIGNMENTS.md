# Transferable assignments (permanent)

Every assignment must be executable or resumable by **any** new capable
AI agent, with no knowledge of a previous conversation, tab or model.
If a process needs finding a particular previous AI, it is wrong.

## Lifecycle

```
CLAIM → UNDERSTAND → IMPLEMENT → SELF-REVIEW → TEST → REPAIR
→ RETEST → INDEPENDENT REVIEW → AUTHORIZED INTEGRATION
→ MAIN VERIFICATION → COMPLETED
```

A draft PR, a written report or passing local tests alone is never
final completion. Only `finish.py` returning `DONE` (verified on
main) completes an assignment. When the responsible agent cannot
continue, transfer the existing claim (`scripts/claims.py transfer`)
and preserve progress on the same PR/return.

## Execution environments — only two classifications

| Class | Use when |
|---|---|
| **CLOUD AI** (default) | Repository development, research, coding, automated tests, architecture, documentation, review and integration. |
| **LAPTOP AI** | Local machine files, installed software, physical devices, hardware measurements and machine-specific verification. |

Default to CLOUD AI whenever technically possible. Never require
laptop access for work that can be performed in the cloud.

## Every assignment must include

1. Assignment identity (ID, base SHA, target branch, PR if any)
2. Execution environment (CLOUD AI / LAPTOP AI)
3. Objective and acceptance requirements
4. Relevant repository context and existing implementation
5. Previous progress, commits and PRs, open review threads
6. Required skills and recommended sources (with rights/revisions)
7. Dependencies (assignments that must land first)
8. Exact modification scope (allowed paths)
9. Implementation instructions
10. Known mistakes and traps for this area
11. Testing instructions (commands, fixtures, expected/observed)
12. Independent review procedure (who, exact head, per-criterion
    procedure/expected/observed/verdict — see below)
13. Repair instructions (what to do on failure, never self-approve)
14. Integration procedure (`finish.py`, authorized integrator only)
15. Recovery instructions (resume command, checkpoint location)
16. Final delivery requirements (return.json fields, evidence links)

## Claiming

Before work, claim the assignment so a second agent cannot start
duplicate work:

```sh
python3 -B scripts/claims.py claim 11.001 --holder "<agent id>" \
  --branch arena/<session>-szm-forge --base-sha <issued SHA> \
  --file <owned path>...
```

Heartbeat before expiry (default 1 h TTL), transfer on handoff,
release on completion. Production coordination uses
`--backend git --remote origin` (refs `refs/claims/<assignment>`; the
owner must allow that ref namespace). A local file store is for
simulation only.

## Independent review

Mandatory reviewer rows (`[Cn] A separate/different reviewer …`) may
stay `not-run` on a ready return so draft review can start, but
integration requires structured evidence per criterion: exact
assignment, exact head SHA, distinct reviewer, procedure, expected,
observed, verdict. A generic GitHub approval without that evidence
does not satisfy a mandatory criterion. Never fabricate a review,
never fill a reviewer row for your own work, never self-approve.

## Recovery

Work is recoverable from GitHub alone:

```sh
git fetch --no-tags origin main && git show FETCH_HEAD:scripts/resume.sh | bash -s -- <ID>
python3 -B scripts/returns.py show <ID> --github
python3 -B scripts/finish.py <PR number>
```

Keep one `docs/reports/<ID>/return.json` on the PR, publish an
early draft checkpoint, and record the next safe command even when
blocked. Interrupted work retains sufficient information in GitHub
for another agent to continue.
