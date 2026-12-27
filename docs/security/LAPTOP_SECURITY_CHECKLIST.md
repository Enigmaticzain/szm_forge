# Laptop security checklist

A developer machine holds the credentials that make a supply-chain compromise
serious. This checklist is the baseline; anything not ticked is a known gap that
should be recorded in the dashboard.

## Baseline

- [ ] Disk encryption enabled (FileVault / BitLocker / LUKS).
- [ ] OS and browser fully patched; automatic updates on.
- [ ] Screen lock ≤ 5 minutes; firmware password / Secure Boot enabled.
- [ ] Standard user for daily work; administrator only when needed.
- [ ] Password manager for all credentials; no secrets in shell profiles, notes or
      notebooks.
- [ ] Full-disk backup configured and one restore tested.
- [ ] Host firewall on; no services listening on `0.0.0.0` for development.

## Development environment

- [ ] `git config --global credential.helper` uses the OS keychain, not
      `store` (plaintext `~/.git-credentials`).
- [ ] No long-lived `NPM_TOKEN`, `HF_TOKEN`, cloud keys in shell profiles.
- [ ] Project dependencies installed with `npm ci --ignore-scripts` per
      [DEPENDENCY_POLICY.md](DEPENDENCY_POLICY.md) unless an allowlisted native
      package needs a build step.
- [ ] Python work in a per-project virtual environment; no `sudo pip install`.
- [ ] Local services (CAD/AI/bridge) reachable only on `127.0.0.1`
      (`ss -ltnp` / `lsof -iTCP -sTCP:LISTEN` review).
- [ ] Agent tooling (`.claude/`, `.mcp.json`) reviewed before use; hooks run only
      allowlisted local programs.
- [ ] Browser extensions minimal; no extension allowed to read all sites unless
      required.

## After any suspicious package install

1. Disconnect from the network.
2. Do not run cleanup commands from the package or from web instructions.
3. Follow [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md): preserve evidence, rotate
   credentials, rebuild the machine.
4. Treat the machine as compromised until rebuilt — a "cleaned" host is not a
   trusted host.

## Weekly habits

- `python3 scripts/security/security_check.py scan` in each active repository.
- Review GitHub security alerts (secret scanning, Dependabot, CodeQL).
- Review `gh api repos/{owner}/{repo}/actions/runs --paginate --jq '.workflow_runs[].head_sha'`
  against expected commits when something looks off.
