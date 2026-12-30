# Local service and IPC security

SZM Forge ships privileged local processes: the CAD kernel service, the AI
service, the external engine bridge and the desktop webview. A visiting web page
must not be able to drive them.

## Implemented changes

| Service | Before | Now |
| --- | --- | --- |
| `ai_service/main.py` | `allow_origins=["*"]` + `allow_credentials=True`, bound `0.0.0.0` | loopback origin allowlist, credentials only with an explicit list, `SZM_AI_HOST` default `127.0.0.1` |
| `cad_service/main.py` | `allow_origins=["*"]` | loopback origin allowlist, `SZM_CAD_CORS_ORIGINS` for deployments, documented loopback run command |
| `ai_service/external_engine_bridge.py` | `SZM_BRIDGE_HOST` default `0.0.0.0` | default `127.0.0.1`; containers opt in explicitly |
| DXF import route | parsed any uploaded text | `cad_service/input_guard.py` bound + executable-content rejection before parsing |

Regression tests live in `tests/security/test_service_boundaries.py` and
`tests/security/test_credentials.py`.

## AI service accounts

The prototype keeps users and projects in process memory. Registration uses
PBKDF2-HMAC-SHA256 with 600,000 iterations and a fresh 16-byte salt per password.
Restarting the process clears those records, so there is no on-disk migration.

When `SZM_JWT_SECRET` is unset or empty, the service generates a temporary signing
key at startup. Sessions issued with that key expire on restart. For a stable key,
provide a randomly generated secret with at least 32 bytes of entropy through the
deployment's secret manager. Rotating the key invalidates existing tokens.
Sharing a key across workers does not synchronize their accounts or projects.

## Rules

1. **Bind loopback by default.** Containers set `SZM_AI_HOST=0.0.0.0` /
   `SZM_BRIDGE_HOST=0.0.0.0` deliberately, together with a restricted CORS list.
2. **Origins are explicit.** Allowed defaults are the local UI ports
   (3000/5173/8000/8080 on `localhost` and `127.0.0.1`; 8000 is the packaged
   desktop app's UI origin). A wildcard requires the
   owner-visible opt-in variable and must never be paired with credentials.
   The method list must still cover the real API (the CAD workbench issues
   `PUT` document updates from the browser); the origin allowlist, not the
   method list, is the boundary.
3. **Bounded request bodies.** Validate size before parsing (64 KiB default for
   IPC messages, 64 MiB for project/DXF payloads, overridable per deployment).
4. **Schema-validated messages.** Use `security/ipc-schemas/*.json` with
   `python3 scripts/security/security_check.py validate-ipc <schema> <message>`;
   `additionalProperties: false` so an injected field cannot reach a native
   handler.
5. **No implicit authentication bypass.** If a future build adds a token or
   session cookie, the origin allowlist is still required; CORS is not
   authentication.
6. **Local state stays local.** Service caches, logs and databases live under the
   user's data directory with restrictive permissions; logs never contain
   credentials or full file contents from user projects.

## Desktop / webview (SZM_Forge side)

- The webview bridge accepts only the documented message envelope; unknown types
  are rejected rather than ignored.
- File selection and export paths come from native dialogs, not from message
  payloads. Payload paths are validated as relative and traversal-free.
- External links open in the system browser through an explicit allowlist of
  schemes (`https`), never `file:` or `javascript:`.

## SZM_AI compatibility notes (unverified in this environment)

The SZM_AI Electron shell is not part of this repository. The expected baseline
when it is inspected: `contextIsolation: true`, `nodeIntegration: false`,
`sandbox: true`, a restrictive CSP, `will-navigate`/`setWindowOpenHandler`
blocking, IPC sender validation, and no remote module. Record the actual state in
`docs/security/SANITIZED_INVENTORY.md` once the repository is accessible.
