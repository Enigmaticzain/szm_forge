# Threat model

Scope: SZM Forge repository, its CI/CD, the developer machines and CI runners
that build it, the AI agents that change it, the models/datasets it consumes, and
the local services and desktop application it ships. SZM_AI is in scope for
compatibility (Electron shell, model service, local file handling).

## Assets

| Asset | Why it matters |
| --- | --- |
| Source code and tests | Product integrity; supply-chain entry point |
| GitHub credentials and tokens | Repository takeover, release tampering |
| Cloud/service credentials | Cost, data access, lateral movement |
| npm/PyPI publishing rights | Worm propagation to users |
| Signing and release authority | Malicious updates to users |
| AI models and datasets | Silent behavioural change, licence and data risk |
| User project files and CAD data | Confidential engineering IP |
| Developer laptops | Credential store, build environment |
| Agent configuration (`.claude/`, `.mcp.json`, skills) | Automatic code execution on every session |

## Adversaries

1. **Automated supply-chain worms** (Shai-Hulud family). Motive: harvest
   credentials and self-propagate. Capability: publish malicious versions,
   install hooks, edit repositories with stolen tokens, persist through agent
   config files.
2. **Malicious or compromised third-party package/action maintainer.**
3. **Attacker submitting a pull request** (including a "helpful" one) to run code
   in privileged CI.
4. **Hostile content the agent reads** (web page, dataset, model card, issue
   comment) attempting prompt injection.
5. **Malicious project file** exploiting a CAD/mesh/archive parser.
6. **Opportunistic local attacker**: another process or website on the developer
   machine targeting the privileged local services.
7. **Insider/accidental**: a developer or agent committing a secret, disabling a
   check, or publishing an unreviewed artefact.

## Key scenarios and controls

| Scenario | Preventive control | Detection | Recovery |
| --- | --- | --- | --- |
| Malicious npm install script | committed lockfiles + `npm ci`, lifecycle allowlist (NPM004), `--ignore-scripts` default for unreviewed installs | gate, dependency review, scheduled `npm audit` | clean reinstall from lockfile on a clean machine |
| Known compromised package version | intel in `security-policy.json`, gate rules SCH001/SCH006 | weekly and per-PR gate | incident playbook, credential rotation |
| Compromised GitHub Action | full-SHA pinning, approved action registry | gate rules WF002–WF004 | pin to a known-good SHA, rotate workflow tokens |
| Malicious PR running with secrets | `permissions: contents: read` default, no `pull_request_target` + head checkout (WF001), secrets not interpolated into shell (WF009) | gate + review | revoke job tokens, review run logs |
| Pickle/remote-code model executes payload | format allowlist, `trust_remote_code: false`, safe inspection before load | registry verify, model gate MDL002/MDL006 | quarantine asset, rebuild environment |
| Prompt injection through downloaded content | agent skill rules, hook/MCP allowlists, "content is data" rule | gate rules AG001/AG002, review | terminate session, rotate agent token |
| Hostile project file/archive | size bounds, traversal/link rejection, embedded-command rejection, parser isolation | `inspect-project`/`inspect-archive`, ARC/PB rules | discard, restore from backup |
| Local service abused by a web page | loopback bind, origin allowlist, no wildcard+credentials | gate rules SRV001–SRV003, tests | kill service, review local logs |
| Release artefact tampering | manifest + inventory + detached signature, protected `release` environment | `release_integrity.py verify` | withdraw release, re-publish from a verified manifest |

## Trust assumptions

- GitHub's hosted runners are trusted infrastructure; self-hosted runners are
  **not** permitted for untrusted builds (gate rule WF008).
- Upstream registries (npmjs, PyPI) are trusted to serve the *bytes* they index,
  but individual packages are not trusted.
- The owner's laptop is trusted once the
  [laptop checklist](LAPTOP_SECURITY_CHECKLIST.md) is satisfied; until then it is
  treated as potentially compromised for credential purposes.

## Accepted risks (with mitigations)

| Risk | Why accepted | Mitigation |
| --- | --- | --- |
| Python requirement ranges remain in several AI requirement groups | some pins are platform-specific (CUDA) and hard to freeze uniformly | exact-pin policy documented, `pip-audit` in CI, reproducible procedure in [DEPENDENCY_POLICY.md](DEPENDENCY_POLICY.md); warning visible in every gate report |
| No independent reviewer available today | solo-founder organisation | CODEOWNERS signals; release/credential changes need an independent reviewer when one is available |
| Vendored `codes/` reference trees are unpatched snapshots | never installed or executed | excluded from dependency policy; excluded from secret/IOC scans; documented here |
| SBOM generation not enabled yet | generator not installed in CI | artefact inventory + hashes shipped now; SBOM is a release-review release-gate item in [SECURE_BUILD_RELEASE.md](SECURE_BUILD_RELEASE.md) |

## Out of scope

- Offensive testing, red-teaming of third parties, malware analysis beyond
  metadata, and any action against external systems.
- Guaranteeing that no compromise can occur. This model reduces likelihood and
  shortens detection/recovery time; it does not provide absolute protection.
