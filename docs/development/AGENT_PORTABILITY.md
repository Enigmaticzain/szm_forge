# Agent portability and safe Git entry points

The canonical contract is AGENTS.md. Tool-specific rules point to it and retain the optional graph workflow. The repository no longer assumes a particular user's home directory for the reviewed configurations.

Install Code Review Graph separately in the active agent environment, ensure its executable is on PATH, and open the intended worktree as the workspace. The MCP launchers use `code-review-graph serve` with workspace-relative cwd. Some clients may resolve cwd differently: check the client logs and run `code-review-graph status --repo "$(git rev-parse --show-toplevel)"` before relying on its output. If the server is unavailable, use targeted source inspection. No automatic install or remote downloads are performed.

Gemini and Claude hooks resolve the current worktree at runtime rather than indexing a hardcoded checkout. Verify the graph points to the intended checkout when several agents run simultaneously.

The old force_push.sh and push.sh names are retained as disabled, fail-closed entry points. Their original implementation remains in Git history. Neither can delete Git locks, stage unrelated changes, mutate global Git identity or push. Follow explicit staging and reviewed PRs instead.

Validation: parse changed JSON; run bash -n on the modified shell scripts and verify hooks under two separate worktrees with graph available/unavailable. Confirm MCP startup in each installed agent. Client-specific runtime verification is required before calling this fully validated.

Upstream reference: https://github.com/tirth8205/code-review-graph

## Consistent instructions and automated hygiene

Root `AGENTS.md` is authoritative. Claude and Gemini entry points, Cursor always-on project rule, Copilot instructions, Kiro steering, Continue, legacy Cursor/Windsurf rules and skill discovery refer to it. OpenCode/Codex and other agents should read the canonical file directly; actual instruction loading depends on client version and workspace configuration. Verify in each client, rather than assuming that a file guarantees obedience.

`python3 -B scripts/repo_guard.py --base BASE_SHA --head HEAD --scope path/to/owned/module` inspects committed changes, including rename source/target and deletions. Repeat scopes as needed. Repository hygiene CI checks new cache and likely credential paths, unexpected top-level additions, and canonical instruction entry points. Existing tracked legacy artifacts are not retroactively deleted. The guard is not a secret scanner, access control system, semantic reviewer, or proof of task acceptance. With main unprotected, it reports failures but cannot prevent authorized direct pushes or merges. Review the exact candidate and all checks independently.

For a pinned historical product without the control adapters, run the current control copy from the product worktree using `python3 /absolute/control/scripts/repo_guard.py --base BASE_SHA --head HEAD --scope-only --scope path/to/owned/module`. This explicitly distinguishes local scope qualification from integrated policy checks. CI never passes `--scope-only`.
