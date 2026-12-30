# Security dashboard

Sanitized status of the defensive program. Updated 2026-12-27 (gate run against
branch `arena/a51a5a04-szm-forge`). No confidential values are shown.

## Gate result (last run in this workspace)

| Metric | Value |
| --- | --- |
| Error-level findings | **0** |
| Warning-level findings | 19 (all `PY003`: requirement files not exactly pinned) |
| Informational findings | 59 (`NPM007` floating ranges, `SEC002` synthetic fixtures) |
| Checks executed | 55 (15 workflows, 7 npm lockfiles, 22 Python definition files, native build files, agent configs, secrets, supply-chain intel, local services, exceptions) |
| Insufficient-evidence items | 0 in this environment |
| CI verification | PR head `f56f412d`: `Repository security policy`, `Security regression tests` and `Dependency diff (pull requests)` all **success**; `Security gate (release)` succeeded in the push run before it |
| Defensive regression tests | **93 passing** locally and in CI (`python3 -m unittest discover -s tests/security`) |

Reproduce:

```bash
python3 scripts/security/security_check.py scan --markdown security-report.md
python3 -m unittest discover -s tests/security -p 'test_*.py'
```

## Coverage by area

| Area | Implemented | Status |
| --- | --- | --- |
| Repository protection | CODEOWNERS extended; protection/ruleset JSON + dry-run apply script | **AWAITING OWNER CONFIGURATION** |
| GitHub Actions | all 14 existing workflows hardened (permissions, SHA pins, `persist-credentials: false`); new reusable `security-gate.yml`; `release` environment on the publish job | implemented (environment rules owner-only) |
| npm/JS | lockfile checks, lifecycle allowlist, first-party dependency diff on PRs, scheduled `npm audit` | implemented |
| Python | index/URL checks, unpinned warnings, `pip-audit` scheduled, reproducible procedure documented | implemented (pins partially outstanding) |
| C++/CMake | `URL_HASH` for both FetchContent downloads, git-ref policy, script download checks | implemented; configure not re-run here (no CMake in this sandbox) |
| Secret scanning | 9 credential patterns, tracked-file scan, expiring synthetic-fixture allowlist | implemented |
| Dependency diff (PR) | first-party offline diff of newly introduced sources/scripts/namespaces | implemented, CI green |
| Supply-chain intel | Shai-Hulud/CHAINDROP/TanStack indicator comparison across active lockfiles | implemented; **no matching evidence** in inspected material |
| AI models/datasets | registry schema + seal/verify tooling, format and pickle rejection, `trust_remote_code` enforcement | implemented; no assets registered yet |
| AI agents | portable skill, hook/MCP allowlists, prompt-injection rules, identity rules | implemented |
| Local services | loopback defaults, origin allowlists, DXF import guard, IPC schemas, [AI service account handling](LOCAL_SERVICE_SECURITY.md#ai-service-accounts) | implemented in Forge. SZM_AI Electron baseline unverified |
| Project files/assets | archive/project/model inspectors + tests | implemented; importer wiring currently only on the DXF route |
| Release pipeline | manifest + inventory + signature staging, publish-job verification, tamper test | staging implemented; **production signing enrolment owner-only** |
| OS architecture | specification + threat model + requirements | proposed |
| Incident response | playbook + credential rotation checklist | implemented (unexercised) |

The health dashboard lists matching files and finding types. Its JSON ownership
summary keeps the assignment, PR number and expiry. Use `python3 scripts/claims.py list`
to inspect the full public claims locally. The 11.016 replay prints check names and
outcomes. Pass `--json` with a local output path to inspect measurements.

## Open items

| # | Item | Severity | Owner | Next step |
| --- | --- | --- | --- | --- |
| 1 | Branch protection / ruleset not applied | high | owner | `scripts/security/apply_repository_protection.sh --apply` |
| 2 | `release` environment protection rules not configured | high | owner | see [ADMIN_SETUP_CHECKLIST.md](ADMIN_SETUP_CHECKLIST.md) §2 |
| 3 | Secret scanning + push protection not confirmed enabled | high | owner | §3 |
| 4 | 26 Python requirement entries not exactly pinned | medium | dev | freeze per [DEPENDENCY_POLICY.md](DEPENDENCY_POLICY.md) |
| 5 | SBOM not generated in CI | medium | dev | add pinned generator, fail release when absent |
| 6 | SZM_AI Electron/IPC settings unverified | medium | SZM_AI agent | inspect `main.cjs`/`preload.cjs`, record findings |
| 7 | Only the DXF import route is wired to the input guard | medium | dev | wire STEP/mesh/project importers |
| 8 | Scheduled audit + CodeQL have not run in CI yet | low | dev | check first scheduled run |
| 9 | Shai-Hulud classification for laptops/CI history | unknown | owner | run [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) §6 checks |
| 10 | Exception EXC-2027-001 (puppeteer) expires 2027-03-31 | low | dev | renew or remove |

## Readiness classification

- **DEFENSIVE BASELINE IMPLEMENTED** — gate, tests, workflow hardening, service
  boundaries, release integrity staging.
- **AWAITING OWNER CONFIGURATION** — branch protection, release environment,
  secret-scanning/push-protection, actions policy.
- **AWAITING INDEPENDENT REVIEW** — this change set; and the CMake hash change,
  which could not be configured here (no CMake in the sandbox).
- **AWAITING INCIDENT INVESTIGATION** — any host or CI history outside this
  workspace (no evidence either way).
- **READY FOR CONTROLLED DEVELOPMENT** — yes, with the gate required on PRs.
- **READY FOR RELEASE SECURITY REVIEW** — not yet: SBOM, production signing
  enrolment and the owner settings above are outstanding.

This dashboard does not claim the project is secure or unhackable; it records
measurable risk reduction and what remains open.
