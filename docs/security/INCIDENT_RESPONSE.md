# Incident response

Written for the current threat landscape (Shai-Hulud family, TanStack/May 2026,
CHAINDROP/August 2026, Mini Shai-Hulud) and for ordinary repository compromise.
Intel and verification dates: [DEPENDENCY_INTEL_2027.md](DEPENDENCY_INTEL_2027.md).

## 1. Detect

| Signal | Source |
| --- | --- |
| Gate error (SCH001/SCH006/SEC-*, NPM003/NPM004) | `security_check.py scan` |
| Unexpected lockfile change or new install script | dependency review, PR diff |
| New/edited `.claude/setup.mjs`, `router_runtime.js`, `setup_bun.js`, `bun_environment.js` | gate SCH002 |
| Outbound traffic to campaign domains | host/network monitoring (see intel doc) |
| Unexpected workflow, branch, release, or runner registration | GitHub audit log, `gh api repos/{owner}/{repo}/actions/runners` |
| Secret scanning alert or push-protection bypass | GitHub security tab |
| Credential use from an unexpected IP/location | provider audit logs |

## 2. Classify

- **Confirmed exposure** — an affected version/indicator is present in a lockfile,
  install log or filesystem.
- **Possible exposure** — the window matches but evidence is incomplete (e.g. CI
  job ran `npm install` on a vulnerable date).
- **No matching evidence in inspected material** — nothing found in what we could
  inspect.
- **Insufficient evidence** — the relevant log/host/repository was not available.

"Nothing found" is not "not affected". Record the scope you actually inspected.

## 3. Contain (within authorised scope, without destroying evidence)

1. Stop affected workflows/builds from the UI or by reverting the introducing
   change; do **not** disable branch protection.
2. Freeze the affected branch and cancel in-progress runs.
3. Preserve evidence: lockfiles, `npm ls --all`, CI logs, shell history timestamps,
   file metadata. Never copy the payload into the repository or into a report.
4. Isolate affected machines from the network; do not run cleanup tools on a
   possibly compromised host.
5. Notify the owner privately (`@Enigmaticzain`) — never in a public issue.

## 4. Eradicate and recover

1. Identify affected credential **types** (never values) using
   [CREDENTIAL_MANAGEMENT.md](CREDENTIAL_MANAGEMENT.md).
2. Owner rotates credentials in the documented order.
3. Rebuild from a clean machine/image: fresh OS user profile, fresh clone, `npm ci`
   from a reviewed lockfile, new virtual environment.
4. Verify the rebuild: gate clean, tests green, hashes match, no persistence files.
5. Re-enable workflows one at a time, watching the first runs.

## 5. Credential rotation checklist (owner-controlled, exact order)

1. GitHub personal access tokens / App private keys used by agents.
2. npm publish tokens; then check for unauthorised published versions.
3. PyPI tokens; same check.
4. Cloud keys (AWS/GCP/Azure); review billing and audit logs for the exposure
   window.
5. Hugging Face and other data-platform tokens.
6. SSH keys, deploy keys, and any `~/.git-credentials`.
7. Local service/database passwords and API keys.
8. Release signing keys (re-issue; re-sign or withdraw affected artefacts).

Record each rotation (type, date, reason) — never the value.

## 6. Shai-Hulud specific playbook

1. Search every active lockfile for the affected versions/namespaces (the gate
   does this automatically): `security_check.py shai-hulud`.
2. Search the filesystem for persistence indicators: `.claude/settings.json`
   SessionStart hooks added unexpectedly, `.claude/setup.mjs`,
   `router_runtime.js`, `setup_bun.js`, `bun_environment.js`, `math_init.js`.
3. Check GitHub for repositories/releases/self-hosted runners created during the
   window.
4. Treat any host that installed an affected version as compromised even if
   `node_modules` looks clean or the install "failed" — the payloads deliberately
   fail after execution.
5. Rebuild the host; do not attempt surgical cleanup.

## 7. Communicate

- Private report to the owner: what happened, indicators matched, scope inspected,
  credential types at risk, recommended actions.
- Public statement only after the owner decides, and only with sanitized facts.
- Do not publish exploit details, payload hashes of live samples, or internal
  findings.

## 8. After action

- Add the indicator/package to `security/security-policy.json` so the gate catches
  it next time.
- Add a regression test if the failure mode is reproducible with synthetic data.
- Write a short post-incident note in `docs/security/SECURITY_DASHBOARD.md`
  (sanitized), including what detection was late and why.
