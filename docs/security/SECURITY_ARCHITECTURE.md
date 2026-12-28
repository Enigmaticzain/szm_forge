# Security architecture

## Layers

```
            ┌────────────────────────────────────────────────────────────┐
  people →  │  Agent/human change  ──►  PR  ──►  security gate + review   │
            └────────────────────────────────────────────────────────────┘
                                  │
                        trusted CI (read-only token)
                                  │
        ┌─────────────────────────┴──────────────────────────┐
        │               Source and dependency layer           │
        │  committed lockfiles · pinned actions · URL_HASH    │
        │  lifecycle allowlist · model/dataset registry       │
        └─────────────────────────┬──────────────────────────┘
                                  │
                     build (clean runner, no secrets)
                                  │
        ┌─────────────────────────┴──────────────────────────┐
        │            Artefact layer (manifest + hashes)       │
        │  inventory · SBOM (when available) · signature      │
        └─────────────────────────┬──────────────────────────┘
                                  │
                 protected `release` environment (owner)
                                  │
                            published release
                                  │
        ┌─────────────────────────┴──────────────────────────┐
        │                  Runtime layer                      │
        │  loopback services · bounded parsers · IPC schemas  │
        │  model loading without remote code                  │
        └────────────────────────────────────────────────────┘
```

## Control map

| Control | Where it lives | Enforced by |
| --- | --- | --- |
| Policy (machine readable) | `security/security-policy.json` | `scripts/security/security_check.py` |
| Repository gate | `scripts/security/security_check.py` | `.github/workflows/security-gate.yml`, tests |
| Action pinning registry | `security/security-policy.json` → `approved_actions` | gate rule WF002/WF003/WF004 |
| Lifecycle-script allowlist | `security/security-policy.json` → `dependency_lifecycle_allowlist` | gate rule NPM004 |
| Secret scanning + synthetic-fixture allowlist | `security/secret-allowlist.json` | gate rules SEC-* |
| Expiring exceptions | `security/exceptions.json`, policy `workflow_exceptions` | gate rules EXC001/EXC002 |
| Supply-chain intel | `security/security-policy.json` → `shai_hulud` | gate rules SCH001–SCH006 |
| Untrusted artefact inspection | `scripts/security/szm_security.py` | gate CLI + CAD `input_guard` |
| Model/dataset registry | `security/models/`, `scripts/security/model_registry.py` | registry verify command |
| Release integrity (staging) | `scripts/security/release_integrity.py` | `full-build-release.yml`, tests |
| Repository protection proposals | `security/branch-protection/` | owner applies (documented) |
| Agent rules | `.agents/skills/szm-secure-development/SKILL.md` | gate rules AG001–AG004 |
| Project-file/format boundary | `cad_service/input_guard.py` | CAD service routes + tests |

## Trust boundaries

1. **Untrusted → repository**: pull requests, issues, web content, downloaded
   skills, datasets, model cards. Nothing here may cause code execution with
   repository or deployment credentials.
2. **Untrusted → local process**: project files, DXF/STEP/mesh data, archives,
   model files. Size-bounded, schema-checked, never auto-executed.
3. **Build → release**: the build job never holds signing authority. Release
   publishing runs in a protected environment and verifies the sealed manifest.
4. **Local browser → local service**: loopback binding + explicit origin
   allowlist; a random web page cannot address the CAD/AI services.
5. **Agent → credentials**: agents never receive the owner's long-lived admin
   token; short-lived, scoped credentials only.

## What the architecture deliberately does *not* do

- It does not attempt to block every malicious package (impossible). It reduces
  the chance of executing one, and makes compromise visible quickly.
- It does not require manual approval for ordinary development (that would stop
  the founder's throughput). Stronger review is reserved for security-sensitive
  paths and release.
- It does not run the dependency-audit or CodeQL jobs on every PR (cost and
  runtime); those run weekly and at release.
