# Agent resource sharing and handoff

Development infrastructure only; not an SZM Forge runtime dependency.

## Quota routing

AI inference/agent quotas and execution hardware quotas are different. Colab, Kaggle and Actions cannot extend an Antigravity or Codex model allowance. Use the owner's already-authorized Google AI Pro/Plus and ChatGPT Plus entitlements via official clients, not copied tokens or subscription impersonation. Codex and Work may share an allowance; Google plans/models may share limits. When a quota is exhausted, stop and hand off to another authorized tool; never evade limits, purchase credits or silently switch to paid APIs.

| Work | First choice | Fallback |
| --- | --- | --- |
| Architecture, difficult code, engineering review | Authorized Codex or Antigravity | Other authorized agent |
| Small bounded changes | OpenCode/Goose with explicitly free model | Local scripts or other authorized agent |
| Build, lint, test, regression | Existing GitHub Actions on standard public-repo runners | Bounded local execution |
| GPU training, scientific numerical experiments | Colab notebook on included/free runtime | Kaggle notebook within quota |
| Interactive build/development | Local worktree | Codespaces within verified included quota |
| Student benefits | GitHub Education, Copilot Student, Azure for Students | Owner verification required |

Read existing plans and active branches first. Use code-review-graph when available; otherwise scoped search. Do not launch all agents on the same files. Reserve stronger reasoning models for difficult decisions; use deterministic scripts/tests for repetitive operations. Avoid repeated full repository scans. Do not assume API access is included in a consumer subscription.

## Local setup

Run `bash scripts/setup_agent_resources.sh` on Ubuntu from this reviewed branch. It installs missing official CLI clients in user-owned locations, does not authenticate, create resources, change agent configs, or invoke models. Review the output and authenticate manually in official clients. Existing installs are kept. Run `codex login` for ChatGPT sign-in; do not choose API billing unless separately authorized. Use the official Kaggle authentication guide; do not store tokens here.

For notebook agents, the optional configuration in `docs/agent-resource-sharing/colab-mcp.example.json` is a template only. Merge into a compatible client's configuration after reviewing the upstream code/version and tool permissions; do not replace existing MCP entries. The upstream Git reference is unpinned: pin a reviewed commit before enabling. The MCP client must support the server's dynamic tools. Installation alone does not grant access or prove compatibility.

Open the [CPU smoke notebook](https://colab.research.google.com/github/Enigmaticzain/szm_forge/blob/infra/agent-resource-sharing/notebooks/agent_compute_smoke.ipynb) after the branch is published. Select an included/free CPU runtime, execute, verify PASS and disconnect. This synthetic test uses no repository source, credentials, Drive or private data. After checking entitlement, the official CLI can execute `colab run scripts/agent_compute_smoke.py`; do not launch if the provider cannot confirm included/no-extra-charge usage. CLI availability and hardware access depend on entitlement. Use Kaggle's official notebook UI/CLI with synthetic or approved public data, never indiscriminate repository sync.

## Handoff contract

Before stopping or changing agents, run `python3 scripts/agent_handoff.py --task PLAN-00-EXAMPLE` in the task's own worktree. It prints a Markdown skeleton with commit, branch, and changed path metadata, without reading file contents, environment values, logs, or credentials. Save the result outside Git (e.g. a local ignored file or private approved task system), fill the fields, review for confidential information, and share with the next authorized agent. Do not commit raw status or logs publicly. Only commit sanitized, task-relevant notes if explicitly approved.

Next agent must check actual branch, HEAD and status; inspect only relevant changes; verify stated results; preserve uncommitted work. Assign disjoint worktrees and file ownership; do not force push, reset someone else's changes or merge without review. If a handoff cannot be trusted, mark it unverified.

## Cost and security gates

- No new paid spend, no auto-upgrades, no paid fallback. Owner verifies billing controls for each account before enabling; a repository policy cannot enforce external provider billing. Do not use a provider where zero incremental charge cannot be established.
- Never upload environment files, OAuth/session state, API keys, personal Drive contents, private datasets or entire local worktrees. Use reviewed public commits and minimal explicit job inputs. Public repository logs/artifacts can be visible to others.
- Use standard GitHub-hosted runners for repository work only; avoid larger paid runners and excessive artifact retention. Existing CI is the first choice; do not add redundant workflows. At the inspected main baseline, integration.yml and verify-stack.yml suppress some failures with `|| true`; do not treat these checks as proof of correctness until Plan 00 fixes failure propagation.
- Use finite jobs, checkpoint long experiments and terminate cloud sessions. Log source commit, input hashes, environment versions, command, exit status, results and limitations. Review output before importing into the repository.
- Never grant blanket agent approval or broad credentials. Keep project configs free of credentials. Use branch/PR review and independent verification.

## Official resources

- https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan
- https://antigravity.google/docs/plans/
- https://github.com/googlecolab/google-colab-cli
- https://github.com/googlecolab/colab-mcp
- https://research.google.com/colaboratory/faq.html
- https://github.com/Kaggle/kaggle-cli
- https://docs.github.com/en/actions/concepts/billing-and-usage
- https://docs.github.com/en/billing/reference/product-usage-included
- https://education.github.com/pack
- https://azure.microsoft.com/free/students/
- https://openrouter.ai/collections/free-models/
- https://huggingface.co/docs/hub/spaces-gpus

Status: repository-side setup and templates; actual account authentication, external runtime execution, billing controls and agent compatibility require owner verification. No cloud resources are provisioned by these files.
