# Sanitized security inventory

Repository-safe summary. No secret values, hostnames, tokens or personal data.
Prepared 2026-12-27 against commit `87d74bd` (source of this workstream).

## Repository

| Item | Value |
| --- | --- |
| Repository | `Enigmaticzain/szm_forge` |
| Visibility | public |
| Default branch | `main` |
| Branch protection | not readable with the automation token (403); no rulesets visible |
| CODEOWNERS | present, owner-based, now extended to security-sensitive paths |
| SECURITY.md | present (updated by this workstream) |
| Dependabot | configured for Actions, pip (`ai_service`, `cad_service`), npm (`new ui`, `webui`) |
| Workflows | 15 after this change (14 pre-existing + `security-gate.yml`) |

## Dependency footprint

| Ecosystem | Active manifests | Lockfile | Install scripts |
| --- | --- | --- | --- |
| npm | 7 workspaces under `new ui/`, `webui/`, `webui/backend/`, `src/WebViewer/react-app/`, `experimental/`, `webui/website/` | all present (`lockfileVersion` 3) | `esbuild`, `fsevents`, `puppeteer` (nested `fsevents`) |
| Python | `ai_service/requirements*` (22 files), `cad_service/requirements*` | n/a (requirements pinning) | none fetched by SZM tooling |
| Native | `CMakeLists.txt` FetchContent + 2 submodules | hashes now pinned | n/a |

Vendored reference trees under `codes/` (~4 GB) and `external*/` are excluded from
policy checks and from the incident indicator scan; they are never installed or
executed.

## Third-party GitHub Actions in use

`actions/checkout`, `actions/setup-node`, `actions/setup-python`,
`actions/upload-artifact`, `actions/download-artifact`,
`actions/dependency-review-action`, `github/codeql-action`,
`softprops/action-gh-release` — all pinned to full commit SHAs, all registered in
`security/security-policy.json`.

## AI / agent surface

| Item | State |
| --- | --- |
| `.mcp.json`, `.opencode.json`, `.cursor/mcp.json` | one MCP server (`code-review-graph`), locally installed binary |
| `.claude/settings.json` | two hooks invoking `code-review-graph` via shell; reviewed and allowlisted |
| `.agents/skills/` | 6 pre-existing skills + new `szm-secure-development` |
| Model/dataset acquisition | new registry (`security/models/`) with hash sealing; no assets currently registered |
| Hugging Face usage in code | `ai_service/ai/llm_provider.py`, `ai_service/ai/szm_adapter_chat.py`, `training/colab_finetune_workflow.py` — must be registered before release use |

## Local services

| Service | Bind | CORS |
| --- | --- | --- |
| `ai_service` (FastAPI, port 8001) | `127.0.0.1` default (`SZM_AI_HOST` override) | loopback origins only |
| `cad_service` (FastAPI, port 8010) | documented loopback | loopback origins only (`SZM_CAD_CORS_ORIGINS` override) |
| `external_engine_bridge` (port 8003) | `127.0.0.1` default (`SZM_BRIDGE_HOST` override) | n/a |
| `webui/backend` | Node dev server, dev-only | n/a |

## Not inspected / unverified

- SZM_AI repository contents (private to this environment): Electron security
  settings, model service permissions and IPC validation are **unverified**.
- Branch protection and ruleset state: not readable with the automation token.
- Organisation-level settings (2FA, App permissions, members): owner-only.
- Actual vulnerability counts: the scheduled audit job has not run in CI yet.
