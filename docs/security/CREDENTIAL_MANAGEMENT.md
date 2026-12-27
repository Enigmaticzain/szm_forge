# Credential management

We never display, copy, log or commit secret values. This document describes which
credential types exist, where they may live, and when they must be rotated.

## Inventory by type (values never recorded)

| Credential type | Used for | Preferred form | Rotation trigger |
| --- | --- | --- | --- |
| GitHub personal access token | agent/CLI operations | fine-grained, single repository, short expiry | session end, any suspicion, expiry |
| GitHub App installation token | automation with scoped permissions | short-lived (≤1 h) | automatic |
| GitHub Actions `GITHUB_TOKEN` | workflow operations | per-job, least privilege | per run |
| npm publish token | publishing packages | automation token, 2FA-protected account | any supply-chain incident, quarterly |
| PyPI API token | publishing packages | project-scoped token | any supply-chain incident, quarterly |
| Hugging Face token | model/dataset download | read-only token | quarterly, incident |
| Cloud (AWS/GCP/Azure) keys | compute/storage | OIDC federation where possible | incident, role change |
| Local signing keys | release signing | hardware-backed or CI-managed keyless | per release cycle review |
| SSH keys | git operations | per-device, passphrase-protected | device loss, incident |

## Storage rules

- Secrets live in GitHub Actions secrets, an environment-scoped secret store or a
  password manager. Never in the repository, prompts, notebooks, issues, PR text
  or screenshots.
- Local development uses `.env.local` files that are git-ignored; never commit a
  `.env` with real values.
- Agents receive their own short-lived credentials, never the owner's.
- Logs and reports redact values; the security gate scans tracked files and agent
  configuration for credential patterns.

## Rotation checklist (owner-controlled)

Use after any suspected exposure (see [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md)).
Rotate in this order:

1. GitHub personal access tokens and App keys used by agents.
2. npm and PyPI publishing tokens.
3. Cloud provider keys (then review billing and audit logs).
4. Hugging Face and other data-platform tokens.
5. SSH keys and any deploy keys.
6. Local service/API keys and database passwords.
7. Release signing material (re-issue; re-sign the last known-good artefacts if
   they must remain available).

After rotation: revoke the old value, confirm the new one works from a clean
environment, and record the rotation (type, date, reason) in
`docs/security/SECURITY_DASHBOARD.md` — never the value itself.

## Things this repository will not do

- Rotate your credentials, revoke users, or change organisation settings on your
  behalf.
- Store production signing secrets.
- Print a secret value in a report, even when it is known to be synthetic.
