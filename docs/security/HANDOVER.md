# Handover: continuing this security work

Written for a replacement AI agent or maintainer. Read this first, then
[SECURITY_DASHBOARD.md](SECURITY_DASHBOARD.md).

## 1. Where things are

| Path | What it is |
| --- | --- |
| `security/security-policy.json` | machine-readable policy: approved actions, trusted indexes, lifecycle allowlist, intel, sensitive paths |
| `security/exceptions.json`, `security/secret-allowlist.json` | expiring exemptions |
| `security/branch-protection/` | validated protection proposals + dry-run apply script |
| `security/models/` | AI asset registry (schema + template; no assets committed) |
| `security/ipc-schemas/` | bounded message schemas for the native bridge |
| `scripts/security/security_check.py` | the gate (repo checks + untrusted-artefact CLI) |
| `scripts/security/szm_security.py` | reusable inspection library (stdlib only) |
| `scripts/security/model_registry.py` | model/dataset seal + verify |
| `scripts/security/release_integrity.py` | manifest, inventory, detached signature, verification |
| `scripts/security/apply_repository_protection.sh` | owner-only protection apply (dry-run default) |
| `tests/security/` | 88 defensive regression tests + harmless fixtures |
| `.github/workflows/security-gate.yml` | CI gate (PR, main, weekly schedule, reusable) |
| `.agents/skills/szm-secure-development/SKILL.md` | portable rules every future assignment should load |

## 2. First hour of a new session

```bash
git status --short && git log --oneline -5
python3 scripts/security/security_check.py scan --fail-on error
python3 -m unittest discover -s tests/security -p 'test_*.py'
```

If the gate reports errors, do not "fix" it by weakening the rule: either fix the
underlying issue or add an expiring, owner-approved exception.

## 3. How to make a change safely

1. Read the skill (`.agents/skills/szm-secure-development/SKILL.md`).
2. Touch only your scope; security-sensitive paths need owner review.
3. Add a regression test for any new rule or guard (fixtures must be harmless).
4. Update `SECURITY_DASHBOARD.md` when a status changes; update the relevant doc
   when a procedure changes.
5. Run gate + tests. Commit in focused commits with a clear message.

## 4. Known gaps to pick up (in priority order)

1. Apply branch protection / ruleset and the `release` environment (owner).
2. Enable secret scanning + push protection; verify Actions policy (owner).
3. Freeze Python requirement pins per platform; store hashed locks.
4. Add a pinned SBOM generator and make release fail without it.
5. Wire `cad_service/input_guard.py` (and `szm_security.inspect_project_bundle`)
   into the STEP/mesh/project import endpoints.
6. Inspect SZM_AI's Electron configuration and record the baseline.
7. Run the quarterly restore drill and the laptop checklist.

## 5. Things not to do

- Do not push to `main`, disable protections, approve your own PR, rotate or
  revoke credentials, or change organisation settings.
- Do not download or execute payloads to "check" them; use metadata inspection.
- Do not claim a protection exists because a file documenting it exists — check
  whether it is applied (the dashboard separates implemented from proposed).
- Do not mark an unavailable scanner as passed; the gate reports *insufficient
  evidence* instead.

## 6. Continuation commands

```bash
# refresh intel and re-check indicators
$EDITOR security/security-policy.json      # shai_hulud section + verified_on
python3 scripts/security/security_check.py shai-hulud

# inspect a suspicious download without executing it
python3 scripts/security/security_check.py inspect-archive suspect.zip
python3 scripts/security/security_check.py inspect-model suspect.safetensors

# stage a release locally with a disposable key
python3 scripts/security/release_integrity.py keygen /tmp/keys
python3 scripts/security/release_integrity.py seal dist sealed --private-key /tmp/keys/release-signing.key
python3 scripts/security/release_integrity.py verify dist sealed --public-key /tmp/keys/release-signing.pub
```
