# SZM security documentation

This directory is the working security system for SZM Forge (and, for
compatibility, SZM_AI). It is written so a replacement engineer or AI agent can
pick it up without the original context.

## Start here

| Document | What it answers |
| --- | --- |
| [SECURITY_DASHBOARD.md](SECURITY_DASHBOARD.md) | What is protected today, what is still open, what is unverified |
| [THREAT_MODEL.md](THREAT_MODEL.md) | What we are defending against and what we accept |
| [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md) | How the controls fit together |
| [DEPENDENCY_POLICY.md](DEPENDENCY_POLICY.md) | Rules for npm, Python and native dependencies |
| [GITHUB_ACTIONS_HARDENING.md](GITHUB_ACTIONS_HARDENING.md) | Workflow permissions, pinning and untrusted PRs |
| [AI_AGENT_SECURITY.md](AI_AGENT_SECURITY.md) | How agents may access the repository and tools |
| [AI_MODEL_ACQUISITION.md](AI_MODEL_ACQUISITION.md) | Model/dataset acquisition gate |
| [TRAINING_DATA_INTEGRITY.md](TRAINING_DATA_INTEGRITY.md) | Keeping training data trustworthy |
| [LOCAL_SERVICE_SECURITY.md](LOCAL_SERVICE_SECURITY.md) | CAD/AI/bridge services and IPC |
| [PROJECT_FILE_SECURITY.md](PROJECT_FILE_SECURITY.md) | Untrusted project files, CAD assets and archives |
| [CREDENTIAL_MANAGEMENT.md](CREDENTIAL_MANAGEMENT.md) | Token types, storage and rotation triggers |
| [SECURE_BUILD_RELEASE.md](SECURE_BUILD_RELEASE.md) | From reviewed source to verified artefact |
| [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) | Shai-Hulud/compromise playbook and rotation checklist |
| [BACKUP_AND_RECOVERY.md](BACKUP_AND_RECOVERY.md) | Getting back to a known-good state |
| [ADMIN_SETUP_CHECKLIST.md](ADMIN_SETUP_CHECKLIST.md) | Owner-only GitHub settings, with rollback |
| [LAPTOP_SECURITY_CHECKLIST.md](LAPTOP_SECURITY_CHECKLIST.md) | Developer machine baseline |
| [SECURITY_EXCEPTIONS.md](SECURITY_EXCEPTIONS.md) | How to make an exception without losing the control |
| [DEPENDENCY_INTEL_2027.md](DEPENDENCY_INTEL_2027.md) | Supply-chain campaign intel and comparison result |
| [SANITIZED_INVENTORY.md](SANITIZED_INVENTORY.md) | Repository-safe inventory summary |
| [HANDOVER.md](HANDOVER.md) | Instructions for a replacement agent or maintainer |
| [os/](os/OS_SECURITY_ARCHITECTURE.md) | Future SZM Engineering OS security architecture |
| [ACCEPTANCE_REPORT_2027.md](ACCEPTANCE_REPORT_2027.md) | Final acceptance report for this workstream |

The portable agent skill is
[`.agents/skills/szm-secure-development/SKILL.md`](../../.agents/skills/szm-secure-development/SKILL.md).

## How to run the checks

```bash
# Whole repository gate (fails on error-level findings)
python3 scripts/security/security_check.py scan --fail-on error

# Machine-readable + human-readable reports
python3 scripts/security/security_check.py scan --json security-report.json --markdown security-report.md

# Supply-chain indicator comparison only
python3 scripts/security/security_check.py shai-hulud

# Untrusted artefact inspection (never executes the file)
python3 scripts/security/security_check.py inspect-archive download.zip
python3 scripts/security/security_check.py inspect-project project.szm
python3 scripts/security/security_check.py inspect-model model.safetensors
python3 scripts/security/security_check.py validate-ipc security/ipc-schemas/native-command.schema.json msg.json

# Release integrity (staging)
python3 scripts/security/release_integrity.py seal dist sealed --build-id "$(git rev-parse --short HEAD)"
python3 scripts/security/release_integrity.py verify dist sealed

# Defensive regression tests
python3 -m unittest discover -s tests/security -p 'test_*.py' -v
```

`PyYAML` is required for workflow semantics review; without it the gate reports
*insufficient evidence* rather than passing.

## Ground rules for this documentation

- Security-sensitive operational detail stays private (never in public issues or
  PR descriptions).
- We describe what is **implemented**, what is **proposed but owner-only**, and
  what is **unverified**. A missing finding is never reported as proof of safety.
- Nothing here claims the system cannot be compromised.
