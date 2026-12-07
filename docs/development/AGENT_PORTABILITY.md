# Agent portability and safe Git entry points

The canonical contract is AGENTS.md. Tool-specific rules point to it and retain the optional graph workflow. The repository no longer assumes a particular user's home directory for the reviewed configurations.

Install Code Review Graph separately in the active agent environment, ensure its executable is on PATH, and open the intended worktree as the workspace. The MCP launchers use `code-review-graph serve` with workspace-relative cwd. Some clients may resolve cwd differently: check the client logs and run `code-review-graph status --repo "$(git rev-parse --show-toplevel)"` before relying on its output. If the server is unavailable, use targeted source inspection. No automatic install or remote downloads are performed.

Gemini and Claude hooks resolve the current worktree at runtime rather than indexing a hardcoded checkout. Verify the graph points to the intended checkout when several agents run simultaneously.

The old force_push.sh and push.sh names are retained as disabled, fail-closed entry points. Their original implementation remains in Git history. Neither can delete Git locks, stage unrelated changes, mutate global Git identity or push. Follow explicit staging and reviewed PRs instead.

Validation: parse changed JSON; run bash -n on the modified shell scripts and verify hooks under two separate worktrees with graph available/unavailable. Confirm MCP startup in each installed agent. Client-specific runtime verification is required before calling this fully validated.

Upstream reference: https://github.com/tirth8205/code-review-graph
