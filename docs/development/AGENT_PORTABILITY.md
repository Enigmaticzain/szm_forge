# Agent portability and safe Git entry points

`AGENTS.md` is the sole repository-wide working agreement. Tool-specific files are thin adapters that link to it; they must not carry a competing copy of policy. Current adapters include GitHub Copilot, Cursor, Windsurf, Continue, Kiro, Claude Code, Gemini CLI, Roo, and Qoder. Root MCP configuration is in `.mcp.json`; optional client settings and skills remain tool-specific. Adapters and hooks are not proof that a client runtime or MCP server is installed or supported.

Install Code Review Graph separately in the active agent environment, ensure its executable is on `PATH`, and open the intended worktree as the workspace. MCP launchers use `code-review-graph serve` with workspace-relative configuration. Some clients may resolve the working directory differently: check client logs and run `code-review-graph status --repo "$(git rev-parse --show-toplevel)"` before relying on graph output. If the server is unavailable, stale, or incomplete, use targeted source inspection. No automatic install or remote downloads are performed.

Hooks must resolve the active repository at runtime; never commit a developer-machine path. The Claude, Gemini, and Qoder graph hooks are best-effort: unavailable tooling should not block editing, and hook output must not contain credentials or raw project data. `python3 scripts/forge_dev.py validate` checks JSON syntax, central-rule references, and machine-specific absolute repository paths without printing matched values. The current environment does not include these agent clients, so their runtime behavior has not been certified here.

The historical `force_push.sh` and `push.sh` names are retained as disabled, fail-closed entry points. They must not delete Git locks, stage unrelated changes, mutate global Git identity, or push. Use explicit staging and reviewed PRs instead.

For changes to adapters or hooks, parse the relevant JSON, run `bash -n` on changed scripts, and test the hook in separate worktrees with graph tooling both available and unavailable when that client runtime can be provisioned safely. Record any unverified client/version limitations. Never install tools or download data as an incidental hook action.

Upstream reference: https://github.com/tirth8205/code-review-graph
